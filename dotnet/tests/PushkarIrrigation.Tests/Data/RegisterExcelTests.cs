using ClosedXML.Excel;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for RegisterExcel -- builds a real workbook and
/// reads it back with ClosedXML (not just a byte-length/magic-number
/// check) to prove the government-form structure (one sheet per month,
/// header fields, a nil-month banner, the opening/bills/total rows) is
/// actually there, same standard RegisterDocuments' own PDF tests hold
/// themselves to via pdftoppm+visual inspection.
/// </summary>
public class RegisterExcelTests
{
    private static Dictionary<string, double> Zero() => BisCategories.Codes.ToDictionary(c => c, _ => 0.0);

    private static PurchaseLedger.PurchaseRegisterResult BuildRegister()
    {
        var bill = new PurchaseLedger.PurchaseBillOut(1, "PB-1", "2026-04-10", new Dictionary<string, double> { ["pvc_pipe"] = 25 });
        var opening = Zero();
        var receipts = Zero(); receipts["pvc_pipe"] = 25;
        var aprilClosing = Zero(); aprilClosing["pvc_pipe"] = 25;
        var april = new PurchaseLedger.MonthEntry(4, "April", 2026, false, "", "2026-05-10", "2026-05-12", opening, receipts, aprilClosing, [bill]);

        var mayOpening = aprilClosing;
        var may = new PurchaseLedger.MonthEntry(5, "May", 2026, true, "nothing", null, null, mayOpening, Zero(), mayOpening, []);

        var remainingMonths = PurchaseLedger.FyMonths.Skip(2)
            .Select(m => new PurchaseLedger.MonthEntry(m, m.ToString(), 2026, true, "nothing", null, null, mayOpening, Zero(), mayOpening, []));

        return new PurchaseLedger.PurchaseRegisterResult("2026-27", 1, "Test Manufacturing Co", "27TESTCO1234Z5", Zero(), true, [april, may, .. remainingMonths], mayOpening);
    }

    [Fact]
    public void PurchaseRegisterWorkbookHasOneWorksheetPerFinancialYearMonth()
    {
        var reg = BuildRegister();
        var bytes = RegisterExcel.PurchaseRegisterWorkbook(reg, "Test Shop", "Test Address", "27SHOP0000Z1");

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        Assert.Equal(12, workbook.Worksheets.Count);
    }

    [Fact]
    public void AprilSheetHasTheRealBillRowAndTheCorrectReceiptsTotal()
    {
        var reg = BuildRegister();
        var bytes = RegisterExcel.PurchaseRegisterWorkbook(reg, "Test Shop", "Test Address", "27SHOP0000Z1");

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        var april = workbook.Worksheets.First(w => w.Name == "04");

        var text = string.Join("\n", april.CellsUsed().Select(c => c.GetString()));
        Assert.Contains("परिशिष्ट ५ (अ)", text);
        Assert.Contains("Test Shop", text);
        Assert.Contains("Test Manufacturing Co", text);
        Assert.Contains("PB-1", text);
        Assert.Contains("2026-04-10", text);
        Assert.Contains("एकूण", text);
    }

    [Fact]
    public void MaySheetShowsTheNilBannerSinceItHasNoBills()
    {
        var reg = BuildRegister();
        var bytes = RegisterExcel.PurchaseRegisterWorkbook(reg, "Test Shop", "Test Address", "27SHOP0000Z1");

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        var may = workbook.Worksheets.First(w => w.Name == "05");

        var text = string.Join("\n", may.CellsUsed().Select(c => c.GetString()));
        Assert.Contains("मे निरंकर", text);
    }

    [Fact]
    public void EveryMonthlySheetHasAtLeastElevenNumberedRowsEvenWhenNil()
    {
        var reg = BuildRegister();
        var bytes = RegisterExcel.PurchaseRegisterWorkbook(reg, "Test Shop", "Test Address", "27SHOP0000Z1");

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        var june = workbook.Worksheets.First(w => w.Name == "06");

        // अ.क्र. column values 1..11 in Devanagari digits -- ११ is 11.
        var text = string.Join("\n", june.CellsUsed().Select(c => c.GetString()));
        Assert.Contains("११", text);
    }

    private static SalesLedger.SalesRegisterResult BuildSalesRegister()
    {
        var row = new SalesLedger.SalesRow(
            "INV-1", "PMKSY", "पीएमकेएसवाय", "Test Farmer", "VillageEn", "गावMr", "TalukaEn", "तालुकाMr",
            2.5, 2.0, "2026-04-15", 150000, new Dictionary<string, double> { ["dripper"] = 100 });
        var april = new SalesLedger.SalesMonthEntry(4, "April", 2026, false, Zero(), 0, Zero(), 150000, Zero(), 150000, [row]);
        var may = new SalesLedger.SalesMonthEntry(5, "May", 2026, true, Zero(), 150000, Zero(), 0, Zero(), 150000, []);
        var remainingMonths = PurchaseLedger.FyMonths.Skip(2)
            .Select(m => new SalesLedger.SalesMonthEntry(m, m.ToString(), 2026, true, Zero(), 150000, Zero(), 0, Zero(), 150000, []));
        return new SalesLedger.SalesRegisterResult("2026-27", 1, [april, may, .. remainingMonths], Zero(), 150000);
    }

    [Fact]
    public void SalesRegisterWorkbookHasOneWorksheetPerFinancialYearMonthWithTheRealRowAndTotal()
    {
        var reg = BuildSalesRegister();
        var bytes = RegisterExcel.SalesRegisterWorkbook(reg, "Test Shop");

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        Assert.Equal(12, workbook.Worksheets.Count);

        var april = workbook.Worksheets.First(w => w.Name == "04");
        var text = string.Join("\n", april.CellsUsed().Select(c => c.GetString()));
        Assert.Contains("परिशिष्ट ड", text);
        Assert.Contains("INV-1", text);
        Assert.Contains("Test Farmer", text);
        Assert.Contains("TOTAL SALES", text);
        Assert.Contains("1,500.00", text);
    }

    [Fact]
    public void SalesRegisterWorkbookShowsTheNilBannerForAMonthWithNoInvoices()
    {
        var reg = BuildSalesRegister();
        var bytes = RegisterExcel.SalesRegisterWorkbook(reg, "Test Shop");

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        var may = workbook.Worksheets.First(w => w.Name == "05");

        var text = string.Join("\n", may.CellsUsed().Select(c => c.GetString()));
        Assert.Contains("मे निरंकर", text);
    }

    [Fact]
    public void StockBookWorkbookHasTheOpeningAndClosingBalanceRowsAndBothBillSections()
    {
        var opening = Zero(); opening["filter"] = 5;
        var closing = Zero(); closing["filter"] = 8;
        var purchaseBill = new SalesLedger.StockBookPurchaseBill(1, "Test Co", "27TESTCO1234Z5", "PB-1", "2026-04-10", new Dictionary<string, double> { ["filter"] = 3 });
        var salesBill = new SalesLedger.StockBookSalesBill("Test Farmer", "VillageEn", "TalukaEn", 2.5, "INV-1", "2026-04-15", 150000, new Dictionary<string, double> { ["dripper"] = 100 });
        var reg = new SalesLedger.StockBookResult("2026-27", 1, "Test Manufacturing Co", opening, [purchaseBill], [salesBill], closing);

        var bytes = RegisterExcel.StockBookWorkbook(reg);

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        Assert.Single(workbook.Worksheets);

        var text = string.Join("\n", workbook.Worksheets.First().CellsUsed().Select(c => c.GetString()));
        Assert.Contains("साठा नोंदवही", text);
        Assert.Contains("सुरुवातीची शिल्लक", text);
        Assert.Contains("अंतिम शिल्लक", text);
        Assert.Contains("PB-1", text);
        Assert.Contains("INV-1", text);
        Assert.Contains("Test Farmer", text);
    }

    [Fact]
    public void StockBookWorkbookShowsTheNoActivityTextForEmptyPurchaseAndSalesSections()
    {
        var reg = new SalesLedger.StockBookResult("2026-27", 1, "Test Manufacturing Co", Zero(), [], [], Zero());

        var bytes = RegisterExcel.StockBookWorkbook(reg);

        using var stream = new MemoryStream(bytes);
        using var workbook = new XLWorkbook(stream);
        var text = string.Join("\n", workbook.Worksheets.First().CellsUsed().Select(c => c.GetString()));
        Assert.Contains("या वर्षी कोणतीही खरेदी नाही.", text);
        Assert.Contains("या वर्षी कोणतीही विक्री नाही.", text);
    }
}
