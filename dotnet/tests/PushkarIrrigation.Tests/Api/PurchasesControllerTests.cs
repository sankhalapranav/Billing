using System.Net.Http.Json;
using Microsoft.Extensions.DependencyInjection;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Direct port of the purchase-register cases in backend/tests/test_ledger.py --
/// same scenarios, same expected numbers, cross-checked against the real
/// Python ledger.py (not just reasoned about). The sales-register/stock-book
/// cases from that file aren't ported: they need Invoice/SchemeFile, which
/// this port doesn't have yet (see PORT_STATUS.md). Because there is no
/// Invoice table here, "closing" in every scenario below is opening +
/// receipts only -- exactly what the ported subset can compute.
/// </summary>
public class PurchasesControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public PurchasesControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private const string Fy = "2099-00";
    private const string PrevFy = "2098-99";

    private async Task<int> CreateSupplierAsync(string name = "Ledger Test Supplier")
    {
        var supplier = (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn(name, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!;
        return supplier.Id;
    }

    private async Task<int> CreateCompanyAsync(string name)
    {
        var company = (await (await _client.PostAsJsonAsync(
            "/api/manufacturing-companies",
            new ManufacturingCompanyIn(name, null, null, null, null, null, null, null, null, null, null)
        )).Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;
        return company.Id;
    }

    private async Task<PurchaseOut> CreatePurchaseAsync(
        int supplierId, int companyId, string billNo, string billDate,
        Dictionary<string, double> quantities, string financialYear = Fy)
    {
        var payload = new PurchaseIn(supplierId, companyId, billNo, billDate, financialYear, quantities);
        var response = await _client.PostAsJsonAsync("/api/purchases", payload);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<PurchaseOut>())!;
    }

    private async Task<PurchaseLedger.PurchaseRegisterResult> GetRegisterAsync(int companyId, string financialYear = Fy) =>
        (await _client.GetFromJsonAsync<PurchaseLedger.PurchaseRegisterResult>(
            $"/api/purchases/annexure-5a?companyId={companyId}&financialYear={financialYear}"))!;

    [Fact]
    public async Task RegisterCarriesOpeningBalanceMonthToMonthAndMarksNil()
    {
        var supplierId = await CreateSupplierAsync();
        var companyId = await CreateCompanyAsync("Ledger Test Co A");

        await _client.PutAsJsonAsync("/api/purchases/opening-balance",
            new OpeningBalancesIn(companyId, Fy, new Dictionary<string, double> { ["pvc_pipe"] = 100 }));
        await CreatePurchaseAsync(supplierId, companyId, "PB-1", "2099-04-10", new() { ["pvc_pipe"] = 50 });
        await CreatePurchaseAsync(supplierId, companyId, "PB-2", "2099-06-05", new() { ["pvc_pipe"] = 20 });

        var reg = await GetRegisterAsync(companyId);
        var months = reg.Months.ToDictionary(m => m.NameEn);

        Assert.Equal(100, reg.OpeningBalances["pvc_pipe"]);
        Assert.True(reg.OpeningIsExplicit);

        var april = months["April"];
        Assert.Equal(100, april.Opening["pvc_pipe"]);
        Assert.Equal(50, april.Receipts["pvc_pipe"]);
        Assert.Equal(150, april.Closing["pvc_pipe"]);
        Assert.False(april.IsNil);
        Assert.Contains("one figure of the year", april.CarryForwardText);

        var may = months["May"];
        Assert.True(may.IsNil);
        Assert.Equal(150, may.Opening["pvc_pipe"]);
        Assert.Equal(0, may.Receipts["pvc_pipe"]);
        Assert.Equal(150, may.Closing["pvc_pipe"]);
        Assert.Contains("April closing", may.CarryForwardText);
        Assert.Contains("150", may.CarryForwardText);

        var june = months["June"];
        Assert.Equal(150, june.Opening["pvc_pipe"]);
        Assert.Equal(20, june.Receipts["pvc_pipe"]);
        Assert.Equal(170, june.Closing["pvc_pipe"]);

        Assert.Equal(170, reg.ClosingBalances["pvc_pipe"]);
    }

    [Fact]
    public async Task CorrectingAnEarlierBillMovesEveryLaterBalance()
    {
        var supplierId = await CreateSupplierAsync();
        var companyId = await CreateCompanyAsync("Ledger Test Co B");

        var p1 = await CreatePurchaseAsync(supplierId, companyId, "PB-CORR-1", "2099-04-10", new() { ["lateral"] = 50 });
        await CreatePurchaseAsync(supplierId, companyId, "PB-CORR-2", "2099-06-05", new() { ["lateral"] = 20 });

        var before = await GetRegisterAsync(companyId);
        Assert.Equal(70, before.Months.ToDictionary(m => m.NameEn)["June"].Closing["lateral"]);

        // Correct April's bill from 50 to 80 units directly in the DB --
        // nothing re-typed downstream, same as the Python test.
        using (var scope = _factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var item = db.PurchaseComponentItems.First(i => i.PurchaseId == p1.Id);
            item.Quantity = 80;
            db.SaveChanges();
        }

        var after = await GetRegisterAsync(companyId);
        var monthsAfter = after.Months.ToDictionary(m => m.NameEn);
        Assert.Equal(80, monthsAfter["April"].Closing["lateral"]);
        Assert.Equal(80, monthsAfter["May"].Opening["lateral"]);
        Assert.Equal(80, monthsAfter["June"].Opening["lateral"]);
        Assert.Equal(100, monthsAfter["June"].Closing["lateral"]); // 80 + 20, moved automatically
    }

    [Fact]
    public async Task CarryForwardTextReadsNothingForATrulyNilMonth()
    {
        var companyId = await CreateCompanyAsync("Ledger Test Co C");
        var reg = await GetRegisterAsync(companyId);
        var may = reg.Months.ToDictionary(m => m.NameEn)["May"];
        Assert.Contains("nothing", may.CarryForwardText);
    }

    [Fact]
    public async Task OpeningBalanceAutoCarriesFromPreviousFinancialYearWhenNotTyped()
    {
        var supplierId = await CreateSupplierAsync();
        var companyId = await CreateCompanyAsync("Ledger Test Co D");

        // Previous FY: no explicit opening typed, just a purchase -> closing = 45.
        await CreatePurchaseAsync(supplierId, companyId, "PB-PREV-1", "2098-04-05", new() { ["dripper"] = 45 }, PrevFy);

        var prevReg = await GetRegisterAsync(companyId, PrevFy);
        Assert.Equal(45, prevReg.ClosingBalances["dripper"]);

        var ob = await _client.GetFromJsonAsync<OpeningBalancesOut>(
            $"/api/purchases/opening-balance?companyId={companyId}&financialYear={Fy}");
        Assert.Equal(45, ob!.Quantities["dripper"]);
        Assert.False(ob.IsExplicit);

        await CreatePurchaseAsync(supplierId, companyId, "PB-NEXT-1", "2099-04-05", new() { ["dripper"] = 10 }, Fy);
        var reg = await GetRegisterAsync(companyId, Fy);
        Assert.Equal(45, reg.OpeningBalances["dripper"]);
        Assert.False(reg.OpeningIsExplicit);
        Assert.Equal(55, reg.Months[0].Closing["dripper"]);
    }

    [Fact]
    public async Task GstrFilingRoundTrips()
    {
        var companyId = await CreateCompanyAsync("Ledger Test Co E");

        var initial = await _client.GetFromJsonAsync<GstrFilingOut>(
            $"/api/purchases/gstr-filing?companyId={companyId}&financialYear={Fy}&month=4");
        Assert.Null(initial!.Gstr3bFiledOn);

        var putResponse = await _client.PutAsJsonAsync("/api/purchases/gstr-filing",
            new GstrFilingIn(companyId, Fy, 4, "2099-05-15", "2099-05-18"));
        putResponse.EnsureSuccessStatusCode();
        var updated = (await putResponse.Content.ReadFromJsonAsync<GstrFilingOut>())!;
        Assert.Equal("2099-05-15", updated.Gstr3bFiledOn);
        Assert.Equal("2099-05-18", updated.Gstr1FiledOn);

        var fetched = await _client.GetFromJsonAsync<GstrFilingOut>(
            $"/api/purchases/gstr-filing?companyId={companyId}&financialYear={Fy}&month=4");
        Assert.Equal("2099-05-15", fetched!.Gstr3bFiledOn);
    }

    [Fact]
    public async Task SupplierCreateAndSearchRoundTrip()
    {
        await CreateSupplierAsync("Findable Supplier Co");
        await CreateSupplierAsync("Someone Else Co");

        var found = await _client.GetFromJsonAsync<List<SupplierOut>>("/api/suppliers?search=Findable");
        Assert.Single(found!);
        Assert.Equal("Findable Supplier Co", found![0].Name);
    }

    [Fact]
    public async Task Annexure5APdfReturnsARealTwelveMonthPdf()
    {
        var supplierId = await CreateSupplierAsync();
        var companyId = await CreateCompanyAsync("Ledger Test Co PDF");
        await CreatePurchaseAsync(supplierId, companyId, "PB-PDF-1", "2099-04-10", new() { ["pvc_pipe"] = 50 });

        var response = await _client.GetAsync($"/api/purchases/annexure-5a/pdf?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 2000, "12 month-pages should produce a substantial PDF");
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Fact]
    public async Task Annexure5AXlsxReturnsARealTwelveSheetWorkbookWithTheRealBillOnItsMonth()
    {
        var supplierId = await CreateSupplierAsync();
        var companyId = await CreateCompanyAsync("Ledger Test Co XLSX");
        await CreatePurchaseAsync(supplierId, companyId, "PB-XLSX-1", "2099-04-10", new() { ["pvc_pipe"] = 50 });

        var response = await _client.GetAsync($"/api/purchases/annexure-5a/xlsx?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        using var stream = new MemoryStream(bytes);
        using var workbook = new ClosedXML.Excel.XLWorkbook(stream);
        Assert.Equal(12, workbook.Worksheets.Count);

        var april = workbook.Worksheets.First(w => w.Name == "04");
        var text = string.Join("\n", april.CellsUsed().Select(c => c.GetString()));
        Assert.Contains("PB-XLSX-1", text);
    }
}
