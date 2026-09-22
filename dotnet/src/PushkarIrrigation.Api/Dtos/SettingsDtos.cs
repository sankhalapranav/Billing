namespace PushkarIrrigation.Api.Dtos;

public record SettingsOut(
    int Id,
    string ShopName,
    string? Mobile,
    string? Address,
    string? Gstin,
    string? LogoPath,
    double DefaultCgstPct,
    double DefaultSgstPct,
    int FyStartMonth,
    string InvoicePrefix,
    string UiLanguage,
    string? State
);

public record SettingsIn(
    string? ShopName,
    string? Mobile,
    string? Address,
    string? Gstin,
    double? DefaultCgstPct,
    double? DefaultSgstPct,
    string? InvoicePrefix,
    string? UiLanguage,
    string? State
);

public record SettingsLogoOut(string LogoPath);
