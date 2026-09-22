using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// QuestPDF print of a Quotation -- the highest-priority gap from
/// VIDEO_UI_GAP_ANALYSIS.md's own recommended order ("self-contained,
/// reuses the existing QuestPDF Annexure work"). The reference
/// recording's own quotation print is bilingual Marathi/English
/// (कोटेशन नं / दिनांक / पीक / क्षेत्र / तपशील table / अनुदान /
/// सी.जी.एस.टी / एकूण रक्कम / शेतकऱ्याने भरावयाची रक्कम / अटी, two
/// signature blocks) -- this prints the same field layout in English
/// only. Correction: a follow-up pass (see PORT_STATUS.md) found that
/// GNU FreeFont's FreeSans -- now embedded and registered via
/// PdfFonts.RegisterMarathiFont for the Annexure 5/6/7 papers
/// (AnnexureDocuments.cs) -- shapes Devanagari correctly through
/// QuestPDF/SkiaSharp. This document just hasn't been converted to use
/// it yet; bilingual/Marathi output here is now a real, comparatively
/// small follow-up (swap the font + translate the field labels), not
/// the "no font available" hard blocker this comment used to describe.
/// </summary>
public class QuotationDocument(
    Quotation quotation,
    Farmer? farmer,
    Crop? crop,
    Settings? settings,
    QuotationSettings? quotationSettings
) : IDocument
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
                col.Item().AlignCenter().Text(string.IsNullOrEmpty(settings?.ShopName) ? "Quotation" : settings!.ShopName)
                    .FontSize(16).Bold();
                col.Item().AlignCenter().Text($"QUOTATION — {quotation.QuotationNumber}").FontSize(12);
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
                        c.Item().Text(quotation.Date);
                    });
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("Crop").Bold();
                        c.Item().Text(crop?.NameEn ?? "");
                    });
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("Area (ha)").Bold();
                        c.Item().Text(quotation.AreaHa?.ToString("0.##") ?? "");
                    });
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("Spacing").Bold();
                        c.Item().Text(quotation.SpacingLabel ?? "");
                    });
                });

                if (!string.IsNullOrWhiteSpace(quotation.ApplicationId) || !string.IsNullOrWhiteSpace(quotation.BankName))
                {
                    col.Item().Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Application ID").Bold();
                            c.Item().Text(quotation.ApplicationId ?? "");
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Bank").Bold();
                            c.Item().Text(quotation.BankName ?? "");
                            c.Item().Text(quotation.BankBranch ?? "");
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Account No.").Bold();
                            c.Item().Text(quotation.BankAccountNo ?? "");
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("IFSC Code").Bold();
                            c.Item().Text(quotation.BankIfscCode ?? "");
                        });
                    });
                }

                col.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.ConstantColumn(25);
                        columns.RelativeColumn(3);
                        columns.RelativeColumn(1.2f);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1.5f);
                        columns.RelativeColumn(1.5f);
                    });

                    table.Header(header =>
                    {
                        foreach (var text in new[] { "#", "Material", "Size", "Qty", "Unit", "Disc %", "Rate", "Amount" })
                            header.Cell().Element(HeaderCell).Text(text).Bold();
                    });

                    var n = 1;
                    foreach (var item in quotation.Items.OrderBy(i => i.SortOrder))
                    {
                        table.Cell().Element(BodyCell).Text(n.ToString());
                        table.Cell().Element(BodyCell).Text(item.Description);
                        table.Cell().Element(BodyCell).Text(item.SizeSpec ?? "");
                        table.Cell().Element(BodyCell).Text($"{item.Quantity:0.####}");
                        table.Cell().Element(BodyCell).Text(item.Unit);
                        table.Cell().Element(BodyCell).Text(item.DiscountPct > 0 ? $"{item.DiscountPct:0.#}%" : "");
                        table.Cell().Element(BodyCell).AlignRight().Text(Rupees(item.RatePaise));
                        table.Cell().Element(BodyCell).AlignRight().Text(Rupees(item.AmountPaise));
                        n++;
                    }

                    static IContainer HeaderCell(IContainer c) => c.PaddingVertical(4).BorderBottom(1).BorderColor(Colors.Black);
                    static IContainer BodyCell(IContainer c) => c.PaddingVertical(3).BorderBottom(0.5f).BorderColor(Colors.Grey.Lighten2);
                });

                col.Item().AlignRight().Width(220).Column(c =>
                {
                    TotalRow(c, "Subtotal", quotation.SubtotalPaise, false);
                    TotalRow(c, "CGST", quotation.CgstPaise, false);
                    TotalRow(c, "SGST", quotation.SgstPaise, false);
                    TotalRow(c, "Grand Total", quotation.GrandTotalPaise, true);
                    TotalRow(c, $"Subsidy ({quotation.SubsidyPct:0.#}%)", quotation.SubsidyPaise, false);
                    if (quotation.FileExpensePaise > 0) TotalRow(c, "File Expense", quotation.FileExpensePaise, false);
                    TotalRow(c, "Farmer Payable", quotation.FarmerPayablePaise, true);
                    if (quotation.AmountDepositedPaise > 0) TotalRow(c, "Amount Deposited", quotation.AmountDepositedPaise, false);
                });

                if (!string.IsNullOrWhiteSpace(quotationSettings?.TermsText))
                {
                    col.Item().PaddingTop(10).Text(quotationSettings!.TermsText).FontSize(8).Italic();
                }

                col.Item().PaddingTop(30).Row(row =>
                {
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().PaddingTop(20).BorderTop(1).BorderColor(Colors.Black).PaddingTop(2).Text("Farmer's signature");
                    });
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().PaddingTop(20).BorderTop(1).BorderColor(Colors.Black).PaddingTop(2).Text("Dealer's signature");
                    });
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
