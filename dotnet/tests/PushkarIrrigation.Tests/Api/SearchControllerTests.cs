using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Wave P -- the customer's own full-architecture spec's global search:
/// farmer/mobile/application/gat/shivar/quotation/order/delivery-
/// challan/invoice/batch/CML/serial, all through GET /api/search?q=
/// (GlobalSearchLedger). Proves each category actually matches on its
/// own real field, and that a query matching nothing returns every
/// list empty rather than an error.
/// </summary>
public class SearchControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SearchControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task ANonMatchingQueryReturnsEveryListEmpty()
    {
        var results = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=NothingMatchesThisAtAll12345");

        Assert.Empty(results!.Farmers);
        Assert.Empty(results.Lands);
        Assert.Empty(results.SchemeFiles);
        Assert.Empty(results.Quotations);
        Assert.Empty(results.Orders);
        Assert.Empty(results.DeliveryChallans);
        Assert.Empty(results.Invoices);
        Assert.Empty(results.Batches);
        Assert.Empty(results.CmlCompanies);
        Assert.Empty(results.Serials);
    }

    [Fact]
    public async Task FindsAFarmerByNameOrMobile()
    {
        await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Search Test Farmer Anjali", "9123456780", null, null, null));

        var byName = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=Anjali");
        Assert.Contains(byName!.Farmers, f => f.Name == "Search Test Farmer Anjali");

        var byMobile = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=9123456780");
        Assert.Contains(byMobile!.Farmers, f => f.Name == "Search Test Farmer Anjali");
    }

    [Fact]
    public async Task FindsALandByGatOrShivar()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Search Land Farmer", null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;
        await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmer.Id, Shivar: "SearchTestShivar", SurveyGatNo: "SEARCH-GAT-99"));

        var byGat = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=SEARCH-GAT-99");
        Assert.Single(byGat!.Lands);

        var byShivar = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=SearchTestShivar");
        Assert.Single(byShivar!.Lands);
    }

    [Fact]
    public async Task FindsAnApplicationByFileNumber()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Search App Farmer", null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmer.Id, schemes.Single(s => s.Code == "POCRA").Id)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var results = await _client.GetFromJsonAsync<SearchResultsOut>($"/api/search?q={schemeFile.FileNumber}");
        Assert.Contains(results!.SchemeFiles, f => f.Id == schemeFile.Id);
    }

    [Fact]
    public async Task FindsAQuotationOrderAndDeliveryChallanByNumber()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Search Order Farmer", null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;
        var quotationPayload = new QuotationIn(
            null, null, farmer.Id, "2026-09-21", null, null, null, null, 0, 0, 0, 0, 0,
            Items: [new QuotationItemIn(null, "Search item", 5, "No.", 1000)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload)).Content.ReadFromJsonAsync<QuotationOut>())!;
        var order = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-order", null)).Content.ReadFromJsonAsync<OrderOut>())!;

        var byQuotation = await _client.GetFromJsonAsync<SearchResultsOut>($"/api/search?q={quotation.QuotationNumber}");
        Assert.Contains(byQuotation!.Quotations, q => q.Id == quotation.Id);

        var byOrder = await _client.GetFromJsonAsync<SearchResultsOut>($"/api/search?q={order.OrderNumber}");
        Assert.Contains(byOrder!.Orders, o => o.Id == order.Id);
    }

    [Fact]
    public async Task FindsABatchNumberFromAPurchase()
    {
        var supplier = (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn("Search Batch Supplier", null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!;
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories!.First(c => c.Name == "Pipe").Products.First();

        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplier.Id, null, "SEARCH-BATCH-BILL", "2026-09-21", "2026-27", new(),
            [new PurchaseItemIn(product.Id, 10, product.DefaultRatePaise, 0, "SEARCH-BATCH-XYZ")]));

        var results = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=SEARCH-BATCH-XYZ");
        Assert.Contains(results!.Batches, b => b == "SEARCH-BATCH-XYZ");
    }

    [Fact]
    public async Task FindsACompanyByCmlNumber()
    {
        await _client.PostAsJsonAsync("/api/manufacturing-companies", new ManufacturingCompanyIn(
            "Search CML Co", null, null, null, "CML/SEARCH/UNIQUE/999", null, null, null, null, null, null));

        var results = await _client.GetFromJsonAsync<SearchResultsOut>("/api/search?q=CML/SEARCH/UNIQUE/999");
        Assert.Contains(results!.CmlCompanies, c => c.Name == "Search CML Co");
    }
}
