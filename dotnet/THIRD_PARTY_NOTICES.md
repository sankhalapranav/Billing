# Third-party notices

## GNU FreeFont (FreeSans)

`src/PushkarIrrigation.Domain/Pdf/Fonts/FreeSans.ttf` is an unmodified
copy of FreeSans from the [GNU FreeFont](https://savannah.gnu.org/projects/freefont/)
project, used so the Annexure 5/6/7 papers (`PapersController`,
`AnnexureDocument.cs`) can render real Marathi (Devanagari) text via
QuestPDF/SkiaSharp -- these are government forms that must actually be
in Marathi to be worth filing.

Licensed under the GNU General Public License, version 3 or later,
**with a special font-embedding exception**: a document that embeds
this font (which is exactly what every PDF this app generates does)
is not, by that fact alone, covered by the GPL, and may be created,
published, redistributed, and displayed freely. Only redistributing
the font file itself as a separate piece of software (not embedded in
a document) requires GPL compliance for that specific file.

Full text: `/usr/share/doc/fonts-freefont-ttf/copyright` on any Debian/
Ubuntu system with the `fonts-freefont-ttf` package installed, or
https://www.gnu.org/software/freefont/.
