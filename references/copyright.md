# Copyright: the four rights, and how to clear them

Not legal advice. This is triage: it tells you whether to stop worrying or to
write to somebody, and which somebody.

## The four rights

A hymn arrangement can borrow four separate things, each with its own owner and
its own expiry:

1. **The tune** — the melody, as composed.
2. **The original text** — the words in their original language.
3. **The translation** — a separate copyrightable work, usually much later than
   the original.
4. **The harmonisation or arrangement you are quoting** — if you took a
   published four-part setting rather than harmonising the tune yourself.

**A public-domain tune with a 1969 translation is not a public-domain piece.**
This is the single most common way a composer gets caught: the German is from
1622, the tune from 1666, and the English is owned until 2064.

Your own new setting of a public-domain text is entirely yours. Your own
arrangement of a copyrighted tune is a *derivative work* — you need permission
before you can publish it, and often before you can perform it.

## US term arithmetic (as of 2026)

`scripts/check_copyright.py --status` does this arithmetic for you.

| Situation | Status |
|---|---|
| Published before 1931 | Public domain |
| Published 1931–1963, **not renewed** in its 28th year | Public domain |
| Published 1931–1963, renewed | Protected 95 years from publication |
| Published 1964–1977 | Protected 95 years from publication (renewal automatic) |
| Published 1978 or later | Life of the author + 70 years |
| Published without a copyright notice, before 1978 | Usually public domain — verify |
| Never published, author died more than 70 years ago | Public domain |

The 1931 cutoff moves forward one year every January. For anything published
1931–1963, the renewal question is decisive and often answerable: search the
Catalog of Copyright Entries or the Stanford Copyright Renewal Database. Small
poetry volumes were very often not renewed.

Outside the US: the UK, EU and most of the Commonwealth use life + 70 with no
renewal formality, so a work can be free in Britain and owned in America, or the
reverse. Say which country your edition is for.

## Fast diagnostics

- **hymnary.org.** If a text page says *"Representative text cannot be shown for
  this hymn due to copyright"*, it is owned. If the full text is printed, it is
  almost certainly free. The page also gives author dates and the copyright line
  from hymnals that printed it.
- **A tune that feels ancient may not be.** ABBOT'S LEIGH sounds like Victorian
  hymnody and was written in 1941; it is owned by Hope Publishing until 2037.
  ENGELBERG, DOWN AMPNEY, SINE NOMINE, THAXTED, WOODLANDS and REPTON are all
  20th-century. Check every tune, including the ones you have sung all your life.
- **A translation is a separate work.** Winkworth (d. 1878) is free; Seltz
  (© 1969 Concordia) is not; the LSB, ELW, Hymnal 1982 and GIA translations are
  mostly owned.
- **Modern liturgical psalters are owned.** The Revised Grail Psalms are © 2010
  Conception Abbey/GIA; ICEL lectionary psalms are © ICEL; the 1979 Book of
  Common Prayer psalter is free to use. "Which translation is this?" is a rights
  question, not a curiosity.

## Working a score

1. List everything borrowed: tune, text, translation, quoted harmonisation.
2. For each, find the author, the date and the first publication.
3. Run `check_copyright.py --lookup "<name>"` — the catalogue in
   `sources.json` already covers this composer's repertoire. If it is not there,
   run `--status` with what dates you have and add an entry.
4. For anything owned, decide: get permission, substitute a free alternative, or
   don't publish. A free alternative is often easy — an older translation, a
   different tune, or your own words.
5. Write the credit lines. Then check they are actually on the score.

## Credit lines

Every borrowed element gets named on the first page of music, whether or not it
is still in copyright. Attribution is a scholarly obligation and a courtesy; the
licence is a separate legal one.

Public domain:

> Text: John Donne (1572–1631), *Holy Sonnet XIV*, ed. Grierson (1912)
> Tune: BEACH SPRING, *The Sacred Harp*, 1844

In copyright:

> Text: Rosamond E. Herklots (1905–1987), © 1969 Oxford University Press.
> Used by permission.
>
> Tune: ABBOT'S LEIGH, Cyril V. Taylor, © 1942, ren. 1970 Hope Publishing
> Company. All rights reserved. Used by permission.

Translation with a free original:

> Text: Friedrich von Spee, 1622; tr. Martin L. Seltz, 1965,
> © 1969 Concordia Publishing House. Used by permission.

`check_copyright.py --audit extract.json` reads a score's credit block and
reports what is missing — a copyright notice, a permission statement, an
attribution for the text, an attribution for the tune.

## Where to write

| Publisher | Route |
|---|---|
| Hope Publishing | hopepublishing.com — also via OneLicense |
| Oxford University Press | global.oup.com/academic/rights — also OneLicense and CCLI |
| Concordia Publishing House | cph.org/permissions |
| GIA Publications | giamusic.com/permissions — holds the Revised Grail Psalms |
| Augsburg Fortress | augsburgfortress.org/copyrights |
| OneLicense | onelicense.net — annual reprint licence, most mainline publishers |
| CCLI | ccli.com — congregational song; weak coverage for printed choral music |

A congregational reprint licence is **not** a licence to publish an anthem. For
a printed edition, a recording or a stream, ask for the specific right you need
and say what you are doing: how many copies, what occasion, whether it will be
recorded, whether it goes online.

## What this composer's catalogue looks like

`references/sources.json` holds the details. The headline:

- **In copyright, and currently uncredited on the score** — the Herklots text of
  *Forgive Our Sins as We Forgive* (© 1969 OUP), the Seltz translation in
  *O Savior, Rend the Heavens Wide* (© 1969 Concordia), and the ABBOT'S LEIGH
  tune (© 1942/1970 Hope). All three need permission and a credit line before
  publication or recording.
- **Needs identifying** — the Psalm 118 text of *Give Thanks to the Lord*, and
  the Simonopetra melody behind *Fantasy on Agni Parthene*.
- **Needs a publication date** — the Cripps poem in *An Easter Hymn*, whose US
  status turns on when it first appeared and whether it was renewed.
- **Clear** — Donne, the Latin liturgical texts, Winkworth, Gerhardt, Ebeling,
  Wesley, the Sacred Harp tunes, and the plainsong.
