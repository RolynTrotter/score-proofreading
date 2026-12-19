"""check_structure -- does the score have the same bars as its source?

    python3 check_structure.py SCORE.musicxml                      # print its structure
    python3 check_structure.py SCORE.musicxml --source counts.txt  # compare

Run this before any other check when a score or a part was copied, arranged or
transcribed from a printed source. An extra or missing bar puts a player out
with everyone else, and no note-by-note check can see it: every bar adds up.

counts.txt is counted BY HAND from the printed pages. Never make it from the
score being checked, or it will agree with the mistakes. One line per rehearsal
mark, in order, giving the time signature of every bar:

    start: 3/4*12        # the bars before the first mark
    A: 3/4*3 3/2
    B: 3/4*8

Text after # is ignored. Write a composite signature as 2/4+3/8 and unmetered
bars as "free"; common and cut time are 4/4 and 2/2. Count printed bars; ignore repeats and D.S. jumps.
Reads MusicXML (.xml/.musicxml/.mxl). Exits 1 for
a mismatch, 2 if a file can't be read, otherwise 0.
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
import sys
import xml.etree.ElementTree as ET
from itertools import groupby

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scorelib as S           # noqa: E402

START = "start"
METER = r"\d+(?:\+\d+)*/\d+"


def _meter(time):
    """'3/4', '3+2/8', '2/4+3/8' for a composite signature, or 'free'."""
    pairs = zip((b.text or "?" for b in time.findall("beats")),
                (b.text or "?" for b in time.findall("beat-type")))
    return "+".join(f"{b.strip()}/{t.strip()}" for b, t in pairs) or "free"


def read_score(path):
    """([{"mark", "first", "bars"}], findings about the parts) for a MusicXML file."""
    low = path.lower()
    if not low.endswith((".xml", ".musicxml", ".mxl")):
        raise ValueError("the structure check reads MusicXML only; export "
                         f"{os.path.basename(path)} as MusicXML")
    if low.endswith(".mxl"):
        data = S._read_mxl(path)
    else:
        with open(path, "rb") as fh:
            data = fh.read()
    root = S._strip_ns(ET.fromstring(data))
    if root.tag != "score-partwise":
        raise ValueError("only score-partwise MusicXML is supported")
    names = {p.get("id"): (p.findtext("part-name") or "").strip()
             for p in root.iter("score-part")}
    parts = []                      # (unique name, [measure])
    for i, p in enumerate(root.findall("part"), start=1):
        name = names.get(p.get("id")) or f"part {i}"
        if any(name == n for n, _ in parts):
            name = f"{name} ({i})"
        parts.append((name, p.findall("measure")))
    if not parts:
        raise ValueError("no parts in this file")

    findings = []
    if len({len(bars) for _, bars in parts}) > 1:
        findings.append(_finding(
            "part-lengths", "the parts have different numbers of bars: "
            + ", ".join(f"{n} {len(bars)}" for n, bars in parts)))

    sections = [{"mark": START, "first": None, "bars": []}]
    meters, before = {}, None       # the signature in force in each part
    for i in range(max(len(bars) for _, bars in parts)):
        here = [(n, bars[i]) for n, bars in parts if i < len(bars)]
        number = here[0][1].get("number") or str(i + 1)
        marks = {}
        for n, m in here:
            times = [_meter(t) for t in m.findall("attributes/time")]
            if times:
                meters[n] = " and ".join(dict.fromkeys(times))
            for r in m.iter("rehearsal"):
                if r.text and r.text.strip():
                    marks.setdefault(r.text.strip(), []).append(n)

        now = {}
        for n, _ in here:
            if n in meters:
                now.setdefault(meters[n], []).append(n)
        if len(now) > 1 and now != before:
            findings.append(_finding(
                "part-meters", "the parts have different time signatures here: "
                + "; ".join(f"{k} in {', '.join(v)}" for k, v in now.items())
                + ". Fine only if that is deliberate", number, "SUSPECT"))
        before = now
        if len(marks) > 1:
            findings.append(_finding(
                "part-marks", "the parts have different rehearsal marks here: "
                + "; ".join(f"{k} in {', '.join(v)}" for k, v in marks.items()), number))

        if marks:
            sections.append({"mark": next(iter(marks)), "first": None, "bars": []})
        if sections[-1]["first"] is None:
            sections[-1]["first"] = number
        sections[-1]["bars"].append(next(iter(now), "?"))
    return [s for s in sections if s["bars"]], findings


def read_source(path):
    """[{"mark", "bars"}] from a hand count."""
    out = []
    with open(path, encoding="utf-8") as fh:
        for no, raw in enumerate(fh, start=1):
            line = raw.split("#")[0].strip()
            if not line:
                continue
            mark, colon, rest = line.rpartition(":")
            if not colon or not mark.strip():
                raise ValueError(f"{path}, line {no}: expected 'MARK: 4/4*8', got {line!r}")
            bars = []
            for tok in rest.split():
                g = re.fullmatch(rf"({METER}(?:\+{METER})*|free)(?:\*([1-9]\d*))?", tok)
                if not g:
                    raise ValueError(f"{path}, line {no}: can't read {tok!r}")
                bars += [g.group(1)] * int(g.group(2) or 1)
            if not bars:
                raise ValueError(f"{path}, line {no}: no bars given for {mark.strip()!r}")
            out.append({"mark": mark.strip(), "bars": bars})
    if not out:
        raise ValueError(f"{path}: no sections in it")
    return out


def short(bars):
    out = []
    for meter, run in groupby(bars):
        n = len(list(run))
        out.append(f"{meter}*{n}" if n > 1 else meter)
    return " ".join(out)


def _finding(category, message, measure=None, severity="ERROR"):
    return {"severity": severity, "category": category, "message": message,
            "measure": measure, "voices": [], "detail": ""}


def compare(sections, source):
    """Findings for every mark that differs and every stretch whose bars differ.

    A renamed mark never hides its bars: the two sections are still compared.
    Where a mark is missing or added, its bars run on from the section before, so
    that whole stretch is compared as one.
    """
    have = [s["mark"] for s in sections]
    want = [s["mark"] for s in source]
    groups = []                     # (source sections, score sections, marks differ)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(
            None, want, have, autojunk=False).get_opcodes():
        if i2 - i1 == j2 - j1:
            groups += [([a], [b], op != "equal")
                       for a, b in zip(source[i1:i2], sections[j1:j2])]
            continue
        prev = groups.pop() if groups else ([], [], False)
        groups.append((prev[0] + source[i1:i2], prev[1] + sections[j1:j2], True))

    out, offset = [], 0
    for src, sec, renamed in groups:
        a = [b for s in src for b in s["bars"]]
        b = [b for s in sec for b in s["bars"]]
        first = sec[0]["first"] if sec else None
        mark = None
        src_names = ", ".join(s["mark"] for s in src) or "none"
        sec_names = ", ".join(s["mark"] for s in sec) or "none"
        if renamed:
            mark = _finding(
                "rehearsal-marks", f"rehearsal marks differ: the source has {src_names}, "
                f"the score has {sec_names}. The bars under them "
                + ("agree" if a == b else "differ too"), first)
        if a == b:
            out += [mark] if mark else []
            continue
        d = len(b) - len(a)
        offset += d
        if d:
            what = f"{abs(d)} bar{'' if abs(d) == 1 else 's'} {'too many' if d > 0 else 'too few'}"
        else:
            what = "right number of bars, different time signatures"
        out.append(_finding(
            "bar-count" if d else "bar-meters",
            f"section {sec_names if sec else src_names}: {what}. "
            f"Source {len(a)} ({short(a)}), score {len(b)} ({short(b)}). "
            f"After this section the score's numbering is {offset:+d} against the source",
            first))
        out += [mark] if mark else []       # the bars matter more than their label
    return out


def run(score_path, source_path=None):
    """(findings, sections). Without a source, only the parts are compared."""
    sections, findings = read_score(score_path)
    if source_path:
        findings += compare(sections, read_source(source_path))
    return findings, sections


def split(findings):
    """(mismatches, things that may be deliberate, such as two meters at once)."""
    return ([f for f in findings if f["severity"] == "ERROR"],
            [f for f in findings if f["severity"] != "ERROR"])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("--source", help="bars counted by hand from the printed source")
    args = ap.parse_args()
    try:
        findings, sections = run(args.score, args.source)
    except (ValueError, OSError, ET.ParseError) as e:
        print(f"check_structure: {e}", file=sys.stderr)
        sys.exit(2)

    total = sum(len(s["bars"]) for s in sections)
    if not args.source:
        for s in sections:
            print(f"{s['mark']}: {short(s['bars'])}   # from bar {s['first']}")
        print(f"# {total} bars, NOT COMPARED with a source. Count the printed source "
              "by hand and pass it as --source.")
    errors, warnings = split(findings)
    if args.source and not errors:
        print(f"{total} bars; every section matches the source.")
    for group, title in ((errors, "STRUCTURE MISMATCH. Report this first, before any other finding:"),
                         (warnings, "To check, may be deliberate:")):
        if group:
            print(title)
        for f in group:
            at = f"m. {f['measure']}: " if f["measure"] else ""
            print(f"  - {at}{f['message']}")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
