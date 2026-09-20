namespace PushkarIrrigation.Api.Dtos;

public record SchemeSettingsOut(
    int SchemeId,
    string? HsnNo,
    string FinancialYear,
    string? JurisdictionTown,
    double CgstPct,
    double SgstPct
);

public record SchemeSettingsIn(
    string? HsnNo,
    string FinancialYear,
    string? JurisdictionTown,
    double CgstPct,
    double SgstPct
);
