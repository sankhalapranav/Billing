using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for RegisterCsv -- the export side is exercised
/// against hand-built PurchaseLedger/SalesLedger result records (not a
/// real DB, since the rendering logic itself is what's under test),
/// and the import side against the same row/error shapes register_csv.py
/// itself defines.
/// </summary>
public class RegisterCsvTests
{
    private static readonly IReadOnlyList<string> Codes = BisCategories.Codes;

    private static Dictionary<string, double> Zero() => Codes.ToDictionary(c => c, _ => 0.0);

    [Fact]
    public void PurchaseRegisterCsvHasOneHeaderRowAndOneRowPerBillWithTheSupplierNameJoinedIn()
    {
        var bill = new PurchaseLedger.PurchaseBillOut(1, "PB-1", "2026-04-10", new Dictionary<string, double> { ["pvc_pipe"] = 12.5 });
        var month = new PurchaseLedger.MonthEntry(4, "April", 2026, false, "", null, null, Zero(), Zero(), Zero(), [bill]);
        var reg = new PurchaseLedger.PurchaseRegisterResult("2026-27", 1, "Test Co", null, Zero(), true, [month], Zero());

        var csv = RegisterCsv.RenderPurchaseRegisterCsv(reg, new Dictionary<int, string> { [1] = "Acme Supplier" });
        var lines = csv.TrimEnd('\n', '\r').Split('\n');

        Assert.Equal(2, lines.Length);
        Assert.StartsWith("bill_no,bill_date,supplier,", lines[0]);
        Assert.Contains("pvc_pipe", lines[0]);
        Assert.StartsWith("PB-1,2026-04-10,Acme Supplier,", lines[1]);
        Assert.Contains("12.5", lines[1]);
    }

    [Fact]
    public void PurchaseRegisterCsvQuotesFieldsThatContainACommaOrQuote()
    {
        var bill = new PurchaseLedger.PurchaseBillOut(1, "PB, 1", "2026-04-10", Zero());
        var month = new PurchaseLedger.MonthEntry(4, "April", 2026, false, "", null, null, Zero(), Zero(), Zero(), [bill]);
        var reg = new PurchaseLedger.PurchaseRegisterResult("2026-27", 1, null, null, Zero(), true, [month], Zero());

        var csv = RegisterCsv.RenderPurchaseRegisterCsv(reg, new Dictionary<int, string> { [1] = "Supplier \"X\"" });

        Assert.Contains("\"PB, 1\"", csv);
        Assert.Contains("\"Supplier \"\"X\"\"\"", csv);
    }

    [Fact]
    public void SalesRegisterCsvRendersOneRowPerInvoiceWithFarmerAndLocationColumns()
    {
        var row = new SalesLedger.SalesRow(
            "INV-1", "PMKSY", "पीएमकेएसवाय", "Farmer One", "VillageEn", "VillageMr", "TalukaEn", "TalukaMr",
            2.5, 2.0, "2026-05-01", 150000, new Dictionary<string, double> { ["dripper"] = 100 });
        var month = new SalesLedger.SalesMonthEntry(5, "May", 2026, false, Zero(), 0, Zero(), 150000, Zero(), 150000, [row]);
        var reg = new SalesLedger.SalesRegisterResult("2026-27", 1, [month], Zero(), 150000);

        var csv = RegisterCsv.RenderSalesRegisterCsv(reg);
        var lines = csv.TrimEnd('\n', '\r').Split('\n');

        Assert.Equal(2, lines.Length);
        Assert.StartsWith("invoice_number,bill_date,farmer_name,village,taluka,area_ha,bill_amount_rupees,", lines[0]);
        Assert.StartsWith("INV-1,2026-05-01,Farmer One,VillageEn,TalukaEn,2.5,1500,", lines[1]);
        Assert.Contains("100", lines[1]);
    }

    [Fact]
    public void StockBookCsvHasAnOpeningAndAClosingRow()
    {
        var opening = Zero(); opening["filter"] = 5;
        var closing = Zero(); closing["filter"] = 8;
        var reg = new SalesLedger.StockBookResult("2026-27", 1, "Test Co", opening, [], [], closing);

        var csv = RegisterCsv.RenderStockBookCsv(reg);
        var lines = csv.TrimEnd('\n', '\r').Split('\n');

        Assert.Equal(3, lines.Length);
        Assert.StartsWith("balance,", lines[0]);
        Assert.StartsWith("Opening balance,", lines[1]);
        Assert.Contains(",5,", lines[1] + ",");
        Assert.StartsWith("Closing balance,", lines[2]);
        Assert.Contains(",8,", lines[2] + ",");
    }

    [Fact]
    public void ParsePurchaseImportCsvReadsBillNoBillDateAndOnlyTheNonZeroCategoryColumns()
    {
        var content = "bill_no,bill_date,pvc_pipe,lateral\nPB-1,2026-04-10,12,0\nPB-2,2026-04-15,,5\n";

        var rows = RegisterCsv.ParsePurchaseImportCsv(content);

        Assert.Equal(2, rows.Count);
        Assert.Equal("PB-1", rows[0].BillNo);
        Assert.Equal("2026-04-10", rows[0].BillDate);
        Assert.Equal(12, rows[0].Quantities["pvc_pipe"]);
        Assert.False(rows[0].Quantities.ContainsKey("lateral"));
        Assert.Equal(5, rows[1].Quantities["lateral"]);
        Assert.False(rows[1].Quantities.ContainsKey("pvc_pipe"));
    }

    [Fact]
    public void ParsePurchaseImportCsvThrowsWhenBillNoOrBillDateColumnIsMissing()
    {
        var ex = Assert.Throws<RegisterCsv.PurchaseCsvError>(() => RegisterCsv.ParsePurchaseImportCsv("bill_no,pvc_pipe\nPB-1,12\n"));
        Assert.Contains("bill_no", ex.Message);
        Assert.Contains("bill_date", ex.Message);
    }

    [Fact]
    public void ParsePurchaseImportCsvThrowsWithARowNumberWhenBillNoOrBillDateIsBlank()
    {
        var content = "bill_no,bill_date\nPB-1,2026-04-10\n,2026-04-15\n";
        var ex = Assert.Throws<RegisterCsv.PurchaseCsvError>(() => RegisterCsv.ParsePurchaseImportCsv(content));
        Assert.Contains("Row 3", ex.Message);
    }

    [Fact]
    public void ParsePurchaseImportCsvThrowsWithARowNumberWhenAQuantityIsNotANumber()
    {
        var content = "bill_no,bill_date,pvc_pipe\nPB-1,2026-04-10,not-a-number\n";
        var ex = Assert.Throws<RegisterCsv.PurchaseCsvError>(() => RegisterCsv.ParsePurchaseImportCsv(content));
        Assert.Contains("Row 2", ex.Message);
        Assert.Contains("pvc_pipe", ex.Message);
    }

    [Fact]
    public void ParsePurchaseImportCsvHandlesQuotedFieldsWithEmbeddedCommas()
    {
        var content = "bill_no,bill_date\n\"PB, 1\",2026-04-10\n";
        var rows = RegisterCsv.ParsePurchaseImportCsv(content);
        Assert.Single(rows);
        Assert.Equal("PB, 1", rows[0].BillNo);
    }
}
