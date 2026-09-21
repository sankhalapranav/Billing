namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// A farmer returning already-invoiced drip components (defective
/// equipment, wrong size delivered, etc.). Genuinely new -- there is no
/// Python precedent to port; see PORT_STATUS.md's own Returns wave for
/// the honest scoping notes. Always against a specific Invoice (never a
/// bare "return with no sale on file"), and each line is capped at that
/// invoice line's own remaining-returnable quantity
/// (SalesReturnLedger.RemainingReturnableQuantity) -- enforced at the
/// point of creation, not just trusted from the caller.
/// </summary>
public class SalesReturn : EntityBase
{
    public int InvoiceId { get; set; }
    public string Date { get; set; } = "";
    public string? Reason { get; set; }
    public long TotalPaise { get; set; } = 0;

    public List<SalesReturnItem> Items { get; set; } = new();
}

public class SalesReturnItem : EntityBase
{
    public int SalesReturnId { get; set; }
    public int InvoiceItemId { get; set; }
    public int? ProductId { get; set; }
    public double Quantity { get; set; }
    public long RatePaise { get; set; }
    public long AmountPaise { get; set; }

    // Carried through from the originating InvoiceItem's own BatchNo --
    // the returned stock goes back into the same batch it was invoiced
    // from, same traceability convention StockMovement.BatchNo already
    // follows for purchases/sales.
    public string? BatchNo { get; set; }
}

/// <summary>The dealer returning already-purchased components to a
/// supplier (defective delivery, wrong item, etc.). Mirrors SalesReturn
/// structurally -- always against a specific Purchase, each line capped
/// at that purchase line's remaining-returnable quantity.</summary>
public class PurchaseReturn : EntityBase
{
    public int PurchaseId { get; set; }
    public string Date { get; set; } = "";
    public string? Reason { get; set; }
    public long TotalPaise { get; set; } = 0;

    public List<PurchaseReturnItem> Items { get; set; } = new();
}

public class PurchaseReturnItem : EntityBase
{
    public int PurchaseReturnId { get; set; }
    public int PurchaseItemId { get; set; }
    public int ProductId { get; set; }
    public double Quantity { get; set; }
    public long RatePaise { get; set; }
    public long AmountPaise { get; set; }
    public string? BatchNo { get; set; }
}
