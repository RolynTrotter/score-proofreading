# Lyrics, text and underlay

Singers find text errors before they find wrong notes, and a text error in a
printed anthem is embarrassing in a way a hidden fifth is not. This is the
check that earns its keep.

## First, repair the extraction

If the text came from a PDF, it has been through a music font, and music fonts
steal the ligature slots. `flower` comes out `6ow'r` or `/ow'r`; `flute` comes
out `6ute`. `pdf_extract.py` works the mapping out per document and prints it.

**Before reporting any spelling problem from a PDF, check it against the
rendered image.** Most of them are the font.

Also normalised on the way in: curly quotes to straight, en-dashes, `ﬁ`/`ﬂ`
presentation forms, verse numbers stripped from the head of each lyric line.

## What `check_lyrics.py` finds

**Words that are not words.** Checked against a 76,000-word dictionary plus a
hymn-and-liturgy lexicon covering *alleluia*, *hosanna*, *Magnificat*, the
archaic verb forms (*hast, doth, wilt, shalt, canst, didst*), the elided forms
(*heav'n, ev'ry, pow'r, o'er, lov'd, bless'd*), and organ-stop vocabulary. Real
misspellings survive; so do proper nouns you will need to eyeball.

**The same word spelled two ways.** *Savior*/*Saviour*, *forever*/*for ever*,
*lov'd*/*loved*, *heav'n*/*heaven*, *marvelous*/*marvellous*. In one score, sung
by different voices at the same moment, this is a typo every time.

**American and British spelling mixed.** Reported only when the word actually
has a counterpart in the other dialect — the raw dictionary difference is noise.

**Archaic and modern address mixed.** *thou/thee/thy* against *you/your*. Hymn
texts are constantly modernised, often stanza by stanza; deciding which edition
you are setting and holding to it is a real editorial act.

**Divine pronouns capitalised inconsistently.** *Your* in one line and *your*
three bars later. This composer has done it — see `style-profile.md`.

**Voices singing different words at the same place.** The extracted text of each
voice is aligned and the differences reported. Genuinely different material is
ignored; a one-word divergence inside otherwise identical text is flagged.

**Underlay problems** (needs a score file, not a PDF):

- a word divided into a syllable count that does not match how the word divides
- a run of four or more notes with no syllable and no tie — either a melisma
  missing its extender line, or text that never got entered
- syllables held over very long values

**A diff against the source.** Pass `--source-text poem.txt` and the score's
text is aligned word by word against the poem you actually set. This catches
more than every rule above put together.

## Getting the source text right

For a public-domain poem, find a real edition — not a lyrics site.

- **Donne.** Editions differ, and the differences land in the underlay:
  *three person'd* / *three-person'd*, *usurp'd* / *usurped*, *betroth'd* /
  *betrothed*, *Labour* / *Labor*, and whether divine pronouns are capitalised.
  Grierson (1912) and Gardner (1952) are the standard choices. Name the edition
  in the front matter and follow it exactly.
- **Hymn texts.** hymnary.org gives authorship, date, and — usefully — a
  diagnostic: if the page says *"Representative text cannot be shown for this
  hymn due to copyright"*, the text is still owned. That is a fast rights check
  as well as a text check.
- **Latin liturgical texts.** Use the Liber Usualis or the Graduale for the
  received form. Watch *ejus*/*eius* and *jubilate*/*iubilate* — pick one
  orthography for the whole score, including the title.
- **Psalms.** Which translation is a rights question as much as a text question.
  See `copyright.md`.

## Underlay conventions to check by eye

The script cannot see any of this. The rendered images can.

- **Hyphens between syllables of a word, extender lines after a melisma.** Every
  syllable that is not the last in its word needs a hyphen; every syllable held
  over more than one note needs a line. Missing extenders are the single most
  common engraving fault in choral music.
- **Elisions.** Two syllables under one note need a slur or an elision mark, and
  the convention has to be the same throughout.
- **Repeated text.** When a voice repeats a phrase, is the repeat punctuated the
  same way? Commas inside repeated fragments drift.
- **Capitalisation at phrase starts.** Poetry set line by line: are line-initial
  capitals kept from the source, or normalised to sentence case? Either is
  defensible; mixing them is not.
- **Punctuation carried into the underlay.** Commas and question marks tell a
  singer where the phrase ends. They are frequently dropped in entry — check the
  last syllable of every phrase against the source.
- **Verse numbers** on multi-stanza settings, and whether stanza 2 lines up
  syllable-for-syllable with stanza 1.
- **Which voice carries the text** when the choir splits. In a passage marked
  `S/A`, does the lower voice have its own underlay or is it reading the
  soprano's?
- **Collisions.** Lyrics against ledger lines, hairpins and low stems.
- **Font and size consistency** between verses, and between the choir staves and
  any accompaniment cue text.

## Reporting text findings

Quote the word, name the voice and the bar, and give the source reading:

> m. 34, Tenor — "Labor to admit you". Donne (Grierson) has "Labour". The
> soprano at m. 31 has "Labour". One of the two is wrong; probably this one.

Never report a bare word list. A singer needs to know where to look.
