using QuestPDF.Fluent;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// Shared header-logo rendering for QuotationDocument/TaxInvoiceDocument/
/// DeliveryChallanDocument -- identical col.Item().AlignCenter().Image()
/// call in all three, factored out rather than repeated. Settings.LogoPath
/// is an absolute path on disk (set by Settings.razor's file picker or the
/// API's POST /api/settings/logo); a missing/unreadable file just means no
/// logo is printed, same as the existing "no ShopName" fallback already
/// does for the shop-name line right below it.
/// </summary>
public static class PdfLogo
{
    public static void Render(ColumnDescriptor col, string? logoPath)
    {
        if (string.IsNullOrWhiteSpace(logoPath) || !File.Exists(logoPath)) return;

        try
        {
            var bytes = File.ReadAllBytes(logoPath);
            col.Item().AlignCenter().MaxHeight(60).Image(bytes).FitHeight();
        }
        catch (IOException)
        {
            // Unreadable file (locked, corrupt, etc.) -- print without a logo.
        }
    }
}
