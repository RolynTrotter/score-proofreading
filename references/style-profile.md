# The composer's idiom, and where it slips

Drawn from fifteen scores by Alexander Bean: *Adoro Te Devote*, *All My Heart
This Night Rejoices*, *An Easter Hymn*, *Aria*, *Aurelia*, *Batter my Heart
Three-Person'd God*, *Beach Spring*, *Forgive Our Sins as We Forgive*, *Give
Thanks to the Lord*, *Hymn to God the Father*, *Meditation*, *O Savior Rend the
Heavens Wide*, *Verbum Caro Factum Est*, *Abbot's Leigh*, *Fantasy on Agni
Parthene*.

Read this before calling anything a mistake. Most of what a general-purpose
part-writing checker complains about in this music is deliberate.

## What the catalogue is

Five kinds of piece, and they want different proofreading:

**Choral anthems with organ.** *Batter my Heart* (87 bars), *O Savior Rend the
Heavens Wide* (62 bars), *Give Thanks to the Lord* (97 bars), *An Easter Hymn*
(69 bars), *Forgive Our Sins* (35 bars). Choir on two staves, organ on two or
three below, with `ped.` markings. Long-breathed, sectional, driven by the text.

**A cappella or lightly accompanied choral.** *Verbum Caro Factum Est* (SATB
with piano), *Hymn to God the Father*. Denser imitation, more independence.

**Organ hymn-tune preludes and fantasias.** *Adoro Te Devote*, *Aurelia*, *Beach
Spring*, *Abbot's Leigh*, *Aria*, *Fantasy on Agni Parthene* (250+ bars). Three
staves, worked-out registration, long note values in the chant-derived ones.

**Original organ solos.** *Meditation* (59 bars, three staves, 4/4 throughout,
no key signature, ♩=66 *cantabile ma non legato*). No borrowed tune at all —
freely chromatic, sectional, built from a long-breathed melodic line over
chromatic chord planing, with the melody moving between Swell and Great. These
want a different proofread from the preludes: nothing to clear, and the whole
weight falls on registration, page turns and readability.

**Brass and mixed ensemble.** *All My Heart This Night Rejoices* (two trumpets
in B♭, two trombones). *Give Thanks to the Lord* adds horn, trumpet and
handbells to choir and organ.

## Harmonic and contrapuntal habits

- **Chromatic and modal by turns.** *Fantasy on Agni Parthene* moves through
  ♯/♮/♭ inflections of the same degree within a phrase; *Abbot's Leigh* sits in
  one flat and colours nearly every bar. Expect cross-relations and mixture
  chords. A false relation between voices is a colour here, not an accident —
  report it as INFO unless it lands on a cadence.
- **Text-driven texture, not four-part hymnody.** Voices enter separately,
  drop out, sing different words at once, and pair off as S/A against T/B. The
  scores are explicitly marked `S/A` and `T/B` where the choir splits into duets.
  Vertical checks on a four-voice grid will over-report during those passages —
  check how many voices are actually sounding before believing a spacing or
  doubling complaint.
- **Long note values in the chant-derived pieces.** *Agni Parthene* is notated in
  breves and dotted wholes with a half-note pulse. Duration-based melisma and
  static-voice thresholds need loosening there.
- **Homophonic declamation at the climaxes.** The big moments (`Full Organ`,
  `Maestoso`, `con forza`) are chordal and deliberately parallel-leaning. Direct
  octaves into a downbeat at a climax are a choice.

## Tempo and expression vocabulary

Italian and English mixed freely, always with a metronome mark:

> `moderato ♩=60` · `Andante con fuoco ♩=48` · `Allegro moderato ♩=92` ·
> `cantabile ma non legato ♩=66` ·
> `adagio ♩=72` · `Joyfully ♩=80` · `with motion, lyrically ♩=66` ·
> `Moderato ♩=88` · `Sempre non legato ma dolce ♩=60` · `lento e mesto ♩=27` ·
> `con forza ♩=36` · `Maestoso ♩=48` · `Grave` · `poco più mosso ♩=72` ·
> `Dialogue, with more motion 𝅗𝅥=92` · `Tempo I`

Inflections: `rit.` `rall.` `molto rall.` `poco rit.` `a tempo` `Tempo I` `lunga`
`sub.` `sim.` `cresc.` `accelerando poco a poco` `string. poco a poco` `e leggiero`.

Articulation on the manual staves: breath commas used as phrase lifts, and `>`
accents (which on an organ mean detachment and agogic weight, not attack).

**Recurring slip: capitalisation of tempo terms is not consistent.** `moderato`
and `adagio` are lower-case in some scores; `Moderato`, `Maestoso`, `Allegro
moderato` are capitalised in others — sometimes in the same piece. Pick one
(convention: capitalise the first word of a tempo indication, lower-case
subsequent Italian modifiers) and apply it across the catalogue.

## Organ registration

Registration is given in words above the staff, in the composer's own shorthand:

> `Pr 8, 4, 2` · `Pr 16, 8` · `Gt: Pr 8 4, Fl 8 4` · `Ped: Pr 16 8, Fl 16 8` ·
> `Sw: Fl 8 4` · `Gt + Pr 2` · `Gt + mixt` · `Ped + Pr 4 Fl` ·
> `soft flute 8 (4)` · `Full Organ` · `soft reed 8` · `soft string 8'` ·
> `Sw: Tpt 8 Cornet V mixt` · `Ped: 16 8 4 Tpt 16` · `GT- Pr 8, 4, Fl 8, 4, 2 2/3 Ch/Gt` ·
> `CH- Pr 8, Fl 8, 4, 1 1/3` · `SW - Fl 8, 2 2/3` · `PED - Fl 16, 8 Pr 8 (reed 8)`

Prose directions appear too, and are good practice: *"Use two contrasting gap
registrations on CH and SW"*, *"GT and SW should be two contrasting Fl, Gt, and
mutation sets, somewhat noisy"*.

**Recurring slip: the shorthand is not stable.** Across the catalogue you will
find `Gt:` and `GT-` and `GT ` for the same thing; `Sw` and `SW`; `Pr 8 4` and
`Pr 8, 4`; `Ped` and `PED`. It drifts *within* a piece too: *Meditation* has
`soft reed 8` and `soft string 8'` in the same system — foot mark on one, not
the other — and four different Pedal formats (`Ped: Fl 16 Pr 8`,
`Ped: Pr 16 8 4`, `Ped: Pr 16 8`, `Ped: 16 8 4 Tpt 16`, the last dropping the
stop family altogether). Recommend one form — division abbreviated
capitalised-initial (`Gt`, `Sw`, `Ch`, `Ped`), colon, stops comma-separated with
pitch in feet (`Gt: Pr 8, 4; Fl 8, 4`) — and normalise.

Also check, on every organ score:

- every manual change has a registration, or an explicit `sim.` — **this is the
  one that fails most often.** *Meditation* has six bare `Gt` / `Sw` marks with
  no registration, two of them across a page turn.
- **something reduces the organ before a quiet ending.** In *Meditation* the
  last registration is a full chorus with mixtures at bar 49 and nothing changes
  for the remaining eleven bars, which end with a diminuendo and a crescendo
  *to* `mf`. A closing dynamic that is quieter than the registration in force is
  the single most common organ-score fault in this catalogue — check the last
  registration against the last dynamic on every piece.
- the first bar of every movement or major section registers all three divisions
- pedal registration is given whenever the pedal enters after a rest
- **hairpins are attached to the division they govern.** Drawn between two manual
  staves they are ambiguous; only the enclosed division has a box.
- dynamics that differ between divisions (`ff` on the Swell against `f` on the
  Great) are really instructions about the box — say so
- prose registration directions say what the *effect* should be, so a player on a
  different instrument can substitute

## Recurring slips, in order of how often they bite

These are drawn from the actual scores, not from a textbook.

**1. Borrowed texts and tunes are set without a credit.** The title block of
*Forgive Our Sins as We Forgive* reads "Alexander Bean" and nothing else —
Rosamond Herklots, whose text it is and who is still in copyright, is not named.
*O Savior, Rend the Heavens Wide* credits "arr. Alexander Bean" and names
neither Friedrich Spee nor Martin Seltz, whose translation is owned by Concordia.
*Give Thanks to the Lord* and *Verbum Caro Factum Est* name no text source at
all. By contrast the poem settings do it right: *An Easter Hymn* credits Arthur
Shearly Cripps, and both Donne settings credit Donne. **Check the title block of
every piece with a borrowed text, every time.** See `copyright.md`.

**2. Divine pronouns capitalised in one line and not the next.** *Batter my
Heart* has "bend **Y**our force" and, twenty bars earlier, "Reason, **y**our
viceroy in me". Donne's text has neither capital. Reverential capitals are a
house style — have one, or don't, but not both in a piece.

**3. Source text quietly Americanised.** The same piece sets Donne's "Labour to
admit you" as "**Labor** to admit you". If the edition is British, keep it
British; if you are modernising deliberately, modernise consistently and say so
in the front matter.

**4. Punctuation dropped from the underlay.** *Batter my Heart* opens "Batter my
heart three person'd God" — Donne has a comma after "heart", and the comma is
doing rhetorical work. Commas and question marks in the underlay tell a singer
where the phrase ends. Restore them from the source.

**5. No copyright line of the composer's own.** Even the pieces with nothing
borrowed carry only a title and a name. A `© <year> Alexander Bean` at the foot
of the first page of music costs nothing and puts a date and an owner on a file
that will circulate as a PDF.

**6. Titles are not stable across files.** "Abbots leigh" for ABBOT'S LEIGH,
"Batter my Heart ThreePersond God" against the score's "Batter my Heart
Three-Person'd God", "Forgive Our Sins as **we** Forgive" with a lower-case
"we". Settle the canonical title, apply it to the title block, the running head,
the filename and the credit line.

**7. Melodic and text material differs between voices in imitative passages.**
Often deliberate (*O Savior* sets "flow'r" in one voice against "in bud" in
another). But the same passage sometimes differs by a single word or a spelling,
which is not deliberate. `check_lyrics.py` reports these as `voice-text-mismatch`
findings; each one needs a decision.

## Calibrating the machine profile

`style-profile.json` ships with textbook defaults and a note saying so, because
the corpus available to build it was PDFs, and PDFs do not carry reliable
pitch. **To make it real:**

```
python3 scripts/learn_style.py references/style-profile.json --dir ~/Scores/MusicXML
```

Export MusicXML from Dorico and Sibelius for as many finished pieces as you
have. It needs 150+ measures across 3+ files before it will demote anything;
below that it measures ranges and spacing but leaves severities alone. Re-run it
when the writing changes.

What it learns: actual vocal ranges (replacing the generic ones), actual spacing
between adjacent voices, the mix of contrary/similar/oblique motion, doubling
habits, and the rate per hundred bars of every flagged category — so that a
thing done routinely stops being reported as an error.

## Engraving software

Two families in the catalogue, and they behave differently under extraction:

- The files named "Full score" (*Abbot's Leigh*, *Agni Parthene*, *All My Heart*,
  *Aurelia*, *Beach Spring*, *Adoro Te Devote*, *Aria*, *Give Thanks*) extract as
  readable music characters — `œ ˙ w ™ # b n & ? ∑` — which is the signature of
  a **Dorico** export. These are Tier A: rough pitches can be read from the PDF.
  *Meditation* is Dorico too but newer, and writes real SMuFL codepoints from
  Bravura rather than the legacy character map. Pitch reading was verified
  against it note for note on the opening system — 23 of 23, accidentals
  included.
- The others (*Batter my Heart*, *Forgive Our Sins*, *O Savior*, *An Easter
  Hymn*, *Hymn to God the Father*, *Verbum Caro*) extract with blank glyph boxes
  where the noteheads are, which is what **Sibelius**'s Opus font does. Tier B:
  words and layout only.

`pdf_extract.py` prints the font names, which settles it for any given file.
