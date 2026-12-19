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

Text after # is ignored. Count printed bars; ignore repeats and D.S. jumps.
Reads MusicXML (.xml/.musicxml/.mxl). Exits 1 if anything differs.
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


def read_score(path):
    """([{"mark", "first", "bars"}], {part name: bar count}) for a MusicXML file."""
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
    parts, counts = [], {}
    for i, p in enumerate(root.findall("part"), start=1):
        bars = p.findall("measure")
        parts.append(bars)
        name = names.get(p.get("id")) or f"part {i}"
        counts[f"{name} ({i})" if name in counts else name] = len(bars)
    if not parts:
        raise ValueError("no parts in this file")

    sections, meter = [{"mark": START, "first": None, "bars": []}], "?"
    for i in range(max(len(p) for p in parts)):
        here = [p[i] for p in parts if i < len(p)]
        for m in here:
            t = m.find("attributes/time")
            if t is not None and t.findtext("beats"):
                meter = f"{t.findtext('beats').strip()}/{(t.findtext('beat-type') or '?').strip()}"
                break
        mark = next((r.text.strip() for m in here for r in m.iter("rehearsal")
                     if r.text and r.text.strip()), None)
        if mark:
            sections.append({"mark": mark, "first": None, "bars": []})
        if sections[-1]["first"] is None:
            sections[-1]["first"] = here[0].get("number") or str(i + 1)
        sections[-1]["bars"].append(meter)
    return [s for s in sections if s["bars"]], counts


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
                g = re.fullmatch(r"(\d+(?:\+\d+)*/\d+)(?:\*([1-9]\d*))?", tok)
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


def _finding(category, message, measure=None):
    return {"severity": "ERROR", "category": category, "message": message,
            "measure": measure, "voices": [], "detail": ""}


def compare(sections, source):
    """One finding per section that differs from the source."""
    out, offset = [], 0
    have = [s["mark"] for s in sections]
    want = [s["mark"] for s in source]
    ops = difflib.SequenceMatcher(None, want, have, autojunk=False).get_opcodes()
    for op, i1, i2, j1, j2 in ops:
        if op != "equal":
            offset += (sum(len(s["bars"]) for s in sections[j1:j2])
                       - sum(len(s["bars"]) for s in source[i1:i2]))
            out.append(_finding(
                "rehearsal-marks",
                f"rehearsal marks differ: the source has {', '.join(want[i1:i2]) or 'none'} "
                f"where the score has {', '.join(have[j1:j2]) or 'none'}; settle this "
                "before trusting the counts on either side",
                sections[j1]["first"] if j1 < len(sections) else None))
            continue
        for src, sec in zip(source[i1:i2], sections[j1:j2]):
            if src["bars"] == sec["bars"]:
                continue
            d = len(sec["bars"]) - len(src["bars"])
            offset += d
            if d:
                what = (f"{abs(d)} bar{'' if abs(d) == 1 else 's'} "
                        f"{'too many' if d > 0 else 'too few'}")
            else:
                what = "right number of bars, different time signatures"
            out.append(_finding(
                "bar-count" if d else "bar-meters",
                f"section {sec['mark']}: {what}. Source {len(src['bars'])} "
                f"({short(src['bars'])}), score {len(sec['bars'])} ({short(sec['bars'])}). "
                f"After this section the score's numbering is {offset:+d} against the source",
                sec["first"]))
    return out


def run(score_path, source_path=None):
    """(findings, sections). Without a source, only the parts are compared."""
    sections, counts = read_score(score_path)
    findings = []
    if len(set(counts.values())) > 1:
        findings.append(_finding(
            "part-lengths", "the parts have different numbers of bars: "
            + ", ".join(f"{k} {v}" for k, v in counts.items())))
    if source_path:
        findings += compare(sections, read_source(source_path))
    return findings, sections


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score")
    ap.add_argument("--source", help="bars counted by hand from the printed source")
    args = ap.parse_args()
    try:
        findings, sections = run(args.score, args.source)
    except (ValueError, OSError, ET.ParseError) as e:
        sys.exit(f"check_structure: {e}")

    total = sum(len(s["bars"]) for s in sections)
    if not args.source:
        for s in sections:
            print(f"{s['mark']}: {short(s['bars'])}   # from bar {s['first']}")
        print(f"# {total} bars, NOT COMPARED with a source. Count the printed source "
              "by hand and pass it as --source.")
    elif not findings:
        print(f"{total} bars; every section matches the source.")
    if findings:
        print("STRUCTURE MISMATCH. Report this first, before any other finding:")
        for f in findings:
            at = f"m. {f['measure']}: " if f["measure"] else ""
            print(f"  - {at}{f['message']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
