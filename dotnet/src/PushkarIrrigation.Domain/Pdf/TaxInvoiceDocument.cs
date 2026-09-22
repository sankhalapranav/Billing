using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// QuestPDF port of the simple Tax Invoice print view
/// (backend/app/routers/invoices.py::print_invoice) -- the one Tax
/// Invoice paper in the Python backend that's fully self-contained
/// given Invoice/InvoiceItem/Farmer, with no SchemeFile/BoqItem/
/// LandParcel dependency. The fuller bilingual Annexure-style Tax
/// Invoice (app/services/papers.py::render_tax_invoice, which prints
/// BOQ line items with batch/CML numbers and the farmer's Gat No./crop/
/// spacing) needs SchemeFile + BoqItem, neither ported yet -- deferred,
/// see PORT_STATUS.md.
///
/// One deliberate deviation from the Python source: that print view
/// hardcodes the literal heading "PUSHKAR IRRIGATION" regardless of
/// which dealer is running the app, which contradicts this same
/// codebase's own "blank shop identity" seeding principle (see
/// SeedData.cs) for an app distributed to other dealers. This version
/// prints Settings.ShopName instead -- a correction, not a silent
/// behaviour change, since printing another dealer's software with a
/// third dealer's brand hardcoded on every invoice would be a real bug
/// for anyone but the original shop.
/// </summary>
public class TaxInvoiceDocument(Invoice invoice, Farmer? farmer, Settings? settings) : IDocument
{
    private static string Rupees(long paise) => (paise / 100m).ToString("N2");

    public DocumentMetadata GetMetadata() => DocumentMetadata.Default;

    public void Compose(IDocumentContainer container)
    {
        container.Page(page =>
        {
            page.Size(PageSizes.A4);
            page.Margin(30);
            page.DefaultTextStyle(x => x.FontSize(10));

            page.Header().Column(col =>
            {
                PdfLogo.Render(col, settings?.LogoPath);
                col.Item().AlignCenter().Text(string.IsNullOrEmpty(settings?.ShopName) ? "Tax Invoice" : settings!.ShopName)
                    .FontSize(16).Bold();
                col.Item().AlignCenter().Text($"TAX INVOICE — {invoice.InvoiceNumber}").FontSize(12);
            });

            page.Content().Column(col =>
            {
                col.Spacing(10);

                col.Item().Row(row =>
                {
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("Farmer").Bold();
                        c.Item().Text(farmer?.Name ?? "");
                        c.Item().Text(farmer?.Mobile ?? "");
                    });
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("Date").Bold();
                        c.Item().Text(invoice.Date);
                    });
                });

                col.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.ConstantColumn(25);
                        columns.RelativeColumn(3);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1.5f);
                        columns.RelativeColumn(1.5f);
                    });

                    table.Header(header =>
                    {
                        foreach (var text in new[] { "#", "Material", "Qty", "Unit", "Rate", "Amount" })
                            header.Cell().Element(HeaderCell).Text(text).Bold();
                    });

                    var n = 1;
                    foreach (var item in invoice.Items)
                    {
                        table.Cell().Element(BodyCell).Text(n.ToString());
                        table.Cell().Element(BodyCell).Text(item.Description);
                        table.Cell().Element(BodyCell).Text($"{item.Quantity:0.####}");
                        table.Cell().Element(BodyCell).Text(item.Unit);
                        table.Cell().Element(BodyCell).AlignRight().Text(Rupees(item.RatePaise));
                        table.Cell().Element(BodyCell).AlignRight().Text(Rupees(item.AmountPaise));
                        n++;
                    }

                    static IContainer HeaderCell(IContainer c) => c.PaddingVertical(4).BorderBottom(1).BorderColor(Colors.Black);
                    static IContainer BodyCell(IContainer c) => c.PaddingVertical(3).BorderBottom(0.5f).BorderColor(Colors.Grey.Lighten2);
                });

                col.Item().AlignRight().Width(220).Column(c =>
                {
                    TotalRow(c, "Subtotal", invoice.SubtotalPaise, false);
                    TotalRow(c, "CGST", invoice.CgstPaise, false);
                    TotalRow(c, "SGST", invoice.SgstPaise, false);
                    TotalRow(c, "Total", invoice.TotalPaise, true);
                    TotalRow(c, "Balance", invoice.BalancePaise, false);
                });
            });
        });
    }

    private static void TotalRow(ColumnDescriptor col, string label, long paise, bool bold)
    {
        col.Item().Row(row =>
        {
            row.RelativeItem().Text(t =>
            {
                if (bold) t.Span(label).Bold(); else t.Span(label);
            });
            row.ConstantItem(100).AlignRight().Text(t =>
            {
                if (bold) t.Span(Rupees(paise)).Bold(); else t.Span(Rupees(paise));
            });
        });
    }
}
