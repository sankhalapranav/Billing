namespace PushkarIrrigation.Api.Dtos;

public record SupplierIn(
    string Name,
    string? Mobile,
    string? Gstin,
    string? Address,
    string? State,
    string? ContactPerson
);

public record SupplierOut(
    int Id,
    string Name,
    string? Mobile,
    string? Gstin,
    string? Address,
    string? State,
    string? ContactPerson
);

/// <summary>
/// Port of Python's PurchaseIn. `component_quantities` is the
/// BIS-category quantities the Purchase Register/Stock Book run on.
/// `items` is the shop's own priced stock-in lines (PurchaseItem) --
/// optional, since a purchase with only component quantities (the
/// original slice of this port) is still valid; when present, each
/// queues a StockMovement via StockLedger.PostPurchaseStockIn.
/// </summary>
public record PurchaseIn(
    int SupplierId,
    int? ManufacturingCompanyId,
    string BillNo,
    string BillDate,
    string FinancialYear,
    Dictionary<string, double> ComponentQuantities,
    List<PurchaseItemIn>? Items = null
);

public record PurchaseItemIn(
    int ProductId, double Quantity, long RatePaise, double GstPct, string? BatchNo = null, bool IsBillable = true,
    string? PaymentMode = null, List<PurchaseSerialIn>? Serials = null
);

/// <summary>One physical unit's identifying numbers, captured at
/// purchase time for a serial-tracked equipment product -- see
/// SerialLedger's own doc comment.</summary>
public record PurchaseSerialIn(string SerialNumber, string? EngineNumber = null, string? ChassisNumber = null);

public record PurchaseItemOut(int Id, int ProductId, double Quantity, long RatePaise, double GstPct, long AmountPaise, string? BatchNo, bool IsBillable, string? PaymentMode, long CgstPaise, long SgstPaise, long IgstPaise);

public record PurchaseComponentItemOut(string CategoryCode, double Quantity);

public record PurchaseOut(
    int Id,
    int SupplierId,
    int? ManufacturingCompanyId,
    string BillNo,
    string BillDate,
    string FinancialYear,
    long TotalPaise,
    List<PurchaseComponentItemOut> ComponentItems,
    List<PurchaseItemOut> Items
);

public record PurchaseBatchOut(string BatchNo, int? ProductId, double TotalQuantity, double AllocatedQuantity, double RemainingQuantity);

public record OpeningBalancesIn(int CompanyId, string FinancialYear, Dictionary<string, double> Quantities);

public record OpeningBalancesOut(int CompanyId, string FinancialYear, Dictionary<string, double> Quantities, bool IsExplicit);

public record GstrFilingIn(int CompanyId, string FinancialYear, int Month, string? Gstr3bFiledOn, string? Gstr1FiledOn);

public record GstrFilingOut(int CompanyId, string FinancialYear, int Month, string? Gstr3bFiledOn, string? Gstr1FiledOn);

public record PurchaseImportResultOut(int Created, int SkippedDuplicates, int TotalRows);
