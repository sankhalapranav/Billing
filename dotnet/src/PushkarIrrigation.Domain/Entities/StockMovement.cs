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

    // Carried through from the originating PurchaseItem/InvoiceItem's own
    // BatchNo, purely for traceability on this movement's own row (e.g. a
    // per-product stock ledger view) -- does not change the running-balance
    // math above, which stays per-product only, same as the rest of this
    // model.
    public string? BatchNo { get; set; }

    // Carried through from the originating PurchaseItem.IsBillable so a
    // Stock Book/report view can show non-billable stock movements
    // separately without re-joining back to PurchaseItem. "out" (invoice)
    // movements are always true -- an invoiced sale is definitionally
    // billed to the customer, whatever stock-in mix it drew from.
    public bool IsBillable { get; set; } = true;
}
