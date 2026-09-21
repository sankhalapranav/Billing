using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of app/routers/reports.py's JSON slice -- sales/purchase/
/// farmers/quotations/scheme/design-materials. Stock report isn't
/// ported (see ReportsController's own doc comment).
/// </summary>
public class ReportsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public ReportsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    [Fact]
    public async Task QuotationsReportFiltersByStatusAndDateRange()
    {
        var farmerId = await CreateFarmerAsync("Reports Test Farmer");

        var early = new QuotationIn(null, null, farmerId, "2050-01-10", null, null, null, null, 0, 0, 0, 0, 0, []);
        var late = new QuotationIn(null, null, farmerId, "2050-06-10", null, null, null, null, 0, 0, 0, 0, 0, []);
        await _client.PostAsJsonAsync("/api/quotations", early);
        await _client.PostAsJsonAsync("/api/quotations", late);

        var all = await _client.GetFromJsonAsync<List<QuotationsReportRow>>("/api/reports/quotations");
        Assert.Equal(2, all!.Count(q => q.Date is "2050-01-10" or "2050-06-10"));

        var ranged = await _client.GetFromJsonAsync<List<QuotationsReportRow>>(
            "/api/reports/quotations?dateFrom=2050-03-01&dateTo=2050-12-31");
        Assert.Contains(ranged!, q => q.Date == "2050-06-10");
        Assert.DoesNotContain(ranged!, q => q.Date == "2050-01-10");

        var byStatus = await _client.GetFromJsonAsync<List<QuotationsReportRow>>("/api/reports/quotations?status=open");
        Assert.Contains(byStatus!, q => q.Date == "2050-01-10");
    }

    [Fact]
    public async Task FarmersReportListsAFarmerWithNoVillage()
    {
        // The full location-master seed (44,595 villages) is
        // deliberately skipped in tests for speed (see SeedData.Seed's
        // own doc comment), so this exercises the unfiltered path and
        // row shape rather than the villageId filter itself.
        await CreateFarmerAsync("Report Farmer With No Village");

        var rows = await _client.GetFromJsonAsync<List<FarmersReportRow>>("/api/reports/farmers");
        Assert.Contains(rows!, r => r.Name == "Report Farmer With No Village" && r.Village == "");
    }

    [Fact]
    public async Task SalesReportReflectsAConvertedInvoice()
    {
        var farmerId = await CreateFarmerAsync("Sales Report Api Test Farmer");
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations",
            new QuotationIn(null, null, farmerId, "2051-02-01", null, null, null, null, 0, 0, 0, 0, 0,
                [new QuotationItemIn(null, "Item", 1, "No.", 50000)])))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null))
            .Content.ReadFromJsonAsync<InvoiceOut>())!;

        var rows = await _client.GetFromJsonAsync<List<SalesReportRow>>("/api/reports/sales");
        var row = rows!.Single(r => r.InvoiceNumber == invoice.InvoiceNumber);
        Assert.Equal("Sales Report Api Test Farmer", row.FarmerName);
        Assert.Equal(500m, row.TotalRupees);
    }

    [Fact]
    public async Task PurchaseReportReflectsARealPurchase()
    {
        var supplier = (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn("Reports Test Supplier", null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!;
        await _client.PostAsJsonAsync("/api/purchases",
            new PurchaseIn(supplier.Id, null, "RPT-1", "2051-03-01", "2050-51", new() { ["pvc_pipe"] = 10 }));

        var rows = await _client.GetFromJsonAsync<List<PurchaseReportRow>>("/api/reports/purchase?dateFrom=2051-01-01&dateTo=2051-12-31");
        Assert.Contains(rows!, r => r.BillNo == "RPT-1" && r.SupplierName == "Reports Test Supplier");
    }

    [Fact]
    public async Task SchemeReportReturnsTheSameShapeAsTheDashboard()
    {
        var schemeId = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!.Single(s => s.Code == "POCRA").Id;

        var dashboard = await _client.GetFromJsonAsync<SchemeDashboardOut>($"/api/schemes/{schemeId}/dashboard");
        var report = await _client.GetFromJsonAsync<SchemeDashboardOut>($"/api/reports/scheme?schemeId={schemeId}");

        Assert.Equal(dashboard!.FilesCount, report!.FilesCount);
    }

    [Fact]
    public async Task DesignMaterialsReportListsBoqItemsLinkedToTheDesign()
    {
        var farmerId = await CreateFarmerAsync("Design Materials Report Farmer");
        var schemeId = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!.Single(s => s.Code == "POCRA").Id;
        var file = (await (await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: 1.21, RowSpacingM: 1.2, PlantSpacingM: 0.6)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var design = (await (await _client.PostAsJsonAsync($"/api/scheme-files/{file.Id}/design", new DesignIn()))
            .Content.ReadFromJsonAsync<DesignOut>())!;
        await _client.PostAsync($"/api/designs/{design.Id}/recalculate", null);
        await _client.PostAsync($"/api/scheme-files/{file.Id}/boq/use-calculated", null);

        var rows = await _client.GetFromJsonAsync<List<DesignMaterialsReportRow>>($"/api/reports/design-materials?designId={design.Id}");
        Assert.NotEmpty(rows!);
        Assert.Contains(rows!, r => r.Name == "Lateral");
    }

    [Fact]
    public async Task SalesReportWithFormatCsvReturnsTextCsvWithHeaderRow()
    {
        var farmerId = await CreateFarmerAsync("Csv Sales Report Farmer");
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations",
            new QuotationIn(null, null, farmerId, "2052-02-01", null, null, null, null, 0, 0, 0, 0, 0,
                [new QuotationItemIn(null, "Item", 1, "No.", 50000)])))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null))
            .Content.ReadFromJsonAsync<InvoiceOut>())!;

        var response = await _client.GetAsync("/api/reports/sales?format=csv");
        Assert.Equal("text/csv", response.Content.Headers.ContentType!.MediaType);

        var csv = await response.Content.ReadAsStringAsync();
        var lines = csv.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        Assert.Equal("InvoiceNumber,Date,FarmerName,TotalRupees", lines[0]);
        Assert.Contains(lines, l => l.StartsWith(invoice.InvoiceNumber) && l.Contains("Csv Sales Report Farmer"));
    }

    [Fact]
    public async Task FarmersReportWithFormatCsvReturnsTextCsvWithHeaderRow()
    {
        await CreateFarmerAsync("Csv Farmers Report Farmer");

        var response = await _client.GetAsync("/api/reports/farmers?format=csv");
        Assert.Equal("text/csv", response.Content.Headers.ContentType!.MediaType);

        var csv = await response.Content.ReadAsStringAsync();
        var lines = csv.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        Assert.Equal("Name,Mobile,Village", lines[0]);
        Assert.Contains(lines, l => l.StartsWith("Csv Farmers Report Farmer"));
    }
}
