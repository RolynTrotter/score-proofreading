"""check_notes -- harmony, counterpoint and part-writing checks.

    python3 check_notes.py SCORE [--profile style.json] [--json out.json]
                                 [--strict] [--roles S,A,T,B]

SCORE may be MusicXML/.mxl/.mscz, or a score JSON produced by scorelib.

Every finding is {severity, category, measure, beat, voices, message, detail}.
Severity vocabulary:
  ERROR    -- almost certainly a mistake (bad measure length, dangling tie,
              out-of-range note, voice crossing that is not marked)
  SUSPECT  -- a departure from your own practice worth a second look
  STYLE    -- textbook rule broken in a way your idiom does elsewhere
  INFO     -- observation, no action implied
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scorelib as S  # noqa: E402

ORDER = ["S", "A", "T", "B"]

DEFAULT_PROFILE = {
    "ranges": {
        "S": {"comfortable": [60, 79], "extreme": [58, 81]},
        "A": {"comfortable": [55, 74], "extreme": [53, 77]},
        "T": {"comfortable": [48, 67], "extreme": [46, 69]},
        "B": {"comfortable": [41, 62], "extreme": [38, 64]},
    },
    "max_spacing": {"S-A": 12, "A-T": 12, "T-B": 19},
    "severity": {
        "parallel-octaves": "ERROR",
        "parallel-fifths": "ERROR",
        "parallel-unisons": "SUSPECT",
        "contrary-fifths": "STYLE",
        "direct-octave-outer": "SUSPECT",
        "direct-fifth-outer": "STYLE",
        "direct-inner": "INFO",
        "voice-crossing": "SUSPECT",
        "voice-overlap": "STYLE",
        "spacing": "SUSPECT",
        "range-extreme": "ERROR",
        "range-comfortable": "STYLE",
        "doubled-leading-tone": "SUSPECT",
        "unresolved-leading-tone": "STYLE",
        "unresolved-seventh": "SUSPECT",
        "augmented-second": "SUSPECT",
        "melodic-seventh": "SUSPECT",
        "leap-over-octave": "SUSPECT",
        "unbalanced-leap": "INFO",
        "cross-relation": "STYLE",
        "simultaneous-cross-relation": "SUSPECT",
        "incomplete-triad": "INFO",
        "doubled-third": "INFO",
        "measure-length": "ERROR",
        "dangling-tie": "ERROR",
        "static-voice": "INFO",
        "similar-motion-density": "INFO",
    },
    "thresholds": {
        "repeated_note_run": 6,
        "static_voice_ratio": 0.62,
        "similar_motion_ratio": 0.62,
        "melisma_max": 16,
    },
    "allow": [],
}

PERF = {0: "unison/octave", 7: "fifth"}


# ---------------------------------------------------------------- utilities

def load_profile(path=None):
    prof = json.loads(json.dumps(DEFAULT_PROFILE))
    if path:
        with open(path) as fh:
            user = json.load(fh)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(prof.get(k), dict):
                prof[k].update(v)
            else:
                prof[k] = v
    return prof


def ivl(a, b):
    """(semitones, generic) between two voice dicts, unsigned."""
    return abs(a["midi"] - b["midi"]), abs(a["dpitch"] - b["dpitch"])


def perfect_kind(a, b):
    semi, gen = ivl(a, b)
    if semi % 12 == 0 and gen % 7 == 0:
        return "unison" if semi == 0 else "octave"
    if semi % 12 == 7 and gen % 7 == 4:
        return "fifth"
    return None


def key_tonic(score, measure_no):
    fifths = 0
    for m in score["measures"]:
        if m["number"] <= measure_no:
            fifths = m["fifths"]
        else:
            break
    # major tonic pitch class from circle of fifths
    return (fifths * 7) % 12, fifths


class Findings(list):
    def add(self, prof, category, measure, beat, voices, message, detail=None,
            severity=None):
        sev = severity or prof["severity"].get(category, "SUSPECT")
        if category in prof.get("allow", []):
            return
        self.append({
            "severity": sev, "category": category,
            "measure": measure, "beat": round(beat, 3) if beat is not None else None,
            "voices": list(voices), "message": message, "detail": detail,
        })


# ---------------------------------------------------------------- the checks

def check_structure(score, prof, F):
    """Measure lengths and ties -- catches real notation slips."""
    for m in score["measures"]:
        if m["nominal"] and abs(m["dur"] - m["nominal"]) > 1e-4 and m["dur"] > 0:
            # pickup and final measures are legitimately short
            if m["index"] in (1, len(score["measures"])):
                continue
            F.add(prof, "measure-length", m["number"], 1, [],
                  f"measure holds {m['dur']:g} quarter-notes, time signature wants {m['nominal']:g}",
                  "check for a missing rest, an extra note, or a tuplet that did not export")

    mstart = {m["number"]: (m["start"], m["nominal"]) for m in score["measures"]}
    for ln in score["lines"]:
        if ln["role"] in (None, "acc"):
            continue
        per_measure = defaultdict(float)
        for ev in ln["events"]:
            if not ev["grace"]:
                per_measure[ev["measure"]] += ev["dur"]
        for mno, total in sorted(per_measure.items()):
            nominal = mstart.get(mno, (0, 0))[1]
            if not nominal:
                continue
            if mno in (min(per_measure), max(per_measure)):
                continue
            if abs(total - nominal) > 1e-4:
                F.add(prof, "measure-length", mno, 1, [ln["role"]],
                      f"{ln['role']} has {total:g} quarter-notes in a bar of {nominal:g}",
                      "a voice that does not fill its bar is usually a missing rest or a wrong duration")

        # dangling ties
        evs = [e for e in ln["events"] if not e["grace"] and not e["rest"]]
        for i, ev in enumerate(evs):
            for n in ev["notes"]:
                if not n.get("tie_start"):
                    continue
                nxt = evs[i + 1] if i + 1 < len(evs) else None
                ok = nxt is not None and any(
                    x["midi"] == n["midi"] and x.get("tie_stop") for x in nxt["notes"])
                if not ok:
                    F.add(prof, "dangling-tie", ev["measure"], ev["beat"], [ln["role"] or ln["id"]],
                          f"tie on {S.note_name(n)} has no matching note",
                          "a tie that starts and never stops usually means a deleted note or a slur "
                          "entered as a tie")


def check_ranges(score, prof, F):
    for role, notes in S.melodic_lines(score).items():
        cfg = prof["ranges"].get(role)
        if not cfg:
            continue
        lo_c, hi_c = cfg["comfortable"]
        lo_x, hi_x = cfg["extreme"]
        worst = {}
        for n in notes:
            if n["midi"] < lo_x or n["midi"] > hi_x:
                F.add(prof, "range-extreme", n["measure"], n["beat"], [role],
                      f"{role} {n['name']} is outside the singable range "
                      f"({S.spell(*_midi_spell(lo_x))}-{S.spell(*_midi_spell(hi_x))})")
            elif n["midi"] < lo_c or n["midi"] > hi_c:
                k = (role, "high" if n["midi"] > hi_c else "low")
                worst.setdefault(k, []).append(n)
        for (role_, side), ns in worst.items():
            ns.sort(key=lambda x: -x["midi"] if side == "high" else x["midi"])
            first = ns[0]
            F.add(prof, "range-comfortable", first["measure"], first["beat"], [role_],
                  f"{role_} goes {side} to {first['name']} "
                  f"({len(ns)} note{'s' if len(ns)>1 else ''} outside the comfortable range)",
                  "fine for a strong choir or a brief peak; check it is not sustained")


def _midi_spell(m):
    names = [("C", 0), ("C", 1), ("D", 0), ("E", -1), ("E", 0), ("F", 0),
             ("F", 1), ("G", 0), ("A", -1), ("A", 0), ("B", -1), ("B", 0)]
    step, alter = names[m % 12]
    return step, alter, m // 12 - 1


def check_verticals(score, prof, F, slices):
    max_sp = prof["max_spacing"]
    for sl in slices:
        v = sl["voices"]
        present = [r for r in ORDER if r in v]
        # crossing
        for i in range(len(present) - 1):
            hi, lo = present[i], present[i + 1]
            if v[lo]["midi"] > v[hi]["midi"]:
                F.add(prof, "voice-crossing", sl["measure"], sl["beat"], [hi, lo],
                      f"{lo} ({v[lo]['name']}) is above {hi} ({v[hi]['name']})",
                      "deliberate crossing is fine but should be visible in the engraving "
                      "(separate staves, stem direction, or a note in the score)")
        # spacing
        for i in range(len(present) - 1):
            hi, lo = present[i], present[i + 1]
            gap = v[hi]["midi"] - v[lo]["midi"]
            limit = max_sp.get(f"{hi}-{lo}")
            if limit and gap > limit:
                F.add(prof, "spacing", sl["measure"], sl["beat"], [hi, lo],
                      f"{gap} semitones between {hi} ({v[hi]['name']}) and {lo} ({v[lo]['name']})",
                      f"more than {limit} semitones between adjacent upper voices thins the sound")
        # simultaneous cross relation
        by_step = defaultdict(set)
        for r in present:
            by_step[v[r]["step"]].add(v[r]["alter"])
        for step, alts in by_step.items():
            if len(alts) > 1:
                who = [r for r in present if v[r]["step"] == step]
                spelled = ", ".join("{}={}".format(r, v[r]["name"]) for r in who)
                F.add(prof, "simultaneous-cross-relation", sl["measure"], sl["beat"], who,
                      f"{step}{'/'.join(_acc(a) for a in sorted(alts))} sounding together "
                      f"({spelled})")
        # chord description
        if len(present) >= 3:
            pcs = sorted({v[r]["midi"] % 12 for r in present})
            if len(pcs) == 2:
                # three or more voices collapsing onto two pitch classes
                gap = (pcs[1] - pcs[0]) % 12
                F.add(prof, "incomplete-triad", sl["measure"], sl["beat"], present,
                      "triad with no third" if gap in (5, 7) else "two-note sonority")
            else:
                root, qual = identify_chord(pcs)
                if qual in ("major", "minor"):
                    third = (root + (4 if qual == "major" else 3)) % 12
                    who = [r for r in present if v[r]["midi"] % 12 == third]
                    if len(who) > 1:
                        F.add(prof, "doubled-third", sl["measure"], sl["beat"], who,
                              "{} chord with the third doubled ({})".format(
                                  qual, ", ".join(v[r]["name"] for r in who)))


def _acc(a):
    return {-2: "bb", -1: "b", 0: "♮", 1: "#", 2: "x"}.get(int(a), str(a))


TRIADS = {(0, 4, 7): "major", (0, 3, 7): "minor", (0, 3, 6): "diminished",
          (0, 4, 8): "augmented", (0, 4, 7, 10): "dominant seventh",
          (0, 3, 7, 10): "minor seventh", (0, 4, 7, 11): "major seventh",
          (0, 3, 6, 10): "half-diminished", (0, 3, 6, 9): "diminished seventh"}


def identify_chord(pcs):
    for root in pcs:
        iv = tuple(sorted({(p - root) % 12 for p in pcs}))
        if iv in TRIADS:
            return root, TRIADS[iv]
    return None, None


def check_motion(score, prof, F, slices):
    """Parallels, directs, overlaps -- the pairwise motion rules."""
    sim_counts = Counter()
    for i in range(len(slices) - 1):
        a, b = slices[i], slices[i + 1]
        for j, hi in enumerate(ORDER):
            for lo in ORDER[j + 1:]:
                if hi not in a["voices"] or lo not in a["voices"]:
                    continue
                if hi not in b["voices"] or lo not in b["voices"]:
                    continue
                a_hi, a_lo, b_hi, b_lo = a["voices"][hi], a["voices"][lo], b["voices"][hi], b["voices"][lo]
                d_hi = b_hi["midi"] - a_hi["midi"]
                d_lo = b_lo["midi"] - a_lo["midi"]
                if d_hi == 0 and d_lo == 0:
                    continue
                k1, k2 = perfect_kind(a_hi, a_lo), perfect_kind(b_hi, b_lo)
                outer = (hi, lo) == ("S", "B")

                if d_hi and d_lo and k1 and k1 == k2:
                    same_dir = (d_hi > 0) == (d_lo > 0)
                    if same_dir:
                        cat = {"octave": "parallel-octaves", "fifth": "parallel-fifths",
                               "unison": "parallel-unisons"}[k1]
                        F.add(prof, cat, b["measure"], b["beat"], [hi, lo],
                              f"parallel {k1}s {hi}/{lo}: "
                              f"{a_hi['name']}-{a_lo['name']} to {b_hi['name']}-{b_lo['name']}")
                    else:
                        F.add(prof, "contrary-fifths", b["measure"], b["beat"], [hi, lo],
                              f"consecutive {k1}s by contrary motion {hi}/{lo}: "
                              f"{a_hi['name']}-{a_lo['name']} to {b_hi['name']}-{b_lo['name']}")
                elif k2 and not k1 and d_hi and d_lo and (d_hi > 0) == (d_lo > 0):
                    leap = abs(d_hi) > 2
                    if outer and k2 == "octave":
                        F.add(prof, "direct-octave-outer", b["measure"], b["beat"], [hi, lo],
                              f"direct octave into {b_hi['name']}/{b_lo['name']} between outer voices"
                              + (" with a leap in the soprano" if leap else ""),
                              None, None if leap else "STYLE")
                    elif outer and k2 == "fifth" and leap:
                        F.add(prof, "direct-fifth-outer", b["measure"], b["beat"], [hi, lo],
                              f"direct fifth into {b_hi['name']}/{b_lo['name']} with a leap above")
                    elif not outer and leap:
                        F.add(prof, "direct-inner", b["measure"], b["beat"], [hi, lo],
                              f"direct {k2} {hi}/{lo} into {b_hi['name']}/{b_lo['name']}")

                if d_hi and d_lo and (d_hi > 0) == (d_lo > 0):
                    sim_counts[(hi, lo)] += 1
                if d_hi or d_lo:
                    sim_counts[(hi, lo, "total")] += 1

                # overlap
                if b_lo["midi"] > a_hi["midi"] and b_lo["attack"]:
                    F.add(prof, "voice-overlap", b["measure"], b["beat"], [hi, lo],
                          f"{lo} moves to {b_lo['name']}, above where {hi} just was ({a_hi['name']})")
                elif b_hi["midi"] < a_lo["midi"] and b_hi["attack"]:
                    F.add(prof, "voice-overlap", b["measure"], b["beat"], [hi, lo],
                          f"{hi} moves to {b_hi['name']}, below where {lo} just was ({a_lo['name']})")

    ratio_limit = prof["thresholds"]["similar_motion_ratio"]
    for pair in [("S", "B"), ("S", "A"), ("T", "B")]:
        tot = sim_counts.get(pair + ("total",), 0)
        sim = sim_counts.get(pair, 0)
        if tot >= 20 and sim / tot > ratio_limit:
            F.add(prof, "similar-motion-density", None, None, list(pair),
                  f"{pair[0]}/{pair[1]} move in the same direction {sim}/{tot} "
                  f"({sim/tot:.0%}) of the time",
                  "high similar motion between outer voices flattens the counterpoint")


def check_cross_relations(score, prof, F, slices):
    for i in range(len(slices) - 1):
        a, b = slices[i], slices[i + 1]
        for r1 in a["voices"]:
            for r2 in b["voices"]:
                if r1 == r2:
                    continue
                n1, n2 = a["voices"][r1], b["voices"][r2]
                if n1["step"] == n2["step"] and n1["alter"] != n2["alter"] \
                        and abs(n1["midi"] - n2["midi"]) < 12:
                    if r2 in a["voices"] and a["voices"][r2]["step"] == n2["step"]:
                        continue  # same voice already had the letter -- chromatic, fine
                    F.add(prof, "cross-relation", b["measure"], b["beat"], [r1, r2],
                          f"{n1['name']} in {r1} against {n2['name']} in {r2}",
                          "false relation; idiomatic in some contexts, jarring in others")


def check_dissonance(score, prof, F, slices):
    """Sevenths above the bass and leading tones."""
    for i, sl in enumerate(slices):
        v = sl["voices"]
        present = [r for r in ORDER if r in v]
        if len(present) < 2:
            continue
        bass_role = present[-1]
        bass = v[bass_role]
        tonic_pc, fifths = key_tonic(score, sl["measure"])
        lt_pc = (tonic_pc - 1) % 12

        for r in present[:-1]:
            n = v[r]
            semi = (n["midi"] - bass["midi"]) % 12
            if semi in (10, 11) and n["attack"]:
                nxt = _next_in_voice(slices, i, r)
                if nxt is None:
                    continue
                step_down = -2 <= nxt["midi"] - n["midi"] < 0
                if not step_down and nxt["midi"] != n["midi"]:
                    F.add(prof, "unresolved-seventh", sl["measure"], sl["beat"], [r],
                          f"seventh {n['name']} over {bass['name']} moves to {nxt['name']}",
                          "the seventh of a chord normally falls by step")

        lt_voices = [r for r in present if v[r]["midi"] % 12 == lt_pc]
        if len(lt_voices) > 1:
            chord_pcs = {v[r]["midi"] % 12 for r in present}
            if (tonic_pc + 7) % 12 in chord_pcs:   # dominant-ish
                F.add(prof, "doubled-leading-tone", sl["measure"], sl["beat"], lt_voices,
                      f"leading tone doubled in {' and '.join(lt_voices)}")
        for r in lt_voices:
            if r not in ("S", "B"):
                continue
            nxt = _next_in_voice(slices, i, r)
            if nxt and (nxt["midi"] - v[r]["midi"]) not in (1, 0) and nxt["midi"] % 12 != tonic_pc:
                F.add(prof, "unresolved-leading-tone", sl["measure"], sl["beat"], [r],
                      f"{r} leading tone {v[r]['name']} does not rise to the tonic "
                      f"(goes to {nxt['name']})")


def _next_in_voice(slices, i, role):
    cur = slices[i]["voices"].get(role)
    if not cur:
        return None
    for sl in slices[i + 1:]:
        nv = sl["voices"].get(role)
        if nv is None:
            return None
        if nv["onset"] != cur["onset"]:
            return nv
    return None


def check_melody(score, prof, F):
    th = prof["thresholds"]
    for role, notes in S.melodic_lines(score).items():
        run, prev = 1, None
        for i in range(len(notes) - 1):
            a, b = notes[i], notes[i + 1]
            semi = b["midi"] - a["midi"]
            gen = b["dpitch"] - a["dpitch"]
            if semi == 0:
                run += 1
            else:
                if run >= th["repeated_note_run"]:
                    F.add(prof, "static-voice", a["measure"], a["beat"], [role],
                          f"{role} repeats {a['name']} {run} times in a row")
                run = 1
            if abs(gen) == 1 and abs(semi) == 3:
                F.add(prof, "augmented-second", b["measure"], b["beat"], [role],
                      f"{role} augmented second {a['name']} to {b['name']}",
                      "hard to tune; a passing tone or a different spelling usually fixes it")
            if abs(gen) == 6 and abs(semi) in (10, 11):
                F.add(prof, "melodic-seventh", b["measure"], b["beat"], [role],
                      f"{role} leaps a seventh, {a['name']} to {b['name']}")
            if abs(semi) > 12:
                F.add(prof, "leap-over-octave", b["measure"], b["beat"], [role],
                      f"{role} leaps {abs(semi)} semitones, {a['name']} to {b['name']}")
            if abs(semi) >= 8 and i + 2 < len(notes):
                c = notes[i + 2]
                nxt = c["midi"] - b["midi"]
                if nxt and (nxt > 0) == (semi > 0) and abs(nxt) > 2:
                    F.add(prof, "unbalanced-leap", c["measure"], c["beat"], [role],
                          f"{role} leaps {a['name']}->{b['name']}->{c['name']} "
                          "without turning back")
            prev = b

        moves = sum(1 for i in range(len(notes) - 1) if notes[i + 1]["midi"] != notes[i]["midi"])
        if len(notes) > 30 and moves / max(1, len(notes) - 1) < (1 - th["static_voice_ratio"]):
            F.add(prof, "static-voice", None, None, [role],
                  f"{role} repeats the previous pitch on {1 - moves/(len(notes)-1):.0%} of its notes")


# ---------------------------------------------------------------- driver

def run(score, prof, roles=ORDER):
    F = Findings()
    used, slices = S.build_timeline(score, roles=tuple(roles))
    check_structure(score, prof, F)
    if not slices:
        F.add(prof, "no-voices", None, None, [],
              "no S/A/T/B lines were identified; name the parts or pass --roles",
              severity="ERROR")
        return F, slices
    check_ranges(score, prof, F)
    check_verticals(score, prof, F, slices)
    check_motion(score, prof, F, slices)
    check_cross_relations(score, prof, F, slices)
    check_dissonance(score, prof, F, slices)
    check_melody(score, prof, F)
    return F, slices


SEV_ORDER = {"ERROR": 0, "SUSPECT": 1, "STYLE": 2, "INFO": 3}


def sort_findings(findings):
    return sorted(findings, key=lambda f: (SEV_ORDER.get(f["severity"], 9),
                                           f["measure"] if f["measure"] is not None else 10 ** 6,
                                           f["beat"] or 0))


def condense(findings, keep=3):
    """A voice that sits above its range for eight bars is one problem, not
    eight findings. Collapse long runs of the same category in the same voices
    into a single row that lists where it happens."""
    groups = defaultdict(list)
    order = []
    for f in findings:
        key = (f["category"], tuple(f["voices"]))
        if key not in groups:
            order.append(key)
        groups[key].append(f)
    out = []
    for key in order:
        g = groups[key]
        if len(g) <= keep + 1:
            out.extend(g)
            continue
        out.extend(g[:keep])
        rest = g[keep:]
        bars = sorted({f["measure"] for f in rest if f["measure"]})
        head = dict(rest[0])
        head["message"] = (f"{len(rest)} more of the same"
                           + (f" (m. {', '.join(str(b) for b in bars[:14])}"
                              + (" …" if len(bars) > 14 else "") + ")" if bars else ""))
        head["condensed"] = len(rest)
        out.append(head)
    return sort_findings(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("--profile")
    ap.add_argument("--json")
    ap.add_argument("--roles", default="S,A,T,B")
    ap.add_argument("--strict", action="store_true",
                    help="promote every STYLE finding to SUSPECT")
    args = ap.parse_args()

    if args.score.lower().endswith(".json"):
        score = json.load(open(args.score))
    else:
        score = S.load(args.score)
    prof = load_profile(args.profile)
    if args.strict:
        for k, v in prof["severity"].items():
            if v in ("STYLE", "INFO"):
                prof["severity"][k] = "SUSPECT"

    findings, slices = run(score, prof, args.roles.split(","))
    findings = condense(findings)

    if args.json:
        json.dump({"findings": findings, "slices": len(slices),
                   "work": score["work"]}, open(args.json, "w"), indent=1)
        print(f"{len(findings)} findings -> {args.json}")

    counts = Counter(f["severity"] for f in findings)
    print(f"{score['work'].get('title') or os.path.basename(args.score)}: "
          + ", ".join(f"{counts.get(s,0)} {s}" for s in ["ERROR", "SUSPECT", "STYLE", "INFO"]))
    for f in findings:
        loc = f"m.{f['measure']}" + (f" b.{f['beat']:g}" if f["beat"] else "") \
            if f["measure"] else "whole piece"
        print(f"  [{f['severity']:<7}] {loc:<12} {f['category']:<28} {f['message']}")


if __name__ == "__main__":
    main()
