"""check_lyrics -- text, underlay and consistency checks.

    python3 check_lyrics.py SOURCE [--source-text poem.txt] [--json out.json]

SOURCE is a MusicXML/.mscz score, a scorelib JSON, or an extract.json written
by pdf_extract.py. From a score it can also check underlay (syllables against
notes); from a PDF it checks the words only.

What it looks for
-----------------
* words that are not words (after repairing the ligature glyphs engraving
  fonts steal, so 'flower' is not reported as '6ow'r')
* the same word spelled two ways in one piece -- Savior/Saviour,
  forever/for ever, lov'd/loved, heav'n/heaven
* American and British spellings mixed
* archaic and modern pronouns mixed (thou/thy against you/your)
* divine pronouns capitalised in one line and not the next
* voices that sing the same line with different words
* syllable breaks that do not match how the word divides
* melismas, missing syllables, and notes with no text at all
* a diff against the poem or hymn text you actually set, when you pass one
"""

from __future__ import annotations

import argparse
import difflib
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
sys.path.insert(0, HERE)

SEV_ORDER = {"ERROR": 0, "SUSPECT": 1, "STYLE": 2, "INFO": 3}

# Words a general dictionary will not have but a hymn or an anthem will.
LEXICON = """
alleluia allelujah hallelujah amen hosanna kyrie eleison christe gloria excelsis
deo domine dominus sanctus benedictus agnus dei miserere magnificat nunc dimittis
verbum caro factum est virgine maria puer nobis natus filius datus vidimus gloriam
ejus eius adoro te devote latens deitas jesu jesus christ christe emmanuel immanuel
zion sion judah jesse israel jacob abraham david bethlehem nazareth calvary golgotha
gethsemane galilee eden sinai horeb babylon seraphim cherubim archangel evermore
nevermore forevermore heavenward homeward wayfaring pilgrim ransomed redeemer
saviour savior comforter paraclete advent epiphany lenten eastertide whitsun
pentecost trinity incarnate incarnation eucharist sacrament chalice paten
thou thee thy thine ye hast hath doth dost art wilt shalt canst wouldst couldst
shouldst didst wast wert hadst mayst thyself myself himself ourselves
'tis 'twas 'twere 'neath 'gainst 'mid 'midst o'er e'er ne'er e'en oft ofttimes
heav'n heav'nly heav'ns ev'ry ev'ning ev'ry sov'reign pow'r pow'rs flow'r flow'rs
show'r show'rs tow'r bow'r glor'ous vict'ry mem'ry ling'ring wand'ring gath'ring
suff'ring cov'ring diff'rent trav'ler wond'rous rev'rence bless'd belov'd
lov'd prais'd rais'd sav'd call'd fill'd seal'd heal'd wash'd cleans'd
usurp'd captiv'd betroth'd enthrall'd ravish'd wallow'd shriv'led
viceroy threefold threescore firstborn wellspring lovingkindness
noel nowell wassail carol carols yuletide
plainsong descant faburden fauxbourdon organum antiphon responsory
introit gradual offertory communion recessional processional
manuals swell great choir positiv pedal principal gedeckt bourdon flute
mixture mutation nazard tierce quintadena krummhorn trompette cornet
"""
LEXICON = set(LEXICON.split())

VARIANT_PAIRS = [
    ("savior", "saviour"), ("labor", "labour"), ("honor", "honour"),
    ("favor", "favour"), ("splendor", "splendour"), ("glory", "glorie"),
    ("marvelous", "marvellous"), ("traveler", "traveller"),
    ("worshiped", "worshipped"), ("center", "centre"), ("gray", "grey"),
    ("praise", "prayse"), ("forever", "for ever"), ("everlasting", "ever lasting"),
]

ELISION_PAIRS = [
    ("heav'n", "heaven"), ("ev'ry", "every"), ("pow'r", "power"),
    ("flow'r", "flower"), ("o'er", "over"), ("e'er", "ever"),
    ("ne'er", "never"), ("sov'reign", "sovereign"), ("vict'ry", "victory"),
    ("mem'ry", "memory"), ("bless'd", "blessed"), ("belov'd", "beloved"),
    ("lov'd", "loved"), ("wand'ring", "wandering"), ("gath'ring", "gathering"),
    ("suff'ring", "suffering"), ("show'r", "shower"), ("tow'r", "tower"),
]

ARCHAIC = {"thou", "thee", "thy", "thine", "ye", "hast", "hath", "doth", "dost",
           "art", "wilt", "shalt", "canst", "didst", "wast", "wert", "hadst"}
MODERN2 = {"you", "your", "yours", "yourself"}

DIVINE = ["you", "your", "yours", "he", "him", "his", "thee", "thou", "thy",
          "thine", "who", "whom", "lord", "god", "father", "son", "spirit",
          "savior", "saviour", "king", "christ"]

VOWELS = "aeiouy"


# ------------------------------------------------------------------ helpers

_WORDS = None
_VARIANTS = None


def wordlist():
    global _WORDS
    if _WORDS is None:
        p = os.path.join(ASSETS, "wordlist.txt.gz")
        _WORDS = set()
        if os.path.exists(p):
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                _WORDS = {w.strip().lower() for w in fh if w.strip()}
        _WORDS |= LEXICON
    return _WORDS


def variants():
    global _VARIANTS
    if _VARIANTS is None:
        p = os.path.join(ASSETS, "variants.txt.gz")
        us, gb, cur = set(), set(), None
        if os.path.exists(p):
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                for line in fh:
                    w = line.strip()
                    if w == "US":
                        cur = us
                    elif w == "GB":
                        cur = gb
                    elif w and cur is not None:
                        cur.add(w.lower())
        _VARIANTS = (us, gb)
    return _VARIANTS


def syllables(word):
    """Rough English syllable count -- good enough to catch gross mis-division."""
    w = re.sub(r"[^a-z']", "", word.lower())
    if not w:
        return 0
    w = w.replace("'", "")
    if not w:
        return 1
    count, prev_vowel = 0, False
    for ch in w:
        v = ch in VOWELS
        if v and not prev_vowel:
            count += 1
        prev_vowel = v
    if w.endswith("e") and count > 1 and not w.endswith(("le", "ee", "ye")):
        count -= 1
    if w.endswith(("ion", "ious", "iant", "ial")):
        count += 0
    return max(1, count)


class Findings(list):
    def add(self, category, message, severity="SUSPECT", where=None, detail=None):
        self.append({"severity": severity, "category": category, "message": message,
                     "where": where, "detail": detail})


def norm_word(w):
    return re.sub(r"^[^\w']+|[^\w']+$", "", w.replace("’", "'")).lower()


# ------------------------------------------------------------- input shapes

def voice_texts_from_score(score):
    """{role: [ (measure, verse, word, [syllable events]) ]} plus flat text."""
    out = {}
    for ln in score["lines"]:
        role = ln.get("role") or ln["id"]
        if role == "acc":
            continue
        verses = defaultdict(list)
        for ev in ln["events"]:
            for vno, ly in (ev.get("lyrics") or {}).items():
                verses[int(vno)].append({
                    "measure": ev["measure"], "beat": ev["beat"],
                    "text": ly["text"], "syllabic": ly.get("syllabic", "single"),
                    "notes": len(ev["notes"]), "dur": ev["dur"],
                })
        if verses:
            out[role] = dict(verses)
    return out


def words_from_syllables(events):
    """Group syllable events into words using the syllabic markers."""
    words, cur = [], []
    for e in events:
        cur.append(e)
        if e["syllabic"] in ("single", "end"):
            words.append(cur)
            cur = []
    if cur:
        words.append(cur)
    return words


def voice_texts_from_pdf(extract):
    """Group PDF lyric rows by staff index so each voice reads as one stream."""
    by_staff = defaultdict(list)
    for row in extract.get("lyrics", []):
        by_staff[row.get("staff") or 0].append(row)
    out = {}
    for staff, rows in sorted(by_staff.items()):
        rows.sort(key=lambda r: (r["page"], r["top"]))
        out[f"staff {staff}"] = " ".join(r["joined"] for r in rows)
    return out


# ----------------------------------------------------------------- checks

def check_spelling(text, F, where=""):
    wl = wordlist()
    unknown = Counter()
    for raw in re.findall(r"[A-Za-z][A-Za-z'’\-]*", text):
        w = norm_word(raw)
        if not w or len(w) < 2:
            continue
        if w in wl or w.replace("'", "") in wl or w.rstrip("'") in wl:
            continue
        if w.replace("-", "") in wl:
            continue
        if "'" in w and w.split("'")[0] in wl:
            continue
        unknown[raw] += 1
    for w, n in unknown.most_common():
        F.add("unknown-word", f"{w!r} is not in the dictionary"
              + (f" ({n}x)" if n > 1 else ""), "SUSPECT", where,
              "check the spelling, or the word may be an archaism, a proper "
              "noun, or a syllable that lost its hyphen in extraction")


_SPELL_SWAPS = [("or", "our"), ("our", "or"), ("ize", "ise"), ("ise", "ize"),
                ("yze", "yse"), ("er", "re"), ("re", "er"), ("l", "ll"),
                ("ll", "l"), ("og", "ogue"), ("ogue", "og"), ("e", "ae"),
                ("ae", "e"), ("e", "oe"), ("oe", "e")]


def _has_counterpart(word, other):
    """Only call a word an Americanism if the Briticism actually exists.

    The raw dictionary difference is full of noise -- 'bend' is in one list and
    not the other for reasons that have nothing to do with spelling."""
    for a, b in _SPELL_SWAPS:
        if a in word and word.replace(a, b, 1) in other:
            return True
        if word.endswith(a) and (word[: -len(a)] + b) in other:
            return True
    return False


def check_variant_mixing(text, F, where=""):
    low = " " + re.sub(r"[^a-z' ]+", " ", text.lower()) + " "
    toks = set(low.split())
    us, gb = variants()
    us_hits = sorted(w for w in toks & us if _has_counterpart(w, gb))[:8]
    gb_hits = sorted(w for w in toks & gb if _has_counterpart(w, us))[:8]
    if us_hits and gb_hits:
        F.add("spelling-region",
              f"American and British spellings both appear: "
              f"{', '.join(us_hits)} vs {', '.join(gb_hits)}", "SUSPECT", where,
              "pick one and apply it to the whole score, including the title page")
    for a, b in VARIANT_PAIRS + ELISION_PAIRS:
        na, nb = f" {a} ", f" {b} "
        if na in low and nb in low:
            F.add("inconsistent-spelling",
                  f"both {a!r} and {b!r} appear", "SUSPECT", where,
                  "the same word set two ways reads as a typo to a singer")


def check_pronouns(text, F, where=""):
    toks = [norm_word(w) for w in text.split()]
    arch = [t for t in toks if t in ARCHAIC]
    mod = [t for t in toks if t in MODERN2]
    if arch and mod:
        F.add("pronoun-register",
              f"archaic and modern address mixed: {', '.join(sorted(set(arch))[:6])} "
              f"against {', '.join(sorted(set(mod))[:4])}", "SUSPECT", where,
              "hymn texts are often modernised in one stanza and not the next; "
              "decide which edition you are setting and follow it throughout")


def check_divine_caps(text, F, where=""):
    """'bend Your force' next to 'your viceroy' is the classic slip."""
    for w in DIVINE:
        cap = len(re.findall(rf"(?<![\w']){w.capitalize()}(?![\w'])", text))
        low = len(re.findall(rf"(?<![\w'])(?<!^){w}(?![\w'])", text))
        if cap and low and w in ("you", "your", "yours", "thee", "thou", "thy",
                                 "thine", "he", "him", "his", "who", "whom"):
            F.add("divine-capitalisation",
                  f"{w!r} appears capitalised {cap}x and lower-case {low}x", "SUSPECT",
                  where, "reverential capitals are a house style; apply it or drop it, "
                         "but not both in one piece")


def check_cross_voice(voice_text, F):
    """Different voices singing the same line should sing the same words."""
    roles = [r for r in voice_text if voice_text[r]]
    for i in range(len(roles)):
        for j in range(i + 1, len(roles)):
            a, b = roles[i], roles[j]
            ta = [norm_word(w) for w in voice_text[a].split() if norm_word(w)]
            tb = [norm_word(w) for w in voice_text[b].split() if norm_word(w)]
            if not ta or not tb:
                continue
            sm = difflib.SequenceMatcher(None, ta, tb)
            ratio = sm.ratio()
            if ratio < 0.35:
                continue          # genuinely different material, not a typo
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    continue
                seg_a = " ".join(ta[i1:i2])
                seg_b = " ".join(tb[j1:j2])
                if tag == "replace" and len(seg_a.split()) <= 3 and len(seg_b.split()) <= 3:
                    if difflib.SequenceMatcher(None, seg_a, seg_b).ratio() > 0.6:
                        ctx = " ".join(ta[max(0, i1 - 3):i1])
                        F.add("voice-text-mismatch",
                              f"{a} sings {seg_a!r} where {b} sings {seg_b!r}"
                              + (f" (after '{ctx}')" if ctx else ""),
                              "SUSPECT", f"{a}/{b}")


def check_underlay(score, F):
    vt = voice_texts_from_score(score)
    for role, verses in vt.items():
        for vno, events in verses.items():
            where = f"{role} v.{vno}"
            for word_events in words_from_syllables(events):
                word = "".join(e["text"] for e in word_events)
                if not word.strip():
                    continue
                got, want = len(word_events), syllables(word)
                if got > 1 and abs(got - want) >= 2:
                    F.add("syllable-division",
                          f"{word!r} is divided into {got} syllables "
                          f"(expected about {want})", "SUSPECT",
                          f"{where} m.{word_events[0]['measure']}")
                for e in word_events:
                    if e["dur"] >= 6 and len(word_events) == 1:
                        F.add("long-melisma",
                              f"{word!r} is held for {e['dur']:g} quarter-notes",
                              "INFO", f"{where} m.{e['measure']}")

    # notes with no text in a voice that otherwise carries text
    for ln in score["lines"]:
        role = ln.get("role")
        if role in (None, "acc") or role not in vt:
            continue
        sung = [ev for ev in ln["events"] if not ev["rest"] and not ev["grace"]]
        if not sung:
            continue
        gaps = []
        run = None
        for ev in sung:
            has = bool(ev.get("lyrics"))
            tied_in = any(n.get("tie_stop") for n in ev["notes"])
            if has or tied_in:
                if run and run[1] >= 4:
                    gaps.append(run)
                run = None
            else:
                run = [ev["measure"], (run[1] + 1) if run else 1] if run else [ev["measure"], 1]
        if run and run[1] >= 4:
            gaps.append(run)
        for m, n in gaps[:6]:
            F.add("missing-underlay",
                  f"{role} has {n} notes from m.{m} with no syllable and no tie",
                  "SUSPECT", role,
                  "either a melisma that needs an extender line, or text that "
                  "never got entered")


def check_against_source(text, source_path, F):
    with open(source_path, encoding="utf-8") as fh:
        src = fh.read()
    a = [norm_word(w) for w in re.findall(r"[A-Za-z'’\-]+", src) if norm_word(w)]
    b = [norm_word(w) for w in re.findall(r"[A-Za-z'’\-]+", text) if norm_word(w)]
    sm = difflib.SequenceMatcher(None, a, b)
    shown = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or shown >= 25:
            continue
        src_seg = " ".join(a[i1:i2])[:70]
        sc_seg = " ".join(b[j1:j2])[:70]
        if tag == "delete" and len(a[i1:i2]) > 6:
            continue          # whole stanza not set; not an error
        ctx = " ".join(a[max(0, i1 - 4):i1])
        F.add("source-mismatch",
              f"source has {src_seg!r} / score has {sc_seg!r}"
              + (f" (after '{ctx}')" if ctx else ""),
              "SUSPECT", os.path.basename(source_path))
        shown += 1
    F.add("source-similarity",
          f"score text matches {os.path.basename(source_path)} at {sm.ratio():.0%} "
          "(repeats and omitted stanzas lower this)", "INFO")


# ------------------------------------------------------------------- driver

def run(data, kind, source_text=None):
    F = Findings()
    if kind == "score":
        vt_events = voice_texts_from_score(data)
        voice_text = {}
        for role, verses in vt_events.items():
            parts = []
            for vno in sorted(verses):
                words = words_from_syllables(verses[vno])
                parts.append(" ".join("".join(e["text"] for e in w) for w in words))
            voice_text[role] = " ".join(parts)
        check_underlay(data, F)
    else:
        voice_text = voice_texts_from_pdf(data)

    full = " ".join(voice_text.values())
    if not full.strip():
        F.add("no-lyrics", "no lyrics were found in this file", "INFO")
        return F, voice_text

    check_spelling(full, F)
    check_variant_mixing(full, F)
    check_pronouns(full, F)
    check_divine_caps(full, F)
    check_cross_voice(voice_text, F)
    if source_text:
        check_against_source(full, source_text, F)
    return F, voice_text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--source-text", help="the poem or hymn text you set, as .txt")
    ap.add_argument("--json")
    args = ap.parse_args()

    if args.source.lower().endswith(".json"):
        data = json.load(open(args.source))
        kind = "pdf" if "lyrics" in data and "pages" in data else "score"
    else:
        import scorelib
        data = scorelib.load(args.source)
        kind = "score"

    F, voice_text = run(data, kind, args.source_text)
    F = sorted(F, key=lambda f: SEV_ORDER.get(f["severity"], 9))

    if args.json:
        json.dump({"findings": F, "voice_text": voice_text},
                  open(args.json, "w"), indent=1)

    counts = Counter(f["severity"] for f in F)
    print(f"{os.path.basename(args.source)}: "
          + ", ".join(f"{counts.get(s,0)} {s}" for s in ["ERROR", "SUSPECT", "STYLE", "INFO"]))
    for f in F:
        w = f" [{f['where']}]" if f.get("where") else ""
        print(f"  [{f['severity']:<7}] {f['category']:<24}{w} {f['message']}")
    print()
    for role, t in voice_text.items():
        print(f"  {role}: {t[:160]}")


if __name__ == "__main__":
    main()
