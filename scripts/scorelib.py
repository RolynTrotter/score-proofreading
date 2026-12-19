"""scorelib -- normalized score model + readers.

Stdlib only. Reads MusicXML (.xml/.musicxml/.mxl), MuseScore (.mscz/.mscx),
and emits a normalized JSON model that the checkers consume.

Model
-----
score = {
  "source":   {"path", "format", "fidelity"},        # fidelity: exact | inferred
  "work":     {"title", "composer", "lyricist", "arranger", "copyright", "software"},
  "lines":    [ Line, ... ],                          # one per (part, staff, voice)
  "measures": [ {"number", "beats", "beat_type", "fifths", "start", "dur"} ],
}
Line = {
  "id", "part_id", "part_name", "staff", "voice", "role",   # role: S|A|T|B|acc|unknown
  "clef", "events": [Event]
}
Event = {
  "onset": float (quarter notes from start of piece),
  "dur":   float (quarter notes),
  "measure": int, "beat": float,
  "rest": bool, "grace": bool,
  "notes": [ {"step","alter","octave","midi","tie_start","tie_stop"} ],   # low->high
  "lyrics": { verse_no: {"text", "syllabic", "extend"} },
}

All durations are in quarter notes (floats).
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

# The composer's own notes are not shipped with the skill. They are looked for next
# to the other references, then in a private folder that survives a reinstall.
PRIVATE_DIR = os.environ.get("SCORE_PROOFREADING_DATA") \
    or os.path.join(os.path.expanduser("~"), ".config", "score-proofreading")


def private_file(name):
    """Path of a private reference file, or None if this machine has no copy."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for d in (os.path.join(here, "references"), PRIVATE_DIR):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


STEP_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
STEP_DIATONIC = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}
DIATONIC_STEP = "CDEFGAB"

ROLE_PATTERNS = [
    ("S", r"\b(soprano|sopran|cantus|descant|treble\s*1|sop)\b"),
    ("A", r"\b(alto|contralto|altus|alt)\b"),
    ("T", r"\b(tenor|tenore|tenour|ten)\b"),
    ("B", r"\b(bass|basso|bassus|baritone|bar|bs)\b"),
]
# single letters only count when they are the whole name -- otherwise a part
# called "Part A" or "Trumpet in B" gets sung by the alto
ROLE_INITIALS = {"s": "S", "s.": "S", "a": "A", "a.": "A",
                 "t": "T", "t.": "T", "b": "B", "b.": "B"}

ACCOMP_PATTERNS = r"\b(organ|piano|keyboard|pedal|manual|harp|guitar|continuo|acc\.?|accompaniment|" \
                  r"trumpet|trombone|horn|handbell|bells|strings|violin|viola|cello|flute|oboe|clarinet)\b"


# --------------------------------------------------------------------------
# pitch helpers
# --------------------------------------------------------------------------

def midi_of(step: str, alter: float, octave: int) -> int:
    return int((octave + 1) * 12 + STEP_SEMITONE[step] + (alter or 0))


def dpitch_of(step: str, octave: int) -> int:
    """Diatonic pitch number: C0=0, D0=1, ... Useful for staff-step logic."""
    return octave * 7 + STEP_DIATONIC[step]


def spell(step: str, alter: float, octave: int) -> str:
    acc = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "x"}.get(int(alter or 0), f"({alter:+g})")
    return f"{step}{acc}{octave}"


def note_name(n: dict) -> str:
    return spell(n["step"], n.get("alter", 0), n["octave"])


# --------------------------------------------------------------------------
# XML helpers
# --------------------------------------------------------------------------

def _txt(el, path, default=None):
    if el is None:
        return default
    f = el.find(path)
    if f is None or f.text is None:
        return default
    return f.text.strip()


def _num(el, path, default=None):
    v = _txt(el, path)
    if v is None:
        return default
    try:
        return float(v)
    except ValueError:
        return default


def _strip_ns(tree_root):
    for el in tree_root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return tree_root


# --------------------------------------------------------------------------
# container readers
# --------------------------------------------------------------------------

def _read_mxl(path):
    with zipfile.ZipFile(path) as z:
        root_path = None
        if "META-INF/container.xml" in z.namelist():
            c = _strip_ns(ET.fromstring(z.read("META-INF/container.xml")))
            rf = c.find(".//rootfile")
            if rf is not None:
                root_path = rf.get("full-path")
        if root_path is None:
            cands = [n for n in z.namelist()
                     if n.lower().endswith((".xml", ".musicxml")) and not n.startswith("META-INF")]
            if not cands:
                raise ValueError("no MusicXML inside .mxl")
            root_path = cands[0]
        return z.read(root_path)


def _read_mscz(path):
    with zipfile.ZipFile(path) as z:
        cands = [n for n in z.namelist() if n.lower().endswith(".mscx")]
        if not cands:
            raise ValueError("no .mscx inside .mscz")
        return z.read(cands[0])


# --------------------------------------------------------------------------
# MusicXML reader
# --------------------------------------------------------------------------

def read_musicxml(path: str) -> dict:
    if path.lower().endswith(".mxl") or zipfile.is_zipfile(path):
        data = _read_mxl(path)
    else:
        with open(path, "rb") as fh:
            data = fh.read()
    root = _strip_ns(ET.fromstring(data))

    if root.tag == "score-timewise":
        raise ValueError("score-timewise MusicXML is not supported; re-export as score-partwise")

    work = {
        "title": _txt(root, "work/work-title") or _txt(root, "movement-title"),
        "composer": None, "lyricist": None, "arranger": None,
        "copyright": _txt(root, "identification/rights"),
        "software": _txt(root, "identification/encoding/software"),
    }
    for cr in root.findall("identification/creator"):
        t = (cr.get("type") or "").lower()
        val = (cr.text or "").strip()
        if not val:
            continue
        if t in ("composer", "lyricist", "arranger"):
            work[t] = val
        elif t == "poet":
            work["lyricist"] = work["lyricist"] or val
        elif not work["composer"]:
            work["composer"] = val
    # credit words often hold arranger / poet when creator tags are absent
    work["credits"] = [c.strip() for c in
                       (w.text or "" for w in root.findall("credit/credit-words")) if c.strip()]

    part_names = {}
    for sp in root.findall("part-list/score-part"):
        pid = sp.get("id")
        part_names[pid] = {
            "name": _txt(sp, "part-name") or pid,
            "abbrev": _txt(sp, "part-abbreviation") or "",
        }

    lines = {}       # (pid, staff, voice) -> Line
    measures = []
    global_time = 0.0

    for part in root.findall("part"):
        pid = part.get("id")
        pinfo = part_names.get(pid, {"name": pid, "abbrev": ""})
        divisions = 1.0
        cur_time = 0.0            # quarter notes from start of piece
        beats, beat_type, fifths = 4, 4, 0
        clefs = {}                # staff -> clef string
        measure_index = 0

        for m in part.findall("measure"):
            measure_index += 1
            mnum_raw = m.get("number") or str(measure_index)
            try:
                mnum = int(re.sub(r"[^0-9-]", "", mnum_raw) or measure_index)
            except ValueError:
                mnum = measure_index
            m_start = cur_time
            pos = cur_time
            max_pos = cur_time

            attrs = m.find("attributes")
            if attrs is not None:
                d = _num(attrs, "divisions")
                if d:
                    divisions = d
                t = attrs.find("time")
                if t is not None:
                    b = _txt(t, "beats")
                    bt = _txt(t, "beat-type")
                    if b and bt:
                        try:
                            beats, beat_type = int(b.split("+")[0]), int(bt)
                        except ValueError:
                            pass
                k = attrs.find("key")
                if k is not None:
                    f = _num(k, "fifths")
                    if f is not None:
                        fifths = int(f)
                for c in attrs.findall("clef"):
                    st = int(c.get("number") or 1)
                    clefs[st] = f"{_txt(c,'sign','G')}{_txt(c,'line','2')}"

            # element-level attributes can also appear mid-measure
            for child in m:
                if child.tag == "attributes":
                    d = _num(child, "divisions")
                    if d:
                        divisions = d
                    for c in child.findall("clef"):
                        st = int(c.get("number") or 1)
                        clefs[st] = f"{_txt(c,'sign','G')}{_txt(c,'line','2')}"
                    continue
                if child.tag == "backup":
                    pos -= (_num(child, "duration", 0) or 0) / divisions
                    continue
                if child.tag == "forward":
                    pos += (_num(child, "duration", 0) or 0) / divisions
                    max_pos = max(max_pos, pos)
                    continue
                if child.tag != "note":
                    continue

                note = child
                is_chord = note.find("chord") is not None
                is_grace = note.find("grace") is not None
                is_rest = note.find("rest") is not None
                staff = int(_txt(note, "staff", "1"))
                voice = _txt(note, "voice", "1")
                dur_div = _num(note, "duration", 0) or 0
                dur = 0.0 if is_grace else dur_div / divisions

                key = (pid, staff, voice)
                if key not in lines:
                    lines[key] = {
                        "id": f"{pid}-s{staff}-v{voice}",
                        "part_id": pid, "part_name": pinfo["name"],
                        "part_abbrev": pinfo["abbrev"],
                        "staff": staff, "voice": voice, "role": None,
                        "clef": clefs.get(staff, "G2"), "events": [],
                    }
                ln = lines[key]
                if not ln["clef"]:
                    ln["clef"] = clefs.get(staff, "G2")

                if is_chord and ln["events"]:
                    ev = ln["events"][-1]
                else:
                    ev = {
                        "onset": round(pos, 6), "dur": round(dur, 6),
                        "measure": mnum, "beat": round((pos - m_start) * beat_type / 4.0 + 1, 6),
                        "rest": is_rest, "grace": is_grace,
                        "notes": [], "lyrics": {},
                    }
                    ln["events"].append(ev)

                if not is_rest:
                    p = note.find("pitch")
                    if p is not None:
                        step = _txt(p, "step", "C")
                        alter = _num(p, "alter", 0) or 0
                        octave = int(_num(p, "octave", 4))
                        tie_start = any(t.get("type") == "start" for t in note.findall("tie"))
                        tie_stop = any(t.get("type") == "stop" for t in note.findall("tie"))
                        ev["notes"].append({
                            "step": step, "alter": alter, "octave": octave,
                            "midi": midi_of(step, alter, octave),
                            "dpitch": dpitch_of(step, octave),
                            "tie_start": tie_start, "tie_stop": tie_stop,
                        })
                        ev["rest"] = False

                for ly in note.findall("lyric"):
                    vno = ly.get("number") or "1"
                    try:
                        vno = int(re.sub(r"[^0-9]", "", vno) or 1)
                    except ValueError:
                        vno = 1
                    text = "".join(t.text or "" for t in ly.findall("text"))
                    syllabic = _txt(ly, "syllabic", "single")
                    if text or ly.find("extend") is not None:
                        ev["lyrics"][vno] = {
                            "text": text,
                            "syllabic": syllabic,
                            "extend": ly.find("extend") is not None,
                        }

                if not is_chord and not is_grace:
                    pos += dur
                    max_pos = max(max_pos, pos)

            measure_dur = max_pos - m_start
            if len(measures) < measure_index:
                measures.append({
                    "number": mnum, "index": measure_index,
                    "beats": beats, "beat_type": beat_type, "fifths": fifths,
                    "start": round(m_start, 6), "dur": round(measure_dur, 6),
                    "nominal": round(beats * 4.0 / beat_type, 6),
                })
            cur_time = max_pos
        global_time = max(global_time, cur_time)

    for ln in lines.values():
        ln["events"].sort(key=lambda e: (e["onset"], -len(e["notes"])))
        for ev in ln["events"]:
            ev["notes"].sort(key=lambda n: n["midi"])

    score = {
        "source": {"path": os.path.abspath(path), "format": "musicxml", "fidelity": "exact"},
        "work": work,
        "lines": list(lines.values()),
        "measures": measures,
        "duration": round(global_time, 6),
    }
    assign_roles(score)
    return score


# --------------------------------------------------------------------------
# MuseScore reader (best effort -- .mscx is MuseScore's own XML, not MusicXML)
# --------------------------------------------------------------------------

_MS_DUR = {
    "long": 16.0, "breve": 8.0, "whole": 4.0, "half": 2.0, "quarter": 1.0,
    "eighth": 0.5, "16th": 0.25, "32nd": 0.125, "64th": 0.0625, "128th": 0.03125,
    "measure": None,
}
_MS_TPC_STEP = {}
for _i, _s in enumerate("FCGDAEB"):
    for _o in range(-1, 4):
        _MS_TPC_STEP[_i + 7 * _o + 1] = (_s, _o - 1)


def _tpc_to_step_alter(tpc: int):
    """MuseScore tpc: 0=Fbb .. 13=Bbb, 14=Fb.., F=1? Use standard: tpc 14 == F natural."""
    idx = tpc - 14
    step = "FCGDAEB"[idx % 7]
    alter = (idx + 1) // 7 if idx >= 0 else -((-idx + 5) // 7)
    return step, alter


def read_mscx(path: str) -> dict:
    data = _read_mscz(path) if path.lower().endswith(".mscz") else open(path, "rb").read()
    root = _strip_ns(ET.fromstring(data))
    scoreEl = root.find("Score") if root.find("Score") is not None else root

    meta = {m.get("name"): (m.text or "").strip() for m in scoreEl.findall("metaTag")}
    work = {
        "title": meta.get("workTitle") or meta.get("movementTitle"),
        "composer": meta.get("composer"), "lyricist": meta.get("lyricist"),
        "arranger": meta.get("arranger"), "copyright": meta.get("copyright"),
        "software": meta.get("source") or "MuseScore", "credits": [],
    }

    part_names = []
    for prt in scoreEl.findall("Part"):
        nm = _txt(prt, "trackName") or _txt(prt, "Instrument/longName") or ""
        nstaves = max(1, len(prt.findall("Staff")))
        for _ in range(nstaves):
            part_names.append(nm)

    lines = {}
    measures = []
    for si, staffEl in enumerate(scoreEl.findall("Staff"), start=1):
        pname = part_names[si - 1] if si - 1 < len(part_names) else f"Staff {si}"
        cur = 0.0
        beats, beat_type, fifths = 4, 4, 0
        for mi, m in enumerate(staffEl.findall("Measure"), start=1):
            m_start = cur
            longest = 0.0
            for vi, vEl in enumerate(m.findall("voice"), start=1):
                pos = m_start
                key = (si, vi)
                if key not in lines:
                    lines[key] = {
                        "id": f"s{si}-v{vi}", "part_id": f"P{si}", "part_name": pname,
                        "part_abbrev": "", "staff": si, "voice": str(vi), "role": None,
                        "clef": "G2", "events": [],
                    }
                ln = lines[key]
                for ch in vEl:
                    if ch.tag == "TimeSig":
                        try:
                            beats = int(_txt(ch, "sigN", beats))
                            beat_type = int(_txt(ch, "sigD", beat_type))
                        except (TypeError, ValueError):
                            pass
                        continue
                    if ch.tag == "KeySig":
                        try:
                            fifths = int(_txt(ch, "accidental", fifths))
                        except (TypeError, ValueError):
                            pass
                        continue
                    if ch.tag == "Clef":
                        cc = _txt(ch, "concertClefType", "")
                        ln["clef"] = {"G": "G2", "F": "F4", "C": "C3"}.get(cc[:1], ln["clef"])
                        continue
                    if ch.tag not in ("Chord", "Rest"):
                        continue
                    dtype = _txt(ch, "durationType", "quarter")
                    base = _MS_DUR.get(dtype)
                    if base is None:
                        base = beats * 4.0 / beat_type
                    dots = int(_txt(ch, "dots", "0") or 0)
                    dur = base * (2 - 0.5 ** dots)
                    tm = ch.find("TimeModification") if ch.find("TimeModification") is not None else None
                    if tm is not None:
                        try:
                            dur *= int(_txt(tm, "normalNotes", "1")) / int(_txt(tm, "actualNotes", "1"))
                        except (TypeError, ValueError, ZeroDivisionError):
                            pass
                    ev = {
                        "onset": round(pos, 6), "dur": round(dur, 6),
                        "measure": mi, "beat": round((pos - m_start) * beat_type / 4.0 + 1, 6),
                        "rest": ch.tag == "Rest", "grace": False,
                        "notes": [], "lyrics": {},
                    }
                    for nEl in ch.findall("Note"):
                        try:
                            pitch = int(_txt(nEl, "pitch", "60"))
                            tpc = int(_txt(nEl, "tpc", _txt(nEl, "tpc1", "14")))
                        except (TypeError, ValueError):
                            continue
                        step, alter = _tpc_to_step_alter(tpc)
                        octave = (pitch - STEP_SEMITONE[step] - alter) // 12 - 1
                        ev["notes"].append({
                            "step": step, "alter": alter, "octave": octave, "midi": pitch,
                            "dpitch": dpitch_of(step, octave),
                            "tie_start": nEl.find("Spanner") is not None,
                            "tie_stop": False,
                        })
                    for lyEl in ch.findall("Lyrics"):
                        try:
                            vno = int(_txt(lyEl, "no", "0") or 0) + 1
                        except ValueError:
                            vno = 1
                        syl = {0: "single", 1: "begin", 2: "end", 3: "middle"}.get(
                            int(_txt(lyEl, "syllabic", "0") or 0), "single")
                        ev["lyrics"][vno] = {"text": _txt(lyEl, "text", ""),
                                             "syllabic": syl, "extend": False}
                    ev["notes"].sort(key=lambda n: n["midi"])
                    ln["events"].append(ev)
                    pos += dur
                longest = max(longest, pos - m_start)
            if len(measures) < mi:
                measures.append({
                    "number": mi, "index": mi, "beats": beats, "beat_type": beat_type,
                    "fifths": fifths, "start": round(m_start, 6), "dur": round(longest, 6),
                    "nominal": round(beats * 4.0 / beat_type, 6),
                })
            cur = m_start + (longest or beats * 4.0 / beat_type)

    score = {
        "source": {"path": os.path.abspath(path), "format": "musescore", "fidelity": "exact"},
        "work": work, "lines": list(lines.values()), "measures": measures,
        "duration": max([m["start"] + m["dur"] for m in measures] or [0]),
    }
    assign_roles(score)
    return score


# --------------------------------------------------------------------------
# role assignment
# --------------------------------------------------------------------------

def assign_roles(score: dict) -> None:
    """Tag each line S / A / T / B / acc / unknown.

    Named parts win. Otherwise a two-staff closed score is assumed: highest
    voice on the top staff is S, next A, top of the lower staff T, next B.
    """
    lines = score["lines"]
    for ln in lines:
        name = f"{ln['part_name']} {ln.get('part_abbrev','')}".lower()
        if re.search(ACCOMP_PATTERNS, name):
            ln["role"] = "acc"
            continue
        for role, pat in ROLE_PATTERNS:
            if re.search(pat, name):
                ln["role"] = role
                break
        if ln["role"] is None:
            for cand in (ln["part_name"], ln.get("part_abbrev", "")):
                r = ROLE_INITIALS.get((cand or "").strip().lower())
                if r:
                    ln["role"] = r
                    break

    unassigned = [ln for ln in lines if ln["role"] is None]
    if not unassigned:
        return

    # group by staff, order by mean pitch descending
    by_staff = {}
    for ln in unassigned:
        by_staff.setdefault((ln["part_id"], ln["staff"]), []).append(ln)

    def mean_pitch(ln):
        ps = [n["midi"] for ev in ln["events"] for n in ev["notes"]]
        return sum(ps) / len(ps) if ps else 0

    staves = sorted(by_staff.items(), key=lambda kv: -max((mean_pitch(l) for l in kv[1]), default=0))
    if len(staves) == 2 and all(len(v) <= 2 for _, v in staves):
        seq = ["S", "A", "T", "B"]
        i = 0
        for _, group in staves:
            for ln in sorted(group, key=mean_pitch, reverse=True):
                ln["role"] = seq[i] if i < 4 else "unknown"
                i += 1
    elif len(staves) == 1 and len(staves[0][1]) == 4:
        for role, ln in zip(["S", "A", "T", "B"],
                            sorted(staves[0][1], key=mean_pitch, reverse=True)):
            ln["role"] = role
    else:
        for ln in unassigned:
            ln["role"] = "unknown"


# --------------------------------------------------------------------------
# timeline / slices
# --------------------------------------------------------------------------

def build_timeline(score: dict, roles=("S", "A", "T", "B"), include_unknown=False):
    """Return (lines_used, slices).

    A slice is a vertical sonority:
      {"t", "measure", "beat", "voices": {role: {"midi","step","alter","octave",
                                                 "attack": bool, "event": ev}}}
    Slices are cut at every attack in any participating line.
    """
    wanted = set(roles)
    if include_unknown:
        wanted.add("unknown")
    used = [ln for ln in score["lines"] if ln["role"] in wanted]
    if not used:
        return [], []

    # de-duplicate roles: if two lines claim the same role keep the longer one
    best = {}
    for ln in used:
        r = ln["role"]
        if r not in best or len(ln["events"]) > len(best[r]["events"]):
            best[r] = ln
    used = [best[r] for r in sorted(best, key=lambda r: "SATB".find(r) if r in "SATB" else 9)]

    cuts = set()
    for ln in used:
        for ev in ln["events"]:
            if ev["grace"]:
                continue
            cuts.add(round(ev["onset"], 4))
    cuts = sorted(cuts)

    # index each line for fast lookup
    idx = {ln["id"]: sorted([e for e in ln["events"] if not e["grace"]],
                            key=lambda e: e["onset"]) for ln in used}

    mstarts = [(m["start"], m["number"], m["beat_type"]) for m in score["measures"]]

    def locate(t):
        num, bt = None, 4
        for st, n, b in mstarts:
            if st <= t + 1e-6:
                num, bt, s0 = n, b, st
            else:
                break
        if num is None:
            return (score["measures"][0]["number"] if score["measures"] else 1), 1.0
        return num, round((t - s0) * bt / 4.0 + 1, 4)

    slices = []
    for t in cuts:
        m, b = locate(t)
        sl = {"t": t, "measure": m, "beat": b, "voices": {}}
        for ln in used:
            ev = None
            for e in idx[ln["id"]]:
                if e["onset"] <= t + 1e-6 < e["onset"] + e["dur"] - 1e-9:
                    ev = e
                    break
                if e["onset"] > t + 1e-6:
                    break
            if ev is None or ev["rest"] or not ev["notes"]:
                continue
            top = ev["notes"][-1]
            attack = abs(ev["onset"] - t) < 1e-6
            tied_in = top.get("tie_stop", False)
            sl["voices"][ln["role"]] = {
                "midi": top["midi"], "step": top["step"], "alter": top.get("alter", 0),
                "octave": top["octave"], "dpitch": top["dpitch"],
                "attack": attack and not tied_in, "onset": ev["onset"], "dur": ev["dur"],
                "chord": [n["midi"] for n in ev["notes"]],
                "name": note_name(top),
            }
        if sl["voices"]:
            slices.append(sl)
    return used, slices


def melodic_lines(score: dict, roles=("S", "A", "T", "B")):
    """Return {role: [ {midi, step, alter, octave, measure, beat, onset, dur, name} ]}"""
    out = {}
    for ln in score["lines"]:
        if ln["role"] not in roles:
            continue
        seq = []
        for ev in ln["events"]:
            if ev["rest"] or not ev["notes"] or ev["grace"]:
                continue
            top = ev["notes"][-1]
            if seq and top.get("tie_stop") and seq[-1]["midi"] == top["midi"]:
                seq[-1]["dur"] += ev["dur"]
                continue
            seq.append({
                "midi": top["midi"], "step": top["step"], "alter": top.get("alter", 0),
                "octave": top["octave"], "dpitch": top["dpitch"],
                "measure": ev["measure"], "beat": ev["beat"],
                "onset": ev["onset"], "dur": ev["dur"], "name": note_name(top),
            })
        if seq:
            out.setdefault(ln["role"], []).extend(seq)
    for r in out:
        out[r].sort(key=lambda n: n["onset"])
    return out


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------

def load(path: str) -> dict:
    low = path.lower()
    if low.endswith((".xml", ".musicxml", ".mxl")):
        return read_musicxml(path)
    if low.endswith((".mscz", ".mscx")):
        return read_mscx(path)
    if low.endswith((".sib", ".dorico", ".mus", ".musx")):
        raise ValueError(
            f"{os.path.basename(path)} is a proprietary project file. Export MusicXML first:\n"
            "  Dorico:   File > Export > MusicXML\n"
            "  Sibelius: File > Export > MusicXML (uncompressed)\n"
            "  Finale:   File > Export > MusicXML"
        )
    raise ValueError(f"unrecognised score format: {path}")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    score = load(sys.argv[1])
    out = sys.argv[2] if len(sys.argv) > 2 else None
    js = json.dumps(score, indent=1)
    if out:
        with open(out, "w") as fh:
            fh.write(js)
        roles = ", ".join(f"{l['role']}:{l['part_name']}" for l in score["lines"])
        print(f"{len(score['lines'])} lines, {len(score['measures'])} measures -> {out}")
        print(f"roles: {roles}")
    else:
        print(js)


if __name__ == "__main__":
    main()
