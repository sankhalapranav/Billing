using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// QuestPDF rendering of a DeliveryChallan -- genuinely new (no Python
/// precedent), same layout convention as TaxInvoiceDocument (this
/// port's other simple, self-contained A4 print view). Prints the
/// farmer's own details plus the items snapshot (name, size, batch no.,
/// CML no., quantity) that DeliveryChallanLedger.Create copied from the
/// scheme file's BOQ at the moment the challan was generated.
/// </summary>
public class DeliveryChallanDocument(DeliveryChallan challan, Farmer? farmer, SchemeFile? schemeFile, Settings? settings) : IDocument
{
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
                col.Item().AlignCenter().Text(string.IsNullOrEmpty(settings?.ShopName) ? "Delivery Challan" : settings!.ShopName)
                    .FontSize(16).Bold();
                col.Item().AlignCenter().Text($"DELIVERY CHALLAN — {challan.ChallanNumber}").FontSize(12);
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
                        c.Item().Text("Scheme File").Bold();
                        c.Item().Text(schemeFile?.FileNumber ?? "");
                    });
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("Date").Bold();
                        c.Item().Text(challan.Date);
                        if (!string.IsNullOrWhiteSpace(challan.VehicleNo))
                            c.Item().Text($"Vehicle: {challan.VehicleNo}");
                    });
                });

                col.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.ConstantColumn(25);
                        columns.RelativeColumn(2.5f);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(0.8f);
                        columns.RelativeColumn(0.8f);
                    });

                    table.Header(header =>
                    {
                        foreach (var text in new[] { "#", "Item", "Size", "Batch No.", "CML No.", "Qty", "Unit" })
                            header.Cell().Element(HeaderCell).Text(text).Bold();
                    });

                    var n = 1;
                    foreach (var item in challan.Items.OrderBy(i => i.SortOrder))
                    {
                        table.Cell().Element(BodyCell).Text(n.ToString());
                        table.Cell().Element(BodyCell).Text(item.Name);
                        table.Cell().Element(BodyCell).Text(item.SizeSpec ?? "-");
                        table.Cell().Element(BodyCell).Text(item.BatchNo ?? "-");
                        table.Cell().Element(BodyCell).Text(item.CmlNo ?? "-");
                        table.Cell().Element(BodyCell).Text($"{item.Quantity:0.####}");
                        table.Cell().Element(BodyCell).Text(item.Unit);
                        n++;
                    }

                    static IContainer HeaderCell(IContainer c) => c.PaddingVertical(4).BorderBottom(1).BorderColor(Colors.Black);
                    static IContainer BodyCell(IContainer c) => c.PaddingVertical(3).BorderBottom(0.5f).BorderColor(Colors.Grey.Lighten2);
                });

                if (!string.IsNullOrWhiteSpace(challan.Note))
                {
                    col.Item().Text("Note").Bold();
                    col.Item().Text(challan.Note);
                }

                col.Item().PaddingTop(30).Row(row =>
                {
                    row.RelativeItem().Text("Delivered By: __________________");
                    row.RelativeItem().Text("Received By: __________________");
                });
            });
        });
    }
}
