using ClosedXML.Excel;
using PushkarIrrigation.Domain.Billing;

namespace PushkarIrrigation.Data;

/// <summary>
/// Government-form-styled Excel export of the Purchase Register
/// (Parishisht 5(अ)), Sales Register (Parishisht ड) and Stock Book via
/// ClosedXML -- laid out to match the same real government form
/// structure RegisterDocuments already renders as PDF for each (same
/// header fields, month-by-month worksheets with a "{month} निरंकर"
/// banner and row numbers padded to a minimum of eleven for the two
/// registers; a single multi-section sheet for Stock Book, which has no
/// government form to mirror -- see RegisterDocuments.StockBook's own
/// doc comment), so an officer gets an editable/auditable version of the
/// same paper form rather than a bare data dump -- Excel already opens
/// CSV natively, so a flat re-export of the same columns would add
/// nothing CSV doesn't already give. There is no Python precedent for
/// any of this (register_print.py only ever produced browser-printed
/// HTML/PDF) -- see PORT_STATUS.md's own Excel-export waves for the
/// scoping notes.
/// </summary>
public static class RegisterExcel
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

    private static string MonthDateRange(string financialYear, int month)
    {
        var year = FinancialYear.CalendarYear(financialYear, month);
        var lastDay = DateTime.DaysInMonth(year, month);
        return $"दि. 01/{month:D2}/{year} ते {lastDay:D2}/{month:D2}/{year}";
    }

    /// <summary>One worksheet per financial-year month, named e.g.
    /// "04-April"/"01-January" so Excel's own tab order stays FY order
    /// (calendar-month order alone would put January before April).
    /// Column count is fixed (5 fixed columns + one per BIS category, 14
    /// total) -- same shape every month.</summary>
    public static byte[] PurchaseRegisterWorkbook(
        PurchaseLedger.PurchaseRegisterResult reg, string? shopName, string? shopAddress, string? shopGstin)
    {
        var cats = BisCategories.All;
        var lastCol = 4 + cats.Count; // 0-based: अ.क्र., कंपनीचे नाव, जिएसटी क्र., बिल क्रमांक, बिल तारीख, then categories

        using var workbook = new XLWorkbook();
        foreach (var m in reg.Months)
        {
            // Sheet names can't hold Devanagari reliably across every
            // Excel version's tab-name character set, so the tab itself
            // stays a plain "MM" ASCII key -- the Marathi month name is
            // still printed in the sheet's own title row below. Tab
            // left-to-right order follows reg.Months' own FY order
            // (April..March, PurchaseLedger.FyMonths), not this name.
            var sheet = workbook.Worksheets.Add($"{m.Month:D2}");

            var row = 1;
            sheet.Cell(row, lastCol).Value = "परिशिष्ट ५ (अ)";
            sheet.Cell(row, lastCol).Style.Font.Bold = true;
            row++;

            sheet.Range(row, 1, row, lastCol).Merge();
            sheet.Cell(row, 1).Value = $"सूक्ष्म सिंचन योजनेअंतर्गत {reg.FinancialYear} मध्ये कंपनीकडून प्राप्त झालेल्या सूक्ष्म सिंचन संच घटकांचा महिनावार तपशील";
            sheet.Cell(row, 1).Style.Font.Bold = true;
            sheet.Cell(row, 1).Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
            row++;

            void HeaderLine(string text)
            {
                sheet.Range(row, 1, row, lastCol).Merge();
                sheet.Cell(row, 1).Value = text;
                row++;
            }

            HeaderLine("वितरकाचे नाव व पत्ता :- " + (shopName ?? "") + (string.IsNullOrEmpty(shopAddress) ? "" : $", {shopAddress}"));
            HeaderLine("वितरकाचे जिएसटी क्र.:- " + (shopGstin ?? ""));
            HeaderLine("प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- " + (reg.CompanyName ?? "")
                + (string.IsNullOrEmpty(reg.CompanyGstin) ? "" : $"   जीएसटी क्रमांक :- {reg.CompanyGstin}"));
            HeaderLine($"महिना /तिमाही :- {MonthNamesMr[m.Month]}");
            HeaderLine($"जिएसटीआर ३ बी फाईल केल्याची दि. :- {m.Gstr3bFiledOn ?? ""}");
            HeaderLine($"जिएसटीआर १ फाईल केल्याची दि. :- {m.Gstr1FiledOn ?? ""}");
            HeaderLine(MonthDateRange(reg.FinancialYear, m.Month));

            if (m.IsNil)
            {
                sheet.Range(row, 1, row, lastCol).Merge();
                sheet.Cell(row, 1).Value = $"{MonthNamesMr[m.Month]} निरंकर";
                sheet.Cell(row, 1).Style.Font.Bold = true;
                sheet.Cell(row, 1).Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
                row++;
            }

            row++; // blank separator row before the table, same visual gap the PDF's PaddingTop gives

            var headerRow = row;
            var col = 1;
            void HeaderCell(string text)
            {
                var cell = sheet.Cell(headerRow, col);
                cell.Value = text;
                cell.Style.Font.Bold = true;
                cell.Style.Fill.BackgroundColor = XLColor.FromArgb(240, 240, 240);
                cell.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
                col++;
            }
            HeaderCell("अ.क्र.");
            HeaderCell("कंपनीचे नाव");
            HeaderCell("जिएसटी क्र.");
            HeaderCell("बिल क्रमांक");
            HeaderCell("बिल तारीख");
            foreach (var c in cats) HeaderCell($"{c.LabelMr} ({c.UnitMr})");
            row++;

            void DataRow(IReadOnlyList<string> cells, bool bold = false)
            {
                for (var i = 0; i < cells.Count; i++)
                {
                    var cell = sheet.Cell(row, i + 1);
                    cell.Value = cells[i];
                    cell.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
                    cell.Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
                    if (bold) cell.Style.Font.Bold = true;
                }
                row++;
            }

            var openingCells = new List<string> { "", "OPENING BALANCE", "", "", "" };
            foreach (var c in cats) openingCells.Add(Num(m.Opening.GetValueOrDefault(c.Code, 0.0)));
            DataRow(openingCells, bold: true);

            var i2 = 1;
            foreach (var bill in m.Bills)
            {
                var cells = new List<string> { MrNum(i2), reg.CompanyName ?? "", reg.CompanyGstin ?? "", bill.BillNo, bill.BillDate };
                foreach (var c in cats) cells.Add(Num(bill.Quantities.GetValueOrDefault(c.Code, 0.0)));
                DataRow(cells);
                i2++;
            }
            for (; i2 <= MinPaddedRows; i2++)
            {
                var cells = new List<string> { MrNum(i2), "", "", "", "" };
                foreach (var _ in cats) cells.Add("");
                DataRow(cells);
            }

            var totalCells = new List<string> { "", "", "", "", "एकूण" };
            foreach (var c in cats) totalCells.Add(Num(m.Receipts.GetValueOrDefault(c.Code, 0.0)));
            DataRow(totalCells, bold: true);

            sheet.Columns(1, lastCol).AdjustToContents(5, 30);
        }

        using var stream = new MemoryStream();
        workbook.SaveAs(stream);
        return stream.ToArray();
    }

    /// <summary>One worksheet per financial-year month, mirroring
    /// RegisterDocuments.SalesRegister's own PDF layout (9 fixed columns
    /// -- scheme/farmer/village/taluka/area/invoice/date/amount -- plus
    /// one per BIS category, a nil-month banner, a bold TOTAL SALES
    /// row). No row-count padding here, unlike the Purchase Register:
    /// the printed Parishisht ड reference this port's own PDF was built
    /// against never padded blank rows the way Parishisht 5(अ) does, so
    /// this workbook doesn't invent that either.</summary>
    public static byte[] SalesRegisterWorkbook(SalesLedger.SalesRegisterResult reg, string? shopName)
    {
        var cats = BisCategories.All;
        var lastCol = 8 + cats.Count; // अ.क्र., योजना, शेतकरी, गाव, तालुका, क्षेत्र, बिल क्र., तारीख, रक्कम, then categories

        using var workbook = new XLWorkbook();
        foreach (var m in reg.Months)
        {
            var sheet = workbook.Worksheets.Add($"{m.Month:D2}");

            var row = 1;
            sheet.Cell(row, lastCol).Value = "परिशिष्ट ड";
            sheet.Cell(row, lastCol).Style.Font.Bold = true;
            row++;

            sheet.Range(row, 1, row, lastCol).Merge();
            sheet.Cell(row, 1).Value = $"सूक्ष्म सिंचन योजनेअंतर्गत {reg.FinancialYear} मध्ये शेतकरी निहाय विक्री केलेल्या सूक्ष्म सिंचन संच घटकांचा महिनावार तपशील";
            sheet.Cell(row, 1).Style.Font.Bold = true;
            sheet.Cell(row, 1).Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
            row++;

            void HeaderLine(string text)
            {
                sheet.Range(row, 1, row, lastCol).Merge();
                sheet.Cell(row, 1).Value = text;
                row++;
            }

            HeaderLine("वितरकाचे नाव :- " + (shopName ?? ""));
            HeaderLine($"महिना :- {MonthNamesMr[m.Month]}");

            if (m.IsNil)
            {
                sheet.Range(row, 1, row, lastCol).Merge();
                sheet.Cell(row, 1).Value = $"{MonthNamesMr[m.Month]} निरंकर";
                sheet.Cell(row, 1).Style.Font.Bold = true;
                sheet.Cell(row, 1).Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
                row++;
            }

            row++;

            var headerRow = row;
            var col = 1;
            void HeaderCell(string text)
            {
                var cell = sheet.Cell(headerRow, col);
                cell.Value = text;
                cell.Style.Font.Bold = true;
                cell.Style.Fill.BackgroundColor = XLColor.FromArgb(240, 240, 240);
                cell.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
                col++;
            }
            HeaderCell("अ.क्र."); HeaderCell("योजनेचे नाव"); HeaderCell("शेतकऱ्याचे नाव"); HeaderCell("गाव");
            HeaderCell("तालुका"); HeaderCell("क्षेत्र"); HeaderCell("बिल क्रमांक"); HeaderCell("तारीख"); HeaderCell("बिल रक्कम");
            foreach (var c in cats) HeaderCell($"{c.LabelMr} ({c.UnitMr})");
            row++;

            void DataRow(IReadOnlyList<string> cells, bool bold = false)
            {
                for (var i = 0; i < cells.Count; i++)
                {
                    var cell = sheet.Cell(row, i + 1);
                    cell.Value = cells[i];
                    cell.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
                    cell.Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
                    if (bold) cell.Style.Font.Bold = true;
                }
                row++;
            }

            var i2 = 1;
            foreach (var r in m.Rows)
            {
                var cells = new List<string>
                {
                    MrNum(i2), r.SchemeNameMr, r.FarmerName, r.VillageMr, r.TalukaMr,
                    r.IrrigationAreaHa is double a ? Num(a) : "-", r.InvoiceNumber, r.BillDate, Rupees(r.BillAmountPaise),
                };
                foreach (var c in cats) cells.Add(Num(r.Quantities.GetValueOrDefault(c.Code, 0.0)));
                DataRow(cells);
                i2++;
            }

            var totalCells = new List<string> { "", "", "", "", "", "", "", "TOTAL SALES", Rupees(m.SalesAmountPaise) };
            foreach (var _ in cats) totalCells.Add("");
            DataRow(totalCells, bold: true);

            sheet.Columns(1, lastCol).AdjustToContents(5, 30);
        }

        using var stream = new MemoryStream();
        workbook.SaveAs(stream);
        return stream.ToArray();
    }

    /// <summary>A single multi-section sheet, mirroring
    /// RegisterDocuments.StockBook's own PDF layout exactly (opening/
    /// closing balance table, then an आवक माल/purchase-bills table,
    /// then a जावक माल/sales-bills table) -- Stock Book has no
    /// government form to mirror in the first place (see that method's
    /// own doc comment), so there's no month-by-month structure to
    /// reproduce here either.</summary>
    public static byte[] StockBookWorkbook(SalesLedger.StockBookResult reg)
    {
        var cats = BisCategories.StockBookCategories;
        using var workbook = new XLWorkbook();
        var sheet = workbook.Worksheets.Add("Stock Book");
        var row = 1;

        void SectionTitle(string text)
        {
            sheet.Cell(row, 1).Value = text;
            sheet.Cell(row, 1).Style.Font.Bold = true;
            row++;
        }

        SectionTitle("साठा नोंदवही");
        sheet.Cell(row, 1).Value = $"प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- {reg.CompanyName ?? ""}      आर्थिक वर्ष :- {reg.FinancialYear}";
        row += 2;

        var col = 1;
        var headerRow = row;
        void HeaderCell(string text)
        {
            var cell = sheet.Cell(headerRow, col);
            cell.Value = text;
            cell.Style.Font.Bold = true;
            cell.Style.Fill.BackgroundColor = XLColor.FromArgb(240, 240, 240);
            cell.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
            col++;
        }
        void DataRow(IReadOnlyList<string> cells)
        {
            for (var i = 0; i < cells.Count; i++)
            {
                var cell = sheet.Cell(row, i + 1);
                cell.Value = cells[i];
                cell.Style.Border.OutsideBorder = XLBorderStyleValues.Thin;
                cell.Style.Alignment.Horizontal = XLAlignmentHorizontalValues.Center;
            }
            row++;
        }

        HeaderCell("शिल्लक");
        foreach (var c in cats) HeaderCell($"{c.LabelMr} ({c.UnitMr})");
        row++;

        var opening = new List<string> { "सुरुवातीची शिल्लक" };
        foreach (var c in cats) opening.Add(Num(reg.OpeningBalances.GetValueOrDefault(c.Code, 0.0)));
        DataRow(opening);

        var closing = new List<string> { "अंतिम शिल्लक (सुरुवातीची + खरेदी - विक्री)" };
        foreach (var c in cats) closing.Add(Num(reg.ClosingBalances.GetValueOrDefault(c.Code, 0.0)));
        DataRow(closing);

        row += 2;
        SectionTitle("आवक माल — खरेदी");
        row++;
        col = 1; headerRow = row;
        HeaderCell("बिल क्रमांक"); HeaderCell("तारीख");
        foreach (var c in cats) HeaderCell($"{c.LabelMr} ({c.UnitMr})");
        row++;

        if (reg.PurchaseBills.Count == 0)
        {
            sheet.Cell(row, 1).Value = "या वर्षी कोणतीही खरेदी नाही.";
            sheet.Cell(row, 1).Style.Font.Italic = true;
            row++;
        }
        else
        {
            foreach (var b in reg.PurchaseBills)
            {
                var cells = new List<string> { b.BillNo, b.BillDate };
                foreach (var c in cats) cells.Add(Num(b.Quantities.GetValueOrDefault(c.Code, 0.0)));
                DataRow(cells);
            }
        }

        row += 2;
        SectionTitle("जावक माल — विक्री");
        row++;
        col = 1; headerRow = row;
        HeaderCell("बिल क्रमांक"); HeaderCell("तारीख"); HeaderCell("शेतकऱ्याचे नाव");
        foreach (var c in cats) HeaderCell($"{c.LabelMr} ({c.UnitMr})");
        row++;

        if (reg.SalesBills.Count == 0)
        {
            sheet.Cell(row, 1).Value = "या वर्षी कोणतीही विक्री नाही.";
            sheet.Cell(row, 1).Style.Font.Italic = true;
            row++;
        }
        else
        {
            foreach (var s in reg.SalesBills)
            {
                var cells = new List<string> { s.InvoiceNumber, s.BillDate, s.FarmerName };
                foreach (var c in cats) cells.Add(Num(s.Quantities.GetValueOrDefault(c.Code, 0.0)));
                DataRow(cells);
            }
        }

        sheet.Columns(1, 1 + cats.Count).AdjustToContents(5, 40);

        using var stream = new MemoryStream();
        workbook.SaveAs(stream);
        return stream.ToArray();
    }

    private static string Rupees(long paise) => (paise / 100m).ToString("N2");
}
