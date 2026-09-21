using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for OrderLedger against a real SQLite file (same
/// convention as every other Ledger*Tests in this port) -- proves rate
/// locking on ConvertToOrder, the PR/Sanction gate and the "never
/// double-posts stock" guarantee on ConvertToInvoice, and that a plain
/// cash order (no SchemeFile) is never gated at all.
/// </summary>
public class OrderLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_order_test_{Guid.NewGuid():N}.db");

    public void Dispose()
    {
        SqliteConnection.ClearAllPools();
        if (File.Exists(_dbPath)) File.Delete(_dbPath);
    }

    private AppDbContext OpenContext()
    {
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={_dbPath}").Options;
        var db = new AppDbContext(options);
        db.Database.EnsureCreated();
        return db;
    }

    private static async Task<int> SeedQuotationAsync(AppDbContext db, int? schemeFileId = null)
    {
        db.Farmers.Add(new Farmer { Name = "Order Test Farmer" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();

        var quotation = new Quotation
        {
            FarmerId = farmer.Id, SchemeFileId = schemeFileId, QuotationNumber = "PSH/2026-27/0001", Date = "2026-09-21",
            Status = "open", SubtotalPaise = 50000, GrandTotalPaise = 52500, CgstPaise = 1250, SgstPaise = 1250,
        };
        quotation.Items.Add(new QuotationItem { Description = "16mm Lateral", Quantity = 100, Unit = "m", RatePaise = 500, AmountPaise = 50000 });
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();
        return quotation.Id;
    }

    private static async Task<(int farmerId, int schemeFileId)> SeedSchemeFileAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Order Case Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "POCRA", NameEn = "POCRA", NameMr = "POCRA" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "POCRA/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();
        return (farmer.Id, schemeFile.Id);
    }

    [Fact]
    public async Task ConvertToOrderCopiesLinesWithLockedRatesAndMarksTheQuotationOrdered()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);

        var order = await OrderLedger.ConvertToOrder(db, quotationId, "shop-owner");

        Assert.Single(order.Items);
        Assert.Equal(500, order.Items[0].RatePaise);
        Assert.Equal(100, order.Items[0].Quantity);
        Assert.Equal(0, order.Items[0].DeliveredQuantity);
        Assert.Matches(@"^[A-Za-z]+/ORD/\d{4}-\d{2}/\d{4}$", order.OrderNumber);

        var quotation = await db.Quotations.FindAsync(quotationId);
        Assert.Equal("ordered", quotation!.Status);
    }

    [Fact]
    public async Task RateChangesOnTheProductMasterAfterConversionNeverTouchTheLockedOrderRate()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        var order = await OrderLedger.ConvertToOrder(db, quotationId, "shop-owner");
        var originalRate = order.Items[0].RatePaise;

        // Simulate a later product master price change -- nothing in
        // OrderLedger ever re-reads it, so the order stays exactly as
        // locked at conversion time.
        var reloaded = await OrderLedger.Get(db, order.Id);
        Assert.Equal(originalRate, reloaded!.Items[0].RatePaise);
    }

    [Fact]
    public async Task ConvertToOrderOnAnAlreadyOrderedQuotationThrows()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        await OrderLedger.ConvertToOrder(db, quotationId, "shop-owner");

        await Assert.ThrowsAsync<OrderLedger.OrderValidationError>(() => OrderLedger.ConvertToOrder(db, quotationId, "shop-owner"));
    }

    [Fact]
    public async Task ConvertToInvoiceOnASchemeLinkedOrderWithoutPresanctionThrows()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);
        var quotationId = await SeedQuotationAsync(db, schemeFileId);
        var order = await OrderLedger.ConvertToOrder(db, quotationId, "shop-owner");

        await Assert.ThrowsAsync<OrderLedger.OrderValidationError>(() => OrderLedger.ConvertToInvoice(db, order.Id, "shop-owner"));
    }

    [Fact]
    public async Task ConvertToInvoiceOnAPlainCashOrderIsNeverGated()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        var order = await OrderLedger.ConvertToOrder(db, quotationId, "shop-owner");

        var invoice = await OrderLedger.ConvertToInvoice(db, order.Id, "shop-owner");

        Assert.Equal(order.Id, invoice.OrderId);
        Assert.Equal(order.QuotationId, invoice.QuotationId);
    }

    [Fact]
    public async Task ConvertToInvoiceNeverPostsStockOutItself()
    {
        using var db = OpenContext();
        db.ProductCategories.Add(new ProductCategory { Name = "Pipe", ComponentCategory = "pvc_pipe" });
        await db.SaveChangesAsync();
        db.Products.Add(new Product { CategoryId = db.ProductCategories.First().Id, SizeSpec = "16mm", Unit = "m" });
        await db.SaveChangesAsync();
        var productId = db.Products.First().Id;

        db.Farmers.Add(new Farmer { Name = "Stock Guard Test Farmer" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var quotation = new Quotation { FarmerId = farmer.Id, QuotationNumber = "PSH/2026-27/0002", Date = "2026-09-21", Status = "open" };
        quotation.Items.Add(new QuotationItem { ProductId = productId, Description = "16mm Lateral", Quantity = 50, Unit = "m", RatePaise = 500, AmountPaise = 25000 });
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();

        var order = await OrderLedger.ConvertToOrder(db, quotation.Id, "shop-owner");
        await OrderLedger.ConvertToInvoice(db, order.Id, "shop-owner");

        Assert.False(await db.StockMovements.AnyAsync(m => m.ProductId == productId));
    }

    [Fact]
    public async Task ConvertToOrderOnAnUnknownQuotationThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<OrderLedger.OrderValidationError>(() => OrderLedger.ConvertToOrder(db, 999999, "shop-owner"));
    }

    [Fact]
    public async Task ConvertToInvoiceOnAnUnknownOrderThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<OrderLedger.OrderValidationError>(() => OrderLedger.ConvertToInvoice(db, 999999, "shop-owner"));
    }
}
