# Harmony and counterpoint: what the script checks, and what it can't

`check_notes.py` computes the mechanical part. This file is for the rest, which
is most of it.

## What the script computes

Run over every pair of adjacent slices and every voice pair:

| Category | Default severity | What it means |
|---|---|---|
| `parallel-octaves`, `parallel-fifths` | ERROR | both voices move, same perfect interval before and after |
| `parallel-unisons` | SUSPECT | as above at the unison — sometimes deliberate doubling |
| `contrary-fifths` | STYLE | consecutive fifths reached by contrary motion (C–G to G–D) |
| `direct-octave-outer`, `direct-fifth-outer` | SUSPECT / STYLE | similar motion into a perfect interval between soprano and bass, worse with a leap on top |
| `direct-inner` | INFO | the same between inner voices, where it rarely matters |
| `voice-crossing` | SUSPECT | a lower voice above a higher one |
| `voice-overlap` | STYLE | a voice moves past where its neighbour just was |
| `spacing` | SUSPECT | more than an octave between adjacent upper voices |
| `range-extreme` / `range-comfortable` | ERROR / STYLE | outside the singable / the easy range |
| `doubled-leading-tone` | SUSPECT | leading tone doubled in a dominant-function chord |
| `unresolved-leading-tone` | STYLE | leading tone in an outer voice not rising to the tonic |
| `unresolved-seventh` | SUSPECT | a seventh above the bass that does not fall by step |
| `augmented-second`, `melodic-seventh`, `leap-over-octave` | SUSPECT | hard melodic intervals |
| `unbalanced-leap` | INFO | a leap of a sixth or more not turned back |
| `cross-relation`, `simultaneous-cross-relation` | STYLE / SUSPECT | the same letter with two different alterations |
| `incomplete-triad`, `doubled-third` | INFO | chord spelling observations |
| `measure-length`, `dangling-tie` | ERROR | notation errors, not musical ones |
| `no-voices` | ERROR | no S/A/T/B lines were identified — name the parts or pass `--roles` |
| `static-voice`, `similar-motion-density` | INFO | whole-piece texture statistics |

Two things about that table are more important than the table:

**Severity comes from the profile, not from the rule.** Load
`references/style-profile.json` (or one built by `learn_style.py`) and habits
this composer has get demoted. `--strict` pushes everything up if you want the
textbook read for comparison.

**`measure-length` and `dangling-tie` are the ones that always matter.** They
are not musical judgements — a bar that does not add up is wrong, and a tie with
no destination means a note was deleted or a slur was entered as a tie. These
survive every profile and should lead the report.

## What the script cannot see, and you must

### Harmonic rhythm and cadence

- Where are the cadences, and does each one arrive on a strong beat?
- Is the leading tone spelled correctly at each cadence — and in a modal piece,
  is it *meant* to be there? A Phrygian or Aeolian cadence with a raised seventh
  is a decision, not a default.
- Do the cadences vary, or does the piece land the same way six times?
- Is the harmonic rhythm doing something at the climax, or is it flat throughout?

### Whether the counterpoint is counterpoint

Similar-motion percentage is a blunt instrument. Look at the actual voices:

- Do the inner voices have shape, or are they filling chords?
- In imitative passages: is the answer real or tonal, and is that consistent?
  Does the interval of imitation stay put or drift?
- Do voices enter and leave for a reason, or because the texture ran out?
- Is there a passage where every voice moves in the same rhythm for a long
  stretch that is not a deliberate homophonic block?

### Modal and chromatic writing

This composer writes both, which breaks a lot of common-practice defaults:

- **Cross-relations** are colour here. Do not report them as errors. Report one
  only when it lands on a cadence or when the two spellings sound in the same
  chord and the effect is muddy rather than pungent.
- **Modal degrees** — flat sevenths, raised fourths, Phrygian seconds — will
  trigger `unresolved-leading-tone` and cross-relation checks constantly. Read
  the key signature and the actual mode before believing any of it.
- **Mixture chords** confuse `identify_chord`, so `incomplete-triad` fires on
  legitimate sonorities. INFO only.
- **Augmented seconds** in a chant-derived or Eastern-flavoured piece
  (*Agni Parthene*) are idiomatic, not errors.

### Voicing and practicality

- Count the voices actually sounding before judging spacing. In this catalogue,
  passages marked `S/A` or `T/B` are duets: a four-voice spacing rule is
  meaningless there.
- Is a low bass note doubled or supported? An exposed low E is different from
  the same note under an organ pedal.
- Is a high soprano note approached by step and prepared, or leapt into cold?
- Is any voice sitting at the top of its range for more than a few bars?
  `range-comfortable` counts notes; it does not measure *tessitura*, which is
  what actually tires a choir. Check sustained high writing by eye.
- Can the organ part be played by two hands and two feet? Check every chord in
  a manual staff for span and for notes that need a third hand.

### Instrumental parts

- Transposing instruments: is the written range right for the *written* part?
  B♭ trumpet written range roughly F♯3–C6; trombone in bass clef E2–B♭4;
  horn in F written F3–C6. `check_notes.py` reads roles S/A/T/B only, so
  brass and handbells are not range-checked at all.
- Handbells: is the set required actually a set somebody owns? Note the range
  and count the accidentals.
- Breathing: a wind or brass line with no rest for sixteen bars is a mistake
  even if it is a beautiful one.

## Working through a SUSPECT list

Most of the effort in a real proofread is triage. A workable order:

1. Filter to the ones in exposed textures — few voices, slow harmonic rhythm,
   soft dynamic. A parallel fifth inside a `Full Organ` tutti is invisible; the
   same fifth in a two-voice passage at `dolce` is not.
2. Group by cause. Six spacing complaints in one passage usually means one
   decision about where the alto sits, not six problems.
3. For each survivor, decide: error, or choice? Say which, and say why. "m. 41,
   S/B parallel octaves in a two-voice texture at *dolce* — this one is audible"
   is a proofreader's note. "Parallel octaves, m. 41" is a linter's.
4. Anything you cannot decide from the score, ask about. That list belongs in
   the report.
