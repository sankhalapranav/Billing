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
    string? SizeSpec = null,
    double DiscountPct = 0.0,
    int SortOrder = 0
);

public record QuotationItemOut(
    int Id,
    int? ProductId,
    string Description,
    string? SizeSpec,
    double Quantity,
    string Unit,
    long RatePaise,
    double DiscountPct,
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
    List<QuotationItemIn> Items,
    string? ApplicationId = null,
    string? BankName = null,
    string? BankBranch = null,
    string? BankAccountNo = null,
    string? BankIfscCode = null,
    int? ProjectId = null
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
    List<QuotationItemOut> Items,
    string? ApplicationId,
    string? BankName,
    string? BankBranch,
    string? BankAccountNo,
    string? BankIfscCode,
    int? ProjectId,
    int VersionNumber,
    bool IsLocked,
    int? RootQuotationId,
    int? SupersededByQuotationId
);
