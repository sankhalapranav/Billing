using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// End-to-end coverage of StockLedger (current_stock/low_stock/
/// stock_ledger/batches) -- the "half-built" stock module
/// PYTHON_VS_DOTNET_GAP_ANALYSIS.md flagged, now that PurchaseItem/
/// StockMovement exist. Exercises the real posting hooks
/// (PurchasesController.Create -> PostPurchaseStockIn,
/// QuotationsController.ConvertToInvoice -> PostInvoiceStockOut), not
/// just StockLedger's arithmetic in isolation.
/// </summary>
public class StockMovementControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public StockMovementControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private static readonly string Fy = FinancialYear.Current();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> CreateSupplierAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn(name, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;

    private async Task<(int ProductId, string SizeSpec)> Find63mmPipeProductAsync()
    {
        var categories = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!;
        var pipe = categories.Single(c => c.Name == "Pipe");
        var product = pipe.Products.Single(p => p.SizeSpec == "63mm X 4 KG");
        return (product.Id, product.SizeSpec);
    }

    private async Task<PurchaseOut> CreatePurchaseWithItemsAsync(int supplierId, string billNo, List<PurchaseItemIn> items)
    {
        var response = await _client.PostAsJsonAsync("/api/purchases",
            new PurchaseIn(supplierId, null, billNo, DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(), items));
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<PurchaseOut>())!;
    }

    [Fact]
    public async Task CreatingAPurchaseWithItemsPostsAnInStockMovementAndUpdatesCurrentStock()
    {
        var supplierId = await CreateSupplierAsync("Stock Movement Supplier A");
        var (productId, _) = await Find63mmPipeProductAsync();

        var purchase = await CreatePurchaseWithItemsAsync(supplierId, "SM-1",
            [new PurchaseItemIn(productId, 100, 9000, 18, "BATCH-A")]);

        Assert.Single(purchase.Items);
        Assert.Equal(900000, purchase.TotalPaise); // 100 * 9000

        var current = await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock");
        var row = current!.Single(r => r.ProductId == productId);
        Assert.Equal(100, row.Balance);

        var ledger = await _client.GetFromJsonAsync<List<StockMovementOut>>($"/api/stock/ledger?productId={productId}");
        Assert.Single(ledger!);
        Assert.Equal("in", ledger![0].MovementType);
        Assert.Equal("purchase", ledger[0].ReferenceType);
        Assert.Equal(100, ledger[0].BalanceAfter);
    }

    [Fact]
    public async Task TwoPurchaseLinesOfTheSameProductOnOneBillBothPostCorrectRunningBalances()
    {
        // Same product, two batches on one bill -- the exact edge case
        // that needs in-memory running-balance tracking within a single
        // PostPurchaseStockIn call rather than re-querying CurrentBalance
        // per line (see StockLedger.cs's own comment on why).
        var supplierId = await CreateSupplierAsync("Stock Movement Supplier B");
        var (productId, _) = await Find63mmPipeProductAsync();

        await CreatePurchaseWithItemsAsync(supplierId, "SM-2",
        [
            new PurchaseItemIn(productId, 40, 9000, 18, "BATCH-B1"),
            new PurchaseItemIn(productId, 25, 9000, 18, "BATCH-B2"),
        ]);

        var ledger = await _client.GetFromJsonAsync<List<StockMovementOut>>($"/api/stock/ledger?productId={productId}");
        Assert.Equal(2, ledger!.Count);
        Assert.Equal(40, ledger[0].BalanceAfter);
        Assert.Equal(65, ledger[1].BalanceAfter); // 40 + 25, not 25 alone
    }

    [Fact]
    public async Task ConvertingAQuotationToInvoicePostsAnOutStockMovement()
    {
        var farmerId = await CreateFarmerAsync("Stock Movement Invoice Farmer");
        var supplierId = await CreateSupplierAsync("Stock Movement Supplier C");
        var (productId, _) = await Find63mmPipeProductAsync();
        await CreatePurchaseWithItemsAsync(supplierId, "SM-3", [new PurchaseItemIn(productId, 50, 9000, 18, "BATCH-C")]);

        var quotationPayload = new QuotationIn(
            SchemeFileId: null, SchemeId: null, FarmerId: farmerId, Date: DateTime.UtcNow.ToString("yyyy-MM-dd"),
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(productId, "63mm pipe", 12, "m", 9000)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        var convertResponse = await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null);
        convertResponse.EnsureSuccessStatusCode();

        var current = await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock");
        Assert.Equal(38, current!.Single(r => r.ProductId == productId).Balance); // 50 - 12

        var ledger = await _client.GetFromJsonAsync<List<StockMovementOut>>($"/api/stock/ledger?productId={productId}");
        Assert.Equal(2, ledger!.Count);
        Assert.Equal("out", ledger[1].MovementType);
        Assert.Equal("invoice", ledger[1].ReferenceType);
        Assert.Equal(38, ledger[1].BalanceAfter);
    }

    [Fact]
    public async Task LowStockOnlyReturnsProductsBelowTheThreshold()
    {
        var supplierId = await CreateSupplierAsync("Stock Movement Supplier D");
        var (productId, _) = await Find63mmPipeProductAsync();
        // Below StockLedger.LowStockThreshold (10).
        await CreatePurchaseWithItemsAsync(supplierId, "SM-4", [new PurchaseItemIn(productId, 3, 9000, 18, null)]);

        var low = await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock/low");
        Assert.Contains(low!, r => r.ProductId == productId && r.Balance == 3);

        // A well-stocked product from the same purchase run must not appear.
        var flushValveCategories = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!;
        var flushValveProductId = flushValveCategories.Single(c => c.Name == "Flush Valve").Products.First().Id;
        await CreatePurchaseWithItemsAsync(supplierId, "SM-5", [new PurchaseItemIn(flushValveProductId, 500, 0, 0, null)]);
        var low2 = await _client.GetFromJsonAsync<List<CurrentStockOut>>("/api/stock/low");
        Assert.DoesNotContain(low2!, r => r.ProductId == flushValveProductId);
    }

    [Fact]
    public async Task BatchesComputesRemainingQuantityAfterBoqAllocation()
    {
        var supplierId = await CreateSupplierAsync("Stock Movement Supplier E");
        var (productId, sizeSpec) = await Find63mmPipeProductAsync();
        await CreatePurchaseWithItemsAsync(supplierId, "SM-6", [new PurchaseItemIn(productId, 200, 9000, 18, "BATCH-E")]);

        // Allocate 80 of BATCH-E to a BOQ row on a real scheme file.
        var farmerId = await CreateFarmerAsync("Batches Test Farmer");
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeId = schemes.Single(s => s.Code == "POCRA").Id;
        var fileResponse = await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId));
        var fileId = (await fileResponse.Content.ReadFromJsonAsync<SchemeFileOut>())!.Id;
        await _client.PutAsJsonAsync($"/api/scheme-files/{fileId}/boq", new List<BoqItemIn>
        {
            new("Pipe", 80, "m", "fixed_cost", SizeSpec: sizeSpec, BatchNo: "BATCH-E", ProductId: productId),
        });

        var batches = await _client.GetFromJsonAsync<List<PurchaseBatchOut>>($"/api/purchases/batches?productId={productId}");
        var batch = batches!.Single(b => b.BatchNo == "BATCH-E");
        Assert.Equal(200, batch.TotalQuantity);
        Assert.Equal(80, batch.AllocatedQuantity);
        Assert.Equal(120, batch.RemainingQuantity);
    }

    [Fact]
    public async Task ReportsStockDelegatesToCurrentStock()
    {
        var supplierId = await CreateSupplierAsync("Stock Movement Supplier F");
        var (productId, _) = await Find63mmPipeProductAsync();
        await CreatePurchaseWithItemsAsync(supplierId, "SM-7", [new PurchaseItemIn(productId, 17, 9000, 18, null)]);

        var rows = await _client.GetFromJsonAsync<List<StockReportRow>>("/api/reports/stock");
        Assert.Contains(rows!, r => r.Category == "Pipe" && r.SizeSpec == "63mm X 4 KG" && r.Balance == 17);
    }
}
