using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for DeliveryChallanLedger.CreateFromOrder (Wave K)
/// -- the Order-driven sibling of Create (Wave D), which snapshots a
/// SchemeFile's BOQ and never moves stock. This one caps each line at
/// its OrderItem's own remaining-deliverable quantity, actually posts
/// stock movements, supports multiple partial deliveries against the
/// same order line, and marks the Order "delivered" once every line's
/// remaining quantity reaches zero.
/// </summary>
public class DeliveryChallanFromOrderTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_dc_from_order_test_{Guid.NewGuid():N}.db");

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

    private static async Task<(int orderId, int orderItemId, int productId)> SeedOrderAsync(AppDbContext db, double quantity = 100)
    {
        db.ProductCategories.Add(new ProductCategory { Name = "Pipe", ComponentCategory = "pvc_pipe" });
        await db.SaveChangesAsync();
        db.Products.Add(new Product { CategoryId = db.ProductCategories.First().Id, SizeSpec = "16mm", Unit = "m" });
        await db.SaveChangesAsync();
        var productId = db.Products.First().Id;

        db.Farmers.Add(new Farmer { Name = "DC From Order Test Farmer" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();

        var quotation = new Quotation { FarmerId = farmer.Id, QuotationNumber = "PSH/2026-27/0001", Date = "2026-09-21", Status = "ordered" };
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();

        var order = new Order
        {
            QuotationId = quotation.Id, FarmerId = farmer.Id, OrderNumber = "PSH/ORD/2026-27/0001", Date = "2026-09-21",
            GrandTotalPaise = 50000, Status = "open",
        };
        order.Items.Add(new OrderItem { ProductId = productId, Description = "16mm Lateral", Quantity = quantity, Unit = "m", RatePaise = 500, AmountPaise = (long)(quantity * 500) });
        db.Orders.Add(order);
        await db.SaveChangesAsync();

        return (order.Id, order.Items.First().Id, productId);
    }

    [Fact]
    public async Task CreateFromOrderPostsAStockOutMovementForEachProductLinkedLine()
    {
        using var db = OpenContext();
        var (orderId, orderItemId, productId) = await SeedOrderAsync(db);

        await DeliveryChallanLedger.CreateFromOrder(db, orderId,
            [new DeliveryChallanLedger.DeliveryLineIn(orderItemId, 40, "B-001")], "shop-owner");

        var movement = await db.StockMovements.SingleAsync(m => m.ProductId == productId);
        Assert.Equal("out", movement.MovementType);
        Assert.Equal(40, movement.Quantity);
        Assert.Equal(-40, movement.BalanceAfter);
    }

    [Fact]
    public async Task CreateFromOrderIncrementsDeliveredQuantityAndSupportsPartialDeliveries()
    {
        using var db = OpenContext();
        var (orderId, orderItemId, _) = await SeedOrderAsync(db);

        await DeliveryChallanLedger.CreateFromOrder(db, orderId,
            [new DeliveryChallanLedger.DeliveryLineIn(orderItemId, 50, null)], "shop-owner");
        await DeliveryChallanLedger.CreateFromOrder(db, orderId,
            [new DeliveryChallanLedger.DeliveryLineIn(orderItemId, 50, null)], "shop-owner");

        var orderItem = await db.OrderItems.FindAsync(orderItemId);
        Assert.Equal(100, orderItem!.DeliveredQuantity);

        var order = await db.Orders.FindAsync(orderId);
        Assert.Equal("delivered", order!.Status);
    }

    [Fact]
    public async Task CreateFromOrderRefusesToDeliverMoreThanRemaining()
    {
        using var db = OpenContext();
        var (orderId, orderItemId, _) = await SeedOrderAsync(db, quantity: 50);

        await Assert.ThrowsAsync<DeliveryChallanLedger.DeliveryChallanValidationError>(() =>
            DeliveryChallanLedger.CreateFromOrder(db, orderId,
                [new DeliveryChallanLedger.DeliveryLineIn(orderItemId, 51, null)], "shop-owner"));
    }

    [Fact]
    public async Task CreateFromOrderRefusesAZeroOrNegativeQuantity()
    {
        using var db = OpenContext();
        var (orderId, orderItemId, _) = await SeedOrderAsync(db);

        await Assert.ThrowsAsync<DeliveryChallanLedger.DeliveryChallanValidationError>(() =>
            DeliveryChallanLedger.CreateFromOrder(db, orderId,
                [new DeliveryChallanLedger.DeliveryLineIn(orderItemId, 0, null)], "shop-owner"));
    }

    [Fact]
    public async Task CreateFromOrderNudgesALinkedCaseIntoDeliveryChallanThenStockOut()
    {
        using var db = OpenContext();
        db.Farmers.Add(new Farmer { Name = "DC Case Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "POCRA", NameEn = "POCRA", NameMr = "POCRA" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();
        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "POCRA/2026/002", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();

        var quotation = new Quotation { FarmerId = farmer.Id, SchemeFileId = schemeFile.Id, QuotationNumber = "PSH/2026-27/0002", Date = "2026-09-21", Status = "ordered" };
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();

        var order = new Order { QuotationId = quotation.Id, FarmerId = farmer.Id, SchemeFileId = schemeFile.Id, OrderNumber = "PSH/ORD/2026-27/0002", Date = "2026-09-21", Status = "open" };
        order.Items.Add(new OrderItem { Description = "Item with no ProductId", Quantity = 10, Unit = "No.", RatePaise = 1000, AmountPaise = 10000 });
        db.Orders.Add(order);
        await db.SaveChangesAsync();
        var orderItemId = order.Items.First().Id;

        await DeliveryChallanLedger.CreateFromOrder(db, order.Id,
            [new DeliveryChallanLedger.DeliveryLineIn(orderItemId, 10, null)], "shop-owner");

        var updatedFile = await db.SchemeFiles.FindAsync(schemeFile.Id);
        Assert.Equal(CaseStages.StockOut, updatedFile!.Status);

        var timeline = await CaseStatusLedger.GetTimeline(db, schemeFile.Id);
        Assert.Contains(timeline, h => h.Status == CaseStages.DeliveryChallan);
        Assert.Contains(timeline, h => h.Status == CaseStages.StockOut);
    }

    [Fact]
    public async Task CreateFromOrderOnAnUnknownOrderThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<DeliveryChallanLedger.DeliveryChallanValidationError>(() =>
            DeliveryChallanLedger.CreateFromOrder(db, 999999, [], "shop-owner"));
    }
}
