namespace PushkarIrrigation.Api.Dtos;

public record ProductOut(
    int Id,
    int CategoryId,
    string SizeSpec,
    string Unit,
    long? GovtRatePaise,
    long DefaultRatePaise,
    int SortOrder,
    bool IsActive,
    string? Brand,
    string? Model,
    string? Hsn,
    double GstPct,
    long? MrpPaise,
    int? WarrantyMonths,
    bool SerialNumberRequired,
    double? MinStockOverride,
    bool SubsidyEligible,
    string? SubsidySchemeName,
    double? SubsidyPct,
    long? MaxSubsidyAmountPaise,
    int? ManufacturingCompanyId
);

public record ProductCategoryOut(
    int Id,
    string Name,
    string Section,
    int SortOrder,
    string? ComponentCategory,
    List<ProductOut> Products
);

/// <summary>Create/update payload for an Agricultural Equipment
/// product -- the drip catalog's own Products screen only ever needs
/// the plain rate-update Update(id, defaultRatePaise, govtRatePaise)
/// endpoint above, so this carries the equipment-only fields
/// separately rather than widening that endpoint's query-string
/// signature.</summary>
public record EquipmentIn(
    int CategoryId,
    string SizeSpec,
    string Unit,
    long DefaultRatePaise,
    long? GovtRatePaise,
    string? Brand,
    string? Model,
    string? Hsn,
    double GstPct,
    long? MrpPaise,
    int? WarrantyMonths,
    bool SerialNumberRequired,
    double? MinStockOverride,
    bool SubsidyEligible,
    string? SubsidySchemeName,
    double? SubsidyPct,
    long? MaxSubsidyAmountPaise,
    int? ManufacturingCompanyId = null
);
