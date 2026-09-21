using ClosedXML.Excel;
using PushkarIrrigation.Domain.Billing;

namespace PushkarIrrigation.Data;

/// <summary>
/// Government-form-styled Excel export of the Purchase Register
/// (Parishisht 5(अ)) via ClosedXML -- laid out to match the same real
/// government form structure RegisterDocuments.PurchaseRegister already
/// renders as PDF (तालुका/जिल्हा/वितरकाचे नाव header fields, one
/// worksheet per financial-year month, a "{month} निरंकर" banner when a
/// month has no activity, row numbers padded to a minimum of eleven per
/// month), so an officer gets an editable/auditable version of the same
/// paper form rather than a bare data dump -- Excel already opens CSV
/// natively, so a flat re-export of the same columns would add nothing
/// CSV doesn't already give. There is no Python precedent for this
/// (register_print.py only ever produced browser-printed HTML/PDF) --
/// see PORT_STATUS.md's own Excel-export wave for the scoping notes.
/// Sales Register/Stock Book Excel export stays out of scope for this
/// pass; see the same doc.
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
}
