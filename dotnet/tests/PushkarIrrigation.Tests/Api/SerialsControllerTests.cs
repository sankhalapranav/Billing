using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Wave N -- the customer's own full-architecture spec's Purchase -&gt;
/// Batch/Serial -&gt; Delivery -&gt; Farmer -&gt; Invoice -&gt; Warranty
/// traceability chain (section 40) for serial-tracked equipment.
/// Product.SerialNumberRequired existed before this wave as a
/// decorative checkbox nothing ever enforced or read (see
/// PORT_STATUS.md) -- these tests prove it's now real: a purchase for
/// a serial-required product must carry exactly one serial per unit,
/// each serial is globally unique, and the full chain (which purchase
/// a unit came in on, who it was sold to, when its warranty expires)
/// is walkable from a bare serial number via /api/serials/{sn}/trace.
/// </summary>
public class SerialsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SerialsControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private static readonly string Fy = FinancialYear.Current();

    private async Task<int> CreateSupplierAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn(name, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<ProductOut> CreateSerialRequiredProductAsync(string sizeSpec)
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var brushCutter = categories!.Single(c => c.Name == "Brush Cutter");
        var payload = new EquipmentIn(brushCutter.Id, sizeSpec, "No.", 15000_00, null,
            "TestBrand", "TB-SN", "8433", 12, 18000_00, 12, SerialNumberRequired: true, null, false, null, null, null);
        var response = await _client.PostAsJsonAsync("/api/products/equipment", payload);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<ProductOut>())!;
    }

    [Fact]
    public async Task PurchasingASerialRequiredProductWithTooFewSerialsIsRefused()
    {
        var supplierId = await CreateSupplierAsync("Serial Test Supplier 1");
        var product = await CreateSerialRequiredProductAsync("Serial Test Model 1");

        var payload = new PurchaseIn(supplierId, null, "SN-BILL-1", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 2, 15000_00, 12, Serials: [new PurchaseSerialIn("SN-A-0001")])]);
        var response = await _client.PostAsJsonAsync("/api/purchases", payload);

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);

        // Nothing should have been created -- not the purchase, not the
        // one serial that was valid on its own.
        var purchases = await _client.GetFromJsonAsync<List<PurchaseOut>>("/api/purchases");
        Assert.DoesNotContain(purchases!, p => p.BillNo == "SN-BILL-1");
    }

    [Fact]
    public async Task PurchasingWithADuplicateSerialNumberIsRefused()
    {
        var supplierId = await CreateSupplierAsync("Serial Test Supplier 2");
        var product = await CreateSerialRequiredProductAsync("Serial Test Model 2");

        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "SN-BILL-2A", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 1, 15000_00, 12, Serials: [new PurchaseSerialIn("SN-DUP-0001")])]));

        var response = await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "SN-BILL-2B", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 1, 15000_00, 12, Serials: [new PurchaseSerialIn("SN-DUP-0001")])]));

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task PurchasingWithExactlyOneSerialPerUnitCreatesInStockSerials()
    {
        var supplierId = await CreateSupplierAsync("Serial Test Supplier 3");
        var product = await CreateSerialRequiredProductAsync("Serial Test Model 3");

        var payload = new PurchaseIn(supplierId, null, "SN-BILL-3", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 2, 15000_00, 12, Serials: [
                new PurchaseSerialIn("SN-C-0001", EngineNumber: "ENG-0001", ChassisNumber: "CHS-0001"),
                new PurchaseSerialIn("SN-C-0002", EngineNumber: "ENG-0002", ChassisNumber: "CHS-0002"),
            ])]);
        var response = await _client.PostAsJsonAsync("/api/purchases", payload);
        response.EnsureSuccessStatusCode();

        var available = await _client.GetFromJsonAsync<List<ProductSerialOut>>($"/api/products/{product.Id}/serials");
        Assert.Equal(2, available!.Count);
        Assert.Contains(available, s => s.SerialNumber == "SN-C-0001" && s.EngineNumber == "ENG-0001" && s.Status == "in_stock");
    }

    [Fact]
    public async Task AssigningSerialsToAnInvoiceItemMarksThemSoldAndStampsWarrantyExpiry()
    {
        var supplierId = await CreateSupplierAsync("Serial Test Supplier 4");
        var farmerId = await CreateFarmerAsync("Serial Test Farmer 4");
        var product = await CreateSerialRequiredProductAsync("Serial Test Model 4");

        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "SN-BILL-4", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 1, 15000_00, 12, Serials: [new PurchaseSerialIn("SN-D-0001")])]));

        var quotationPayload = new QuotationIn(
            SchemeFileId: null, SchemeId: null, FarmerId: farmerId, Date: DateTime.UtcNow.ToString("yyyy-MM-dd"),
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(product.Id, "Brush Cutter", 1, "No.", 15000_00)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload)).Content.ReadFromJsonAsync<QuotationOut>())!;
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null)).Content.ReadFromJsonAsync<InvoiceOut>())!;
        var invoiceItemId = invoice.Items[0].Id;

        var assignResponse = await _client.PostAsJsonAsync($"/api/invoice-items/{invoiceItemId}/serials", new AssignSerialsIn(["SN-D-0001"]));
        assignResponse.EnsureSuccessStatusCode();

        var trace = await _client.GetFromJsonAsync<SerialTraceOut>("/api/serials/SN-D-0001/trace");
        Assert.Equal("sold", trace!.Status);
        Assert.Equal(farmerId, trace.FarmerId);
        Assert.Equal(invoice.Id, trace.InvoiceId);
        Assert.Equal("SN-BILL-4", trace.PurchaseBillNo);
        Assert.NotNull(trace.WarrantyExpiresOn);

        var expectedExpiry = DateOnly.Parse(invoice.Date).AddMonths(12).ToString("yyyy-MM-dd");
        Assert.Equal(expectedExpiry, trace.WarrantyExpiresOn);

        // No longer available to sell again.
        var available = await _client.GetFromJsonAsync<List<ProductSerialOut>>($"/api/products/{product.Id}/serials");
        Assert.DoesNotContain(available!, s => s.SerialNumber == "SN-D-0001");
    }

    [Fact]
    public async Task AssigningAnAlreadySoldSerialIsRefused()
    {
        var supplierId = await CreateSupplierAsync("Serial Test Supplier 5");
        var farmerId = await CreateFarmerAsync("Serial Test Farmer 5");
        var product = await CreateSerialRequiredProductAsync("Serial Test Model 5");

        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "SN-BILL-5", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 1, 15000_00, 12, Serials: [new PurchaseSerialIn("SN-E-0001")])]));

        var quotationPayload = new QuotationIn(
            null, null, farmerId, DateTime.UtcNow.ToString("yyyy-MM-dd"), null, null, null, null,
            0, 0, 0, 0, 0, [new QuotationItemIn(product.Id, "Brush Cutter", 1, "No.", 15000_00)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload)).Content.ReadFromJsonAsync<QuotationOut>())!;
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null)).Content.ReadFromJsonAsync<InvoiceOut>())!;
        var invoiceItemId = invoice.Items[0].Id;

        await _client.PostAsJsonAsync($"/api/invoice-items/{invoiceItemId}/serials", new AssignSerialsIn(["SN-E-0001"]));

        var response = await _client.PostAsJsonAsync($"/api/invoice-items/{invoiceItemId}/serials", new AssignSerialsIn(["SN-E-0001"]));
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task TraceForAnUnknownSerialReturns404()
    {
        var response = await _client.GetAsync("/api/serials/NOT-A-REAL-SERIAL/trace");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task AvailableSerialsForAnUnknownProductReturns404()
    {
        var response = await _client.GetAsync("/api/products/999999/serials");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task ANonSerialRequiredProductCanStillBePurchasedWithoutSerials()
    {
        var supplierId = await CreateSupplierAsync("Serial Test Supplier 6");
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe = categories!.Single(c => c.Name == "Pipe");
        var product = pipe.Products.First();

        var response = await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "SN-BILL-6", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 10, product.DefaultRatePaise, 0)]));
        response.EnsureSuccessStatusCode();
    }
}
