using QuestPDF.Drawing;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// Registers GNU FreeFont's FreeSans with QuestPDF so its documents can
/// render real Devanagari (Marathi) text, not just Latin. Earlier
/// TaxInvoiceDocument.cs/QuotationDocument.cs doc comments claimed "no
/// Devanagari-capable font is available in this build environment" --
/// that was true only in the sense that nobody had checked: FreeSans
/// (already packaged on Debian/Ubuntu as fonts-freefont-ttf, and
/// embedded here as this project's own copy so it works on Windows too)
/// covers the full Devanagari Unicode block and shapes conjuncts/matras
/// correctly via SkiaSharp -- verified by rendering real sentences from
/// papers.py and visually inspecting the output, not assumed. See
/// PORT_STATUS.md and THIRD_PARTY_NOTICES.md.
/// </summary>
public static class PdfFonts
{
    public const string MarathiFontFamily = "FreeSans";

    private static bool _registered;

    public static void RegisterMarathiFont()
    {
        if (_registered) return;

        const string resourceName = "PushkarIrrigation.Domain.Pdf.Fonts.FreeSans.ttf";
        using var stream = typeof(PdfFonts).Assembly.GetManifestResourceStream(resourceName)
            ?? throw new InvalidOperationException($"Embedded resource not found: {resourceName}");
        FontManager.RegisterFontFromStream(stream);

        _registered = true;
    }
}
