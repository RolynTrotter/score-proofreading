# The report

One Markdown file, saved next to the score. `proofread.py` writes a draft with
the mechanical findings already in it; your job is to cut it down, sort the
suspects into decisions, and add everything the scripts could not see.

## Shape

```
# Proofreading report — <title>
<date> · checked from <files>, parts read as S=…, A=…, T=…, B=…
<caveat about what was readable>

## Structure             only if the bars do not match the source; always first
## Summary               severity counts, then "fix these first" (max 5)
## Errors                wrong on the page
## Worth a second look   departures from the composer's practice
## Style notes           summarised, not listed exhaustively
## Observations          INFO-level context, kept short
## Lyrics and text
## Layout and engraving
## Copyright and credits
## Questions for the composer
## What was and was not checked
```

## Rules for writing it

**A bar that is not in the source, or is missing, goes first.** Above the summary,
and in your message to the person as soon as you find it: both bar numbers, and
who comes in early or late.

**Then lead with the count, then the five things to fix first.** Someone opening this
before a rehearsal should get what they need in fifteen seconds.

**Every finding names a bar.** "m. 41, beat 2, S/B" — not "several places".

**Say error or choice.** For anything below ERROR, say which you think it is:

> m. 41, S/B, parallel octaves — a two-voice texture at *dolce*, so this one is
> audible. m. 63 has the same figure inside the tutti, where it is not.

**Do not paste the STYLE list.** Summarise: "Fourteen direct fifths between
inner voices, all in the chordal passages from m. 55 — consistent with the rest
of your writing, listed in the appendix." Then put the table in a `<details>`
block or leave it in `findings.json`.

**Separate what the machine saw from what you saw.** Findings read off a PDF's
glyph positions are approximations — say "reads as" and ask.

**Have a Questions section.** Things you could not settle from the score: which
edition of the text, whether a crossing is deliberate, which psalter the
translation came from. This is usually the most useful part of the report.

**End with what you did not check.** Not an apology — the reader needs to know
what is still open. Always include: whether the music is any good, cautionary
accidentals, slurs and articulation, collisions, page turns you could not verify,
registration playability, and any parts not exported.

## Tone

Write it as a colleague who has read the piece, not as a linter. The composer
knows more about the piece than you do; you have looked at it more carefully
than they can right now. Say what you found, say what you think, be specific
enough to be argued with.

## Worked fragment

> ## Errors
>
> | Where | Voices | Kind | What |
> |---|---|---|---|
> | m. 23 | — | measure-length | bar holds 3 quarter-notes, 4/4 wants 4 |
> | m. 41, beat 2 | S/B | parallel-octaves | D5/D3 to E5/E3 |
> | m. 58, beat 1 | T | dangling-tie | tie on F4 has no matching note |
>
> m. 23 is the one to look at first — a voice is short a beat, which usually
> means a rest was deleted. The tie at m. 58 is probably a slur entered as a tie;
> it will play back wrong and print wrong.
>
> ## Worth a second look
>
> **m. 41, S/B parallel octaves.** Two voices, *dolce*, slow harmonic rhythm —
> audible. The same figure at m. 63 sits inside the tutti and I would leave it.
>
> **Tenor tessitura, mm. 44–52.** Nine bars sitting on F4–A4 at *forte*. Within
> range, but that is a long time up there for a parish choir; a lower alternative
> for the second half would help.
>
> ## Lyrics and text
>
> **m. 34, Tenor — "Labor to admit you".** Donne (Grierson 1912) has "Labour",
> and the soprano at m. 31 has "Labour". One of these is wrong; probably this one.
>
> **Divine pronouns.** "bend **Y**our force" at m. 18 against "**y**our viceroy"
> at m. 36. Donne capitalises neither. Pick a house style.
>
> ## Copyright and credits
>
> **The text is in copyright and is not credited.** Rosamond Herklots, © 1969
> Oxford University Press, protected in the US until 2064. The title block names
> only you. Before this is printed, recorded or streamed you need permission from
> OUP (or via OneLicense) and this line on the first page:
>
> > Text: Rosamond E. Herklots (1905–1987), © 1969 Oxford University Press.
> > Used by permission.
>
> ## Questions for the composer
>
> 1. Which edition of Donne are you following?
> 2. m. 47, tenor above alto for three bars — deliberate, or should the alto go up?
> 3. *Give Thanks to the Lord*: which psalter is the text from? It is not KJV,
>    NRSV, NIV or the 1963 Grail, and the answer decides whether it needs clearing.
```
