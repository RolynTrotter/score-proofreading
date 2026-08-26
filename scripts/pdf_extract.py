"""pdf_extract -- pull everything machine-readable out of an engraved score PDF.

    python3 pdf_extract.py SCORE.pdf --out DIR [--render] [--dpi 200]
                                     [--pages 1-4] [--systems]

Writes DIR/extract.json and prints a summary. With --render, also writes page
images; with --systems, one cropped PNG per system (much easier to read).

What comes out, and how much to trust it
----------------------------------------
RELIABLE on any PDF:  lyrics, tempo/expression/registration text, part names,
                      title and credit block, page/system/staff layout,
                      measure numbers, page-turn analysis.
TIER A PDFs only:     pitches and durations. Tier A means the PDF's music font
                      carries a usable ToUnicode map (Dorico, MuseScore, and
                      most Finale exports). Tier B (many Sibelius PDFs,
                      LilyPond) gives notehead *positions* but no glyph
                      identity -- ask for a MusicXML export instead of guessing.

Nothing here does optical music recognition. Extracted pitches are a
convenience for spotting gross problems, never authority for an edit.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict

try:
    import pdfplumber
except ImportError:
    sys.exit("pdfplumber is required:  pip install pdfplumber --break-system-packages")

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")

MUSIC_FONT_RE = re.compile(
    r"(bravura|emmentaler|maestro|opus|petaluma|leland|sonata|november|gonville|"
    r"mscore|finale|engraver|inkpen|helsinki|musicalsymbol|feta|smufl|profondo|"
    r"ash|golden|beethoven|steinberg)", re.I)

# Legacy "music text" mapping shared by Finale Maestro, Sibelius Opus and the
# ToUnicode tables Dorico writes for Bravura. Verified against real exports.
LEGACY_GLYPH = {
    "œ": ("notehead", "quarter"),      # black notehead with stem
    "š": ("notehead", "quarter"),
    "˙": ("notehead", "half"),
    "w": ("notehead", "whole"),
    "W": ("notehead", "breve"),
    "™": ("dot", None),
    "#": ("accidental", 1), "b": ("accidental", -1), "n": ("accidental", 0),
    "‹": ("accidental", 2), "??": ("accidental", -2),
    "&": ("clef", "G2"), "?": ("clef", "F4"), "B": ("clef", "C3"),
    "∑": ("rest", "measure"), "Ó": ("rest", 2.0), "Œ": ("rest", 1.0),
    "‰": ("rest", 0.5), "≈": ("rest", 0.25), "Ù": ("rest", 4.0), "∏": ("rest", 4.0),
    "J": ("flag", 0.5), "K": ("flag", 0.25), "R": ("flag", 0.5),
}
# SMuFL codepoints (U+E000..U+F8FF) that matter for pitch reading
SMUFL = {
    0xE0A2: ("notehead", "quarter"), 0xE0A3: ("notehead", "half"),
    0xE0A4: ("notehead", "whole"), 0xE0A0: ("notehead", "breve"),
    0xE1D5: ("notehead", "quarter"), 0xE1D3: ("notehead", "half"),
    0xE260: ("accidental", -1), 0xE261: ("accidental", 0), 0xE262: ("accidental", 1),
    0xE263: ("accidental", 2), 0xE264: ("accidental", -2),
    0xE050: ("clef", "G2"), 0xE062: ("clef", "F4"), 0xE05C: ("clef", "C3"),
    0xE1E7: ("dot", None),
    0xE4E3: ("rest", 4.0), 0xE4E4: ("rest", 2.0), 0xE4E5: ("rest", 1.0),
    0xE4E6: ("rest", 0.5), 0xE4E7: ("rest", 0.25),
}

CLEF_REF = {   # diatonic pitch (octave*7+step) sitting on the BOTTOM staff line
    "G2": 4 * 7 + 2,     # E4
    "F4": 3 * 7 + 4,     # G3  (bottom line of bass clef)
    "C3": 3 * 7 + 3,     # F3  (bottom line of alto clef)
    "C4": 3 * 7 + 1,     # D3  (tenor clef)
    "G2-8": 3 * 7 + 2,   # E3  (octave-down treble, tenor part)
}
DIATONIC = "CDEFGAB"
SHARP_ORDER = ["F", "C", "G", "D", "A", "E", "B"]
FLAT_ORDER = ["B", "E", "A", "D", "G", "C", "F"]


# ------------------------------------------------------------------ wordlist

_WORDS = None


def words():
    global _WORDS
    if _WORDS is None:
        p = os.path.join(ASSETS, "wordlist.txt.gz")
        if os.path.exists(p):
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                _WORDS = {w.strip().lower() for w in fh if w.strip()}
        else:
            _WORDS = set()
    return _WORDS


# --------------------------------------------------------------- ligatures

LIGATURES = ["fl", "fi", "ff", "ffi", "ffl", "ft", "tt"]


def find_ligature_map(tokens):
    """Engravers' music fonts often steal the ligature slots, so 'flower'
    extracts as '6ow'r' or '/ow'r'. Work out, per document, which stray
    character stands for which ligature."""
    wl = words()
    if not wl:
        return {}
    suspects = Counter()
    for tok in tokens:
        for i, ch in enumerate(tok):
            if ch.isalpha() or ch in "'’-":
                continue
            rest = tok[i + 1:]
            if rest and rest[0].isalpha():
                suspects[ch] += 1
    mapping = {}
    for ch, n in suspects.items():
        if n < 1:
            continue
        best, best_hits = None, 0
        for lig in LIGATURES:
            hits = 0
            for tok in tokens:
                if ch not in tok:
                    continue
                cand = tok.replace(ch, lig).strip("'’,.;:!?“”\"()").lower()
                cand = cand.replace("’", "'")
                if cand in wl or cand.replace("'", "") in wl:
                    hits += 1
            if hits > best_hits:
                best, best_hits = lig, hits
        if best and best_hits:
            mapping[ch] = best
    return mapping


def repair_ligatures(text, mapping):
    if not mapping:
        return text
    out = []
    for tok in re.split(r"(\s+)", text):
        if tok.strip() and any(ch in tok for ch in mapping):
            fixed = tok
            for ch, lig in mapping.items():
                if ch in fixed and re.search(re.escape(ch) + r"[A-Za-z]", fixed):
                    fixed = fixed.replace(ch, lig)
            tok = fixed
        out.append(tok)
    return "".join(out)


def normalise(text):
    return (text.replace("’", "'").replace("‘", "'")
                .replace("“", '"').replace("”", '"')
                .replace("–", "-").replace("—", "--")
                .replace("ﬁ", "fi").replace("ﬂ", "fl"))


# ------------------------------------------------------------------- staves

def horizontal_segments(page):
    segs = []
    for ln in page.lines:
        if abs(ln["y0"] - ln["y1"]) < 0.6 and abs(ln["x1"] - ln["x0"]) > 30:
            segs.append((ln["x0"], ln["x1"], (ln["top"] + ln["bottom"]) / 2))
    for r in page.rects:
        h = abs(r["y1"] - r["y0"])
        w = abs(r["x1"] - r["x0"])
        if h < 1.6 and w > 30:
            segs.append((r["x0"], r["x1"], (r["top"] + r["bottom"]) / 2))
    return segs


def detect_staves(page):
    """Group horizontal rules into 5-line staves. Returns list of dicts."""
    segs = horizontal_segments(page)
    if not segs:
        return []
    segs.sort(key=lambda s: s[2])
    rows = []
    for x0, x1, y in segs:
        if rows and abs(rows[-1]["y"] - y) < 0.8 and not (x1 < rows[-1]["x0"] or x0 > rows[-1]["x1"]):
            r = rows[-1]
            r["x0"], r["x1"] = min(r["x0"], x0), max(r["x1"], x1)
        else:
            rows.append({"x0": x0, "x1": x1, "y": y})

    staves, i = [], 0
    while i + 4 < len(rows):
        window = rows[i:i + 5]
        gaps = [window[j + 1]["y"] - window[j]["y"] for j in range(4)]
        if not gaps or min(gaps) <= 0:
            i += 1
            continue
        if max(gaps) - min(gaps) < 0.35 * statistics.mean(gaps) and 3 < statistics.mean(gaps) < 30:
            staves.append({
                "top": window[0]["y"], "bottom": window[4]["y"],
                "space": statistics.mean(gaps),
                "x0": min(w["x0"] for w in window), "x1": max(w["x1"] for w in window),
                "lines": [w["y"] for w in window],
            })
            i += 5
        else:
            i += 1
    return staves


def system_brackets(page, staves):
    """The vertical rule down the left edge of a system, which is the only
    reliable statement of where one system stops and the next begins.

    Spacing alone will not do it: on a real organ score the gap between two
    systems can be smaller than the gap between two staves inside one."""
    if not staves:
        return []
    sp = staves[0]["space"]
    xmin = min(s["x0"] for s in staves)
    spans = []
    for r in list(page.rects) + list(page.lines):
        if abs(r["x1"] - r["x0"]) > 2.5:
            continue
        if not (xmin - 4 <= r["x0"] <= xmin + 8 * sp):
            continue
        if (r["bottom"] - r["top"]) < 1.5 * (staves[0]["bottom"] - staves[0]["top"]):
            continue
        spans.append((r["top"], r["bottom"]))
    spans.sort()
    merged = []
    for t, b in spans:
        if merged and t <= merged[-1][1] + sp:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([t, b])
    return merged


def group_systems(staves, page_width, page=None):
    """Staves that belong to one system.

    Primary evidence is the system's left bracket. Where that is missing, fall
    back to splitting at the conspicuously large vertical gaps."""
    if not staves:
        return []
    groups = None
    if page is not None:
        spans = system_brackets(page, staves)
        if spans:
            bucket = {i: [] for i in range(len(spans))}
            loose = []
            tol = staves[0]["space"]
            for st in staves:
                mid = (st["top"] + st["bottom"]) / 2
                for i, (t, b) in enumerate(spans):
                    if t - tol <= mid <= b + tol:
                        bucket[i].append(st)
                        break
                else:
                    loose.append(st)
            groups = [g for g in bucket.values() if g]
            for st in loose:                       # first system often sits
                placed = False                     # left of the bracket run
                for g in groups:
                    if abs(st["top"] - g[-1]["bottom"]) < 2.5 * tol or \
                            abs(g[0]["top"] - st["bottom"]) < 2.5 * tol:
                        g.append(st)
                        placed = True
                        break
                if not placed:
                    groups.append([st])
            for g in groups:
                g.sort(key=lambda s: s["top"])
            groups.sort(key=lambda g: g[0]["top"])

    if not groups:
        gaps = [staves[i + 1]["top"] - staves[i]["bottom"] for i in range(len(staves) - 1)]
        cut = max(1.75 * statistics.median(gaps), 6 * staves[0]["space"]) if gaps \
            else float("inf")
        groups, cur = [], [staves[0]]
        for st, gap in zip(staves[1:], gaps):
            aligned = abs(st["x0"] - cur[-1]["x0"]) < 0.10 * page_width
            if aligned and gap <= cut:
                cur.append(st)
            else:
                groups.append(cur)
                cur = [st]
        groups.append(cur)
    systems = groups
    return [{
        "staves": s,
        "top": min(x["top"] for x in s), "bottom": max(x["bottom"] for x in s),
        "x0": min(x["x0"] for x in s), "x1": max(x["x1"] for x in s),
    } for s in systems if s]


def barlines_in(page, system):
    """Count measures from the vertical rules that act as barlines.

    A stem can be as long as a staff is tall, so "spans one staff" over-counts
    badly -- a four-page organ piece came out with 202 bars instead of 66.
    Prefer rules that span the WHOLE system (which is what an organ or piano
    score draws), and only fall back to per-staff rules when a score barlines
    each staff separately."""
    sp = system["staves"][0]["space"]
    tol = 0.6 * sp
    verticals = []
    for r in list(page.rects) + list(page.lines):
        if abs(r["x1"] - r["x0"]) > 2.2 or (r["bottom"] - r["top"]) < 2 * sp:
            continue
        verticals.append((round((r["x0"] + r["x1"]) / 2, 1), r["top"], r["bottom"]))

    spanning = sorted({x for x, t, b in verticals
                       if t <= system["top"] + tol and b >= system["bottom"] - tol})
    if len(spanning) >= 2:
        return _dedupe(spanning, 1.4 * sp)

    # Otherwise a barline is a vertical that crosses the SAME x in more than one
    # staff. A stem is tall enough to span its own staff but never lines up with
    # a stem in the staff below, so this is what separates the two.
    per_staff = []
    for st in system["staves"]:
        xs = sorted({x for x, t, b in verticals
                     if t <= st["top"] + tol and b >= st["bottom"] - tol})
        per_staff.append(_dedupe(xs, 1.4 * sp))
    if len(per_staff) < 2:
        return per_staff[0] if per_staff else []
    # A real barline is drawn through every staff of the system. A stem is
    # never echoed at the same x in all of them, so insisting on unanimity
    # throws the stems out.
    need = len(per_staff) - 1
    shared = []
    for x in per_staff[0]:
        hits = sum(1 for other in per_staff[1:]
                   if any(abs(x - y) <= 0.7 * sp for y in other))
        if hits >= need:
            shared.append(x)
    if len(shared) < 2 and need > 1:            # a staff that stops early
        shared = [x for x in per_staff[0]
                  if sum(1 for other in per_staff[1:]
                         if any(abs(x - y) <= 0.7 * sp for y in other)) >= need - 1]
    return _dedupe(shared, 1.4 * sp) if len(shared) >= 2 \
        else max(per_staff, key=len)


def _dedupe(xs, tol):
    """Collapse the two rules of a double barline, or a barline drawn twice."""
    out = []
    for x in xs:
        if not out or x - out[-1] > tol:
            out.append(x)
    return out


# -------------------------------------------------------------------- text

def _drop_fake_bold(row):
    """Bold text is often faked by drawing every glyph twice a hair apart, so
    'molto rall.' extracts as 'mmoollttoo rraallll..'. Drop the second copy."""
    out = []
    for c in row:
        if out:
            prev = out[-1]
            if (c["text"] == prev["text"]
                    and abs(c["x0"] - prev["x0"]) < 0.35 * max(1.0, c["size"] * 0.1 + 0.6)
                    and abs(c["top"] - prev["top"]) < 0.6):
                continue
        out.append(c)
    return out


def _word_gap(gaps, size):
    """Threshold separating kerning from a real space.

    Kerning inside a word is under ~0.06 em; a word space is 0.12 em or more,
    and lyric syllable spacing is wider still (we want those split too)."""
    return max(0.09 * size, 0.55)


def char_lines(chars, tol=2.2):
    """Cluster chars into baseline rows, then into words by gap."""
    rows = defaultdict(list)
    for c in chars:
        key = round(c["top"] / tol)
        rows[key].append(c)
    out = []
    for key in sorted(rows):
        row = sorted(rows[key], key=lambda c: c["x0"])
        row = _drop_fake_bold(row)
        if not row:
            continue
        size = statistics.median(c["size"] for c in row) or 10
        gaps = [b["x0"] - a["x1"] for a, b in zip(row, row[1:])]
        unit = _word_gap(gaps, size)
        words_, cur = [], []
        for prev, c in zip([None] + row, row):
            if c["text"].isspace():
                if cur:
                    words_.append(cur)
                cur = []
                continue
            if prev is None or (prev["text"].isspace() and cur) or \
                    (prev is not None and not prev["text"].isspace()
                     and c["x0"] - prev["x1"] > unit and cur):
                if cur:
                    words_.append(cur)
                cur = [c]
            else:
                cur.append(c)
        if cur:
            words_.append(cur)
        if not words_:
            continue
        out.append({
            "top": statistics.median(c["top"] for c in row),
            "size": round(statistics.median(c["size"] for c in row), 2),
            "fonts": sorted({c["fontname"].split("+")[-1] for c in row}),
            "words": [{"text": "".join(c["text"] for c in w),
                       "x0": round(w[0]["x0"], 1), "x1": round(w[-1]["x1"], 1)}
                      for w in words_],
        })
    return out


def _nearest_staff_above(y, systems):
    """Which staff does this lyric row belong to? (index within the page)"""
    best, bi, idx = None, None, 0
    for sy in systems:
        for st in sy["staves"]:
            idx += 1
            d = y - st["bottom"]
            if d > -st["space"] and (best is None or d < best):
                best, bi = d, idx
    return bi


# Text that lives on a staff but is not sung: registration, tempo, technique.
TECHNICAL_RE = re.compile(
    r"\b(gt|sw|ch|ped|pos|r[ée]cit|man|hw|great|swell|choir|pedal|positiv)\b\s*[:.\-]"
    r"|\b(pr|fl|gt|tpt|mixt|mixture|bourdon|gedeckt|principal|flute|reed|string|"
    r"cornet|nazard|tierce|quint|krummhorn|trompette|clarion|celeste|voix|salicional|"
    r"octave|super|sub|coupler|tremulant|div|unis|solo|tutti)\b\s*\d"
    r"|\b\d+\s*['′]|\b\d+\s*[-–]\s*\d+/\d+\b"
    r"|\b(rit|rall|accel|cresc|dim|dolce|legato|staccato|sim|sub|poco|molto|"
    r"tempo|adagio|andante|allegro|moderato|lento|grave|maestoso|cantabile|"
    r"con|senza|piu|più|meno|mosso|lunga|tacet|a tempo|v\.?s\.?)\b", re.I)


def is_lyric_row(row, systems):
    """A lyric row sits inside a system, BELOW a staff, in a text font, and is
    mostly short tokens or hyphens.

    An organ score has no lyrics but plenty of text on the staves; without the
    technical filter every registration line is read as a lyric."""
    toks = [w["text"] for w in row["words"]]
    if not toks:
        return False
    joined = " ".join(toks)
    if TECHNICAL_RE.search(joined):
        return False
    hyphenish = sum(1 for t in toks if set(t) <= set("-‐–"))
    shortish = sum(1 for t in toks if len(t) <= 6)
    if hyphenish >= max(2, 0.5 * len(toks)):
        return True
    if len(toks) < 3:
        return False
    below = False
    for sy in systems:
        sp = sy["staves"][0]["space"]
        for st in sy["staves"]:
            if st["bottom"] - 0.5 * sp < row["top"] < st["bottom"] + 7 * sp:
                below = True
    return below and shortish / len(toks) > 0.6


def small_marks(page):
    """Short horizontal strokes: lyric hyphens (and long ones: extender lines).

    Dorico and Finale draw lyric hyphens as text; LilyPond and Sibelius draw
    them as paths, so a text-only reader silently loses every syllable join."""
    out = []
    for r in list(page.rects) + list(page.lines):
        w = abs(r["x1"] - r["x0"])
        h = abs(r["y1"] - r["y0"])
        if h < 2.0 and 1.0 < w < 60:
            out.append({"x0": r["x0"], "x1": r["x1"],
                        "y": (r["top"] + r["bottom"]) / 2, "w": w})
    return out


def join_syllables(row, marks=(), size=10.0):
    """'Al - le - lu - ia,' -> 'Alleluia,' keeping word boundaries.

    A hyphen may arrive as its own token or as a drawn stroke between two
    tokens; both mean "same word"."""
    toks = list(row["words"])
    band = 1.4 * size
    near = [m for m in marks if abs(m["y"] - row["top"]) < band]
    ext = 0

    def joined_by_stroke(a, b):
        """A hyphen floats in the middle of the gap between two syllables; a
        melisma extender starts flush against the syllable it follows."""
        nonlocal ext
        for m in near:
            if not (a["x1"] - 0.5 <= m["x0"] and m["x1"] <= b["x0"] + 0.5):
                continue
            lead = m["x0"] - a["x1"]
            trail = b["x0"] - m["x1"]
            if lead < 0.35 * size and trail > 2 * lead:
                ext += 1          # extender line, not a syllable join
                continue
            return True
        return False

    out, buf = [], ""
    i = 0
    while i < len(toks):
        t = toks[i]
        if t["text"] and set(t["text"]) <= set("-‐–"):
            i += 1
            continue
        buf += t["text"]
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if nxt is not None:
            explicit = bool(nxt["text"]) and set(nxt["text"]) <= set("-‐–")
            if explicit:
                i += 2
                continue
            if joined_by_stroke(t, nxt):
                i += 1
                continue
        out.append(buf)
        buf = ""
        i += 1
    if buf:
        out.append(buf)
    text = " ".join(out)
    text = re.sub(r"^\s*\d+[.)]\s*", "", text)          # strip verse numbers
    return text, ext


# ------------------------------------------------------------------- notes

def classify_glyph(ch, width=None, space=None):
    """Identify a music glyph, by codepoint if we know it and by shape if not.

    Engravers do not stick to the standard SMuFL slots: Dorico writes its
    noteheads from Bravura's private optional range (U+F4BC-U+F4BE), and other
    fonts have their own. A notehead is about 1.2-1.4 staff spaces wide (1.6-2.0
    for a whole note), which is a reliable enough shape test to fall back on."""
    if not ch:
        return None
    cp = ord(ch[0])
    if cp in SMUFL:
        return SMUFL[cp]
    known = LEGACY_GLYPH.get(ch)
    if known:
        return known
    # Shape fallback only in the private range above U+F000. Below that the
    # standard SMuFL assignments hold, and guessing by width there turns a
    # time-signature digit (U+E084, 1.9 spaces wide) into a whole note.
    if width and space and 0xF000 <= cp <= 0xF8FF:
        w = width / space
        if 1.10 <= w <= 1.50:
            return ("notehead", "quarter")     # black and half heads share a width
        if 1.55 <= w <= 2.05:
            return ("notehead", "whole")
    return None


def glyph_baseline(ch, page_height):
    """SMuFL puts a notehead's origin at its vertical centre, so the text
    baseline is the pitch -- far better than the glyph box, whose height is the
    font's, not the glyph's."""
    m = ch.get("matrix")
    if m and len(m) >= 6:
        return page_height - m[5]
    return (ch["top"] + ch["bottom"]) / 2


def staff_step(y, staff):
    """Vertical position -> diatonic steps above the bottom staff line."""
    return round((staff["bottom"] - y) / (staff["space"] / 2.0))


def read_notes(page, systems, fifths=0):
    """Tier A pitch reading. Returns per-staff note lists."""
    out = []
    music = [c for c in page.chars if MUSIC_FONT_RE.search(c["fontname"])]
    if not music:
        return out
    ph = page.height
    # Assign every glyph to its NEAREST staff. Overlapping windows put the
    # soprano's low notes on the alto staff and read an empty pedal staff as
    # full of ledger-line noise.
    all_staves = [(si, ti, st) for si, sy in enumerate(systems)
                  for ti, st in enumerate(sy["staves"])]
    owned = defaultdict(list)
    for c in music:
        y = glyph_baseline(c, ph)
        best, bd = None, None
        for si, ti, st in all_staves:
            d = 0.0 if st["top"] <= y <= st["bottom"] else \
                min(abs(y - st["top"]), abs(y - st["bottom"]))
            if bd is None or d < bd:
                best, bd = (si, ti), d
        if best is not None and bd <= 7 * all_staves[0][2]["space"]:
            owned[best].append(c)

    for si, sy in enumerate(systems):
        for ti, st in enumerate(sy["staves"]):
            glyphs = sorted(owned.get((si, ti), []), key=lambda c: (c["x0"], c["top"]))
            clef = "G2"
            pending_acc = {}
            notes = []
            for g in glyphs:
                kind = classify_glyph(g["text"], g["x1"] - g["x0"], st["space"])
                if not kind:
                    continue
                what, val = kind
                if what == "clef":
                    clef = val
                    continue
                if what == "accidental":
                    pending_acc[round(g["x1"], 1)] = val
                    continue
                if what != "notehead":
                    continue
                y = glyph_baseline(g, ph)
                step = staff_step(y, st)
                if step < -12 or step > 20:
                    continue          # beyond six ledger lines: not a real read
                ref = CLEF_REF.get(clef, CLEF_REF["G2"])
                dp = ref + step
                letter = DIATONIC[dp % 7]
                octave = dp // 7
                alter = key_alter(letter, fifths)
                for x, a in list(pending_acc.items()):
                    if 0 < g["x0"] - x < 2.5 * st["space"]:
                        alter = a
                        pending_acc.pop(x, None)
                conf = "low" if abs(step - 4) > 10 else "medium"
                notes.append({
                    "x": round(g["x0"], 1), "y": round(y, 1), "step": letter,
                    "alter": alter, "octave": octave,
                    "name": f"{letter}{'#' if alter==1 else 'b' if alter==-1 else ''}{octave}",
                    "value": val, "staff_step": step, "confidence": conf,
                })
            if notes:
                out.append({"system": si + 1, "staff": ti + 1, "clef": clef,
                            "count": len(notes), "notes": notes})
    return out



def key_alter(letter, fifths):
    if fifths > 0 and letter in SHARP_ORDER[:fifths]:
        return 1
    if fifths < 0 and letter in FLAT_ORDER[:-fifths]:
        return -1
    return 0


# ------------------------------------------------------------------ render

def audit_measure_numbers(doc):
    """Check the barlines we counted against the measure numbers the engraver
    printed.

    Two independent statements of the same fact. Where they disagree, either a
    barline is being miscounted or a bar number is wrong on the page -- and the
    second is a real engraving fault worth catching."""
    printed = []
    for t in doc.get("text", []):
        s = t.get("text", "").strip()
        if not s.isdigit() or len(s) > 3:
            continue
        printed.append((t["page"], t["top"], int(s)))
    printed.sort()
    # keep only a rising sequence -- page numbers and stray digits do not rise
    seq = []
    for pg, top, n in printed:
        if not seq or n > seq[-1][2]:
            seq.append((pg, top, n))

    lengths = []
    for p in doc.get("pages", []):
        for b in p.get("measures_per_system", []):
            lengths.append((p["page"], b))
    if len(seq) < 2 or not lengths:
        return {"checked": False,
                "note": "not enough printed measure numbers to cross-check"}

    # counted start of each system, assuming the piece starts at bar 1
    starts, cum = [], 1
    for _, b in lengths:
        starts.append(cum)
        cum += b

    mismatches = []
    for i, (pg, _, n) in enumerate(seq):
        idx = i + 1                       # first system usually carries no number
        if idx >= len(starts):
            break
        if starts[idx] != n:
            mismatches.append({"page": pg, "printed": n, "counted": starts[idx],
                               "system_index": idx + 1})
    return {
        "checked": True,
        "printed_numbers": [n for _, _, n in seq],
        "counted_starts": starts,
        "total_counted": cum - 1,
        "total_printed": (seq[-1][2] + lengths[-1][1]) if seq else None,
        "mismatches": mismatches,
        "first_divergence": mismatches[0] if mismatches else None,
    }


def render(pdf_path, outdir, dpi, pages=None, systems_map=None):
    os.makedirs(outdir, exist_ok=True)
    made = []
    args = ["pdftoppm", "-png", "-r", str(dpi)]
    if pages:
        args += ["-f", str(pages[0]), "-l", str(pages[1])]
    args += [pdf_path, os.path.join(outdir, "page")]
    subprocess.run(args, check=True, capture_output=True)
    for f in sorted(os.listdir(outdir)):
        if f.startswith("page") and f.endswith(".png"):
            made.append(os.path.join(outdir, f))
    if systems_map:
        try:
            from PIL import Image
        except ImportError:
            return made
        for png in list(made):
            m = re.search(r"page-?(\d+)\.png$", png)
            if not m:
                continue
            pno = int(m.group(1))
            syss = systems_map.get(pno)
            if not syss:
                continue
            im = Image.open(png)
            scale = dpi / 72.0
            for i, sy in enumerate(syss, 1):
                pad = 2.5 * sy["staves"][0]["space"]
                # generous headroom: tempo text, rall. lines and registration
                # sit well above the top staff and are the first thing a
                # proofreader needs to see
                box = (max(0, int((sy["x0"] - pad) * scale)),
                       max(0, int((sy["top"] - 5.0 * pad) * scale)),
                       min(im.width, int((sy["x1"] + pad) * scale)),
                       min(im.height, int((sy["bottom"] + 3.5 * pad) * scale)))
                if box[2] - box[0] < 20 or box[3] - box[1] < 20:
                    continue
                dst = os.path.join(outdir, f"p{pno:02d}s{i:02d}.png")
                im.crop(box).save(dst)
                made.append(dst)
    return made


# -------------------------------------------------------------------- main

def analyse(pdf_path, outdir, do_render=False, dpi=200, page_range=None,
            crop_systems=False, fifths=0):
    os.makedirs(outdir, exist_ok=True)
    doc = {"file": os.path.abspath(pdf_path), "pages": [], "fonts": {},
           "tier": None, "ligature_map": {}, "lyrics": [], "text": [],
           "notes": [], "layout": {}}

    with pdfplumber.open(pdf_path) as pdf:
        lo, hi = (page_range or (1, len(pdf.pages)))
        sel = pdf.pages[lo - 1:hi]
        font_counter = Counter()
        all_tokens = []
        systems_map = {}

        for page in sel:
            pno = page.page_number
            for c in page.chars:
                font_counter[c["fontname"].split("+")[-1]] += 1
            staves = detect_staves(page)
            systems = group_systems(staves, page.width, page)
            systems_map[pno] = systems
            text_chars = [c for c in page.chars if not MUSIC_FONT_RE.search(c["fontname"])]
            rows = char_lines(text_chars)
            for r in rows:
                for w in r["words"]:
                    all_tokens.append(w["text"])
            meas = []
            for sy in systems:
                bl = barlines_in(page, sy)
                meas.append(max(0, len(bl) - 1))
            doc["pages"].append({
                "page": pno, "width": round(page.width, 1), "height": round(page.height, 1),
                "systems": len(systems),
                "staves_per_system": [len(s["staves"]) for s in systems],
                "measures_per_system": meas,
                "rows": rows,
            })

        doc["fonts"] = dict(font_counter.most_common())
        music_fonts = [f for f in font_counter if MUSIC_FONT_RE.search(f)]
        # tier detection
        tier = "B"
        if music_fonts:
            sample = [c["text"] for p in sel for c in p.chars
                      if MUSIC_FONT_RE.search(c["fontname"])][:400]
            known = sum(1 for ch in sample
                        if classify_glyph(ch) or 0xE000 <= ord(ch[0]) <= 0xF8FF)
            if sample and known / len(sample) > 0.25:
                tier = "A"
        else:
            tier = "C"
        doc["tier"] = tier
        doc["music_fonts"] = music_fonts

        doc["ligature_map"] = find_ligature_map(all_tokens)

        # lyric + text separation
        for pg, page in zip(doc["pages"], sel):
            systems = systems_map[pg["page"]]
            marks = small_marks(page)
            for r in pg["rows"]:
                raw = " ".join(w["text"] for w in r["words"])
                fixed = repair_ligatures(normalise(raw), doc["ligature_map"])
                entry = {"page": pg["page"], "top": round(r["top"], 1),
                         "size": r["size"], "text": fixed}
                if is_lyric_row(r, systems):
                    joined, extenders = join_syllables(r, marks, r["size"])
                    joined = repair_ligatures(normalise(joined), doc["ligature_map"])
                    if joined.strip():
                        entry["joined"] = joined
                        entry["extenders"] = extenders
                        entry["staff"] = _nearest_staff_above(r["top"], systems)
                        doc["lyrics"].append(entry)
                elif fixed.strip():
                    doc["text"].append(entry)
            del pg["rows"]

        if tier == "A":
            for page in sel:
                got = read_notes(page, systems_map[page.page_number], fifths=fifths)
                for g in got:
                    g["page"] = page.page_number
                doc["notes"].extend(got)

        doc["measure_number_audit"] = audit_measure_numbers(doc)
        doc["layout"] = {
            "page_count": len(sel),
            "total_systems": sum(p["systems"] for p in doc["pages"]),
            "total_measures": sum(sum(p["measures_per_system"]) for p in doc["pages"]),
            "staves_per_system": Counter(
                tuple(p["staves_per_system"]) for p in doc["pages"]).most_common(3),
        }

        if do_render:
            imgs = render(pdf_path, os.path.join(outdir, "images"), dpi,
                          page_range, systems_map if crop_systems else None)
            doc["images"] = imgs

    with open(os.path.join(outdir, "extract.json"), "w") as fh:
        json.dump(doc, fh, indent=1)
    return doc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--out", default="extract")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--systems", action="store_true",
                    help="also crop one image per system (needs Pillow)")
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--pages", help="e.g. 1-4")
    ap.add_argument("--fifths", type=int, default=0,
                    help="key signature, for Tier A pitch reading")
    args = ap.parse_args()

    pr = None
    if args.pages:
        a, _, b = args.pages.partition("-")
        pr = (int(a), int(b or a))

    doc = analyse(args.pdf, args.out, args.render, args.dpi, pr, args.systems,
                  args.fifths)

    print(f"{os.path.basename(args.pdf)}")
    print(f"  tier {doc['tier']}  fonts: {', '.join(doc['music_fonts']) or 'none detected'}")
    print(f"  {doc['layout']['page_count']} pages, {doc['layout']['total_systems']} systems, "
          f"~{doc['layout']['total_measures']} measures")
    if doc["ligature_map"]:
        print("  ligature repairs: " + ", ".join(f"{k!r}->{v}" for k, v in doc["ligature_map"].items()))
    print(f"  {len(doc['lyrics'])} lyric rows, {len(doc['text'])} other text rows")
    a = doc.get("measure_number_audit") or {}
    if a.get("checked"):
        if a.get("mismatches"):
            d = a["first_divergence"]
            print(f"  measure numbers: counted bars and printed numbers diverge at "
                  f"system {d['system_index']} (p{d['page']}): printed {d['printed']}, "
                  f"counted {d['counted']}")
        else:
            print(f"  measure numbers agree with the counted barlines "
                  f"({a.get('total_counted')} bars)")
    if doc["notes"]:
        print(f"  {sum(n['count'] for n in doc['notes'])} noteheads read "
              f"across {len(doc['notes'])} staves")
    else:
        print("  no pitches read -- ask for a MusicXML export for note-level checks")
    print(f"  -> {os.path.join(args.out, 'extract.json')}")
    for ly in doc["lyrics"][:12]:
        print(f"    p{ly['page']} y{ly['top']:>6}: {ly.get('joined', ly['text'])[:96]}")


if __name__ == "__main__":
    main()
