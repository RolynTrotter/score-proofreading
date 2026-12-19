"""selftest -- prove the toolchain works in this environment before trusting it.

    python3 scripts/selftest.py

Builds a four-bar SATB fixture with known faults planted in it, runs every
checker, and asserts each fault is found. Exits non-zero if anything is
missing, so a silent breakage (a changed dependency, a bad install) shows up
before it turns into a wrong proofreading report.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0">
 <work><work-title>Selftest</work-title></work>
 <part-list>
  <score-part id="P1"><part-name>Soprano</part-name></score-part>
  <score-part id="P2"><part-name>Alto</part-name></score-part>
  <score-part id="P3"><part-name>Tenor</part-name></score-part>
  <score-part id="P4"><part-name>Bass</part-name></score-part>
 </part-list>
 {parts}
</score-partwise>
"""

PART = """ <part id="P{n}">
  <measure number="1">
   <attributes><divisions>1</divisions><key><fifths>0</fifths></key>
    <time><beats>4</beats><beat-type>4</beat-type></time>
    <clef><sign>{clef}</sign><line>{line}</line></clef></attributes>
{m1}
  </measure>
  <measure number="2">
{m2}
  </measure>
  <measure number="3">
{m3}
  </measure>
 </part>
"""


def n(step, octv, alter=0, dur=1, lyric=None, syl="single", tie=None):
    a = f"<alter>{alter}</alter>" if alter else ""
    t = f'<tie type="{tie}"/>' if tie else ""
    ly = (f'<lyric number="1"><syllabic>{syl}</syllabic><text>{lyric}</text></lyric>'
          if lyric else "")
    return (f"   <note><pitch><step>{step}</step>{a}<octave>{octv}</octave></pitch>"
            f"<duration>{dur}</duration>{t}<type>quarter</type>{ly}</note>")


def build(path):
    # m1: parallel octaves S/B and parallel fifths A/B
    # m2: alto augmented second, tenor above alto (crossing), short bar in tenor
    # m3: dangling tie in bass, soprano out of range
    parts = []
    spec = [
        ("Soprano", "G", "2",
         [n("C", 5, lyric="Praise"), n("D", 5, lyric="to"), n("E", 5, lyric="the"),
          n("F", 5, lyric="Lord")],
         [n("G", 5, lyric="the"), n("G", 5, lyric="Al", syl="begin"),
          n("A", 5, lyric="migh", syl="middle"), n("A", 5, lyric="ty", syl="end")],
         [n("C", 6, lyric="O"), n("B", 5, lyric="my"), n("A", 5, lyric="soul"),
          n("G", 5, lyric="now")]),
        ("Alto", "G", "2",
         [n("G", 4), n("A", 4), n("B", 4), n("C", 5)],
         [n("E", 4), n("F", 4, 1), n("E", 4, -1), n("D", 4)],
         [n("F", 4), n("F", 4), n("F", 4), n("E", 4)]),
        ("Tenor", "G", "2",
         [n("E", 4), n("F", 4), n("G", 4), n("A", 4)],
         [n("B", 4), n("B", 4), n("C", 5)],
         [n("A", 3), n("A", 3), n("C", 4), n("C", 4)]),
        ("Bass", "F", "4",
         [n("C", 3), n("D", 3), n("E", 3), n("F", 3)],
         [n("E", 3), n("D", 3), n("A", 2), n("A", 2)],
         [n("F", 2, tie="start"), n("G", 3), n("F", 3), n("F", 3)]),
    ]
    for i, (name, clef, line, m1, m2, m3) in enumerate(spec, start=1):
        parts.append(PART.format(n=i, clef=clef, line=line,
                                 m1="\n".join(m1), m2="\n".join(m2), m3="\n".join(m3)))
    with open(path, "w") as fh:
        fh.write(FIXTURE.format(parts="".join(parts)))


EXPECTED = {
    "parallel-octaves": "S/B moving in octaves in m.1",
    "parallel-fifths": "A/B moving in fifths",
    "voice-crossing": "tenor above the alto in m.2",
    "augmented-second": "F#4 to Eb4 in the alto",
    "measure-length": "tenor is a beat short in m.2",
    "dangling-tie": "bass F2 tied to nothing",
    "range-extreme": "soprano C6",
}


# The fixture, marked at bar 2, is one 4/4 bar and then two in section A. The
# "cancelling bars" source has the same total and must still be caught.
def structure_failures(path):
    import check_structure as CS
    out = []
    with open(path) as fh:
        xml = fh.read()
    mark = '<direction><direction-type><rehearsal>A</rehearsal></direction-type></direction>'
    marked = path.replace(".musicxml", "-marked.musicxml")
    with open(marked, "w") as fh:
        fh.write(xml.replace('<measure number="2">', '<measure number="2">' + mark, 1))
    counts = path.replace(".musicxml", "-counts.txt")
    cases = [
        ("matching source", "start: 4/4\nA: 4/4*2  # fine\n", []),
        ("missing bar", "start: 4/4\nA: 4/4*3\n", ["bar-count"]),
        ("extra bar", "start: 4/4\nA: 4/4\n", ["bar-count"]),
        ("cancelling bars", "start: 4/4*2\nA: 4/4\n", ["bar-count", "bar-count"]),
        ("changed meter", "start: 4/4\nA: 4/4 3/4\n", ["bar-meters"]),
        ("renamed mark", "start: 4/4\nB: 4/4*2\n", ["rehearsal-marks"]),
        ("renamed mark hiding a bar", "start: 4/4\nB: 4/4*3\n",
         ["bar-count", "rehearsal-marks"]),
        ("mark missing from the score", "start: 4/4\nA: 4/4\nB: 4/4\n", ["rehearsal-marks"]),
        ("missing mark hiding a bar", "start: 4/4\nA: 4/4*2\nB: 4/4\n",
         ["bar-count", "rehearsal-marks"]),
        ("mark missing from the source", "start: 4/4*3\n", ["rehearsal-marks"]),
        ("extra mark hiding a bar", "start: 4/4*2\n", ["bar-count", "rehearsal-marks"]),
    ]
    for name, text, want in cases:
        with open(counts, "w") as fh:
            fh.write(text)
        got = [f["category"] for f in CS.run(marked, counts)[0]]
        if got != want:
            out.append(f"structure, {name}: expected {want}, got {got}")
    with open(counts, "w") as fh:
        fh.write("A 4/4*x\n")
    try:
        CS.run(marked, counts)
        out.append("structure: an unreadable source file was accepted")
    except ValueError:
        pass
    # parts that disagree with each other, and a composite signature
    time = "<time><beats>4</beats><beat-type>4</beat-type></time>"
    both = "<beats>2</beats><beat-type>4</beat-type><beats>3</beats><beat-type>8</beat-type>"
    head, tail = xml.rsplit(time, 1)
    variants = [
        ("part meters", head + time.replace("<beats>4", "<beats>3") + tail, None, ["part-meters"]),
        ("part marks", xml.replace('<measure number="2">', '<measure number="2">' + mark, 1)
         .replace('<measure number="2">\n', '<measure number="2">'
                  + mark.replace(">A<", ">B<") + "\n", 1), None, ["part-marks"]),
        ("composite, right", xml.replace(time, f"<time>{both}</time>"), "start: 2/4+3/8*3\n", []),
        ("composite, wrong", xml.replace(time, f"<time>{both}</time>"), "start: 2/4*3\n",
         ["bar-meters"]),
    ]
    for name, text, source, want in variants:
        with open(marked, "w") as fh:
            fh.write(text)
        if source:
            with open(counts, "w") as fh:
                fh.write(source)
        got = [f["category"] for f in CS.run(marked, counts if source else None)[0]]
        if got != want:
            out.append(f"structure, {name}: expected {want}, got {got}")
        if name == "part meters" and CS.split(CS.run(marked)[0])[0]:
            out.append("structure: two meters at once was called a mismatch")
    short_part = path.replace(".musicxml", "-short.musicxml")
    head, tail = xml.rsplit('<measure number="3">', 1)
    with open(short_part, "w") as fh:
        fh.write(head + tail.split("</measure>", 1)[1])
    if [f["category"] for f in CS.run(short_part)[0]] != ["part-lengths"]:
        out.append("structure: a part with a bar missing was not reported")
    return out


def main():
    import scorelib
    import check_notes
    import check_lyrics

    tmp = tempfile.mkdtemp(prefix="score-selftest-")
    fx = os.path.join(tmp, "selftest.musicxml")
    build(fx)
    failures = []

    score = scorelib.load(fx)
    roles = {l["role"] for l in score["lines"]}
    if not {"S", "A", "T", "B"} <= roles:
        failures.append(f"role assignment: got {sorted(roles)}")

    prof = check_notes.load_profile()
    findings, slices = check_notes.run(score, prof)
    found = {f["category"] for f in findings}
    for cat, why in EXPECTED.items():
        if cat not in found:
            failures.append(f"missed {cat} ({why})")

    failures += structure_failures(fx)

    lf, vt = check_lyrics.run(score, "score")
    if "S" not in vt or "Almighty" not in vt["S"]:
        failures.append(f"lyric reassembly: got {vt.get('S')!r}")

    try:
        import pdf_extract          # noqa: F401
        pdf_ok = True
    except SystemExit:
        pdf_ok = False
    except ImportError:
        pdf_ok = False

    wl = os.path.join(os.path.dirname(HERE), "assets", "wordlist.txt.gz")
    if not os.path.exists(wl):
        failures.append("assets/wordlist.txt.gz is missing (spelling checks degraded)")
    cat = os.path.join(os.path.dirname(HERE), "references", "sources.json")
    if os.path.exists(cat):
        json.load(open(cat, encoding="utf-8"))
    else:
        failures.append("references/sources.json is missing")

    print(f"fixture: {fx}")
    print(f"note checks: {len(findings)} findings over {len(slices)} slices")
    print(f"lyric checks: {len(lf)} findings")
    print(f"pdf support: {'yes' if pdf_ok else 'NO -- pip install pdfplumber --break-system-packages'}")
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(f"  - {f}")
        sys.exit(1)
    print("\nall checks present and correct")


if __name__ == "__main__":
    main()
