# Note parsing: getting music out of a file

Everything downstream depends on how much of the music you can actually read.
Be exact about that, in the report and in your own head.

## The normalised model

`scripts/scorelib.py` turns any readable source into one shape:

```
score = {source, work, lines[], measures[]}
line  = {id, part_id, part_name, staff, voice, role, clef, events[]}
event = {onset, dur, measure, beat, rest, grace, notes[], lyrics{verse: {...}}}
note  = {step, alter, octave, midi, dpitch, tie_start, tie_stop}
```

Durations are quarter-notes throughout. `dpitch` is a diatonic pitch number
(`octave*7 + step`) — the thing you need to tell a diminished fifth from an
augmented fourth, which MIDI numbers cannot do.

`role` is `S`/`A`/`T`/`B`/`acc`/`unknown`. It comes from the part name when
there is one; otherwise a two-staff closed score is assumed and the voices are
ranked by mean pitch. **Check the roles line in the report.** If a piece is
SSAATTBB, or the tenor is on its own staff in an octave-treble clef, or the
organ is being read as a voice, the roles will be wrong and every vertical
finding will be nonsense.

Two functions do the analytical work:

- `build_timeline(score)` cuts the piece into vertical slices at every attack in
  any voice, so consecutive slices can be compared for parallels and spacing.
- `melodic_lines(score)` flattens each voice into a note sequence with ties
  merged, for the melodic checks.

## What each format gives you

### MusicXML (`.xml`, `.musicxml`, `.mxl`) — exact

The only source you should stake an edit on. Handles `backup`/`forward`,
multiple voices per staff, chords, ties, dots, tuplets, multiple lyric verses,
mid-measure clef and division changes.

Known gaps: `score-timewise` is refused (re-export as partwise); figured bass,
harmony symbols and percussion mapping are ignored; `<time-modification>` is
applied but nested tuplets can drift by a rounding error.

Getting one out of the usual programs:

| Program | Route |
|---|---|
| Dorico | File ▸ Export ▸ MusicXML |
| Sibelius | File ▸ Export ▸ MusicXML, **uncompressed** |
| Finale | File ▸ Export ▸ MusicXML |
| MuseScore | File ▸ Export ▸ MusicXML, or hand over the `.mscz` directly |

### MuseScore (`.mscz`, `.mscx`) — exact, best effort

Read directly, no MuseScore install needed: `.mscz` is a zip holding a `.mscx`,
which is MuseScore's own XML. Pitch comes from `<pitch>` plus `<tpc>` (tonal
pitch class), which preserves spelling. Ties are approximated from `<Spanner>`
elements and are less reliable than MusicXML's; if tie findings look odd,
export MusicXML instead.

### PDF — depends on the tier

`pdf_extract.py` classifies every PDF and prints the tier.

**Tier A.** The music font's ToUnicode map is usable. Dorico, MuseScore and most
Finale exports land here: their noteheads come out as recognisable characters.
You get staff geometry, glyph identity, and therefore an approximate pitch by
arithmetic on where the notehead sits relative to the staff lines.

**Tier B.** Noteheads extract as `(cid:N)` or as blank boxes — Sibelius's Opus
font and LilyPond's Emmentaler do this. Positions are available, identity is
not. **Do not guess pitches.** Ask for MusicXML.

**Tier C.** No music font at all: a scan, or a raster image wrapped in a PDF.
Nothing but layout. If proofreading a scan is genuinely the job, render the
pages and read them yourself — that is optical music recognition done by eye,
and it is slow but honest.

### The character tables

Legacy music-text mapping, shared by Finale Maestro, Sibelius Opus and the
ToUnicode tables Dorico writes for Bravura:

| Char | Means | Char | Means |
|---|---|---|---|
| `œ` | black notehead with stem (quarter and shorter) | `&` | treble clef |
| `˙` | half note | `?` | bass clef |
| `w` | whole note | `B` | alto/tenor clef |
| `W` | breve | `∑` | whole-bar rest |
| `™` | augmentation dot | `Ó` | half rest |
| `#` `b` `n` | sharp, flat, natural | `Œ` | quarter rest |
| `‹` | double sharp | `‰` | eighth rest |
| `J` `K` | flags | `Ù` `∏` | whole rest |

SMuFL codepoints are handled directly where present: `U+E0A2` notehead black,
`U+E0A3` half, `U+E0A4` whole, `U+E260`–`U+E264` accidentals, `U+E050` G clef,
`U+E062` F clef, `U+E4E3`–`U+E4E7` rests, `U+E1E7` augmentation dot.

**But engravers do not stay in the standard slots.** Recent Dorico writes its
noteheads from Bravura's private optional range — `U+F4BE` black, `U+F4BD` half,
`U+F4BC` whole — which no lookup table will have. So there is a shape fallback:
in the private range above `U+F000`, a glyph 1.10–1.50 staff spaces wide is a
notehead and one 1.55–2.05 wide is a whole note. The fallback is deliberately
*not* applied below `U+F000`, because the standard assignments hold there and
guessing by width would turn a time-signature digit (`U+E084`, 1.9 spaces wide)
into a whole note.

**Read the pitch off the text baseline, not the glyph box.** SMuFL puts a
notehead's origin at its vertical centre, so `matrix[5]` is the pitch exactly.
The glyph box is the *font's* bounding box — identical for every character in
the font — and using its centre puts every note a constant fraction of a step
out.

**Give every glyph to its nearest staff.** Overlapping vertical windows are how
an empty pedal staff comes back full of impossible ledger-line notes borrowed
from the manual above it.

### How Tier A pitch reading actually works, and where it breaks

1. Horizontal rules are grouped into sets of five evenly spaced lines: a staff.
2. Staves that share an x-span and sit close together become a system.
3. Music-font glyphs inside a staff's vertical window are collected and sorted
   by x.
4. A notehead's vertical position is converted to steps above the bottom staff
   line; the clef gives the pitch of that line; the key signature and any
   preceding accidental glyph give the alteration.

### Counting bars, and checking the count

Barlines are counted from vertical rules, and a stem is easily as tall as a
staff, so "spans one staff" over-counts wildly — a four-page organ piece came
back with 202 bars instead of 59. Two rules fix it: prefer rules that span the
*whole system* (what organ and piano scores draw), and otherwise keep only the
x-positions that appear in **every** staff of the system, since a stem is never
echoed at the same x all the way down.

Systems themselves are found from the **left bracket**, not from spacing. On a
real organ score the gap between two systems can be smaller than the gap between
two staves inside one, so spacing alone splits in the wrong places.

The count is then cross-checked against the measure numbers the engraver printed
on the page. Two independent statements of the same fact: where they disagree,
either a barline is being miscounted or a bar number is wrong on the page, and
the report says which system to look at.

### Where Tier A pitch reading breaks

It breaks on: **ledger lines** (a note far above or below the staff can be
attributed to the neighbouring staff), **octave-transposing clefs** (a tenor's
treble-with-8 clef reads an octave high unless told), **chords** (glyph boxes
overlap and the stem heuristic picks the wrong end), **grace notes and cue
notes** (read as full notes), **cross-staff beaming**, and **anything after a
mid-system clef change**. It has no idea about rhythm beyond the notehead type,
and cannot see beams, so it cannot tell an eighth from a sixteenth.

Which is why: **Tier A pitches are for spotting gross problems, never for
making an edit.** Phrase them as "reads as", give the bar, and ask.

## Words out of a PDF

This part is reliable, and it is where most of the value is.

Text characters are clustered into baseline rows, then split into words at a gap
wider than kerning. Rows that sit under a staff and are mostly short tokens are
treated as lyrics; syllables are rejoined into words, using both hyphen
characters and hyphens *drawn as strokes* — Dorico and Finale write them as
text, LilyPond and Sibelius draw them as paths, and a text-only reader silently
loses every syllable join in the second case. Verse numbers are stripped. Each
lyric row is attached to the nearest staff above it, so voices come out separate.

### Ligatures

Engraving fonts steal the `fl`/`fi`/`ff` slots for music glyphs, so extraction
turns `flower` into `6ow'r` or `/ow'r` and `flute` into `6ute`. The mapping
differs per file, sometimes per font subset within a file.

`find_ligature_map()` works it out per document: it finds stray non-letter
characters sitting where a letter must be, tries each ligature, and keeps the
substitution that turns the most tokens into dictionary words. The report says
which repairs were applied.

**Consequence for proofreading: a word that looks misspelled in a PDF extraction
is usually the font.** Check against the rendered image before reporting it.

## Rendering, and why it is not optional

```
python3 scripts/pdf_extract.py SCORE.pdf --out work --render --systems --dpi 200
```

`--systems` crops one image per system, which is much more legible than a whole
page and lets you check bar by bar. 200 dpi is enough to read accidentals and
lyrics; go to 300 for dense full scores.

Slurs, hairpins, collisions, beaming against the text, stem directions in
divisi, cue notes, whether a page turn has a rest behind it — none of these are
in the extraction, all of them are in the image. Look.
