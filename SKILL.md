---
name: score-proofreading
description: Proofread a music score before it goes to singers, players or a publisher. Checks lyrics for spelling, consistency and faithfulness to the source text; checks harmony, counterpoint and part-writing against the composer's own idiom; catches notation errors (bad bar lengths, dangling ties, out-of-range notes); audits copyright on borrowed tunes, texts and translations; and reviews engraving, page turns and organ registration. Use when asked to proofread, check, review, edit or clear a score, anthem, hymn arrangement, choral piece or organ work, or when handed a .musicxml, .mxl, .mscz, or a PDF of engraved music.
version: 1.1.0
---

# Score proofreading

A proofreading pass on a score is five different jobs wearing one coat. Do them
in this order, because each one changes what the next one is looking at. If the
score was copied or arranged from a printed source, **compare the bars with the
source before any of them** (step 0 below):

1. **Get the notes out** — decide what you can actually read, and say so.
2. **Words** — spelling, consistency, faithfulness to the poem you set.
3. **Notes** — harmony, counterpoint, part-writing, notation errors.
4. **Rights** — the tune, the text, the translation, the arrangement.
5. **The page** — engraving, page turns, registration, what a singer sees.

Then write one report. `references/report-shape.md` has the format.

## Before anything else: what do you have?

Ask, or check, which of these is on the table. It decides everything downstream.

| Input | What you can check | What you cannot |
|---|---|---|
| MusicXML / `.mxl` / `.mscz` | everything about the notes: pitch, rhythm, ties, underlay, ranges, parallels | how it looks on the page |
| PDF, **Tier A** (Dorico, MuseScore, most Finale) | words, layout, page turns, plus rough pitches read from notehead positions | anything you would stake an edit on — the pitches are approximate |
| PDF, **Tier B** (many Sibelius exports, LilyPond) | words, layout, page turns | notes. Do not guess. Ask for MusicXML |
| `.sib`, `.dorico`, `.musx` | nothing directly | everything — ask for a MusicXML export |

`scripts/pdf_extract.py` prints the tier. If it says Tier B and the request is
about harmony or wrong notes, **say so early and ask for a MusicXML export**
(Dorico: File ▸ Export ▸ MusicXML; Sibelius: File ▸ Export ▸ MusicXML; Finale:
File ▸ Export ▸ MusicXML). Half a proofread delivered honestly beats a whole one
invented. `references/note-parsing.md` covers the details and the failure modes.

Whatever the tier, **render the pages and look at them.** Most of what a
proofreader catches — a collision, a missing slur, an accidental that is correct
but unreadable, a page turn with no rest — is visible and not computable.

```
python3 scripts/pdf_extract.py SCORE.pdf --out work --render --systems --dpi 200
```

That writes one PNG per page and one per system in `work/images/`. Read them.
The per-system crops are far easier to read than whole pages.

Everything else in this skill is stdlib-only, but the PDF side needs
`pdfplumber` (`pip install pdfplumber`). Without it the note, lyric and rights
checks still run on a MusicXML or MuseScore file; only the PDF reading and
rendering are unavailable. `python3 scripts/selftest.py` says which you have.

## The one-command version

```
python3 scripts/proofread.py --score SCORE.musicxml --pdf SCORE.pdf \
        --profile references/style-profile.json \
        --source-text the_poem.txt \
        --out proofreading-report.md
```

Give it whatever exists; `--score` alone and `--pdf` alone both work. It runs
the note checks, the lyric checks, the layout scan and the rights lookup, and
writes the report. **Then read the rendered images and add what the scripts
cannot see** — that part is yours, and it is the part that matters most.

## Running the checks one at a time

```
python3 scripts/check_structure.py SCORE.mxl --source counts.txt   # first, if there is a source
python3 scripts/scorelib.py       SCORE.mxl out.json       # parse only
python3 scripts/check_notes.py    SCORE.mxl --profile references/style-profile.json
python3 scripts/check_lyrics.py   SCORE.mxl --source-text poem.txt
python3 scripts/check_copyright.py --lookup "Abbot's Leigh"
python3 scripts/check_copyright.py --status --published 1969
python3 scripts/learn_style.py    references/style-profile.json --dir ~/Scores/MusicXML
```

## Severity, and why it matters more than the checks

Four levels, and the discipline is in keeping them apart:

- **ERROR** — wrong on the page. A bar that does not add up, a tie to nowhere,
  a note no one in that section can sing. Not a matter of taste.
- **SUSPECT** — a departure from what this composer normally does. Might be
  deliberate. The report's job is to make sure it was a decision.
- **STYLE** — a textbook rule broken in a way this composer breaks routinely.
  Listed for completeness, not as a complaint.
- **INFO** — context. Chord spelling, motion statistics, melisma lengths.

A proofreading report that flags forty parallel fifths in a piece whose composer
writes parallel fifths on purpose is worse than no report. That is what
`learn_style.py` and `references/style-profile.json` are for: the profile
records what this composer actually does, and habits get demoted out of the
error list. `references/style-profile.md` is the human-readable version — read
it before judging anything as a mistake.

## Order of work

**0. Structure, when there is a source.** If the score or part was copied,
arranged or transcribed from a printed edition, count the bars of every section
of the source by hand from the pages, write them in a small text file, and run
`check_structure.py --source` (its `--help` has the format), or pass the file to
`proofread.py` as `--source-structure`. Count the whole piece even if the totals
agree: an extra bar in one place hides a missing one in another.

**A mismatch is a finding, not a question.** Tell the person at once, at the top,
with both bar numbers and who comes in wrong. Do not save it for the end of the
report or file it under "worth checking". They may have meant it, but players
reading from those parts need to know either way.

**1. Words.** Run `check_lyrics.py`. Then read the extracted text yourself, as
text — the script finds inconsistency, you find nonsense. If the piece sets a
known poem or hymn, get the authoritative text, save it as `.txt`, and pass
`--source-text`; a diff against the real Donne or the real Herklots catches more
than any rule. `references/lyrics-and-underlay.md`.

**2. Notes.** Run `check_notes.py` with the profile. Read every ERROR. Read the
SUSPECT list and sort it into "meant it" and "didn't". Do not paste the STYLE
list into the report body — summarise it.
`references/harmony-and-counterpoint.md` covers what the script cannot compute:
harmonic rhythm, cadence spelling, whether the counterpoint is actually doing
anything, and the specific traps in modal and chromatic writing.

**3. Rights.** This is the check most likely to save real money, and the one
easiest to skip. Four separate rights, four separate clearances: tune, text,
translation, arrangement. A public-domain tune with a 1969 translation is not a
public-domain piece. `references/copyright.md` and
`scripts/check_copyright.py`; `references/sources.json` already holds the
sources in this composer's catalogue, including three that are still owned.

**4. The page.** `references/engraving-checklist.md`. Page turns, registration,
cues, collisions, rehearsal marks, part extraction, title-page credits.

**5. Write the report.** `references/report-shape.md`.

## Things to get right

- **Never state a pitch from a PDF as fact.** Tier A extraction is
  position-arithmetic on glyph boxes; it gets ledger lines, octave clefs and
  chords wrong often enough to matter. Say "reads as", cite the measure, and
  ask the composer to look.
- **Report a bar-count mismatch at once, first.** It is the one finding that
  derails a rehearsal, and every bar on either side of it can look perfect.
- **Say what you did not check.** Every report ends with that list. It is not an
  apology, it is the most useful section for the person deciding what to do next.
- **Quote the bar.** "Parallel fifths, A and B, m. 14 beat 2, G4/C3 to A4/D3" is
  actionable. "Some parallel fifths" is not.
- **Repair the ligatures before reading the words.** Engraving fonts steal the
  `fl`/`fi`/`ff` slots, so `flower` extracts as `6ow'r` and `flute` as `6ute`.
  `pdf_extract.py` works the mapping out per document and reports it. Text that
  looks misspelled in a PDF extraction is usually the font, not the composer —
  check before reporting it.
- **Distinguish an error from a taste.** Say which one you think it is, and be
  willing to be wrong about the second kind.

## References

| File | What is in it |
|---|---|
| `references/style-profile.md` | this composer's idiom and recurring slips, drawn from fifteen scores |
| `references/style-profile.json` | the machine profile `check_notes.py` reads |
| `references/note-parsing.md` | getting notes out of MusicXML, MuseScore and PDFs; tiers; glyph tables |
| `references/harmony-and-counterpoint.md` | what to check by ear and eye, beyond the rule engine |
| `references/lyrics-and-underlay.md` | text, underlay, syllabification, source fidelity |
| `references/copyright.md` | the four rights, US term arithmetic, how to clear, credit lines |
| `references/sources.json` | rights status of the tunes and texts in this catalogue |
| `references/engraving-checklist.md` | page turns, registration, collisions, parts, front matter |
| `references/report-shape.md` | the report format, with an example |
