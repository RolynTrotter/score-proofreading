"""learn_style -- build an idiom profile from scores you have already written.

    python3 learn_style.py OUT.json score1.musicxml score2.mxl ...
    python3 learn_style.py OUT.json --dir ~/Scores/MusicXML

The profile it writes is what makes the harmony checker idiom-aware. Anything
you do routinely stops being reported as an error and becomes a STYLE note;
your real ranges replace the textbook ones; the report can say "you write this
about N times per 100 bars" instead of pretending a habit is a mistake.

Run it again whenever your practice moves. It needs MusicXML (or .mscz) --
PDFs do not carry reliable pitch.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scorelib as S            # noqa: E402
import check_notes as CN        # noqa: E402

# how many times per 100 measures a habit has to appear before we accept it
DEMOTE_AT = {"ERROR": 1.5, "SUSPECT": 3.0}
NEVER_DEMOTE = {"measure-length", "dangling-tie", "range-extreme"}


def percentile(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def analyse_one(path, base_profile):
    score = S.load(path)
    findings, slices = CN.run(score, base_profile)
    measures = max(1, len(score["measures"]))
    stat = {
        "file": os.path.basename(path),
        "title": score["work"].get("title"),
        "measures": measures,
        "counts": Counter(f["category"] for f in findings),
        "ranges": defaultdict(list),
        "spacing": defaultdict(list),
        "keys": Counter(m["fifths"] for m in score["measures"]),
        "meters": Counter(f'{m["beats"]}/{m["beat_type"]}' for m in score["measures"]),
        "doublings": Counter(),
        "motion": Counter(),
        "textures": Counter(),
    }
    for role, notes in S.melodic_lines(score).items():
        stat["ranges"][role] = [n["midi"] for n in notes]

    prev = None
    for sl in slices:
        v = sl["voices"]
        present = [r for r in CN.ORDER if r in v]
        stat["textures"][len(present)] += 1
        for i in range(len(present) - 1):
            hi, lo = present[i], present[i + 1]
            stat["spacing"][f"{hi}-{lo}"].append(v[hi]["midi"] - v[lo]["midi"])
        if len(present) >= 3:
            pcs = sorted({v[r]["midi"] % 12 for r in present})
            root, qual = CN.identify_chord(pcs)
            if root is not None and qual in ("major", "minor"):
                bass = v[present[-1]]["midi"] % 12
                doubled = Counter(v[r]["midi"] % 12 for r in present).most_common(1)[0]
                deg = {0: "root", 3: "third", 4: "third", 7: "fifth"}.get(
                    (doubled[0] - root) % 12, "other")
                if doubled[1] > 1:
                    stat["doublings"][f"{qual}:{deg}"] += 1
                stat["doublings"][f"bass:{ {0:'root',3:'third',4:'third',7:'fifth'}.get((bass-root)%12,'other') }"] += 1
        if prev:
            for i, hi in enumerate(CN.ORDER):
                for lo in CN.ORDER[i + 1:]:
                    if hi in prev["voices"] and lo in prev["voices"] \
                            and hi in v and lo in v:
                        d1 = v[hi]["midi"] - prev["voices"][hi]["midi"]
                        d2 = v[lo]["midi"] - prev["voices"][lo]["midi"]
                        if d1 == 0 and d2 == 0:
                            stat["motion"]["static"] += 1
                        elif d1 == 0 or d2 == 0:
                            stat["motion"]["oblique"] += 1
                        elif (d1 > 0) == (d2 > 0):
                            stat["motion"]["similar"] += 1
                        else:
                            stat["motion"]["contrary"] += 1
        prev = sl
    return stat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("scores", nargs="*")
    ap.add_argument("--dir", help="folder to scan for .musicxml/.xml/.mxl/.mscz")
    args = ap.parse_args()

    paths = list(args.scores)
    if args.dir:
        for ext in ("*.musicxml", "*.xml", "*.mxl", "*.mscz"):
            paths += glob.glob(os.path.join(os.path.expanduser(args.dir), "**", ext),
                               recursive=True)
    paths = [p for p in dict.fromkeys(paths) if os.path.isfile(p)]
    if not paths:
        sys.exit("no scores given (pass files, or --dir with MusicXML in it)")

    base = CN.load_profile()
    stats, failed = [], []
    for p in paths:
        try:
            stats.append(analyse_one(p, base))
            print(f"  read {os.path.basename(p)}")
        except Exception as exc:                      # noqa: BLE001
            failed.append((os.path.basename(p), str(exc)[:120]))

    if not stats:
        sys.exit("nothing could be read:\n  " + "\n  ".join(f"{a}: {b}" for a, b in failed))

    total_measures = sum(s["measures"] for s in stats)
    cat_total = Counter()
    for s in stats:
        cat_total += s["counts"]

    profile = json.loads(json.dumps(base))
    profile["corpus"] = {
        "files": [s["file"] for s in stats],
        "measures": total_measures,
        "failed": failed,
    }

    # ranges: 2nd..98th percentile of what actually appears, padded a semitone
    ranges = {}
    for role in CN.ORDER:
        allp = [p for s in stats for p in s["ranges"].get(role, [])]
        if len(allp) < 20:
            continue
        lo_c, hi_c = percentile(allp, 0.02), percentile(allp, 0.98)
        ranges[role] = {
            "comfortable": [int(round(lo_c)), int(round(hi_c))],
            "extreme": [int(round(min(allp))) - 1, int(round(max(allp))) + 1],
            "observed": [int(min(allp)), int(max(allp))],
            "median": int(statistics.median(allp)),
        }
    if ranges:
        profile["ranges"].update(ranges)

    # spacing: allow the 97th percentile of what you actually write
    sp = {}
    for pair in ("S-A", "A-T", "T-B"):
        vals = [v for s in stats for v in s["spacing"].get(pair, [])]
        if len(vals) > 30:
            sp[pair] = int(round(percentile(vals, 0.97)))
    if sp:
        profile["max_spacing"].update(sp)

    # demote habits -- but only once the corpus is big enough to be evidence
    MIN_MEASURES, MIN_FILES = 150, 3
    big_enough = total_measures >= MIN_MEASURES and len(stats) >= MIN_FILES
    rates = {}
    for cat, n in cat_total.items():
        rate = 100.0 * n / total_measures
        rates[cat] = round(rate, 2)
        sev = profile["severity"].get(cat)
        if not big_enough or cat in NEVER_DEMOTE or sev is None:
            continue
        limit = DEMOTE_AT.get(sev)
        if limit and rate >= limit and n >= 4:
            profile["severity"][cat] = "STYLE" if sev == "SUSPECT" else "SUSPECT"
    profile["corpus"]["demotion_applied"] = big_enough
    if not big_enough:
        profile["corpus"]["note"] = (
            f"only {total_measures} measures in {len(stats)} files; severities left "
            f"at their defaults. Add scores until you have {MIN_MEASURES}+ measures "
            f"across {MIN_FILES}+ files before the profile can tell a habit from an "
            "accident. Ranges and spacing were still measured from what is here.")
    profile["corpus"]["rates_per_100_measures"] = dict(sorted(rates.items(),
                                                             key=lambda kv: -kv[1]))

    motion = Counter()
    for s in stats:
        motion += s["motion"]
    tot = sum(motion.values()) or 1
    profile["corpus"]["motion_mix"] = {k: round(v / tot, 3) for k, v in motion.most_common()}
    if motion.get("similar", 0) / tot > 0.45:
        profile["thresholds"]["similar_motion_ratio"] = round(
            min(0.85, motion["similar"] / tot + 0.12), 2)

    dbl = Counter()
    for s in stats:
        dbl += s["doublings"]
    profile["corpus"]["doubling_habits"] = dict(dbl.most_common(12))
    keys = Counter()
    meters = Counter()
    tex = Counter()
    for s in stats:
        keys += s["keys"]
        meters += s["meters"]
        tex += s["textures"]
    profile["corpus"]["key_signatures"] = dict(keys.most_common())
    profile["corpus"]["meters"] = dict(meters.most_common())
    profile["corpus"]["voices_sounding"] = dict(sorted(tex.items()))

    with open(args.out, "w") as fh:
        json.dump(profile, fh, indent=1)

    print(f"\nprofile from {len(stats)} scores / {total_measures} measures -> {args.out}")
    if not profile["corpus"]["demotion_applied"]:
        print("  " + profile["corpus"]["note"])
    demoted = [c for c in cat_total if profile["severity"].get(c) != base["severity"].get(c)]
    if demoted:
        print("  treated as idiom (demoted): " + ", ".join(sorted(demoted)))
    for role, r in sorted(ranges.items()):
        print(f"  {role} range {r['observed'][0]}-{r['observed'][1]} "
              f"(usual {r['comfortable'][0]}-{r['comfortable'][1]})")
    if failed:
        print("  could not read: " + ", ".join(f for f, _ in failed))


if __name__ == "__main__":
    main()
