using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Genuinely new -- Customer (Sales) and Purchase Returns have no
/// Python precedent to port from (see PORT_STATUS.md's own Returns
/// wave). Each return line is capped at its originating invoice/
/// purchase line's own remaining-returnable quantity, enforced here (not
/// just trusted from the caller), and posts the matching stock reversal
/// via StockLedger's own running-balance convention so current stock
/// stays correct without a separate reconciliation step. Shared between
/// SalesReturnsController/PurchaseReturnsController (API) and the
/// SalesReturns.razor/PurchaseReturns.razor MAUI pages (direct DB), same
/// "one copy of the logic" pattern RegisterCsv.ImportPurchasesAsync and
/// LocationUpsert already established in this port.
/// </summary>
public static class ReturnsLedger
{
    public sealed class ReturnValidationError(string message) : Exception(message);

    public sealed record SalesReturnLineIn(int InvoiceItemId, double Quantity);

    public sealed record PurchaseReturnLineIn(int PurchaseItemId, double Quantity);

    /// <summary>How much of one InvoiceItem's own Quantity has not
    /// already been returned -- the originally invoiced quantity minus
    /// every SalesReturnItem recorded against it so far (across every
    /// SalesReturn, not just the most recent one).</summary>
    public static async Task<double> RemainingSalesReturnableQuantity(AppDbContext db, int invoiceItemId)
    {
        var item = await db.InvoiceItems.FindAsync(invoiceItemId);
        if (item is null) return 0.0;
        var alreadyReturned = await db.SalesReturnItems
            .Where(i => i.InvoiceItemId == invoiceItemId)
            .SumAsync(i => (double?)i.Quantity) ?? 0.0;
        return item.Quantity - alreadyReturned;
    }

    public static async Task<double> RemainingPurchaseReturnableQuantity(AppDbContext db, int purchaseItemId)
    {
        var item = await db.PurchaseItems.FindAsync(purchaseItemId);
        if (item is null) return 0.0;
        var alreadyReturned = await db.PurchaseReturnItems
            .Where(i => i.PurchaseItemId == purchaseItemId)
            .SumAsync(i => (double?)i.Quantity) ?? 0.0;
        return item.Quantity - alreadyReturned;
    }

    /// <summary>Records a Customer Return against a real Invoice: caps
    /// each line at its own remaining-returnable quantity, prices it at
    /// the invoiced line's own RatePaise (a return is never re-priced),
    /// and posts a stock "in" reversal per product line via
    /// StockLedger's own running-balance math. Throws
    /// ReturnValidationError (never a raw exception) for anything the
    /// caller should have caught first -- an unknown invoice, a line not
    /// on this invoice, or a quantity exceeding what's left to return.</summary>
    public static async Task<SalesReturn> CreateSalesReturn(AppDbContext db, int invoiceId, string date, string? reason, List<SalesReturnLineIn> lines)
    {
        var invoice = await db.Invoices.Include(i => i.Items).FirstOrDefaultAsync(i => i.Id == invoiceId);
        if (invoice is null) throw new ReturnValidationError("Invoice not found");
        if (lines.Count == 0) throw new ReturnValidationError("A return needs at least one line");

        var salesReturn = new SalesReturn { InvoiceId = invoiceId, Date = date, Reason = reason, TotalPaise = 0 };
        long totalPaise = 0;

        foreach (var line in lines)
        {
            var invoiceItem = invoice.Items.FirstOrDefault(i => i.Id == line.InvoiceItemId);
            if (invoiceItem is null) throw new ReturnValidationError($"Invoice item {line.InvoiceItemId} is not on invoice {invoiceId}");
            if (line.Quantity <= 0) throw new ReturnValidationError("Return quantity must be greater than zero");

            var remaining = await RemainingSalesReturnableQuantity(db, line.InvoiceItemId);
            if (line.Quantity > remaining)
                throw new ReturnValidationError($"Only {remaining} of invoice item {line.InvoiceItemId} is left to return");

            var amountPaise = (long)Math.Round(line.Quantity * invoiceItem.RatePaise);
            totalPaise += amountPaise;
            salesReturn.Items.Add(new SalesReturnItem
            {
                InvoiceItemId = invoiceItem.Id,
                ProductId = invoiceItem.ProductId,
                Quantity = line.Quantity,
                RatePaise = invoiceItem.RatePaise,
                AmountPaise = amountPaise,
                BatchNo = invoiceItem.BatchNo,
            });
        }
        salesReturn.TotalPaise = totalPaise;
        db.SalesReturns.Add(salesReturn);
        await db.SaveChangesAsync();

        PostSalesReturnStockIn(db, salesReturn);
        await db.SaveChangesAsync();
        return salesReturn;
    }

    /// <summary>Records a Purchase Return against a real Purchase --
    /// same shape as CreateSalesReturn, mirrored: caps at the purchase
    /// line's own remaining-returnable quantity, prices at the
    /// purchased line's own RatePaise, posts a stock "out" reversal (the
    /// goods are physically leaving, back to the supplier). Only
    /// PurchaseItem lines (priced stock-in) are returnable -- a
    /// PurchaseComponentItem (BIS-category-only quantity, no linked
    /// Product/stock movement) has nothing to reverse.</summary>
    public static async Task<PurchaseReturn> CreatePurchaseReturn(AppDbContext db, int purchaseId, string date, string? reason, List<PurchaseReturnLineIn> lines)
    {
        var purchase = await db.Purchases.Include(p => p.Items).FirstOrDefaultAsync(p => p.Id == purchaseId);
        if (purchase is null) throw new ReturnValidationError("Purchase not found");
        if (lines.Count == 0) throw new ReturnValidationError("A return needs at least one line");

        var purchaseReturn = new PurchaseReturn { PurchaseId = purchaseId, Date = date, Reason = reason, TotalPaise = 0 };
        long totalPaise = 0;

        foreach (var line in lines)
        {
            var purchaseItem = purchase.Items.FirstOrDefault(i => i.Id == line.PurchaseItemId);
            if (purchaseItem is null) throw new ReturnValidationError($"Purchase item {line.PurchaseItemId} is not on purchase {purchaseId}");
            if (line.Quantity <= 0) throw new ReturnValidationError("Return quantity must be greater than zero");

            var remaining = await RemainingPurchaseReturnableQuantity(db, line.PurchaseItemId);
            if (line.Quantity > remaining)
                throw new ReturnValidationError($"Only {remaining} of purchase item {line.PurchaseItemId} is left to return");

            var amountPaise = (long)Math.Round(line.Quantity * purchaseItem.RatePaise);
            totalPaise += amountPaise;
            purchaseReturn.Items.Add(new PurchaseReturnItem
            {
                PurchaseItemId = purchaseItem.Id,
                ProductId = purchaseItem.ProductId,
                Quantity = line.Quantity,
                RatePaise = purchaseItem.RatePaise,
                AmountPaise = amountPaise,
                BatchNo = purchaseItem.BatchNo,
            });
        }
        purchaseReturn.TotalPaise = totalPaise;
        db.PurchaseReturns.Add(purchaseReturn);
        await db.SaveChangesAsync();

        PostPurchaseReturnStockOut(db, purchaseReturn);
        await db.SaveChangesAsync();
        return purchaseReturn;
    }

    private static void PostSalesReturnStockIn(AppDbContext db, SalesReturn salesReturn)
    {
        var runningBalance = new Dictionary<int, double>();
        foreach (var item in salesReturn.Items.Where(i => i.ProductId is not null))
        {
            var productId = item.ProductId!.Value;
            if (!runningBalance.TryGetValue(productId, out var previous))
                previous = StockLedger.CurrentBalance(db, productId);
            var balanceAfter = previous + item.Quantity;
            runningBalance[productId] = balanceAfter;
            db.StockMovements.Add(new StockMovement
            {
                ProductId = productId,
                MovementType = "in",
                ReferenceType = "sales_return",
                ReferenceId = salesReturn.Id,
                Quantity = item.Quantity,
                BalanceAfter = balanceAfter,
                FinancialYear = FinancialYear.Current(),
                MovedAt = salesReturn.Date,
                BatchNo = item.BatchNo,
                IsBillable = true,
            });
        }
    }

    private static void PostPurchaseReturnStockOut(AppDbContext db, PurchaseReturn purchaseReturn)
    {
        var runningBalance = new Dictionary<int, double>();
        foreach (var item in purchaseReturn.Items)
        {
            if (!runningBalance.TryGetValue(item.ProductId, out var previous))
                previous = StockLedger.CurrentBalance(db, item.ProductId);
            var balanceAfter = previous - item.Quantity;
            runningBalance[item.ProductId] = balanceAfter;
            db.StockMovements.Add(new StockMovement
            {
                ProductId = item.ProductId,
                MovementType = "out",
                ReferenceType = "purchase_return",
                ReferenceId = purchaseReturn.Id,
                Quantity = item.Quantity,
                BalanceAfter = balanceAfter,
                FinancialYear = FinancialYear.Current(),
                MovedAt = purchaseReturn.Date,
                BatchNo = item.BatchNo,
                IsBillable = true,
            });
        }
    }
}
