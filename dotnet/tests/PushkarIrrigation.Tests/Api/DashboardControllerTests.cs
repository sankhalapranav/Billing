using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Wave P -- the customer's own full-architecture spec's work-pending
/// dashboard board (pending-by-stage counts + financial summary) via
/// GET /api/dashboard/board (DashboardLedger). Proves a case actually
/// shows up under its own stage, that a closed case never counts as
/// pending, and that the financial summary reflects real
/// invoiced/paid/outstanding totals.
/// </summary>
public class DashboardControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public DashboardControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private async Task<(int farmerId, int schemeFileId)> CreateSchemeFileAsync(string farmerName)
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(farmerName, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmer.Id, schemes.Single(s => s.Code == "POCRA").Id)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        return (farmer.Id, schemeFile.Id);
    }

    [Fact]
    public async Task StageCountsIncludeEveryStageExceptCaseClosed()
    {
        var board = await _client.GetFromJsonAsync<DashboardBoardOut>("/api/dashboard/board");

        Assert.Equal(CaseStages.Ordered.Count - 1, board!.StageCounts.Count);
        Assert.DoesNotContain(board.StageCounts, s => s.Stage == CaseStages.CaseClosed);
    }

    [Fact]
    public async Task ANewSchemeFileCountsUnderQuotationPrepared()
    {
        var before = await _client.GetFromJsonAsync<DashboardBoardOut>("/api/dashboard/board");
        var beforeCount = before!.StageCounts.Single(s => s.Stage == CaseStages.QuotationPrepared).Count;

        await CreateSchemeFileAsync("Dashboard Test Farmer 1");

        var after = await _client.GetFromJsonAsync<DashboardBoardOut>("/api/dashboard/board");
        var afterCount = after!.StageCounts.Single(s => s.Stage == CaseStages.QuotationPrepared).Count;

        Assert.Equal(beforeCount + 1, afterCount);
    }

    [Fact]
    public async Task FinancialSummaryReflectsInvoicedPaidAndOutstanding()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Dashboard Financial Farmer", null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;

        var before = await _client.GetFromJsonAsync<DashboardBoardOut>("/api/dashboard/board");

        var quotationPayload = new QuotationIn(
            null, null, farmer.Id, "2026-09-21", null, null, null, null, 0, 0, 0, 0, 0,
            Items: [new QuotationItemIn(null, "Dashboard item", 1, "No.", 100_00)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload)).Content.ReadFromJsonAsync<QuotationOut>())!;
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null)).Content.ReadFromJsonAsync<InvoiceOut>())!;
        await _client.PostAsJsonAsync($"/api/invoices/{invoice.Id}/payments", new PaymentIn(4000, "Cash", null, null));

        var after = await _client.GetFromJsonAsync<DashboardBoardOut>("/api/dashboard/board");

        Assert.Equal(before!.Financials.TotalInvoicedPaise + 100_00, after!.Financials.TotalInvoicedPaise);
        Assert.Equal(before.Financials.TotalPaidPaise + 4000, after.Financials.TotalPaidPaise);
        Assert.Equal(before.Financials.TotalOutstandingPaise + 100_00 - 4000, after.Financials.TotalOutstandingPaise);
    }
}
