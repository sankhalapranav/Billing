using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// Shared print-document header: a dark-green band carrying the shop's
/// own logo/name plus the document title and number in white text --
/// modelled on the reference "AgriFlow" app's own printed Tax Invoice
/// (a solid dark-green header band, not a plain white page with a bare
/// heading, which is what every print document in this port used
/// before). Used by QuotationDocument/TaxInvoiceDocument/
/// DeliveryChallanDocument so the three keep a consistent printed
/// identity, not just TaxInvoiceDocument's own new bank-details footer.
/// </summary>
public static class PdfHeaderBand
{
    public static void Render(ColumnDescriptor col, Settings? settings, string documentTitle, string documentNumberLine)
    {
        if (!string.IsNullOrWhiteSpace(settings?.Gstin) || !string.IsNullOrWhiteSpace(settings?.State))
        {
            col.Item().BorderBottom(0.75f).BorderColor(Colors.Grey.Lighten2).Padding(4).Row(row =>
            {
                row.RelativeItem().Text($"GST NO- {settings?.Gstin}").FontSize(9).Bold();
                row.RelativeItem().AlignRight().Text($"STATE - {settings?.State}").FontSize(9).Bold();
            });
        }

        col.Item().Background("#0a2e26").Padding(14).Column(inner =>
        {
            PdfLogo.Render(inner, settings?.LogoPath);
            inner.Item().AlignCenter().Text(string.IsNullOrEmpty(settings?.ShopName) ? documentTitle : settings!.ShopName)
                .FontSize(16).Bold().FontColor(Colors.White);
            inner.Item().AlignCenter().Text(documentNumberLine).FontSize(12).FontColor(Colors.White);
        });
    }
}
