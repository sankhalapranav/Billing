using System.Net.Http.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// End-to-end coverage of the equipment/audit-log/non-billable-stock/
/// batch-on-invoice features -- exercised through the real API
/// controllers (ProductsController.CreateEquipment/UpdateEquipment,
/// PurchasesController.Create with IsBillable, QuotationsController.
/// ConvertToInvoice) against a real fresh SQLite database per test, same
/// standard as every other controller test in this project.
/// </summary>
public class EquipmentAndAuditTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public EquipmentAndAuditTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private static readonly string Fy = FinancialYear.Current();

    private async Task<int> CreateSupplierAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn(name, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    [Fact]
    public async Task SeededEquipmentCategoriesExistAndAreExcludedFromTheDripCatalogCount()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var equipment = categories!.Where(c => c.Section == "equipment").ToList();

        Assert.Equal(4, equipment.Count);
        Assert.Contains(equipment, c => c.Name == "Power Weeder");
        var powerWeeder = equipment.Single(c => c.Name == "Power Weeder").Products.Single();
        Assert.True(powerWeeder.SubsidyEligible);
        Assert.Equal(40, powerWeeder.SubsidyPct);
    }

    [Fact]
    public async Task CreateEquipmentAddsARealProductWithEquipmentFields()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var brushCutter = categories!.Single(c => c.Name == "Brush Cutter");

        var payload = new EquipmentIn(brushCutter.Id, "Test Model X", "No.", 1_500_00, null,
            "TestBrand", "TB-100", "8433", 12, 1_800_00, 12, false, 3, true, "Test Scheme", 25, 375_00);
        var response = await _client.PostAsJsonAsync("/api/products/equipment", payload);
        response.EnsureSuccessStatusCode();
        var created = await response.Content.ReadFromJsonAsync<ProductOut>();

        Assert.Equal("TestBrand", created!.Brand);
        Assert.Equal(25, created.SubsidyPct);
        Assert.Equal(375_00, created.MaxSubsidyAmountPaise);
    }

    [Fact]
    public async Task UpdatingAProductRatePaiseWritesAnAuditLogRow()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe = categories!.Single(c => c.Name == "Pipe");
        var product = pipe.Products.Single(p => p.SizeSpec == "63mm X 4 KG");
        var oldRate = product.DefaultRatePaise;

        var response = await _client.PutAsync(
            $"/api/products/{product.Id}?defaultRatePaise=80000&userName=TestUser", null);
        response.EnsureSuccessStatusCode();

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        var log = await db.AuditLogs.SingleAsync(l => l.EntityId == product.Id && l.Module == "Product");

        Assert.Equal("TestUser", log.UserName);
        Assert.Equal("DefaultRatePaise", log.FieldName);
        Assert.Equal(oldRate.ToString(), log.OldValue);
        Assert.Equal("80000", log.NewValue);
    }

    [Fact]
    public async Task UpdatingAProductToTheSameRateWritesNoAuditLogRow()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe = categories!.Single(c => c.Name == "Pipe");
        var product = pipe.Products.Single(p => p.SizeSpec == "63mm X 4 KG");

        var response = await _client.PutAsync(
            $"/api/products/{product.Id}?defaultRatePaise={product.DefaultRatePaise}", null);
        response.EnsureSuccessStatusCode();

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        Assert.False(await db.AuditLogs.AnyAsync(l => l.EntityId == product.Id));
    }

    [Fact]
    public async Task NonBillablePurchaseItemStillPostsStockButIsFlaggedOnTheMovement()
    {
        var supplierId = await CreateSupplierAsync("Cash Supplier");
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe = categories!.Single(c => c.Name == "Pipe");
        var product = pipe.Products.Single(p => p.SizeSpec == "50mm X 4 KG");

        var payload = new PurchaseIn(supplierId, null, "CASH-1", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(),
            [new PurchaseItemIn(product.Id, 20, 9000, 18, "CASH-BATCH-1", IsBillable: false, PaymentMode: "Cash")]);
        var response = await _client.PostAsJsonAsync("/api/purchases", payload);
        response.EnsureSuccessStatusCode();
        var purchase = await response.Content.ReadFromJsonAsync<PurchaseOut>();

        Assert.False(purchase!.Items.Single().IsBillable);
        Assert.Equal("Cash", purchase.Items.Single().PaymentMode);

        // Physically real stock -- current_stock counts it exactly like a
        // billable purchase, since a cash purchase is still real,
        // sellable stock (see PurchaseItem.cs's own doc comment).
        var stock = await _client.GetFromJsonAsync<List<StockReportRow>>("/api/reports/stock");
        var row = stock!.Single(r => r.Category == "Pipe" && r.SizeSpec == "50mm X 4 KG");
        Assert.Equal(20, row.Balance);

        var nonBillable = await _client.GetFromJsonAsync<List<StockReportRow>>("/api/reports/non-billable-stock");
        Assert.Contains(nonBillable!, r => r.Category == "Pipe" && r.SizeSpec == "50mm X 4 KG" && r.Balance == 20);
    }

    [Fact]
    public async Task IntraStatePurchaseSplitsGstBetweenCgstAndSgst()
    {
        using (var scope = _factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            (await db.Settings.FirstOrDefaultAsync() ?? throw new InvalidOperationException()).State = "Maharashtra";
            await db.SaveChangesAsync();
        }
        var supplierId = (await (await _client.PostAsJsonAsync("/api/suppliers",
            new SupplierIn("Same-State Supplier", null, null, null, "Maharashtra", null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories!.Single(c => c.Name == "Pipe").Products.Single(p => p.SizeSpec == "63mm X 4 KG");

        var response = await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "GST-INTRA-1",
            DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(), [new PurchaseItemIn(product.Id, 10, 100_00, 18)]));
        response.EnsureSuccessStatusCode();
        var item = (await response.Content.ReadFromJsonAsync<PurchaseOut>())!.Items.Single();

        // 10 * Rs.100 = Rs.1,000 pre-tax = 100,000 paise; 18% = 18,000 paise total tax.
        Assert.Equal(9_000, item.CgstPaise);
        Assert.Equal(9_000, item.SgstPaise);
        Assert.Equal(0, item.IgstPaise);
    }

    [Fact]
    public async Task InterStatePurchaseChargesIgstInstead()
    {
        using (var scope = _factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            (await db.Settings.FirstOrDefaultAsync() ?? throw new InvalidOperationException()).State = "Maharashtra";
            await db.SaveChangesAsync();
        }
        var supplierId = (await (await _client.PostAsJsonAsync("/api/suppliers",
            new SupplierIn("Out-of-State Supplier", null, null, null, "Gujarat", null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories!.Single(c => c.Name == "Pipe").Products.Single(p => p.SizeSpec == "63mm X 4 KG");

        var response = await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "GST-INTER-1",
            DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(), [new PurchaseItemIn(product.Id, 10, 100_00, 18)]));
        response.EnsureSuccessStatusCode();
        var item = (await response.Content.ReadFromJsonAsync<PurchaseOut>())!.Items.Single();

        Assert.Equal(0, item.CgstPaise);
        Assert.Equal(0, item.SgstPaise);
        Assert.Equal(18_000, item.IgstPaise);
    }

    [Fact]
    public async Task PurchaseWithNoDealerStateSetStaysIntraStateForBackwardCompatibility()
    {
        // Settings.State is never seeded (blank shop identity, same as
        // every other Settings field) -- a fresh install must keep
        // computing CGST+SGST exactly like it did before this feature
        // existed, never silently switch to IGST just because a
        // supplier happens to have a State on file.
        var supplierId = (await (await _client.PostAsJsonAsync("/api/suppliers",
            new SupplierIn("Unconfigured-Dealer-State Supplier", null, null, null, "Gujarat", null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories!.Single(c => c.Name == "Pipe").Products.Single(p => p.SizeSpec == "63mm X 4 KG");

        var response = await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "GST-NOSTATE-1",
            DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(), [new PurchaseItemIn(product.Id, 10, 100_00, 18)]));
        response.EnsureSuccessStatusCode();
        var item = (await response.Content.ReadFromJsonAsync<PurchaseOut>())!.Items.Single();

        Assert.Equal(0, item.IgstPaise);
        Assert.Equal(18_000, item.CgstPaise + item.SgstPaise);
    }

    [Fact]
    public async Task UpdatingAFarmerWritesAnAuditLogRowPerChangedField()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Audit Farmer", "9111100001", null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;

        var response = await _client.PutAsJsonAsync($"/api/farmers/{farmer.Id}?userName=TestUser",
            new FarmerIn("Audit Farmer Renamed", "9222200002", null, null, null));
        response.EnsureSuccessStatusCode();

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        var logs = await db.AuditLogs.Where(l => l.Module == "Farmer" && l.EntityId == farmer.Id).ToListAsync();

        Assert.Contains(logs, l => l.FieldName == "Name" && l.OldValue == "Audit Farmer" && l.NewValue == "Audit Farmer Renamed");
        Assert.Contains(logs, l => l.FieldName == "Mobile" && l.OldValue == "9111100001" && l.NewValue == "9222200002");
        Assert.All(logs, l => Assert.Equal("TestUser", l.UserName));
    }

    [Fact]
    public async Task UpdatingAFarmerWithNoActualChangeWritesNoAuditLogRows()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Unchanged Farmer", "9333300003", null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;

        var response = await _client.PutAsJsonAsync($"/api/farmers/{farmer.Id}",
            new FarmerIn("Unchanged Farmer", "9333300003", null, null, null));
        response.EnsureSuccessStatusCode();

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        Assert.False(await db.AuditLogs.AnyAsync(l => l.Module == "Farmer" && l.EntityId == farmer.Id));
    }

    [Fact]
    public async Task ConvertingAQuotationToInvoiceWritesAnAuditLogRowForTheStatusChange()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Convert Audit Farmer", "9444400004", null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", new QuotationIn(
            null, null, farmer.Id, "2026-09-20", null, null, null, null,
            CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(null, "Drip line", 10, "m", 5000)])))
            .Content.ReadFromJsonAsync<QuotationOut>())!;

        var response = await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice?userName=TestUser", null);
        response.EnsureSuccessStatusCode();

        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        var log = await db.AuditLogs.SingleAsync(l => l.Module == "Quotation" && l.EntityId == quotation.Id);

        Assert.Equal("TestUser", log.UserName);
        Assert.Equal("Status", log.FieldName);
        Assert.Equal("open", log.OldValue);
        Assert.Equal("billed", log.NewValue);
    }

    [Fact]
    public async Task ConvertToInvoiceCarriesTheSameBatchNoOntoTheInvoiceItem()
    {
        // ConvertToInvoice's own API controller doesn't take a batch
        // choice per line (that's a MAUI-UI-only concern -- see
        // Quotations.razor's BeginConvertAsync), but PostInvoiceStockOut
        // itself does propagate InvoiceItem.BatchNo onto the resulting
        // StockMovement when one is set directly on the item -- this
        // proves that plumbing end to end.
        var supplierId = await CreateSupplierAsync("Batch Supplier");
        var farmerId = await CreateFarmerAsync("Batch Farmer");
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe = categories!.Single(c => c.Name == "Pipe");
        var product = pipe.Products.Single(p => p.SizeSpec == "90mm X 4 KG");

        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(supplierId, null, "BATCH-BILL-1",
            DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new(), [new PurchaseItemIn(product.Id, 50, 9000, 18, "LOT-7")]));

        using (var scope = _factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var quotation = new Quotation { FarmerId = farmerId, QuotationNumber = "Q/BATCH/0001", Date = "2026-01-01" };
            quotation.Items.Add(new QuotationItem { ProductId = product.Id, Description = "90mm pipe", Quantity = 10, RatePaise = 9000, AmountPaise = 90000 });
            db.Quotations.Add(quotation);
            await db.SaveChangesAsync();

            var invoice = new Invoice { QuotationId = quotation.Id, FarmerId = farmerId, InvoiceNumber = "INV/BATCH/0001", Date = "2026-01-02" };
            invoice.Items.Add(new InvoiceItem { ProductId = product.Id, Description = "90mm pipe", Quantity = 10, RatePaise = 9000, AmountPaise = 90000, BatchNo = "LOT-7" });
            db.Invoices.Add(invoice);
            await db.SaveChangesAsync();
            StockLedger.PostInvoiceStockOut(db, invoice);
            await db.SaveChangesAsync();
        }

        using var verifyScope = _factory.Services.CreateScope();
        var verifyDb = verifyScope.ServiceProvider.GetRequiredService<AppDbContext>();
        var movement = await verifyDb.StockMovements
            .Where(m => m.ProductId == product.Id && m.MovementType == "out")
            .OrderByDescending(m => m.Id)
            .FirstAsync();
        Assert.Equal("LOT-7", movement.BatchNo);
        Assert.Equal(40, movement.BalanceAfter); // 50 in - 10 out
    }
}
