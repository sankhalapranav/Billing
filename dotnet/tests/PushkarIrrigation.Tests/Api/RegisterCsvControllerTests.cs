using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Wire-level tests for the CSV export/import endpoints added to
/// PurchasesController/SalesController/StockController -- port of the
/// CSV-shaped cases in backend/tests (register_csv export/import),
/// re-verified against this port's own PurchaseLedger/SalesLedger
/// figures rather than assumed.
/// </summary>
public class RegisterCsvControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public RegisterCsvControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private const string Fy = "2099-01";

    private async Task<int> CreateSupplierAsync(string name = "CSV Test Supplier")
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

    [Fact]
    public async Task PurchaseRegisterCsvExportContainsTheRealBillsAndSupplierName()
    {
        var supplierId = await CreateSupplierAsync("Exported Supplier Co");
        var companyId = await CreateCompanyAsync("CSV Export Co A");
        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(
            supplierId, companyId, "PB-CSV-1", "2099-04-10", Fy, new Dictionary<string, double> { ["pvc_pipe"] = 25 }));

        var response = await _client.GetAsync($"/api/purchases/annexure-5a/csv?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("text/csv", response.Content.Headers.ContentType!.MediaType);

        var csv = await response.Content.ReadAsStringAsync();
        Assert.Contains("bill_no,bill_date,supplier", csv);
        Assert.Contains("PB-CSV-1", csv);
        Assert.Contains("Exported Supplier Co", csv);
        Assert.Contains("25", csv);
    }

    [Fact]
    public async Task ImportingAPurchaseCsvCreatesOneComponentPurchasePerRow()
    {
        var supplierId = await CreateSupplierAsync("Import Supplier Co");
        var companyId = await CreateCompanyAsync("CSV Import Co A");
        const string csvContent = "bill_no,bill_date,pvc_pipe,lateral\nPB-IMP-1,2099-04-10,10,0\nPB-IMP-2,2099-05-05,0,20\n";

        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent(System.Text.Encoding.UTF8.GetBytes(csvContent)), "file", "import.csv" },
        };
        var response = await _client.PostAsync(
            $"/api/purchases/annexure-5a/import?companyId={companyId}&supplierId={supplierId}&financialYear={Fy}", content);
        response.EnsureSuccessStatusCode();
        var result = (await response.Content.ReadFromJsonAsync<PurchaseImportResultOut>())!;

        Assert.Equal(2, result.Created);
        Assert.Equal(0, result.SkippedDuplicates);
        Assert.Equal(2, result.TotalRows);

        var reg = await _client.GetFromJsonAsync<PushkarIrrigation.Data.PurchaseLedger.PurchaseRegisterResult>(
            $"/api/purchases/annexure-5a?companyId={companyId}&financialYear={Fy}");
        var months = reg!.Months.ToDictionary(m => m.NameEn);
        Assert.Equal(10, months["April"].Receipts["pvc_pipe"]);
        Assert.Equal(20, months["May"].Receipts["lateral"]);
    }

    [Fact]
    public async Task ReimportingTheSameBillNoIsSkippedNotDuplicated()
    {
        var supplierId = await CreateSupplierAsync("Reimport Supplier Co");
        var companyId = await CreateCompanyAsync("CSV Import Co B");
        const string csvContent = "bill_no,bill_date,pvc_pipe\nPB-DUP-1,2099-04-10,10\n";

        async Task<PurchaseImportResultOut> ImportOnceAsync()
        {
            using var content = new MultipartFormDataContent
            {
                { new ByteArrayContent(System.Text.Encoding.UTF8.GetBytes(csvContent)), "file", "import.csv" },
            };
            var response = await _client.PostAsync(
                $"/api/purchases/annexure-5a/import?companyId={companyId}&supplierId={supplierId}&financialYear={Fy}", content);
            response.EnsureSuccessStatusCode();
            return (await response.Content.ReadFromJsonAsync<PurchaseImportResultOut>())!;
        }

        var first = await ImportOnceAsync();
        Assert.Equal(1, first.Created);
        Assert.Equal(0, first.SkippedDuplicates);

        var second = await ImportOnceAsync();
        Assert.Equal(0, second.Created);
        Assert.Equal(1, second.SkippedDuplicates);

        var purchases = await _client.GetFromJsonAsync<List<PurchaseOut>>($"/api/purchases?financialYear={Fy}&companyId={companyId}");
        Assert.Single(purchases!, p => p.BillNo == "PB-DUP-1");
    }

    [Fact]
    public async Task ImportingAMalformedCsvReturnsA400WithAHelpfulMessage()
    {
        var supplierId = await CreateSupplierAsync("Malformed Supplier Co");
        var companyId = await CreateCompanyAsync("CSV Import Co C");
        const string csvContent = "bill_no,pvc_pipe\nPB-1,10\n";

        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent(System.Text.Encoding.UTF8.GetBytes(csvContent)), "file", "bad.csv" },
        };
        var response = await _client.PostAsync(
            $"/api/purchases/annexure-5a/import?companyId={companyId}&supplierId={supplierId}&financialYear={Fy}", content);

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        var message = await response.Content.ReadAsStringAsync();
        Assert.Contains("bill_date", message);
    }

    [Fact]
    public async Task ImportingAgainstAnUnknownSupplierReturns404()
    {
        var companyId = await CreateCompanyAsync("CSV Import Co D");
        const string csvContent = "bill_no,bill_date\nPB-1,2099-04-10\n";

        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent(System.Text.Encoding.UTF8.GetBytes(csvContent)), "file", "import.csv" },
        };
        var response = await _client.PostAsync(
            $"/api/purchases/annexure-5a/import?companyId={companyId}&supplierId=999999&financialYear={Fy}", content);

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task StockBookCsvExportHasAnOpeningAndAClosingRow()
    {
        var companyId = await CreateCompanyAsync("CSV Stock Co");
        var response = await _client.GetAsync($"/api/stock/book/csv?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("text/csv", response.Content.Headers.ContentType!.MediaType);

        var csv = await response.Content.ReadAsStringAsync();
        Assert.Contains("Opening balance", csv);
        Assert.Contains("Closing balance", csv);
    }

    [Fact]
    public async Task SalesRegisterCsvExportReturnsAHeaderRowEvenWithNoInvoices()
    {
        var response = await _client.GetAsync($"/api/sales/annexure-d/csv?financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("text/csv", response.Content.Headers.ContentType!.MediaType);

        var csv = await response.Content.ReadAsStringAsync();
        Assert.Contains("invoice_number,bill_date,farmer_name", csv);
    }

    [Fact]
    public async Task SalesRegisterXlsxExportReturnsARealTwelveSheetWorkbook()
    {
        var response = await _client.GetAsync($"/api/sales/annexure-d/xlsx?financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        using var stream = new MemoryStream(bytes);
        using var workbook = new ClosedXML.Excel.XLWorkbook(stream);
        Assert.Equal(12, workbook.Worksheets.Count);
    }

    [Fact]
    public async Task StockBookXlsxExportHasTheOpeningAndClosingBalanceRows()
    {
        var companyId = await CreateCompanyAsync("XLSX Stock Co");
        var response = await _client.GetAsync($"/api/stock/book/xlsx?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        using var stream = new MemoryStream(bytes);
        using var workbook = new ClosedXML.Excel.XLWorkbook(stream);
        var text = string.Join("\n", workbook.Worksheets.First().CellsUsed().Select(c => c.GetString()));
        Assert.Contains("सुरुवातीची शिल्लक", text);
        Assert.Contains("अंतिम शिल्लक", text);
    }
}
