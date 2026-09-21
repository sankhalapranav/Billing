using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Direct port of the router-level cases in backend/tests/
/// test_quotation_file_expense.py -- the same real HTTP round trip
/// (create farmer -> create quotation -> fetch -> update), not just the
/// engine math in isolation (QuotationEngineTests already covers that).
/// Plus the Quotation PDF endpoint (English-only, see
/// QuotationDocument's own doc comment).
/// </summary>
public class QuotationsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public QuotationsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<FarmerOut> CreateFarmerAsync(string name, string mobile)
    {
        var response = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, mobile, null, null, null));
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<FarmerOut>())!;
    }

    [Fact]
    public async Task CreateAndFetchRoundTripFileExpenseAndDeposit()
    {
        var farmer = await CreateFarmerAsync("Deposit Test Farmer", "9888800099");

        var payload = new QuotationIn(
            SchemeFileId: null, SchemeId: null, FarmerId: farmer.Id, Date: "2026-09-20",
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0,
            FileExpensePaise: 50000, AmountDepositedPaise: 20000,
            Items: [new QuotationItemIn(null, "Test item", 1, "No.", 100000)]
        );
        var createResponse = await _client.PostAsJsonAsync("/api/quotations", payload);
        createResponse.EnsureSuccessStatusCode();
        var quote = (await createResponse.Content.ReadFromJsonAsync<QuotationOut>())!;

        Assert.Equal(50000, quote.FileExpensePaise);
        Assert.Equal(20000, quote.AmountDepositedPaise);
        // subtotal 1,00,000 + 2.5% + 2.5% = 1,05,000; no subsidy; + file expense
        Assert.Equal(105000, quote.GrandTotalPaise);
        Assert.Equal(105000 + 50000, quote.FarmerPayablePaise);

        var fetched = (await _client.GetFromJsonAsync<QuotationOut>($"/api/quotations/{quote.Id}"))!;
        Assert.Equal(50000, fetched.FileExpensePaise);
        Assert.Equal(20000, fetched.AmountDepositedPaise);
    }

    [Fact]
    public async Task UpdateCanChangeFileExpenseAndRecomputes()
    {
        var farmer = await CreateFarmerAsync("Update Deposit Farmer", "9888800098");

        var createPayload = new QuotationIn(
            null, null, farmer.Id, "2026-09-20", null, null, null, null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(null, "Item", 1, "No.", 10000)]
        );
        var created = (await (await _client.PostAsJsonAsync("/api/quotations", createPayload)).Content.ReadFromJsonAsync<QuotationOut>())!;
        Assert.Equal(10000, created.FarmerPayablePaise);

        var updatePayload = createPayload with { FileExpensePaise = 30000, AmountDepositedPaise = 5000 };
        var updateResponse = await _client.PutAsJsonAsync($"/api/quotations/{created.Id}", updatePayload);
        updateResponse.EnsureSuccessStatusCode();
        var updated = (await updateResponse.Content.ReadFromJsonAsync<QuotationOut>())!;

        Assert.Equal(40000, updated.FarmerPayablePaise);
        Assert.Equal(5000, updated.AmountDepositedPaise);
    }

    [Fact]
    public async Task QuotationItemCanReferenceARealSeededProduct()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe75 = categories!.First(c => c.Name == "Pipe").Products.First(p => p.SizeSpec == "75mm X 4 KG");
        var farmer = await CreateFarmerAsync("Product Link Farmer", "9888800094");

        var payload = new QuotationIn(
            null, null, farmer.Id, "2026-09-20", null, null, null, null,
            0, 0, 0, 0, 0,
            Items: [new QuotationItemIn(pipe75.Id, "Main line pipe", 10, "m", pipe75.DefaultRatePaise)]
        );
        var response = await _client.PostAsJsonAsync("/api/quotations", payload);
        response.EnsureSuccessStatusCode();
        var quote = (await response.Content.ReadFromJsonAsync<QuotationOut>())!;

        Assert.Equal(pipe75.Id, quote.Items[0].ProductId);
        Assert.Equal(10 * pipe75.DefaultRatePaise, quote.SubtotalPaise);
    }

    [Fact]
    public async Task QuotationNumberFollowsPrefixFinancialYearSequenceFormat()
    {
        var farmer = await CreateFarmerAsync("Numbering Test Farmer", "9888800097");
        var payload = new QuotationIn(
            null, null, farmer.Id, "2026-09-20", null, null, null, null,
            0, 0, 0, 0, 0,
            Items: [new QuotationItemIn(null, "Item", 1, "No.", 1000)]
        );
        var quote = (await (await _client.PostAsJsonAsync("/api/quotations", payload)).Content.ReadFromJsonAsync<QuotationOut>())!;

        // "{prefix}/{fy}/{seq:0000}" -- e.g. "PSH/2026-27/0001", same
        // format as the Python backend's numbering.py::next_quotation_number.
        Assert.Matches(@"^[A-Za-z]+/\d{4}-\d{2}/\d{4}$", quote.QuotationNumber);
    }

    /// <summary>
    /// Party & Bank Details and per-item Size/Discount% -- genuinely new
    /// fields vs. the Python original (see Quotation.cs's own doc
    /// comment), matching the reference recording's own quotation form.
    /// </summary>
    [Fact]
    public async Task CreateAndFetchRoundTripBankDetailsAndItemDiscount()
    {
        var farmer = await CreateFarmerAsync("Bank Details Farmer", "9888800096");
        var payload = new QuotationIn(
            null, null, farmer.Id, "2026-09-20", null, null, null, null,
            0, 0, 0, 0, 0,
            Items: [new QuotationItemIn(null, "Lateral", 100, "m", 1000, SizeSpec: "12mm X 4 X 40cm X 2 Class", DiscountPct: 10)],
            ApplicationId: "APP-2026-001",
            BankName: "Bank of Maharashtra", BankBranch: "Jamner", BankAccountNo: "1234567890", BankIfscCode: "MAHB0001234"
        );
        var created = (await (await _client.PostAsJsonAsync("/api/quotations", payload)).Content.ReadFromJsonAsync<QuotationOut>())!;

        Assert.Equal("APP-2026-001", created.ApplicationId);
        Assert.Equal("Bank of Maharashtra", created.BankName);
        Assert.Equal("MAHB0001234", created.BankIfscCode);
        // 100 x 1000 paise x (1 - 10%) = 90,000 paise.
        Assert.Equal(90_000, created.SubtotalPaise);
        Assert.Equal("12mm X 4 X 40cm X 2 Class", created.Items[0].SizeSpec);
        Assert.Equal(10, created.Items[0].DiscountPct);

        var fetched = (await _client.GetFromJsonAsync<QuotationOut>($"/api/quotations/{created.Id}"))!;
        Assert.Equal("Jamner", fetched.BankBranch);
        Assert.Equal(90_000, fetched.Items[0].AmountPaise);
    }

    [Fact]
    public async Task QuotationPdfGeneratesARealPdf()
    {
        var farmer = await CreateFarmerAsync("Quotation PDF Farmer", "9888800095");
        var payload = new QuotationIn(
            null, null, farmer.Id, "2026-09-20", null, "1.20 x 0.60 m", null, 1.21,
            2.5, 2.5, 80, 0, 0,
            Items: [new QuotationItemIn(null, "Lateral", 10083, "m", 1250)]
        );
        var quote = (await (await _client.PostAsJsonAsync("/api/quotations", payload)).Content.ReadFromJsonAsync<QuotationOut>())!;

        var response = await _client.GetAsync($"/api/quotations/{quote.Id}/quotation.pdf");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 500, "PDF should be a real, non-trivial document, not an empty stub");
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Fact]
    public async Task QuotationPdfForUnknownQuotationReturns404()
    {
        var response = await _client.GetAsync("/api/quotations/999999/quotation.pdf");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task MaterialsByAreaReturnsPipeLateralAndValveLines()
    {
        // 1.21 ha / 1.20x0.60 m is the same worked example
        // DesignEngineTests/DesignsControllerTests already cross-check.
        var items = await _client.GetFromJsonAsync<List<QuotationItemIn>>(
            "/api/quotations/materials-by-area?areaHa=1.21&lateralSpacing=1.20x0.60");

        Assert.NotEmpty(items!);
        Assert.Contains(items!, i => i.Description.StartsWith("Main / Sub Main Line"));
        Assert.Contains(items!, i => i.Description.StartsWith("Lateral"));
    }

    [Fact]
    public async Task MaterialsByAreaWithInvalidLateralSpacingReturns400()
    {
        var response = await _client.GetAsync("/api/quotations/materials-by-area?areaHa=1.21&lateralSpacing=bogus");
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    private static QuotationIn SimpleQuotationPayload(int farmerId, long ratePaise = 1000, int? schemeFileId = null, int? schemeId = null) => new(
        SchemeFileId: schemeFileId, SchemeId: schemeId, FarmerId: farmerId, Date: "2026-09-21",
        CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
        CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
        Items: [new QuotationItemIn(null, "Item", 10, "No.", ratePaise)]
    );

    /// <summary>
    /// Wave L -- "V1 -> V2 -> V3" quotation history and the "once
    /// customer is fixed, rates are locked" rule. A fresh quotation
    /// starts unlocked at version 1; PUT keeps working on it exactly as
    /// UpdateCanChangeFileExpenseAndRecomputes above already proves.
    /// These cover what happens once it's locked.
    /// </summary>
    [Fact]
    public async Task UpdateOnALockedQuotationReturnsConflict()
    {
        var farmer = await CreateFarmerAsync("Lock Test Farmer 1", "9888800093");
        var quote = (await (await _client.PostAsJsonAsync("/api/quotations", SimpleQuotationPayload(farmer.Id)))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-order", null);

        var response = await _client.PutAsJsonAsync($"/api/quotations/{quote.Id}", SimpleQuotationPayload(farmer.Id, 2000));
        Assert.Equal(System.Net.HttpStatusCode.Conflict, response.StatusCode);
    }

    [Fact]
    public async Task NewVersionOnALockedQuotationCreatesAnUnlockedV2WithTheOldNumbersUntouched()
    {
        var farmer = await CreateFarmerAsync("Lock Test Farmer 2", "9888800092");
        var quote = (await (await _client.PostAsJsonAsync("/api/quotations", SimpleQuotationPayload(farmer.Id, 1000)))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-order", null);

        var response = await _client.PostAsJsonAsync($"/api/quotations/{quote.Id}/new-version", SimpleQuotationPayload(farmer.Id, 1500));
        response.EnsureSuccessStatusCode();
        var v2 = (await response.Content.ReadFromJsonAsync<QuotationOut>())!;

        Assert.Equal(2, v2.VersionNumber);
        Assert.False(v2.IsLocked);
        Assert.Equal(quote.Id, v2.RootQuotationId);
        Assert.Equal(15000, v2.SubtotalPaise);

        var v1 = await _client.GetFromJsonAsync<QuotationOut>($"/api/quotations/{quote.Id}");
        Assert.Equal(v2.Id, v1!.SupersededByQuotationId);
        Assert.Equal(10000, v1.SubtotalPaise);
    }

    [Fact]
    public async Task VersionsEndpointReturnsTheWholeChainOldestFirst()
    {
        var farmer = await CreateFarmerAsync("Lock Test Farmer 3", "9888800091");
        var v1 = (await (await _client.PostAsJsonAsync("/api/quotations", SimpleQuotationPayload(farmer.Id)))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        await _client.PostAsync($"/api/quotations/{v1.Id}/convert-to-order", null);
        var v2 = (await (await _client.PostAsJsonAsync($"/api/quotations/{v1.Id}/new-version", SimpleQuotationPayload(farmer.Id, 1500)))
            .Content.ReadFromJsonAsync<QuotationOut>())!;

        var history = (await _client.GetFromJsonAsync<List<QuotationOut>>($"/api/quotations/{v2.Id}/versions"))!;

        Assert.Equal([1, 2], history.Select(q => q.VersionNumber));
        Assert.Equal(v1.Id, history[0].Id);
        Assert.Equal(v2.Id, history[1].Id);
    }

    [Fact]
    public async Task NewVersionOnAnUnknownQuotationReturnsNotFound()
    {
        var farmer = await CreateFarmerAsync("Lock Test Farmer 4", "9888800090");
        var response = await _client.PostAsJsonAsync("/api/quotations/999999/new-version", SimpleQuotationPayload(farmer.Id));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
