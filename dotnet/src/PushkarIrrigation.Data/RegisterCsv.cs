using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Direct port of the Python backend's app/services/register_csv.py --
/// CSV export for the Purchase Register (Annexure 5A), Sales Register
/// (Annexure D) and Stock Book, plus CSV import for the Purchase
/// Register only. Export reuses the exact same PurchaseLedger/
/// SalesLedger figures the on-screen registers already compute, so a
/// CSV can never disagree with what's rendered -- same reasoning as
/// the Python original's own module docstring.
///
/// Only Purchase is importable, and only at the category-quantity level
/// the register itself tracks (bill_no/bill_date/BIS category
/// quantities) -- never priced items or stock movements. A CSV of
/// historical Annexure 5(A) data has no honest per-line rate to invent;
/// the priced "Stock-in items" form (which does drive real stock
/// movements) is still the only way to record those. Sales/Stock aren't
/// importable at all, same reasoning as Python: an invoice only comes
/// from the real quotation -&gt; convert-to-invoice flow, and Stock is a
/// live-computed balance, never something typed in directly.
/// </summary>
public static class RegisterCsv
{
    private static string CsvField(string value)
    {
        if (value.IndexOfAny([',', '"', '\n', '\r']) < 0) return value;
        return "\"" + value.Replace("\"", "\"\"") + "\"";
    }

    private static string CsvRow(IEnumerable<string> fields) => string.Join(",", fields.Select(CsvField));

    private static string N(double value) => value == Math.Floor(value) ? ((long)value).ToString() : value.ToString("0.####");

    public static string RenderPurchaseRegisterCsv(PurchaseLedger.PurchaseRegisterResult reg, IReadOnlyDictionary<int, string> supplierNamesByPurchaseId)
    {
        var codes = BisCategories.Codes;
        var sb = new System.Text.StringBuilder();
        sb.AppendLine(CsvRow(new[] { "bill_no", "bill_date", "supplier" }.Concat(codes)));
        foreach (var month in reg.Months)
        {
            foreach (var bill in month.Bills)
            {
                var fields = new List<string>
                {
                    bill.BillNo, bill.BillDate, supplierNamesByPurchaseId.GetValueOrDefault(bill.Id, ""),
                };
                fields.AddRange(codes.Select(code => N(bill.Quantities.GetValueOrDefault(code, 0.0))));
                sb.AppendLine(CsvRow(fields));
            }
        }
        return sb.ToString();
    }

    public static string RenderSalesRegisterCsv(SalesLedger.SalesRegisterResult reg)
    {
        var codes = BisCategories.Codes;
        var sb = new System.Text.StringBuilder();
        sb.AppendLine(CsvRow(new[] { "invoice_number", "bill_date", "farmer_name", "village", "taluka", "area_ha", "bill_amount_rupees" }.Concat(codes)));
        foreach (var month in reg.Months)
        {
            foreach (var row in month.Rows)
            {
                var fields = new List<string>
                {
                    row.InvoiceNumber, row.BillDate, row.FarmerName, row.VillageEn, row.TalukaEn,
                    row.AreaHa is double a ? N(a) : "",
                    N(row.BillAmountPaise / 100.0),
                };
                fields.AddRange(codes.Select(code => N(row.Quantities.GetValueOrDefault(code, 0.0))));
                sb.AppendLine(CsvRow(fields));
            }
        }
        return sb.ToString();
    }

    public static string RenderStockBookCsv(SalesLedger.StockBookResult reg)
    {
        var codes = BisCategories.Codes;
        var sb = new System.Text.StringBuilder();
        sb.AppendLine(CsvRow(new[] { "balance" }.Concat(codes)));
        sb.AppendLine(CsvRow(new[] { "Opening balance" }.Concat(codes.Select(c => N(reg.OpeningBalances.GetValueOrDefault(c, 0.0))))));
        sb.AppendLine(CsvRow(new[] { "Closing balance" }.Concat(codes.Select(c => N(reg.ClosingBalances.GetValueOrDefault(c, 0.0))))));
        return sb.ToString();
    }

    public sealed record ParsedPurchaseRow(int RowNumber, string BillNo, string BillDate, IReadOnlyDictionary<string, double> Quantities);

    /// <summary>A malformed import file -- the message is safe to show
    /// directly to the operator (which row, what's wrong), never a raw
    /// exception/stack trace, same as the Python original's own
    /// PurchaseCsvError doc comment.</summary>
    public sealed class PurchaseCsvError(string message) : Exception(message);

    public static List<ParsedPurchaseRow> ParsePurchaseImportCsv(string content)
    {
        var lines = ParseCsvLines(content);
        if (lines.Count == 0)
            throw new PurchaseCsvError("CSV must have 'bill_no' and 'bill_date' columns (optionally any of: " + string.Join(", ", BisCategories.Codes) + ")");

        var header = lines[0];
        var billNoIdx = Array.IndexOf(header, "bill_no");
        var billDateIdx = Array.IndexOf(header, "bill_date");
        if (billNoIdx < 0 || billDateIdx < 0)
            throw new PurchaseCsvError("CSV must have 'bill_no' and 'bill_date' columns (optionally any of: " + string.Join(", ", BisCategories.Codes) + ")");

        var codeIdx = BisCategories.Codes.ToDictionary(c => c, c => Array.IndexOf(header, c));

        var rows = new List<ParsedPurchaseRow>();
        for (var i = 1; i < lines.Count; i++)
        {
            var lineNo = i + 1; // header is line 1, matching Python's enumerate(reader, start=2)
            var raw = lines[i];
            string Cell(int idx) => idx >= 0 && idx < raw.Length ? raw[idx].Trim() : "";

            var billNo = Cell(billNoIdx);
            var billDate = Cell(billDateIdx);
            if (billNo.Length == 0 || billDate.Length == 0)
                throw new PurchaseCsvError($"Row {lineNo}: bill_no and bill_date are both required");

            var quantities = new Dictionary<string, double>();
            foreach (var code in BisCategories.Codes)
            {
                var cell = Cell(codeIdx[code]);
                if (cell.Length == 0) continue;
                if (!double.TryParse(cell, System.Globalization.CultureInfo.InvariantCulture, out var qty))
                    throw new PurchaseCsvError($"Row {lineNo}: '{code}' must be a number, got '{cell}'");
                if (qty != 0) quantities[code] = qty;
            }
            rows.Add(new ParsedPurchaseRow(lineNo, billNo, billDate, quantities));
        }
        return rows;
    }

    public sealed record ImportResult(int Created, int SkippedDuplicates, int TotalRows);

    /// <summary>Shared end-to-end import (parse + skip-duplicate-bill_no
    /// insert + save) so PurchasesController and PurchaseRegister.razor's
    /// MAUI import button run the exact same logic instead of two
    /// hand-kept copies of it -- see this class's own module doc comment
    /// for why every row shares one supplierId and a bill_no already on
    /// file for this company + financial year is skipped, not
    /// duplicated.</summary>
    public static async Task<ImportResult> ImportPurchasesAsync(AppDbContext db, int companyId, int supplierId, string financialYear, string csvContent)
    {
        var parsedRows = ParsePurchaseImportCsv(csvContent);

        var existingBillNos = (await db.Purchases
            .Where(p => p.ManufacturingCompanyId == companyId && p.FinancialYear == financialYear)
            .Select(p => p.BillNo)
            .ToListAsync()).ToHashSet();

        var created = 0;
        var skipped = 0;
        foreach (var row in parsedRows)
        {
            if (existingBillNos.Contains(row.BillNo)) { skipped++; continue; }

            var purchase = new Purchase
            {
                SupplierId = supplierId,
                ManufacturingCompanyId = companyId,
                BillNo = row.BillNo,
                BillDate = row.BillDate,
                FinancialYear = financialYear,
                TotalPaise = 0,
            };
            foreach (var (code, qty) in row.Quantities)
                purchase.ComponentItems.Add(new PurchaseComponentItem { CategoryCode = code, Quantity = qty });
            db.Purchases.Add(purchase);
            existingBillNos.Add(row.BillNo);
            created++;
        }
        await db.SaveChangesAsync();
        return new ImportResult(created, skipped, parsedRows.Count);
    }

    /// <summary>A small RFC 4180-aware line/field splitter (quoted
    /// fields, "" as an escaped quote, embedded commas/newlines inside
    /// quotes) -- .NET has no CSV parser in the BCL, and this port
    /// deliberately doesn't pull in a package for what's a handful of
    /// simple rows, same "dependency-free" choice Api/CsvExport.cs
    /// already made for the Reports CSV export.</summary>
    private static List<string[]> ParseCsvLines(string content)
    {
        var rows = new List<string[]>();
        var field = new System.Text.StringBuilder();
        var row = new List<string>();
        var inQuotes = false;
        var i = 0;
        var n = content.Length;

        void EndField() { row.Add(field.ToString()); field.Clear(); }
        void EndRow() { EndField(); if (row.Count > 1 || row[0].Length > 0) rows.Add(row.ToArray()); row = []; }

        while (i < n)
        {
            var ch = content[i];
            if (inQuotes)
            {
                if (ch == '"')
                {
                    if (i + 1 < n && content[i + 1] == '"') { field.Append('"'); i += 2; continue; }
                    inQuotes = false; i++; continue;
                }
                field.Append(ch); i++; continue;
            }
            switch (ch)
            {
                case '"': inQuotes = true; i++; break;
                case ',': EndField(); i++; break;
                case '\r': i++; break;
                case '\n': EndRow(); i++; break;
                default: field.Append(ch); i++; break;
            }
        }
        if (field.Length > 0 || row.Count > 0) EndRow();
        return rows;
    }
}
