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

/// <summary>Port of Python's Purchase (app/models/stock.py). PurchaseItem
/// (the shop's own priced-stock lines) is deferred -- this slice only
/// carries the BIS-category quantities the Purchase Register actually
/// runs on. See PORT_STATUS.md.</summary>
public class Purchase : EntityBase
{
    public int SupplierId { get; set; }
    public int? ManufacturingCompanyId { get; set; }
    public string BillNo { get; set; } = "";
    public string BillDate { get; set; } = "";
    public string FinancialYear { get; set; } = "";
    public long TotalPaise { get; set; } = 0;

    public List<PurchaseComponentItem> ComponentItems { get; set; } = new();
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
