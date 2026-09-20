namespace PushkarIrrigation.Api.Dtos;

public record QuotationSettingsOut(
    int Id,
    string? TermsText,
    int? DefaultCropId,
    string? DefaultSpacingLabel,
    string? DefaultIrrigationSetType,
    double DefaultCgstPct,
    double DefaultSgstPct,
    long DefaultFileExpensePaise
);

public record QuotationSettingsIn(
    string? TermsText,
    int? DefaultCropId,
    string? DefaultSpacingLabel,
    string? DefaultIrrigationSetType,
    double? DefaultCgstPct,
    double? DefaultSgstPct,
    long? DefaultFileExpensePaise
);

public record QuotationItemIn(
    int? ProductId,
    string Description,
    double Quantity,
    string Unit,
    long RatePaise,
    int SortOrder = 0
);

public record QuotationItemOut(
    int Id,
    int? ProductId,
    string Description,
    double Quantity,
    string Unit,
    long RatePaise,
    long AmountPaise,
    int SortOrder
);

public record QuotationIn(
    int? SchemeFileId,
    int? SchemeId,
    int FarmerId,
    string Date,
    int? CropId,
    string? SpacingLabel,
    string? IrrigationSetType,
    double? AreaHa,
    double CgstPct,
    double SgstPct,
    double SubsidyPct,
    long FileExpensePaise,
    long AmountDepositedPaise,
    List<QuotationItemIn> Items
);

public record QuotationOut(
    int Id,
    int? SchemeFileId,
    int? SchemeId,
    int FarmerId,
    string QuotationNumber,
    string Date,
    int? CropId,
    string? SpacingLabel,
    string? IrrigationSetType,
    double? AreaHa,
    double CgstPct,
    double SgstPct,
    double SubsidyPct,
    long FileExpensePaise,
    long AmountDepositedPaise,
    long SubtotalPaise,
    long CgstPaise,
    long SgstPaise,
    long GrandTotalPaise,
    long SubsidyPaise,
    long FarmerPayablePaise,
    string Status,
    List<QuotationItemOut> Items
);
