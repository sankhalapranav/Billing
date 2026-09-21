using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for StockLedger.Availability (spec section 11's
/// "Stock Reservation" -- Physical/Reserved/Available) -- proves
/// Reserved is a plain computed read (undelivered quantity across every
/// still-open Order line), not a separate mutable ledger, so it moves
/// automatically as deliveries and cancellations happen.
/// </summary>
public class StockAvailabilityTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_stock_availability_test_{Guid.NewGuid():N}.db");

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

    private static async Task<int> SeedProductWithStockAsync(AppDbContext db, double openingStock)
    {
        db.ProductCategories.Add(new ProductCategory { Name = "Pipe", ComponentCategory = "pvc_pipe" });
        await db.SaveChangesAsync();
        db.Products.Add(new Product { CategoryId = db.ProductCategories.First().Id, SizeSpec = "16mm", Unit = "m" });
        await db.SaveChangesAsync();
        var productId = db.Products.First().Id;

        db.StockMovements.Add(new StockMovement
        {
            ProductId = productId, MovementType = "in", ReferenceType = "purchase", ReferenceId = 1,
            Quantity = openingStock, BalanceAfter = openingStock, FinancialYear = "2026-27", MovedAt = "2026-09-01",
        });
        await db.SaveChangesAsync();
        return productId;
    }

    private static async Task<int> SeedFarmerAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Availability Test Farmer" });
        await db.SaveChangesAsync();
        return db.Farmers.First().Id;
    }

    private static async Task<int> SeedQuotationAsync(AppDbContext db, int farmerId, string quotationNumber)
    {
        var quotation = new Quotation { FarmerId = farmerId, QuotationNumber = quotationNumber, Date = "2026-09-21", Status = "ordered" };
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();
        return quotation.Id;
    }

    [Fact]
    public async Task AvailabilityWithNoOrdersReportsEverythingAsAvailable()
    {
        using var db = OpenContext();
        var productId = await SeedProductWithStockAsync(db, 100);

        var row = await StockLedger.Availability(db, productId);

        Assert.Equal(100, row.Physical);
        Assert.Equal(0, row.Reserved);
        Assert.Equal(100, row.Available);
    }

    [Fact]
    public async Task AnOpenOrderReservesItsUndeliveredQuantity()
    {
        using var db = OpenContext();
        var productId = await SeedProductWithStockAsync(db, 100);
        var farmerId = await SeedFarmerAsync(db);
        var quotationId = await SeedQuotationAsync(db, farmerId, "PSH/2026-27/0001");

        var order = new Order { QuotationId = quotationId, FarmerId = farmerId, OrderNumber = "PSH/ORD/2026-27/0001", Date = "2026-09-21", Status = "open" };
        order.Items.Add(new OrderItem { ProductId = productId, Description = "16mm Lateral", Quantity = 30, Unit = "m", RatePaise = 500, AmountPaise = 15000 });
        db.Orders.Add(order);
        await db.SaveChangesAsync();

        var row = await StockLedger.Availability(db, productId);

        Assert.Equal(100, row.Physical);
        Assert.Equal(30, row.Reserved);
        Assert.Equal(70, row.Available);
    }

    [Fact]
    public async Task PartialDeliveryReducesTheReservedAmount()
    {
        using var db = OpenContext();
        var productId = await SeedProductWithStockAsync(db, 100);
        var farmerId = await SeedFarmerAsync(db);
        var quotationId = await SeedQuotationAsync(db, farmerId, "PSH/2026-27/0002");

        var order = new Order { QuotationId = quotationId, FarmerId = farmerId, OrderNumber = "PSH/ORD/2026-27/0002", Date = "2026-09-21", Status = "open" };
        order.Items.Add(new OrderItem { ProductId = productId, Description = "16mm Lateral", Quantity = 30, Unit = "m", RatePaise = 500, AmountPaise = 15000 });
        db.Orders.Add(order);
        await db.SaveChangesAsync();

        await DeliveryChallanLedger.CreateFromOrder(db, order.Id,
            [new DeliveryChallanLedger.DeliveryLineIn(order.Items.First().Id, 20, null)], "shop-owner");

        var row = await StockLedger.Availability(db, productId);

        // Physical dropped by the 20 actually delivered; only the
        // remaining 10 undelivered units are still reserved.
        Assert.Equal(80, row.Physical);
        Assert.Equal(10, row.Reserved);
        Assert.Equal(70, row.Available);
    }

    [Fact]
    public async Task AnInvoicedOrderNoLongerReservesAnything()
    {
        using var db = OpenContext();
        var productId = await SeedProductWithStockAsync(db, 100);
        var farmerId = await SeedFarmerAsync(db);
        var quotationId = await SeedQuotationAsync(db, farmerId, "PSH/2026-27/0003");

        var order = new Order { QuotationId = quotationId, FarmerId = farmerId, OrderNumber = "PSH/ORD/2026-27/0003", Date = "2026-09-21", Status = "invoiced" };
        order.Items.Add(new OrderItem { ProductId = productId, Description = "16mm Lateral", Quantity = 30, Unit = "m", RatePaise = 500, AmountPaise = 15000 });
        db.Orders.Add(order);
        await db.SaveChangesAsync();

        var row = await StockLedger.Availability(db, productId);

        Assert.Equal(0, row.Reserved);
        Assert.Equal(100, row.Available);
    }
}
