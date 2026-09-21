namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// One running-balance snapshot for a product -- direct port of
/// Python's StockMovement (app/models/stock.py). Per-product only, not
/// per-batch: BalanceAfter is the previous latest movement's
/// BalanceAfter plus/minus this movement's own Quantity, written once
/// at insert time (StockLedger.PostPurchaseStockIn/PostInvoiceStockOut),
/// not recomputed by summing every movement on every read -- current
/// stock for a product is simply its most recent StockMovement row's
/// BalanceAfter (0 if none exists yet). No FIFO/per-batch consumption
/// anywhere in this model, matching the Python original exactly.
/// </summary>
public class StockMovement : EntityBase
{
    public int ProductId { get; set; }
    public string MovementType { get; set; } = ""; // "in" / "out"
    public string ReferenceType { get; set; } = ""; // "purchase" / "invoice" / "adjustment"
    public int? ReferenceId { get; set; }
    public double Quantity { get; set; }
    public double BalanceAfter { get; set; }
    public string FinancialYear { get; set; } = "";
    public string MovedAt { get; set; } = "";
}
