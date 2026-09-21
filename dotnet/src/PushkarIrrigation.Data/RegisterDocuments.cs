using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Pdf;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Data;

/// <summary>
/// Direct port of app/services/register_print.py's Purchase Register
/// (Parishisht 5(अ)), Sales Register (Parishisht ड) and Stock Book --
/// same field layout, same real-government-form structure (तालुका/
/// जिल्हा/वितरकाचे नाव header fields, a month banner reading
/// "{month} निरंकर" when a month has no activity, Devanagari row
/// numbers padded to a minimum of eleven rows per month), but rendered
/// as a real QuestPDF document (GNU FreeFont, PdfFonts.RegisterMarathiFont)
/// instead of Python's browser Print-to-PDF HTML, matching this port's
/// own established convention for every other government document
/// (Quotation/Tax Invoice/Annexures 5-7). Lives in PushkarIrrigation.Data
/// rather than Domain/Pdf alongside its siblings because it renders
/// PurchaseLedger/SalesLedger's own result records directly (those live
/// in Data, which Domain can't reference back into).
/// </summary>
public static class RegisterDocuments
{
    private static readonly IReadOnlyDictionary<int, string> MonthNamesMr = new Dictionary<int, string>
    {
        [4] = "एप्रिल", [5] = "मे", [6] = "जून", [7] = "जुलै", [8] = "ऑगस्ट", [9] = "सप्टेंबर",
        [10] = "ऑक्टोबर", [11] = "नोव्हेंबर", [12] = "डिसेंबर", [1] = "जानेवारी", [2] = "फेब्रुवारी", [3] = "मार्च",
    };

    private const int MinPaddedRows = 11;
    private const string DevanagariDigits = "०१२३४५६७८९";

    private static string MrNum(int n) => string.Concat(n.ToString().Select(c => DevanagariDigits[c - '0']));

    private static string Num(double v) => v == 0 ? "-" : v.ToString("0.####");

    private static string Rupees(long paise) => (paise / 100m).ToString("N2");

    private static string MonthDateRange(string financialYear, int month)
    {
        var year = FinancialYear.CalendarYear(financialYear, month);
        var lastDay = DateTime.DaysInMonth(year, month);
        return $"दि. 01/{month:D2}/{year} ते {lastDay:D2}/{month:D2}/{year}";
    }

    private static void ConfigurePage(PageDescriptor page)
    {
        page.Size(PageSizes.A4.Landscape());
        page.Margin(20);
        page.DefaultTextStyle(x => x.FontFamily(PdfFonts.MarathiFontFamily).FontSize(8));
    }

    private static void HeaderFields(ColumnDescriptor col, string? shopName, string? companyName, string? extra = null)
    {
        col.Item().Text(t =>
        {
            t.Span("तालुका :-        जिल्हा :-        वितरकाचे नाव :- ").FontSize(9);
            t.Span(shopName ?? "").Bold().FontSize(9);
        });
        col.Item().Text(t =>
        {
            t.Span("प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- ").FontSize(9);
            t.Span(companyName ?? "").Bold().FontSize(9);
            if (!string.IsNullOrEmpty(extra)) t.Span(extra).FontSize(9);
        });
    }

    public static byte[] PurchaseRegister(
        PurchaseLedger.PurchaseRegisterResult reg, string? shopName, string? shopAddress, string? shopGstin)
    {
        var cats = BisCategories.All;
        var document = Document.Create(container =>
        {
            foreach (var m in reg.Months)
            {
                container.Page(page =>
                {
                    ConfigurePage(page);
                    page.Content().Column(col =>
                    {
                        col.Item().AlignRight().Text("परिशिष्ट ५ (अ)").Bold().FontSize(11);
                        col.Item().AlignCenter().Text(
                            $"सूक्ष्म सिंचन योजनेअंतर्गत {reg.FinancialYear} मध्ये कंपनीकडून प्राप्त झालेल्या सूक्ष्म सिंचन संच घटकांचा महिनावार तपशील")
                            .Bold().FontSize(10);

                        col.Item().PaddingTop(4).Text(t =>
                        {
                            t.Span("वितरकाचे नाव व पत्ता :- ").FontSize(9);
                            t.Span((shopName ?? "") + (string.IsNullOrEmpty(shopAddress) ? "" : $", {shopAddress}")).Bold().FontSize(9);
                        });
                        col.Item().Text(t => { t.Span("वितरकाचे जिएसटी क्र.:- ").FontSize(9); t.Span(shopGstin ?? "").Bold().FontSize(9); });
                        col.Item().Text(t =>
                        {
                            t.Span("प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- ").FontSize(9);
                            t.Span(reg.CompanyName ?? "").Bold().FontSize(9);
                            if (!string.IsNullOrEmpty(reg.CompanyGstin)) t.Span($"   जीएसटी क्रमांक :- {reg.CompanyGstin}").FontSize(9);
                        });
                        col.Item().Text($"महिना /तिमाही :- {MonthNamesMr[m.Month]}").FontSize(9);
                        col.Item().Text($"जिएसटीआर ३ बी फाईल केल्याची दि. :- {m.Gstr3bFiledOn ?? ""}").FontSize(9);
                        col.Item().Text($"जिएसटीआर १ फाईल केल्याची दि. :- {m.Gstr1FiledOn ?? ""}").FontSize(9);
                        col.Item().Text(MonthDateRange(reg.FinancialYear, m.Month)).FontSize(9);

                        if (m.IsNil)
                            col.Item().PaddingTop(4).AlignCenter().Text($"{MonthNamesMr[m.Month]} निरंकर").Bold().FontSize(10);

                        col.Item().PaddingTop(6).Table(table =>
                        {
                            table.ColumnsDefinition(cd =>
                            {
                                cd.ConstantColumn(20);
                                cd.RelativeColumn(2.2f);
                                cd.RelativeColumn(1.3f);
                                cd.RelativeColumn(1.3f);
                                cd.RelativeColumn(1.3f);
                                foreach (var _ in cats) cd.RelativeColumn(1);
                            });

                            table.Header(header =>
                            {
                                Header(header, "अ.क्र.");
                                Header(header, "कंपनीचे नाव");
                                Header(header, "जिएसटी क्र.");
                                Header(header, "बिल क्रमांक");
                                Header(header, "बिल तारीख");
                                foreach (var c in cats) Header(header, $"{c.LabelMr}\n{c.UnitMr}");
                            });

                            table.Cell().Element(Body).Text("").FontSize(7);
                            table.Cell().ColumnSpan(4).Element(Body).Text("OPNING BALANCE").Bold().FontSize(7);
                            foreach (var c in cats) table.Cell().Element(Body).Text(Num(m.Opening.GetValueOrDefault(c.Code, 0.0))).FontSize(7);

                            var i = 1;
                            foreach (var bill in m.Bills)
                            {
                                table.Cell().Element(Body).Text(MrNum(i)).FontSize(7);
                                table.Cell().Element(Body).Text(reg.CompanyName ?? "").FontSize(7);
                                table.Cell().Element(Body).Text(reg.CompanyGstin ?? "").FontSize(7);
                                table.Cell().Element(Body).Text(bill.BillNo).FontSize(7);
                                table.Cell().Element(Body).Text(bill.BillDate).FontSize(7);
                                foreach (var c in cats) table.Cell().Element(Body).Text(Num(bill.Quantities.GetValueOrDefault(c.Code, 0.0))).FontSize(7);
                                i++;
                            }
                            for (; i <= MinPaddedRows; i++)
                            {
                                table.Cell().Element(Body).Text(MrNum(i)).FontSize(7);
                                for (var k = 0; k < 4 + cats.Count; k++) table.Cell().Element(Body).Text("");
                            }

                            table.Cell().ColumnSpan(5).Element(Body).Text("एकूण").Bold().FontSize(7);
                            foreach (var c in cats) table.Cell().Element(Body).Text(Num(m.Receipts.GetValueOrDefault(c.Code, 0.0))).Bold().FontSize(7);

                            static IContainer Body(IContainer c) => c.Border(0.5f).BorderColor(Colors.Grey.Darken1).Padding(2).AlignCenter();
                        });
                    });
                });
            }
        });
        return document.GeneratePdf();
    }

    public static byte[] SalesRegister(SalesLedger.SalesRegisterResult reg, string? shopName)
    {
        var cats = BisCategories.All;
        var document = Document.Create(container =>
        {
            foreach (var m in reg.Months)
            {
                container.Page(page =>
                {
                    ConfigurePage(page);
                    page.Content().Column(col =>
                    {
                        col.Item().AlignRight().Text("परिशिष्ट ड").Bold().FontSize(11);
                        col.Item().AlignCenter().Text(
                            $"सूक्ष्म सिंचन योजनेअंतर्गत {reg.FinancialYear} मध्ये शेतकरी निहाय विक्री केलेल्या सूक्ष्म सिंचन संच घटकांचा महिनावार तपशील")
                            .Bold().FontSize(10);

                        HeaderFields(col, shopName, null);
                        col.Item().Text($"महिना :- {MonthNamesMr[m.Month]}").FontSize(9);

                        if (m.IsNil)
                            col.Item().PaddingTop(4).AlignCenter().Text($"{MonthNamesMr[m.Month]} निरंकर").Bold().FontSize(10);

                        col.Item().PaddingTop(6).Table(table =>
                        {
                            table.ColumnsDefinition(cd =>
                            {
                                cd.ConstantColumn(20);
                                cd.RelativeColumn(1.6f);
                                cd.RelativeColumn(1.6f);
                                cd.RelativeColumn(1.1f);
                                cd.RelativeColumn(1.1f);
                                cd.RelativeColumn(1);
                                cd.RelativeColumn(1.2f);
                                cd.RelativeColumn(1);
                                cd.RelativeColumn(1.2f);
                                foreach (var _ in cats) cd.RelativeColumn(1);
                            });

                            table.Header(header =>
                            {
                                Header(header, "अ.क्र.");
                                Header(header, "योजनेचे नाव");
                                Header(header, "शेतकऱ्याचे नाव");
                                Header(header, "गाव");
                                Header(header, "तालुका");
                                Header(header, "क्षेत्र");
                                Header(header, "बिल क्रमांक");
                                Header(header, "तारीख");
                                Header(header, "बिल रक्कम");
                                foreach (var c in cats) Header(header, $"{c.LabelMr}\n{c.UnitMr}");
                            });

                            var i = 1;
                            foreach (var r in m.Rows)
                            {
                                table.Cell().Element(Body).Text(MrNum(i)).FontSize(7);
                                table.Cell().Element(Body).Text(r.SchemeNameMr).FontSize(7);
                                table.Cell().Element(Body).Text(r.FarmerName).FontSize(7);
                                table.Cell().Element(Body).Text(r.VillageMr).FontSize(7);
                                table.Cell().Element(Body).Text(r.TalukaMr).FontSize(7);
                                table.Cell().Element(Body).Text(r.IrrigationAreaHa is double a ? Num(a) : "-").FontSize(7);
                                table.Cell().Element(Body).Text(r.InvoiceNumber).FontSize(7);
                                table.Cell().Element(Body).Text(r.BillDate).FontSize(7);
                                table.Cell().Element(Body).Text(Rupees(r.BillAmountPaise)).FontSize(7);
                                foreach (var c in cats) table.Cell().Element(Body).Text(Num(r.Quantities.GetValueOrDefault(c.Code, 0.0))).FontSize(7);
                                i++;
                            }
                            for (; i <= MinPaddedRows; i++)
                            {
                                table.Cell().Element(Body).Text(MrNum(i)).FontSize(7);
                                for (var k = 0; k < 8 + cats.Count; k++) table.Cell().Element(Body).Text("");
                            }

                            table.Cell().ColumnSpan(8).Element(Body).Text("TOTAL SALES").Bold().FontSize(7);
                            table.Cell().Element(Body).Text(Rupees(m.SalesAmountPaise)).Bold().FontSize(7);
                            foreach (var _ in cats) table.Cell().Element(Body).Text("");

                            static IContainer Body(IContainer c) => c.Border(0.5f).BorderColor(Colors.Grey.Darken1).Padding(2).AlignCenter();
                        });
                    });
                });
            }
        });
        return document.GeneratePdf();
    }

    public static byte[] StockBook(SalesLedger.StockBookResult reg)
    {
        var cats = BisCategories.StockBookCategories;
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                ConfigurePage(page);
                page.Content().Column(col =>
                {
                    col.Item().AlignCenter().Text("साठा नोंदवही").Bold().FontSize(13);
                    col.Item().Text($"प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- {reg.CompanyName ?? ""}      आर्थिक वर्ष :- {reg.FinancialYear}").FontSize(9);

                    col.Item().PaddingTop(6).Table(table =>
                    {
                        table.ColumnsDefinition(cd =>
                        {
                            cd.RelativeColumn(2.5f);
                            foreach (var _ in cats) cd.RelativeColumn(1);
                        });
                        table.Header(header =>
                        {
                            Header(header, "शिल्लक");
                            foreach (var c in cats) Header(header, $"{c.LabelMr}\n{c.UnitMr}");
                        });
                        table.Cell().Element(Body).Text("सुरुवातीची शिल्लक").FontSize(7);
                        foreach (var c in cats) table.Cell().Element(Body).Text(Num(reg.OpeningBalances.GetValueOrDefault(c.Code, 0.0))).FontSize(7);
                        table.Cell().Element(Body).Text("अंतिम शिल्लक (सुरुवातीची + खरेदी - विक्री)").FontSize(7);
                        foreach (var c in cats) table.Cell().Element(Body).Text(Num(reg.ClosingBalances.GetValueOrDefault(c.Code, 0.0))).FontSize(7);

                        static IContainer Body(IContainer c) => c.Border(0.5f).BorderColor(Colors.Grey.Darken1).Padding(3).AlignCenter();
                    });

                    col.Item().PaddingTop(10).Text("आवक माल — खरेदी").Bold().FontSize(10);
                    col.Item().PaddingTop(4).Table(table =>
                    {
                        table.ColumnsDefinition(cd =>
                        {
                            cd.RelativeColumn(1.5f);
                            cd.RelativeColumn(1.2f);
                            foreach (var _ in cats) cd.RelativeColumn(1);
                        });
                        table.Header(header =>
                        {
                            Header(header, "बिल क्रमांक");
                            Header(header, "तारीख");
                            foreach (var c in cats) Header(header, $"{c.LabelMr}\n{c.UnitMr}");
                        });
                        if (reg.PurchaseBills.Count == 0)
                        {
                            table.Cell().ColumnSpan((uint)(2 + cats.Count)).Element(Body).Text("या वर्षी कोणतीही खरेदी नाही.").Italic().FontSize(7);
                        }
                        else
                        {
                            foreach (var b in reg.PurchaseBills)
                            {
                                table.Cell().Element(Body).Text(b.BillNo).FontSize(7);
                                table.Cell().Element(Body).Text(b.BillDate).FontSize(7);
                                foreach (var c in cats) table.Cell().Element(Body).Text(Num(b.Quantities.GetValueOrDefault(c.Code, 0.0))).FontSize(7);
                            }
                        }
                        static IContainer Body(IContainer c) => c.Border(0.5f).BorderColor(Colors.Grey.Darken1).Padding(2).AlignCenter();
                    });

                    col.Item().PaddingTop(10).Text("जावक माल — विक्री").Bold().FontSize(10);
                    col.Item().PaddingTop(4).Table(table =>
                    {
                        table.ColumnsDefinition(cd =>
                        {
                            cd.RelativeColumn(1.5f);
                            cd.RelativeColumn(1.2f);
                            cd.RelativeColumn(2f);
                            foreach (var _ in cats) cd.RelativeColumn(1);
                        });
                        table.Header(header =>
                        {
                            Header(header, "बिल क्रमांक");
                            Header(header, "तारीख");
                            Header(header, "शेतकऱ्याचे नाव");
                            foreach (var c in cats) Header(header, $"{c.LabelMr}\n{c.UnitMr}");
                        });
                        if (reg.SalesBills.Count == 0)
                        {
                            table.Cell().ColumnSpan((uint)(3 + cats.Count)).Element(Body).Text("या वर्षी कोणतीही विक्री नाही.").Italic().FontSize(7);
                        }
                        else
                        {
                            foreach (var s in reg.SalesBills)
                            {
                                table.Cell().Element(Body).Text(s.InvoiceNumber).FontSize(7);
                                table.Cell().Element(Body).Text(s.BillDate).FontSize(7);
                                table.Cell().Element(Body).Text(s.FarmerName).FontSize(7);
                                foreach (var c in cats) table.Cell().Element(Body).Text(Num(s.Quantities.GetValueOrDefault(c.Code, 0.0))).FontSize(7);
                            }
                        }
                        static IContainer Body(IContainer c) => c.Border(0.5f).BorderColor(Colors.Grey.Darken1).Padding(2).AlignCenter();
                    });
                });
            });
        });
        return document.GeneratePdf();
    }

    private static void Header(TableCellDescriptor header, string text) =>
        header.Cell().Border(0.5f).BorderColor(Colors.Grey.Darken1).Background(Colors.Grey.Lighten3).Padding(2).AlignCenter()
            .Text(text).Bold().FontSize(7);
}
