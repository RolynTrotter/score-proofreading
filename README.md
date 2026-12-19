# score-proofreading

A Claude skill that proofreads a music score before it goes to singers, players
or a publisher.

**Version 1.0.0**

It covers five jobs that a proofreading pass actually is, in the order they have
to happen:

1. **Get the notes out** — MusicXML, MuseScore or PDF, and an honest statement of
   how much of the music is really readable.
2. **Words** — spelling, consistency, and faithfulness to the poem that was set.
3. **Notes** — harmony, counterpoint, part-writing, and notation errors, judged
   against the composer's own idiom rather than a textbook.
4. **Rights** — the tune, the text, the translation and the arrangement, cleared
   separately.
5. **The page** — engraving, page turns, organ registration.

## Layout

| Path | What it is |
|---|---|
| `SKILL.md` | the skill itself — the entry point Claude reads |
| `references/` | the long-form guidance, loaded as needed |
| `scripts/` | the checkers, stdlib-only apart from the PDF reader |
| `assets/` | word lists for the lyric checks |
| `tools/` | packaging, not part of the skill itself |

Two files are private to the composer and deliberately not here:
`references/style-profile.md` and `references/sources.json`. The skill works
without them; `SKILL.md` says what to do. Keep your own copies in
`~/.config/score-proofreading/`, where a reinstall won't remove them. A `.skill`
built on a machine that has them in `references/` will contain them.

## Requirements

Python 3.9 or newer (CI covers 3.9, 3.11 and 3.13). Everything runs on the
standard library except the PDF side, which needs `pdfplumber`:

```
pip install pdfplumber
```

Without it the note, lyric and rights checks still run on a MusicXML or
MuseScore file; only PDF reading and page rendering are unavailable.

## Check it works

```
python3 scripts/selftest.py
```

It builds a fixture with known faults, runs the note and lyric checks over it,
and reports whether the PDF extras are available. It exits non-zero if a
planted fault goes unfound, so it is worth running after any change to the
checkers.

CI runs exactly that on every push and pull request, with and without
`pdfplumber`, across the supported Python versions.

## Usage

```
python3 scripts/proofread.py --score SCORE.musicxml --pdf SCORE.pdf \
        --profile references/style-profile.json \
        --source-text the_poem.txt \
        --out proofreading-report.md
```

`--score` alone and `--pdf` alone both work. The scripts write the mechanical
findings; the rendered pages still have to be read by eye, and that is where
most of the value is.

## Releases

Merging to `main` builds a `.skill` archive and publishes it as a GitHub
release, tagged from the `version:` field in the `SKILL.md` frontmatter. The
asset is the file to hand to Claude to install the skill.

To cut a release, bump `version:` in `SKILL.md` and merge. A merge that leaves
the version alone republishes nothing, so ordinary documentation changes do not
produce a release.

To build the archive locally:

```
python3 tools/package_skill.py --out dist
```

It packs `SKILL.md`, `references/`, `scripts/` and `assets/` under a single
`score-proofreading/` directory, which is the layout a `.skill` file needs.
Repository furniture — this README, the CI config, the packaging script — is
excluded by an allowlist, so it cannot leak into a published skill.
