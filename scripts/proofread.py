"""proofread -- run every check that the available inputs support and write
one Markdown report.

    python3 proofread.py --pdf Anthem.pdf
    python3 proofread.py --score Anthem.musicxml --pdf Anthem.pdf --out report.md
    python3 proofread.py --score Anthem.mxl --profile style.json \
                         --source-text donne_holy_sonnet_14.txt

Give it whatever you have. With a score file it checks notes; with a PDF it
checks words, layout and page turns and renders images you can look at; with
both it cross-checks the two.

The report is a draft for a human editor, not a verdict. Read the images.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scorelib as S           # noqa: E402
import check_notes as CN       # noqa: E402
import check_lyrics as CL      # noqa: E402
import check_structure as CS   # noqa: E402

SEV = ["ERROR", "SUSPECT", "STYLE", "INFO"]
HEAD = {
    "ERROR": ("Errors", "Things that are wrong on the page. Fix before anyone sings it."),
    "SUSPECT": ("Worth a second look",
                "Departures from your usual practice. Some will be deliberate; "
                "the point is that you decided, not that the software approved."),
    "STYLE": ("Style notes",
              "Textbook rules broken in ways you break elsewhere too. Listed so the "
              "record is complete, not because they need changing."),
    "INFO": ("Observations", "Neither good nor bad — context for the rest."),
}


def loc(f):
    if f.get("measure"):
        b = f.get("beat")
        return f"m. {f['measure']}" + (f", beat {b:g}" if b else "")
    return f.get("where") or "—"


def voices_of(f):
    v = f.get("voices") or []
    return "/".join(v) if v else (f.get("where") or "")


def table(rows, headers):
    if not rows:
        return "_none_\n"
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        cells = [str(c).replace("|", "\\|").replace("\n", " ") for c in r]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def page_turn_notes(extract):
    """A page turn is only usable if somebody has a rest at the moment of it."""
    notes = []
    pages = extract.get("pages", [])
    if len(pages) < 2:
        return notes
    for p in pages[:-1]:
        notes.append((p["page"], p["systems"], sum(p["measures_per_system"])))
    return notes


def build_report(args, score, notes_findings, lyric_findings, voice_text,
                 extract, profile, structure=()):
    now = datetime.date.today().isoformat()
    title = args.title or (score and score["work"].get("title")) \
        or os.path.basename(args.pdf or args.score or "score")
    L = [f"# Proofreading report — {title}", ""]

    inputs = []
    if args.score:
        inputs.append(f"`{os.path.basename(args.score)}` (notes, rhythm, underlay)")
    if args.pdf:
        tier = extract.get("tier") if extract else "?"
        inputs.append(f"`{os.path.basename(args.pdf)}` (text, layout"
                      + (", pitches read from glyph positions" if tier == "A" else "")
                      + ")")
    L += [f"_{now}_ · checked from " + " and ".join(inputs) if inputs else now, ""]

    if score:
        roles = ", ".join(f"{l['role']}={l['part_name']}" for l in score["lines"]
                          if l["role"] and l["role"] != "acc")
        L += [f"Parts read as: {roles}.", ""]
    if extract and extract.get("tier") == "B":
        L += ["> This PDF's music font carries no character mapping, so no pitches "
              "were read from it. Notes below come from the score file if one was "
              "given; otherwise the note-level checks did not run. A MusicXML "
              "export would close that gap.", ""]
    if extract and extract.get("ligature_map"):
        fixes = ", ".join(f"`{k}` → `{v}`" for k, v in extract["ligature_map"].items())
        L += [f"Ligature glyphs repaired while reading the text: {fixes}. "
              "(Engraving fonts steal the ligature slots, so `flower` extracts as "
              "`6ow'r`. Words below are the repaired forms.)", ""]

    # an extra or missing bar outranks everything else in the report
    mismatches, warnings = CS.split(structure)
    if mismatches:
        L += ["## Structure", "",
              "**The bars do not line up. Settle this before anything below:** a player "
              "with an extra or missing bar is out with everyone else, and the bar "
              "numbers in the rest of this report follow the score, not the source.", "",
              table([[loc(f), f["category"], f["message"]] for f in mismatches],
                    ["Where", "Kind", "What"]), ""]
    elif getattr(args, "source_structure", None):
        L += ["Structure: every section has the same bars and time signatures as the "
              "source.", ""]
    elif args.score:
        L += ["> Structure **not compared with a source**. If this was copied or "
              "arranged from a printed score, count its bars section by section and "
              "run `check_structure.py` before relying on anything below.", ""]
    if warnings:
        L += ["Structure, to check (may be deliberate):", ""]
        L += [f"- {loc(f)} — {f['message']}" for f in warnings] + [""]

    counts = Counter(f["severity"] for f in notes_findings) \
        + Counter(f["severity"] for f in lyric_findings) \
        + Counter(f["severity"] for f in structure)
    L += ["## Summary", "",
          table([[s, counts.get(s, 0)] for s in SEV], ["Severity", "Count"]), ""]

    firsts = [f for f in notes_findings if f["severity"] == "ERROR"][:5]
    if firsts:
        L += ["**Fix these first**", ""]
        for f in firsts:
            L.append(f"- {loc(f)} — {f['message']}")
        L.append("")

    # --- note findings by severity
    for sev in SEV:
        rows = [[loc(f), voices_of(f), f["category"], f["message"]]
                for f in notes_findings if f["severity"] == sev]
        if not rows:
            continue
        h, blurb = HEAD[sev]
        L += [f"## {h}", "", blurb, "",
              table(rows, ["Where", "Voices", "Kind", "What"]), ""]
        detail = {}
        for f in notes_findings:
            if f["severity"] == sev and f.get("detail"):
                detail.setdefault(f["category"], f["detail"])
        if detail:
            L.append("<details><summary>Why these matter</summary>\n")
            for cat, d in sorted(detail.items()):
                L.append(f"- **{cat}** — {d}")
            L.append("\n</details>\n")

    # --- lyrics
    L += ["## Lyrics and text", ""]
    if lyric_findings:
        L.append(table([[f["severity"], f["category"], f.get("where") or "", f["message"]]
                        for f in lyric_findings],
                       ["Severity", "Kind", "Where", "What"]))
    else:
        L.append("_Nothing found._\n")
    if voice_text:
        L += ["", "<details><summary>Text as extracted, voice by voice</summary>\n"]
        for role, t in voice_text.items():
            L.append(f"**{role}** — {t}\n")
        L.append("</details>\n")

    # --- layout
    if extract:
        lay = extract.get("layout", {})
        L += ["## Layout and engraving", "",
              f"- {lay.get('page_count')} pages, {lay.get('total_systems')} systems, "
              f"about {lay.get('total_measures')} measures",
              ]
        pp = ", ".join(f"p{p['page']}: {p['systems']} sys / "
                       f"{sum(p['measures_per_system'])} bars"
                       for p in extract.get("pages", [])[:20])
        L += [f"- per page — {pp}"]
        a = extract.get("measure_number_audit") or {}
        if a.get("checked"):
            if a.get("mismatches"):
                d = a["first_divergence"]
                L += [f"- **the printed measure numbers and the counted barlines "
                      f"disagree** from system {d['system_index']} on page {d['page']}: "
                      f"the page says bar {d['printed']}, counting the barlines gives "
                      f"{d['counted']}. Either a bar number is wrong on the page or a "
                      f"barline is being miscounted — look at that system."]
            else:
                L += [f"- printed measure numbers agree with the counted barlines "
                      f"({a['total_counted']} bars), which is a good sign that the "
                      f"numbering is intact"]
        L += [""]
        turns = page_turn_notes(extract)
        if turns:
            L += ["**Page turns.** There is a turn after each of pages "
                  + ", ".join(str(p) for p, _, _ in turns)
                  + ". Check each one against the parts: a turn needs a rest, a held "
                    "note, or a repeat that gives somebody a free hand. The script "
                    "cannot tell whether that rest exists — look at the images.", ""]
        if extract.get("images"):
            L += ["Rendered pages for visual checking:", ""]
            for p in extract["images"][:60]:
                L.append(f"- `{p}`")
            L.append("")

    # --- copyright
    L += ["## Copyright and credits", ""]
    cat_path = os.path.join(os.path.dirname(HERE), "references", "sources.json")
    hits = []
    if os.path.exists(cat_path):
        cat = json.load(open(cat_path, encoding="utf-8"))
        hay = (title + " " + " ".join(voice_text.values())[:400]).lower()
        for e in cat["entries"]:
            key = e["title"].lower()
            if key in hay or any(w in hay for w in key.split() if len(w) > 5):
                hits.append(e)
    if hits:
        L.append(table([[e["title"], e.get("status", "?"), e.get("holder", "—"),
                         (e.get("notes") or "")[:160]] for e in hits],
                       ["Source", "Status", "Holder", "Notes"]))
    else:
        L.append("_No catalogue match. Work through `references/copyright.md`: "
                 "identify the tune, the text, any translation, and any harmonisation "
                 "you quoted, and clear each one separately._\n")
    if score and score["work"].get("copyright"):
        L += ["", f"Rights line in the file: `{score['work']['copyright']}`", ""]

    L += ["## What was and was not checked", "",
          "Checked mechanically: " + ", ".join(sorted({f["category"] for f in notes_findings}
                                                      | {f["category"] for f in lyric_findings}
                                                      | {f["category"] for f in structure})
                                               ) or "nothing", "",
          "**Not** checked mechanically, and still needing your eyes or mine:",
          "- whether the music is any good",
          "- accidentals that are right but confusing, and cautionaries that are missing",
          "- slurs, phrasing, articulation, dynamics and hairpin placement",
          "- beaming against the text, and stem/beam direction in divisi",
          "- collisions between lyrics, hairpins and ledger lines",
          "- page turns (see above), cue notes, rehearsal marks",
          "- organ registration: whether each manual change has a registration, and "
          "whether the piece is playable by two hands and two feet",
          "- text underlay in the parts you did not export",
          ""]
    if profile.get("corpus"):
        c = profile["corpus"]
        L += [f"_Idiom profile: {len(c.get('files', []))} of your scores, "
              f"{c.get('measures', 0)} measures._", ""]
    else:
        L += ["_No idiom profile loaded — severities are the textbook defaults. "
              "Run `learn_style.py` over your own MusicXML exports to calibrate._", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", help="MusicXML / .mxl / .mscz / scorelib JSON")
    ap.add_argument("--pdf")
    ap.add_argument("--out", default="proofreading-report.md")
    ap.add_argument("--profile")
    ap.add_argument("--source-text")
    ap.add_argument("--source-structure",
                    help="bars counted by hand from the printed source "
                         "(format: check_structure.py --help)")
    ap.add_argument("--title")
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    if not args.score and not args.pdf:
        sys.exit("give --score, --pdf, or both")

    if args.source_structure and not args.score:
        sys.exit("--source-structure needs --score")

    structure = []
    if args.score and args.score.lower().endswith((".xml", ".musicxml", ".mxl")):
        try:
            structure, _ = CS.run(args.score, args.source_structure)
        except (ValueError, OSError, CS.ET.ParseError) as e:
            print(f"structure check: {e}", file=sys.stderr)
            sys.exit(2)
    elif args.source_structure:
        sys.exit("--source-structure needs the score as MusicXML")

    workdir = args.workdir or (os.path.splitext(args.out)[0] + "-files")
    os.makedirs(workdir, exist_ok=True)

    profile = CN.load_profile(args.profile)
    if args.strict:
        for k, v in profile["severity"].items():
            if v in ("STYLE", "INFO"):
                profile["severity"][k] = "SUSPECT"

    score = None
    notes_findings = []
    if args.score:
        score = json.load(open(args.score)) if args.score.lower().endswith(".json") \
            else S.load(args.score)
        notes_findings = CN.condense(CN.run(score, profile)[0])

    extract = None
    if args.pdf:
        import pdf_extract
        extract = pdf_extract.analyse(
            args.pdf, os.path.join(workdir, "pdf"),
            do_render=not args.no_render, dpi=args.dpi, crop_systems=True)

    if score:
        lyric_findings, voice_text = CL.run(score, "score", args.source_text)
    elif extract:
        lyric_findings, voice_text = CL.run(extract, "pdf", args.source_text)
    else:
        lyric_findings, voice_text = [], {}
    lyric_findings = sorted(lyric_findings, key=lambda f: CL.SEV_ORDER.get(f["severity"], 9))

    report = build_report(args, score, notes_findings, lyric_findings, voice_text,
                          extract, profile, structure)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(report)

    json.dump({"structure": structure, "notes": notes_findings, "lyrics": lyric_findings,
               "voice_text": voice_text},
              open(os.path.join(workdir, "findings.json"), "w"), indent=1)

    counts = Counter(f["severity"] for f in notes_findings) \
        + Counter(f["severity"] for f in lyric_findings) \
        + Counter(f["severity"] for f in structure)
    mismatches = CS.split(structure)[0]
    if mismatches:
        print("STRUCTURE MISMATCH -- report this first:")
        for f in mismatches:
            print(f"  {loc(f)}: {f['message']}")
    print(f"{args.out}: " + ", ".join(f"{counts.get(s,0)} {s}" for s in SEV))
    if extract and extract.get("images"):
        print(f"  {len(extract['images'])} images in {workdir}/pdf/images "
              "— read them, the script cannot see slurs or collisions")


if __name__ == "__main__":
    main()
