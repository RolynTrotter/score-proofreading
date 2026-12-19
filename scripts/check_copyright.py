"""check_copyright -- clearance triage for a score's borrowed material.

    python3 check_copyright.py --catalogue           # what is already known
    python3 check_copyright.py --lookup "Abbot's Leigh"
    python3 check_copyright.py --status --published 1969 --author-died 1987
    python3 check_copyright.py --audit extract.json  # read the credit block

This is triage, not legal advice. It answers "can I stop worrying, or do I
need to write to somebody", and it tells you which somebody.

Every borrowed score has up to FOUR separate rights to clear, and they expire
at different times:
  1. the tune               2. the original text
  3. the translation        4. the harmonisation or arrangement you are quoting
A public-domain tune with a 1969 translation is not a public-domain piece.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scorelib as S           # noqa: E402

THIS_YEAR = datetime.date.today().year


def load_catalogue():
    path = S.private_file("sources.json")
    if path is None:
        print("note: no sources.json on this machine, so no tune or text is already "
              "known. Work each one through with --status and "
              "references/copyright.md.", file=sys.stderr)
        return {"entries": []}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def us_status(published=None, author_died=None, created=None, registered_notice=True,
              renewed=None):
    """US public-domain triage. Returns (status, explanation)."""
    pd_cutoff = THIS_YEAR - 95
    if published:
        if published < pd_cutoff:
            return "PUBLIC DOMAIN", (
                f"published {published}: anything published before {pd_cutoff} is "
                "in the US public domain")
        if published < 1978:
            if not registered_notice:
                return "PUBLIC DOMAIN", (
                    f"published {published} without a copyright notice, which forfeited "
                    "US protection under the law then in force -- verify the notice really "
                    "was absent before relying on this")
            if published < 1964 and renewed is False:
                return "PUBLIC DOMAIN", (
                    f"published {published} and not renewed in its 28th year; the term "
                    "lapsed")
            if published < 1964 and renewed is None:
                return "CHECK RENEWAL", (
                    f"published {published}: protected only if renewed around "
                    f"{published + 28}. Search the Catalog of Copyright Entries or the "
                    "Stanford renewal database before assuming either way")
            return "IN COPYRIGHT", (
                f"published {published}: protected until {published + 95} "
                f"({published + 95 - THIS_YEAR} years from now)")
        if author_died:
            return ("IN COPYRIGHT" if author_died + 70 >= THIS_YEAR else "PUBLIC DOMAIN"), (
                f"published {published}, author died {author_died}: term runs to "
                f"{author_died + 70}")
        return "IN COPYRIGHT", (
            f"published {published}: modern term is life of the author plus 70 years; "
            "supply --author-died to date it")
    if author_died:
        term = author_died + 70
        return ("IN COPYRIGHT" if term >= THIS_YEAR else "PUBLIC DOMAIN"), (
            f"unpublished, author died {author_died}: term runs to {term}")
    if created and created < 1400:
        return "PUBLIC DOMAIN", f"created about {created}; far outside any term"
    return "UNKNOWN", "not enough dates -- supply --published or --author-died"


def lookup(cat, query):
    q = query.lower().strip()
    hits = []
    for e in cat["entries"]:
        hay = " ".join(str(v) for k, v in e.items()
                       if k in ("title", "tune", "text", "translation", "aka", "notes"))
        if q in hay.lower():
            hits.append(e)
    return hits


def fmt_entry(e):
    out = [f"  {e.get('title', '?')}"]
    for k in ("kind", "tune", "text", "translation", "arrangement"):
        if e.get(k):
            out.append(f"    {k:<12} {e[k]}")
    st = e.get("status", "UNKNOWN")
    out.append(f"    status       {st}")
    if e.get("holder"):
        out.append(f"    holder       {e['holder']}")
    if e.get("credit"):
        out.append(f"    credit line  {e['credit']}")
    if e.get("notes"):
        out.append(f"    notes        {e['notes']}")
    return "\n".join(out)


CREDIT_HINTS = [
    (r"©|\(c\)|copyright", "a copyright notice"),
    (r"all rights reserved|used by permission|reprinted (under|by)|licen[cs]e",
     "a permission or licence statement"),
    (r"\b(text|words|tr\.|translat)", "an attribution for the text"),
    (r"\b(tune|melody|harmoni[sz]|arr\.|arrangement)", "an attribution for the tune"),
]


def audit(extract_path):
    with open(extract_path, encoding="utf-8") as fh:
        doc = json.load(fh)
    rows = doc.get("text", []) if isinstance(doc, dict) else []
    if not rows and isinstance(doc, dict) and doc.get("work"):
        rows = [{"text": v} for v in
                [doc["work"].get("copyright")] + (doc["work"].get("credits") or []) if v]
    blob = "\n".join(r.get("text", "") for r in rows)
    print("credit / rights text found in the file:")
    seen = False
    for r in rows:
        t = r.get("text", "")
        if re.search(r"©|\(c\)|copyright|permission|licen[cs]e|arr\.|tr\.|words|text|tune|"
                     r"melody|harmoni[sz]", t, re.I):
            page = f"p{r['page']} " if r.get("page") else ""
            print(f"  {page}{t}")
            seen = True
    if not seen:
        print("  (nothing that looks like a credit line)")
    print("\nmissing from the credit block:")
    gaps = [what for pat, what in CREDIT_HINTS if not re.search(pat, blob, re.I)]
    for g in gaps or ["nothing obvious"]:
        print(f"  - {g}")
    return gaps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalogue", action="store_true")
    ap.add_argument("--lookup")
    ap.add_argument("--audit")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--published", type=int)
    ap.add_argument("--author-died", type=int)
    ap.add_argument("--created", type=int)
    ap.add_argument("--no-notice", action="store_true")
    ap.add_argument("--renewed", choices=["yes", "no", "unknown"], default="unknown")
    args = ap.parse_args()

    cat = load_catalogue()

    if args.catalogue:
        by_status = {}
        for e in cat["entries"]:
            by_status.setdefault(e.get("status", "UNKNOWN"), []).append(e)
        for st in ["IN COPYRIGHT", "CHECK RENEWAL", "UNCERTAIN", "PUBLIC DOMAIN"]:
            for e in by_status.get(st, []):
                print(fmt_entry(e))
                print()
        return

    if args.lookup:
        hits = lookup(cat, args.lookup)
        if not hits:
            print(f"nothing in the catalogue matches {args.lookup!r}.")
            print("Check hymnary.org: if it says \"Representative text cannot be shown "
                  "for this hymn due to copyright\", the text is still protected.")
            return
        for e in hits:
            print(fmt_entry(e))
            print()
        return

    if args.audit:
        audit(args.audit)
        return

    if args.status:
        renewed = {"yes": True, "no": False, "unknown": None}[args.renewed]
        st, why = us_status(args.published, args.author_died, args.created,
                            not args.no_notice, renewed)
        print(f"{st}\n  {why}")
        return

    ap.print_help()


if __name__ == "__main__":
    main()
