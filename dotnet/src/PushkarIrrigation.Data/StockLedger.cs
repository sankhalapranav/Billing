using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Direct port of the Python backend's app/services/stock_engine.py --
/// current_stock, post_purchase_stock_in, post_invoice_stock_out --
/// plus the query shapes app/routers/stock.py's current_stock/low_stock/
/// stock_ledger endpoints and purchases.py's batches endpoint run on.
/// Per-product running balance only, no FIFO/per-batch consumption,
/// same as the Python original -- see StockMovement.cs's own doc
/// comment for why. LowStockThreshold mirrors Python's own hardcoded
/// module constant (stock.py's LOW_STOCK_THRESHOLD = 10) rather than a
/// per-product field, since Product has no threshold column in either
/// backend.
/// </summary>
public static class StockLedger
{
    public const double LowStockThreshold = 10;

    /// <summary>Current stock for one product: the most recent
    /// StockMovement's BalanceAfter, or 0 if it has never moved --
    /// never recomputed by summing every movement.</summary>
    public static double CurrentBalance(AppDbContext db, int productId) =>
        db.StockMovements
            .Where(m => m.ProductId == productId)
            .OrderByDescending(m => m.Id)
            .Select(m => (double?)m.BalanceAfter)
            .FirstOrDefault() ?? 0.0;

    /// <summary>Queues one "in" StockMovement per priced line on a
    /// Purchase -- call after the Purchase (with its Items already
    /// attached) is added to the context, before SaveChangesAsync, same
    /// as Python's post_purchase_stock_in hook in routers/purchases.py's
    /// own create endpoint. Tracks each product's running balance
    /// in-memory across this call rather than re-querying CurrentBalance
    /// per line -- two lines of the same product on one bill (two
    /// batches, say) would otherwise both read the same stale
    /// pre-purchase balance, since EF Core (unlike SQLAlchemy's default
    /// autoflush) doesn't see a StockMovement added earlier in this same
    /// loop until SaveChanges actually runs.</summary>
    public static void PostPurchaseStockIn(AppDbContext db, Purchase purchase)
    {
        var runningBalance = new Dictionary<int, double>();
        foreach (var item in purchase.Items)
        {
            if (!runningBalance.TryGetValue(item.ProductId, out var previous))
                previous = CurrentBalance(db, item.ProductId);
            var balanceAfter = previous + item.Quantity;
            runningBalance[item.ProductId] = balanceAfter;
            db.StockMovements.Add(new StockMovement
            {
                ProductId = item.ProductId,
                MovementType = "in",
                ReferenceType = "purchase",
                ReferenceId = purchase.Id,
                Quantity = item.Quantity,
                BalanceAfter = balanceAfter,
                FinancialYear = purchase.FinancialYear,
                MovedAt = purchase.BillDate,
                BatchNo = item.BatchNo,
                IsBillable = item.IsBillable,
            });
        }
    }

    /// <summary>Queues one "out" StockMovement per product-linked
    /// InvoiceItem -- call from QuotationsController.ConvertToInvoice
    /// once the Invoice (with its Items already attached) is added,
    /// before SaveChangesAsync, same as Python's post_invoice_stock_out
    /// hook in routers/quotations.py's own convert-to-invoice endpoint.
    /// FinancialYear is computed from today's date (not the invoice's
    /// own Date field), matching the Python original exactly. Same
    /// in-memory running-balance tracking as PostPurchaseStockIn, for
    /// the same reason (two invoice lines for the same product).</summary>
    public static void PostInvoiceStockOut(AppDbContext db, Invoice invoice)
    {
        var fy = FinancialYear.Current();
        var runningBalance = new Dictionary<int, double>();
        foreach (var item in invoice.Items.Where(i => i.ProductId is not null))
        {
            var productId = item.ProductId!.Value;
            if (!runningBalance.TryGetValue(productId, out var previous))
                previous = CurrentBalance(db, productId);
            var balanceAfter = previous - item.Quantity;
            runningBalance[productId] = balanceAfter;
            db.StockMovements.Add(new StockMovement
            {
                ProductId = productId,
                MovementType = "out",
                ReferenceType = "invoice",
                ReferenceId = invoice.Id,
                Quantity = item.Quantity,
                BalanceAfter = balanceAfter,
                FinancialYear = fy,
                MovedAt = invoice.Date,
                BatchNo = item.BatchNo,
                IsBillable = true,
            });
        }
    }

    /// <summary>Genuinely new -- the Order-driven equivalent of
    /// PostInvoiceStockOut (see DeliveryChallanLedger.CreateFromOrder,
    /// Wave K): posts one "out" StockMovement per product-linked line on
    /// a DeliveryChallan, called after the challan (with its Items
    /// already attached) is added to the context, before
    /// SaveChangesAsync -- same in-memory running-balance tracking, for
    /// the same reason (two lines of the same product on one challan).
    /// This is deliberately the *only* place Order-driven stock moves --
    /// OrderLedger.ConvertToInvoice never calls PostInvoiceStockOut, so
    /// an Order-sourced Invoice never double-posts what its own
    /// DeliveryChallan(s) already moved (see OrderLedger.cs's own doc
    /// comment).</summary>
    public static void PostDeliveryChallanStockOut(AppDbContext db, DeliveryChallan challan)
    {
        var fy = FinancialYear.Current();
        var runningBalance = new Dictionary<int, double>();
        foreach (var item in challan.Items.Where(i => i.ProductId is not null))
        {
            var productId = item.ProductId!.Value;
            if (!runningBalance.TryGetValue(productId, out var previous))
                previous = CurrentBalance(db, productId);
            var balanceAfter = previous - item.Quantity;
            runningBalance[productId] = balanceAfter;
            db.StockMovements.Add(new StockMovement
            {
                ProductId = productId,
                MovementType = "out",
                ReferenceType = "delivery_challan",
                ReferenceId = challan.Id,
                Quantity = item.Quantity,
                BalanceAfter = balanceAfter,
                FinancialYear = fy,
                MovedAt = challan.Date,
                BatchNo = item.BatchNo,
                IsBillable = true,
            });
        }
    }

    public sealed record AvailabilityRow(double Physical, double Reserved, double Available);

    /// <summary>"Stock Reservation" (spec section 11): Physical is the
    /// real current balance; Reserved is the undelivered quantity
    /// (Quantity - DeliveredQuantity) across every still-open Order line
    /// for this product -- a plain computed read, not a separate
    /// mutable ledger, so it can never drift out of sync with the
    /// Orders it's derived from. Available = Physical - Reserved, and
    /// can go negative (over-committed) same as the reference spec's
    /// own plain arithmetic -- this reports the number, it doesn't
    /// enforce it (DeliveryChallanLedger.CreateFromOrder is the one
    /// place that actually blocks over-delivery, against Ordered/
    /// Delivered, not against Physical/Reserved).</summary>
    public static async Task<AvailabilityRow> Availability(AppDbContext db, int productId)
    {
        var physical = CurrentBalance(db, productId);
        var reserved = await (
            from item in db.OrderItems
            join order in db.Orders on item.OrderId equals order.Id
            where item.ProductId == productId && order.Status == "open"
            select item.Quantity - item.DeliveredQuantity
        ).SumAsync();
        return new AvailabilityRow(physical, reserved, physical - reserved);
    }

    public sealed record CurrentStockRow(int ProductId, string Category, string SizeSpec, string Unit, double Balance, string Section, double? MinStockOverride);

    /// <summary>Port of stock.py's current_stock: every active Product
    /// with its latest movement balance (0 for a product that's never
    /// moved). A single grouped query rather than Python's per-product
    /// loop, same result. Section/MinStockOverride are genuinely new
    /// (see Product.cs/ProductCategory.cs) -- carried through so callers
    /// can split Drip vs. Equipment stock and apply a per-product
    /// low-stock threshold without a second query.</summary>
    public static async Task<List<CurrentStockRow>> CurrentStock(AppDbContext db)
    {
        var products = await db.Products
            .Where(p => p.IsActive)
            .Join(db.ProductCategories, p => p.CategoryId, c => c.Id, (p, c) => new { p.Id, Category = c.Name, p.SizeSpec, p.Unit, c.Section, p.MinStockOverride })
            .ToListAsync();

        // Two plain queries (latest movement id per product, then that
        // row's own balance) rather than a GroupBy().Select(g =>
        // g.OrderBy().First()) one-liner -- the latter is a well-known
        // EF Core/SQLite translation trap (silently falls back to
        // client-side evaluation or throws, depending on provider
        // version), while MAX(Id) GROUP BY ProductId is a plain,
        // reliably-translated aggregate.
        var latestIds = await db.StockMovements
            .GroupBy(m => m.ProductId)
            .Select(g => g.Max(m => m.Id))
            .ToListAsync();
        var latestByProduct = await db.StockMovements
            .Where(m => latestIds.Contains(m.Id))
            .ToDictionaryAsync(m => m.ProductId, m => m.BalanceAfter);

        return products
            .Select(p => new CurrentStockRow(p.Id, p.Category, p.SizeSpec, p.Unit, latestByProduct.GetValueOrDefault(p.Id, 0.0), p.Section, p.MinStockOverride))
            .ToList();
    }

    /// <summary>Port of stock.py's low_stock: current_stock filtered to
    /// balance below threshold -- a product's own MinStockOverride when
    /// it has one, else the global LowStockThreshold, same as before for
    /// every product that's never set an override.</summary>
    public static async Task<List<CurrentStockRow>> LowStock(AppDbContext db) =>
        (await CurrentStock(db)).Where(r => r.Balance < (r.MinStockOverride ?? LowStockThreshold)).ToList();

    public sealed record StockMovementRow(string MovementType, string ReferenceType, int? ReferenceId, double Quantity, double BalanceAfter, string MovedAt);

    /// <summary>Port of stock.py's stock_ledger: one product's
    /// StockMovement history, oldest first, optionally scoped to a
    /// financial year.</summary>
    public static async Task<List<StockMovementRow>> StockLedgerFor(AppDbContext db, int productId, string? financialYear)
    {
        var query = db.StockMovements.Where(m => m.ProductId == productId);
        if (financialYear is not null) query = query.Where(m => m.FinancialYear == financialYear);
        var rows = await query.OrderBy(m => m.Id).ToListAsync();
        return rows.Select(m => new StockMovementRow(m.MovementType, m.ReferenceType, m.ReferenceId, m.Quantity, m.BalanceAfter, m.MovedAt)).ToList();
    }

    public sealed record BatchRow(string BatchNo, int? ProductId, double TotalQuantity, double AllocatedQuantity, double RemainingQuantity);

    /// <summary>Port of purchases.py's batches endpoint: every distinct
    /// BatchNo ever purchased (optionally scoped to a product), with its
    /// total purchased quantity, the quantity already allocated to a
    /// BoqItem carrying the same BatchNo, and what's left. Same
    /// documented caveat as the Python original: a conservative,
    /// always-live-computed estimate, not true FIFO consumption
    /// tracking -- it double-counts until a filing is actually invoiced,
    /// same honest gap Python itself carries.</summary>
    public static async Task<List<BatchRow>> Batches(AppDbContext db, int? productId)
    {
        var itemsQuery = db.PurchaseItems.Where(i => i.BatchNo != null && i.BatchNo != "");
        if (productId is not null) itemsQuery = itemsQuery.Where(i => i.ProductId == productId);
        var items = await itemsQuery.ToListAsync();
        if (items.Count == 0) return [];

        var purchaseIds = items.Select(i => i.PurchaseId).Distinct().ToList();
        var purchasesById = await db.Purchases
            .Where(p => purchaseIds.Contains(p.Id))
            .ToDictionaryAsync(p => p.Id, p => p);

        var allocatedByBatch = await db.BoqItems
            .Where(b => b.BatchNo != null && b.BatchNo != "")
            .GroupBy(b => b.BatchNo!)
            .Select(g => new { BatchNo = g.Key, Allocated = g.Sum(b => b.Quantity) })
            .ToDictionaryAsync(x => x.BatchNo, x => x.Allocated);

        return items
            .GroupBy(i => (i.BatchNo!, i.ProductId))
            .Select(g =>
            {
                var total = g.Sum(i => i.Quantity);
                var allocated = allocatedByBatch.GetValueOrDefault(g.Key.Item1, 0.0);
                var mostRecentBillDate = g
                    .Select(i => purchasesById.TryGetValue(i.PurchaseId, out var p) ? p.BillDate : "")
                    .Max() ?? "";
                return (Row: new BatchRow(g.Key.Item1, g.Key.ProductId, total, allocated, total - allocated), mostRecentBillDate);
            })
            .OrderByDescending(x => x.mostRecentBillDate)
            .Select(x => x.Row)
            .ToList();
    }
}
