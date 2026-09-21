namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's Supplier (app/models/stock.py).</summary>
public class Supplier : EntityBase
{
    public string Name { get; set; } = "";
    public string? Mobile { get; set; }
    public string? Gstin { get; set; }
    public string? Address { get; set; }
    public string? State { get; set; }
    public string? ContactPerson { get; set; }
}

/// <summary>Port of Python's Purchase (app/models/stock.py). Carries
/// both the BIS-category quantities the Purchase Register runs on
/// (ComponentItems) and the shop's own priced stock-in lines (Items --
/// PurchaseItem, ported alongside StockMovement so current_stock/
/// low-stock/the stock ledger/purchase batches have something to run
/// on; see StockLedger.cs). TotalPaise stays computed from Items when
/// present (0 for a purchase with only ComponentItems, same as before).</summary>
public class Purchase : EntityBase
{
    public int SupplierId { get; set; }
    public int? ManufacturingCompanyId { get; set; }
    public string BillNo { get; set; } = "";
    public string BillDate { get; set; } = "";
    public string FinancialYear { get; set; } = "";
    public long TotalPaise { get; set; } = 0;

    public List<PurchaseComponentItem> ComponentItems { get; set; } = new();
    public List<PurchaseItem> Items { get; set; } = new();
}

/// <summary>A bill's quantities against the nine fixed BIS
/// micro-irrigation component categories -- port of Python's
/// PurchaseComponentItem.</summary>
public class PurchaseComponentItem : EntityBase
{
    public int PurchaseId { get; set; }
    public string CategoryCode { get; set; } = "";
    public double Quantity { get; set; } = 0.0;
}

/// <summary>The shop's own priced stock-in line, one per catalog
/// Product on a bill -- port of Python's PurchaseItem
/// (app/models/stock.py). BatchNo is a plain free-text string typed on
/// the line, not a separate batch/lot entity -- a "batch" is simply the
/// set of PurchaseItem rows that share the same BatchNo, matching the
/// Python original exactly (no expiry/FIFO concept either side).
/// Posting a Purchase with Items queues a StockMovement per line via
/// StockLedger.PostPurchaseStockIn.</summary>
public class PurchaseItem : EntityBase
{
    public int PurchaseId { get; set; }
    public int ProductId { get; set; }
    public double Quantity { get; set; }
    public long RatePaise { get; set; }
    public double GstPct { get; set; }
    public long AmountPaise { get; set; }
    public string? BatchNo { get; set; }

    // Genuinely new, not a Python port: a cash purchase with no GST bill
    // behind it is still real, sellable stock -- StockLedger posts a
    // movement for it exactly like a billable line (physical stock
    // doesn't know or care whether a bill exists). IsBillable exists so
    // the *reporting* layer (PurchaseLedger's Annexure 5A GST register,
    // a future GST purchase report) can exclude it, while the Stock
    // Book/current-stock figures still count it -- see PurchaseLedger.cs
    // for where that exclusion is applied. Defaults true so every
    // existing row/test (all entered against a real GST bill) is
    // unaffected.
    public bool IsBillable { get; set; } = true;
    public string? PaymentMode { get; set; } // Cash / UPI / Bank / Credit / Other -- free text, no enum needed for a single display field

    // Computed once at creation time by GstSplitter (PurchasesController.
    // Create / Purchases.razor's own SaveAsync), from GstPct + whether the
    // Purchase's own Supplier.State differs from Settings.State --
    // informational/display fields only, deliberately not folded into
    // AmountPaise/Purchase.TotalPaise, which stay the pre-tax line
    // amount exactly as before this feature existed (StockLedger/
    // PurchaseLedger/the Annexure 5A register all key off quantities and
    // AmountPaise, none of which change meaning here).
    public long CgstPaise { get; set; } = 0;
    public long SgstPaise { get; set; } = 0;
    public long IgstPaise { get; set; } = 0;
}

/// <summary>The one figure of the year that is typed, per authorised
/// company and BIS component category -- port of Python's
/// ComponentOpeningBalance.</summary>
public class ComponentOpeningBalance : EntityBase
{
    public int ManufacturingCompanyId { get; set; }
    public string FinancialYear { get; set; } = "";
    public string CategoryCode { get; set; } = "";
    public double Quantity { get; set; } = 0.0;
}

/// <summary>GSTR-3B / GSTR-1 filed-on dates, one row per authorised
/// company per month of a financial year -- port of Python's
/// GstrFiling.</summary>
public class GstrFiling : EntityBase
{
    public int ManufacturingCompanyId { get; set; }
    public string FinancialYear { get; set; } = "";
    public int Month { get; set; } // calendar month number, 1-12
    public string? Gstr3bFiledOn { get; set; }
    public string? Gstr1FiledOn { get; set; }
}
