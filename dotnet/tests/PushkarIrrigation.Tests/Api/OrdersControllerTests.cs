using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// API-level tests for OrdersController -- the customer's own full-
/// architecture spec's Order stage (see Order.cs/OrderLedger.cs's own
/// doc comments). Proves the HTTP surface: convert-to-order locks rates,
/// convert-to-invoice is gated by PR/Sanction on a scheme-linked order
/// exactly like QuotationsController's own gate but never gated on a
/// plain cash order, delivery-challans-from-order actually moves stock,
/// and /products/{id}/availability reflects reservations live.
/// </summary>
public class OrdersControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public OrdersControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name)
    {
        var response = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, "9000000098", null, null, null));
        var farmer = (await response.Content.ReadFromJsonAsync<FarmerOut>())!;
        return farmer.Id;
    }

    private async Task<int> GetPocraSchemeIdAsync()
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        return schemes.Single(s => s.Code == "POCRA").Id;
    }

    private async Task<int> FindPvcPipeProductIdAsync()
    {
        var categories = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!;
        var pipeCategory = categories.Single(c => c.ComponentCategory == "pvc_pipe");
        return pipeCategory.Products.First().Id;
    }

    private async Task<int> CreateSupplierAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn(name, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;

    private async Task PostStockInAsync(int productId, double quantity, long ratePaise)
    {
        var supplierId = await CreateSupplierAsync($"Order API Test Supplier {Guid.NewGuid():N}");
        var payload = new PurchaseIn(
            supplierId, null, $"BILL-{Guid.NewGuid():N}", "2026-04-01", "2026-27", new Dictionary<string, double>(),
            Items: [new PurchaseItemIn(productId, quantity, ratePaise, 0)]
        );
        var response = await _client.PostAsJsonAsync("/api/purchases", payload);
        response.EnsureSuccessStatusCode();
    }

    private async Task<int> CreateQuotationAsync(int farmerId, int? schemeFileId, int? schemeId, int? productId = null)
    {
        var payload = new QuotationIn(
            SchemeFileId: schemeFileId, SchemeId: schemeId, FarmerId: farmerId, Date: "2026-09-21",
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(productId, "16mm Lateral", 100, "m", 500)]
        );
        var response = await _client.PostAsJsonAsync("/api/quotations", payload);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<QuotationOut>())!.Id;
    }

    [Fact]
    public async Task ConvertToOrderLocksRatesAndListsUnderTheFarmer()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 1");
        var quotationId = await CreateQuotationAsync(farmerId, null, null);

        var response = await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null);
        response.EnsureSuccessStatusCode();
        var order = (await response.Content.ReadFromJsonAsync<OrderOut>())!;

        Assert.Equal(quotationId, order.QuotationId);
        Assert.Single(order.Items);
        Assert.Equal(500, order.Items[0].RatePaise);
        Assert.Equal(100, order.Items[0].RemainingQuantity);

        var list = await _client.GetFromJsonAsync<List<OrderOut>>($"/api/orders?farmerId={farmerId}");
        Assert.Contains(list!, o => o.Id == order.Id);

        var fetched = await _client.GetFromJsonAsync<OrderOut>($"/api/orders/{order.Id}");
        Assert.Equal(order.Id, fetched!.Id);
    }

    [Fact]
    public async Task ConvertToOrderOnAnUnknownQuotationReturnsNotFound()
    {
        var response = await _client.PostAsync("/api/quotations/999999/convert-to-order", null);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task ConvertToInvoiceOnASchemeLinkedOrderWithoutPresanctionReturnsBadRequest()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 2");
        var schemeId = await GetPocraSchemeIdAsync();
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        var quotationId = await CreateQuotationAsync(farmerId, schemeFile.Id, schemeId);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        var response = await _client.PostAsync($"/api/orders/{order.Id}/convert-to-invoice", null);
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task ConvertToInvoiceOnAPlainCashOrderIsNeverGatedAndNeverPostsStockItself()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 3");
        var productId = await FindPvcPipeProductIdAsync();
        var quotationId = await CreateQuotationAsync(farmerId, null, null, productId);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        var response = await _client.PostAsync($"/api/orders/{order.Id}/convert-to-invoice", null);
        response.EnsureSuccessStatusCode();
        var invoice = (await response.Content.ReadFromJsonAsync<InvoiceOut>())!;
        Assert.Equal(order.Id, invoice.OrderId);

        var availability = await _client.GetFromJsonAsync<AvailabilityOut>($"/api/products/{productId}/availability");
        Assert.Equal(0, availability!.Reserved);
    }

    [Fact]
    public async Task ConvertToInvoiceAfterPresanctionAutoGeneratesAllThreeAnnexuresAndAdvancesTheCase()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 4");
        var schemeId = await GetPocraSchemeIdAsync();
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        using var presanctionContent = new MultipartFormDataContent
        {
            { new StringContent("PS-ORDER-GATE-1"), "presanctionNumber" },
            { new StringContent("2026-09-20"), "presanctionDate" },
        };
        var presanctionResponse = await _client.PostAsync($"/api/scheme-files/{schemeFile.Id}/presanction", presanctionContent);
        presanctionResponse.EnsureSuccessStatusCode();

        var quotationId = await CreateQuotationAsync(farmerId, schemeFile.Id, schemeId);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        var response = await _client.PostAsync($"/api/orders/{order.Id}/convert-to-invoice", null);
        response.EnsureSuccessStatusCode();

        var updatedFile = await _client.GetFromJsonAsync<SchemeFileOut>($"/api/scheme-files/{schemeFile.Id}");
        Assert.Equal("annexures", updatedFile!.Status);

        var docs = await _client.GetFromJsonAsync<List<FarmerDocumentOut>>($"/api/farmers/{farmerId}/documents?schemeFileId={schemeFile.Id}");
        Assert.Contains(docs!, d => d.DocType == "annexure_5");
        Assert.Contains(docs!, d => d.DocType == "annexure_6");
        Assert.Contains(docs!, d => d.DocType == "annexure_7");
    }

    [Fact]
    public async Task ConvertToInvoiceOnAnUnknownOrderReturnsNotFound()
    {
        var response = await _client.PostAsync("/api/orders/999999/convert-to-invoice", null);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task DeliveryChallanFromOrderPostsStockAndReducesAvailability()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 5");
        var productId = await FindPvcPipeProductIdAsync();
        await PostStockInAsync(productId, 100, 500);

        var quotationId = await CreateQuotationAsync(farmerId, null, null, productId);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        var beforeDelivery = await _client.GetFromJsonAsync<AvailabilityOut>($"/api/products/{productId}/availability");
        Assert.Equal(100, beforeDelivery!.Physical);
        Assert.Equal(100, beforeDelivery.Reserved);
        Assert.Equal(0, beforeDelivery.Available);

        var dcPayload = new DeliveryChallanFromOrderIn([new DeliveryLineIn(order.Items[0].Id, 40, "B-001")]);
        var dcResponse = await _client.PostAsJsonAsync($"/api/orders/{order.Id}/delivery-challans", dcPayload);
        dcResponse.EnsureSuccessStatusCode();

        var afterDelivery = await _client.GetFromJsonAsync<AvailabilityOut>($"/api/products/{productId}/availability");
        Assert.Equal(60, afterDelivery!.Physical);
        Assert.Equal(60, afterDelivery.Reserved);
        Assert.Equal(0, afterDelivery.Available);

        var challans = await _client.GetFromJsonAsync<List<DeliveryChallanOut>>($"/api/orders/{order.Id}/delivery-challans");
        Assert.Single(challans!);
        Assert.Equal(order.Id, challans![0].OrderId);
    }

    [Fact]
    public async Task DeliveryChallanFromOrderRefusingToDeliverMoreThanRemainingReturnsBadRequest()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 6");
        var productId = await FindPvcPipeProductIdAsync();
        var quotationId = await CreateQuotationAsync(farmerId, null, null, productId);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        var dcPayload = new DeliveryChallanFromOrderIn([new DeliveryLineIn(order.Items[0].Id, 999, null)]);
        var response = await _client.PostAsJsonAsync($"/api/orders/{order.Id}/delivery-challans", dcPayload);
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task AvailabilityForAnUnknownProductReturnsNotFound()
    {
        var response = await _client.GetAsync("/api/products/999999/availability");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    /// <summary>
    /// Wave Q -- the real implementation of Order.Status's own
    /// documented "cancelled" value (anticipated since Wave K, never
    /// wired up), with a mandatory reason recorded to AuditLog.
    /// </summary>
    [Fact]
    public async Task CancelRequiresAReasonAndSetsStatusToCancelled()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 7");
        var quotationId = await CreateQuotationAsync(farmerId, null, null);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        var blankReason = await _client.PostAsJsonAsync($"/api/orders/{order.Id}/cancel", new CancelReasonIn(""));
        Assert.Equal(System.Net.HttpStatusCode.Conflict, blankReason.StatusCode);

        var response = await _client.PostAsJsonAsync($"/api/orders/{order.Id}/cancel", new CancelReasonIn("Farmer changed their mind"));
        response.EnsureSuccessStatusCode();
        var cancelled = (await response.Content.ReadFromJsonAsync<OrderOut>())!;
        Assert.Equal("cancelled", cancelled.Status);

        var fetched = await _client.GetFromJsonAsync<OrderOut>($"/api/orders/{order.Id}");
        Assert.Equal("cancelled", fetched!.Status);
    }

    [Fact]
    public async Task CancelOnAnAlreadyInvoicedOrderIsRefused()
    {
        var farmerId = await CreateFarmerAsync("Order API Test Farmer 8");
        var quotationId = await CreateQuotationAsync(farmerId, null, null);
        var order = (await (await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;
        await _client.PostAsync($"/api/orders/{order.Id}/convert-to-invoice", null);

        var response = await _client.PostAsJsonAsync($"/api/orders/{order.Id}/cancel", new CancelReasonIn("Too late"));
        Assert.Equal(System.Net.HttpStatusCode.Conflict, response.StatusCode);
    }

    [Fact]
    public async Task CancelOnAnUnknownOrderReturnsNotFound()
    {
        var response = await _client.PostAsJsonAsync("/api/orders/999999/cancel", new CancelReasonIn("Any reason"));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
