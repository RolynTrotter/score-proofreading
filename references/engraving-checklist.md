# Engraving, layout and the practical page

Everything here is checked by looking at the rendered images. Render them:

```
python3 scripts/pdf_extract.py SCORE.pdf --out work --render --systems --dpi 200
```

`--systems` gives one crop per system, which is what you want for detail work.

## Front matter and credits

- Title, exactly as it should be cited — and the same string in the title block,
  the running head, the filename and any credit line. (This composer's titles
  drift: "Abbots leigh" for ABBOT'S LEIGH, "as we Forgive" with a lower-case
  "we".)
- Composer, and *arranger* if it is an arrangement — the two are different
  claims.
- **Text author, poet or translator.** Missing more often than not on hymn and
  psalm settings. See `copyright.md`.
- Tune name in small capitals, with its source and date.
- Copyright and permission lines for anything borrowed.
- Scoring line: voicing, accompaniment, any instruments, and whether the organ
  part is playable on manuals alone.
- Duration, and the liturgical occasion if there is one.
- Performance notes: registration philosophy, divisi, optional parts, pronunciation
  for Latin.

## Page turns

The check that gets forgotten and then ruins a performance.

- For each turn, does the *player* have a rest, a long held note, or a repeat?
  An organist needs roughly a beat with a free hand.
- Singers can turn in less, but not mid-phrase and not while holding a high note.
- Where a turn is unavoidable, is there a `V.S.` at the foot of the page?
- Do the choir and the organ turn at the same time? They usually should not.
- In extracted parts, do the turns fall in different places from the score?
  They will, and each part needs checking separately.

`proofread.py` lists where the turns are; it cannot see whether anybody is free.

## Systems and spacing

- Consistent number of systems per page, without a last page holding two bars.
- Bars per system reasonably even — no system with two bars next to one with nine.
- Staff size consistent between movements.
- Nothing colliding: lyrics against ledger lines, hairpins against low stems,
  tempo marks against high notes, pedal markings against the bass staff.
- Multi-measure rests in parts, never in the full score.
- Rehearsal marks or bar numbers at intervals a conductor can call — every
  system, or every five bars.

## Notation to check by eye

- **Accidentals.** Correct is not the same as clear. A cautionary in parentheses
  after a bar line, or on a note in a different octave, saves a rehearsal. In
  chromatic writing this matters constantly.
- **Spelling.** Is the note spelled the way it functions? An A♭ that resolves
  upward wants to be G♯. This composer writes a lot of mixture, so spelling
  decisions are frequent and worth reviewing.
- **Ties against slurs.** A tie between different pitches is a slur that was
  entered wrong. `check_notes.py` catches ties that go nowhere; it cannot see a
  slur drawn as a tie between two different notes.
- **Beaming against the text.** Vocal music beams by syllable in older
  convention and by beat in modern practice. Pick one. Melismas beam together;
  separate syllables get separate flags — or don't, but consistently.
- **Stem and beam direction** in divisi passages, and whether a divisi is marked
  `div.` and resolved with `unis.`
- **Rests.** Every voice accounted for in every bar. A voice that stops singing
  needs rests, not empty space.
- **Dynamics on every staff that needs them**, positioned consistently (below
  vocal staves, between staves for keyboard).
- **Breath marks and phrase marks** where the text demands them.
- **Final barline**, and double barlines at section changes.

## Organ scores

- Three staves for anything with independent pedal; two only if the pedal
  doubles the left hand throughout.
- Registration at every manual change, or an explicit `sim.` See
  `style-profile.md` for this composer's shorthand and its inconsistencies.
- Manual indications (`Gt`, `Sw`, `Ch`, `Ped`) at every change of division.
- `ped.` markings where the pedal enters; check the pedal line is playable —
  no interval a foot cannot reach, no fast alternation without a way to do it.
- Manual parts playable by two hands: check span, and check for notes that need
  a third hand at the moment they appear.
- Prose registration directions should describe the *effect*, so a player on a
  different instrument can substitute.

## Choral scores

- Voicing named exactly: SATB, SATB div., SSAATTBB, SAB.
- A cappella or accompanied stated on the first page.
- Reduction: if the accompaniment is a reduction of instruments, say so and mark
  it *for rehearsal only*.
- Cue notes where a voice re-enters after a long rest.
- Pitch reference at any a cappella entry after an instrumental passage in a
  different key.
- Divisi marked and resolved.
- Language: pronunciation guidance for Latin (Roman or Germanic), and a
  translation printed for any non-English text.

## Parts

If parts have been extracted, each one needs its own pass:

- Correct transposition, and the key signature that goes with it.
- Multi-measure rests consolidated, with cues before entries.
- Page turns re-checked — they will not be where the score's are.
- Rehearsal marks matching the score exactly.
- Part name, piece title and composer on every page.
- Instrument-specific: brass mutes and breathing, string bowings and divisi,
  percussion setup list, handbell range and count.
