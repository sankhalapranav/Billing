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
/// Port of Python's PurchaseIn, minus `items` (PurchaseItem -- the shop's
/// own priced-stock lines -- is deferred in this port, see PORT_STATUS.md).
/// `component_quantities` is the BIS-category quantities the Purchase
/// Register/Stock Book actually run on -- the only thing this slice needs.
/// </summary>
public record PurchaseIn(
    int SupplierId,
    int? ManufacturingCompanyId,
    string BillNo,
    string BillDate,
    string FinancialYear,
    Dictionary<string, double> ComponentQuantities
);

public record PurchaseComponentItemOut(string CategoryCode, double Quantity);

public record PurchaseOut(
    int Id,
    int SupplierId,
    int? ManufacturingCompanyId,
    string BillNo,
    string BillDate,
    string FinancialYear,
    long TotalPaise,
    List<PurchaseComponentItemOut> ComponentItems
);

public record OpeningBalancesIn(int CompanyId, string FinancialYear, Dictionary<string, double> Quantities);

public record OpeningBalancesOut(int CompanyId, string FinancialYear, Dictionary<string, double> Quantities, bool IsExplicit);

public record GstrFilingIn(int CompanyId, string FinancialYear, int Month, string? Gstr3bFiledOn, string? Gstr1FiledOn);

public record GstrFilingOut(int CompanyId, string FinancialYear, int Month, string? Gstr3bFiledOn, string? Gstr1FiledOn);
