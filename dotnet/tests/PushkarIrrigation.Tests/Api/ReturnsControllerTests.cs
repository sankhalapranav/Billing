using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Customer (Sales) and Purchase Returns -- genuinely new, no Python
/// precedent (see PORT_STATUS.md's own Returns wave). Exercises the real
/// posting path (SalesReturnsController.Create -> ReturnsLedger
/// .CreateSalesReturn -> a real "in" StockMovement), not just
/// ReturnsLedger's arithmetic in isolation, mirroring
/// StockMovementControllerTests' own approach.
/// </summary>
public class ReturnsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public ReturnsControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private static readonly string Fy = FinancialYear.Current();
    private static readonly string Today = DateTime.UtcNow.ToString("yyyy-MM-dd");

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> CreateSupplierAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn(name, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;

    private async Task<int> Find63mmPipeProductIdAsync()
    {
        var categories = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!;
        return categories.Single(c => c.Name == "Pipe").Products.Single(p => p.SizeSpec == "63mm X 4 KG").Id;
    }

    private async Task<PurchaseOut> CreatePurchaseAsync(int supplierId, string billNo, int productId, double quantity, long ratePaise) =>
        (await (await _client.PostAsJsonAsync("/api/purchases",
            new PurchaseIn(supplierId, null, billNo, Today, Fy, new(), [new PurchaseItemIn(productId, quantity, ratePaise, 18, "BATCH-R")])))
        .Content.ReadFromJsonAsync<PurchaseOut>())!;

    private async Task<InvoiceOut> CreateInvoiceAsync(int farmerId, int productId, double quantity, long ratePaise)
    {
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", new QuotationIn(
            SchemeFileId: null, SchemeId: null, FarmerId: farmerId, Date: Today,
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(productId, "63mm pipe", quantity, "m", ratePaise)]
        ))).Content.ReadFromJsonAsync<QuotationOut>())!;
        return (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null))
            .Content.ReadFromJsonAsync<InvoiceOut>())!;
    }

    [Fact]
    public async Task RecordingASalesReturnPostsAnInStockMovementAndReducesRemainingReturnableQuantity()
    {
        var farmerId = await CreateFarmerAsync("Sales Return Farmer A");
        var supplierId = await CreateSupplierAsync("Sales Return Supplier A");
        var productId = await Find63mmPipeProductIdAsync();
        await CreatePurchaseAsync(supplierId, "SR-A", productId, 50, 9000);
        var invoice = await CreateInvoiceAsync(farmerId, productId, 12, 9000);

        var stockBeforeReturn = (await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock"))!.Single(r => r.ProductId == productId).Balance;
        Assert.Equal(38, stockBeforeReturn); // 50 - 12

        var invoiceItemId = invoice.Items.Single().Id;
        var createResponse = await _client.PostAsJsonAsync("/api/sales-returns",
            new SalesReturnIn(invoice.Id, Today, "Wrong size delivered", [new SalesReturnLineIn(invoiceItemId, 5)]));
        createResponse.EnsureSuccessStatusCode();
        var salesReturn = (await createResponse.Content.ReadFromJsonAsync<SalesReturnOut>())!;

        Assert.Equal(5 * 9000, salesReturn.TotalPaise);
        Assert.Equal(invoice.Id, salesReturn.InvoiceId);

        var stockAfterReturn = (await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock"))!.Single(r => r.ProductId == productId).Balance;
        Assert.Equal(43, stockAfterReturn); // 38 + 5

        var ledger = await _client.GetFromJsonAsync<List<StockMovementOut>>($"/api/stock/ledger?productId={productId}");
        var lastMovement = ledger!.Last();
        Assert.Equal("in", lastMovement.MovementType);
        Assert.Equal("sales_return", lastMovement.ReferenceType);
        Assert.Equal(43, lastMovement.BalanceAfter);

        var returnable = await _client.GetFromJsonAsync<List<ReturnableInvoiceItemOut>>($"/api/sales-returns/returnable?invoiceId={invoice.Id}");
        Assert.Equal(7, returnable!.Single().RemainingQuantity); // 12 - 5
    }

    [Fact]
    public async Task ReturningMoreThanWasInvoicedIsRefused()
    {
        var farmerId = await CreateFarmerAsync("Sales Return Farmer B");
        var supplierId = await CreateSupplierAsync("Sales Return Supplier B");
        var productId = await Find63mmPipeProductIdAsync();
        await CreatePurchaseAsync(supplierId, "SR-B", productId, 50, 9000);
        var invoice = await CreateInvoiceAsync(farmerId, productId, 10, 9000);
        var invoiceItemId = invoice.Items.Single().Id;

        var response = await _client.PostAsJsonAsync("/api/sales-returns",
            new SalesReturnIn(invoice.Id, Today, null, [new SalesReturnLineIn(invoiceItemId, 11)]));

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task ReturningTheSameLineTwiceCumulativelyIsCappedByWhatsAlreadyBeenReturned()
    {
        var farmerId = await CreateFarmerAsync("Sales Return Farmer C");
        var supplierId = await CreateSupplierAsync("Sales Return Supplier C");
        var productId = await Find63mmPipeProductIdAsync();
        await CreatePurchaseAsync(supplierId, "SR-C", productId, 50, 9000);
        var invoice = await CreateInvoiceAsync(farmerId, productId, 10, 9000);
        var invoiceItemId = invoice.Items.Single().Id;

        var first = await _client.PostAsJsonAsync("/api/sales-returns",
            new SalesReturnIn(invoice.Id, Today, null, [new SalesReturnLineIn(invoiceItemId, 6)]));
        first.EnsureSuccessStatusCode();

        var second = await _client.PostAsJsonAsync("/api/sales-returns",
            new SalesReturnIn(invoice.Id, Today, null, [new SalesReturnLineIn(invoiceItemId, 5)]));
        Assert.Equal(HttpStatusCode.BadRequest, second.StatusCode); // only 4 left, asked for 5

        var third = await _client.PostAsJsonAsync("/api/sales-returns",
            new SalesReturnIn(invoice.Id, Today, null, [new SalesReturnLineIn(invoiceItemId, 4)]));
        third.EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task SalesReturnAgainstAnUnknownInvoiceReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/sales-returns",
            new SalesReturnIn(999999, Today, null, [new SalesReturnLineIn(1, 1)]));
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task RecordingAPurchaseReturnPostsAnOutStockMovementAndReducesRemainingReturnableQuantity()
    {
        var supplierId = await CreateSupplierAsync("Purchase Return Supplier A");
        var productId = await Find63mmPipeProductIdAsync();
        var purchase = await CreatePurchaseAsync(supplierId, "PR-A", productId, 100, 9000);
        var purchaseItemId = purchase.Items.Single().Id;

        var stockBeforeReturn = (await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock"))!.Single(r => r.ProductId == productId).Balance;
        Assert.Equal(100, stockBeforeReturn);

        var createResponse = await _client.PostAsJsonAsync("/api/purchase-returns",
            new PurchaseReturnIn(purchase.Id, Today, "Defective delivery", [new PurchaseReturnLineIn(purchaseItemId, 15)]));
        createResponse.EnsureSuccessStatusCode();
        var purchaseReturn = (await createResponse.Content.ReadFromJsonAsync<PurchaseReturnOut>())!;

        Assert.Equal(15 * 9000, purchaseReturn.TotalPaise);

        var stockAfterReturn = (await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock"))!.Single(r => r.ProductId == productId).Balance;
        Assert.Equal(85, stockAfterReturn); // 100 - 15

        var ledger = await _client.GetFromJsonAsync<List<StockMovementOut>>($"/api/stock/ledger?productId={productId}");
        var lastMovement = ledger!.Last();
        Assert.Equal("out", lastMovement.MovementType);
        Assert.Equal("purchase_return", lastMovement.ReferenceType);
        Assert.Equal(85, lastMovement.BalanceAfter);

        var returnable = await _client.GetFromJsonAsync<List<ReturnablePurchaseItemOut>>($"/api/purchase-returns/returnable?purchaseId={purchase.Id}");
        Assert.Equal(85, returnable!.Single().RemainingQuantity); // 100 - 15
    }

    [Fact]
    public async Task ReturningMoreThanWasPurchasedIsRefused()
    {
        var supplierId = await CreateSupplierAsync("Purchase Return Supplier B");
        var productId = await Find63mmPipeProductIdAsync();
        var purchase = await CreatePurchaseAsync(supplierId, "PR-B", productId, 20, 9000);
        var purchaseItemId = purchase.Items.Single().Id;

        var response = await _client.PostAsJsonAsync("/api/purchase-returns",
            new PurchaseReturnIn(purchase.Id, Today, null, [new PurchaseReturnLineIn(purchaseItemId, 21)]));

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task PurchaseReturnAgainstAnUnknownPurchaseReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/purchase-returns",
            new PurchaseReturnIn(999999, Today, null, [new PurchaseReturnLineIn(1, 1)]));
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
