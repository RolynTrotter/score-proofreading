#!/usr/bin/env python3
"""Package this repository into a .skill archive.

A .skill file is a zip whose root holds one directory named after the skill:

    score-proofreading/SKILL.md
    score-proofreading/references/...
    score-proofreading/scripts/...
    score-proofreading/assets/...

Only the paths in INCLUDE go in, so repository furniture -- CI config, the
README, this script -- never leaks into the published skill.

    python3 tools/package_skill.py --out dist
    python3 tools/package_skill.py --print-version
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
INCLUDE = ["SKILL.md", "references", "scripts", "assets"]
EXCLUDE_SUFFIX = {".pyc"}
EXCLUDE_DIRS = {"__pycache__"}


def frontmatter(skill_md: pathlib.Path) -> str:
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        sys.exit(f"{skill_md}: no YAML frontmatter")
    return m.group(1)


def field(fm: str, key: str) -> str:
    m = re.search(rf"^{key}:[ \t]*(\S+)[ \t]*$", fm, re.M)
    if not m:
        sys.exit(f"SKILL.md frontmatter has no '{key}' field")
    return m.group(1)


def collect(name: str) -> list[tuple[pathlib.Path, str]]:
    out = []
    for entry in INCLUDE:
        p = ROOT / entry
        if not p.exists():
            sys.exit(f"missing from the repository: {entry}")
        paths = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in paths:
            if f.suffix in EXCLUDE_SUFFIX:
                continue
            if EXCLUDE_DIRS & set(f.relative_to(ROOT).parts):
                continue
            out.append((f, f"{name}/{f.relative_to(ROOT).as_posix()}"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist", help="directory to write the .skill into")
    ap.add_argument("--print-version", action="store_true",
                    help="print the version from SKILL.md and exit")
    args = ap.parse_args()

    fm = frontmatter(ROOT / "SKILL.md")
    name, version = field(fm, "name"), field(fm, "version")

    if args.print_version:
        print(version)
        return

    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit(f"version {version!r} is not MAJOR.MINOR.PATCH")
    if name != ROOT.name:
        print(f"note: skill name {name!r} differs from the repo directory "
              f"{ROOT.name!r}; packaging as {name!r}", file=sys.stderr)

    members = collect(name)
    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"{name}-{version}.skill"

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in members:
            z.write(src, arc)

    size = target.stat().st_size
    print(f"{target}  ({len(members)} files, {size / 1024:.0f} KiB)")


if __name__ == "__main__":
    main()
