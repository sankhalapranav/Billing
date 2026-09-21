using PushkarIrrigation.Domain.Pdf;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using Xunit;

namespace PushkarIrrigation.Tests.Domain;

/// <summary>
/// Verifies the FreeSans font (embedded in PushkarIrrigation.Domain,
/// not read from a system path) actually registers and QuestPDF can
/// render real Devanagari text with it -- the visual correctness
/// (conjuncts/matras shaping) was checked once by hand rendering real
/// sentences from papers.py to an image; this locks in that the
/// pipeline itself (embedded resource -> FontManager -> PDF bytes)
/// keeps working.
/// </summary>
public class PdfFontsTests
{
    public PdfFontsTests()
    {
        QuestPDF.Settings.License = QuestPDF.Infrastructure.LicenseType.Community;
        PdfFonts.RegisterMarathiFont();
    }

    [Fact]
    public void RegisteredFontRendersMarathiTextIntoARealPdf()
    {
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A5);
                page.DefaultTextStyle(x => x.FontFamily(PdfFonts.MarathiFontFamily).FontSize(14));
                page.Content().Text("शेतकऱ्याने भरावयाची रक्कम");
            });
        });

        var bytes = document.GeneratePdf();

        Assert.True(bytes.Length > 500, "PDF should be a real document, not an empty stub");
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }
}
