namespace PushkarIrrigation.Api.Dtos;

public record ManufacturingCompanyOut(
    int Id,
    string Name,
    string? TechnicalRepresentativeName,
    string? LayoutPreparedBy,
    string? Mobile,
    string? CmlPipe,
    string? CmlSubMainLine,
    string? CmlLateral,
    string? CmlFilter,
    string? CmlSandFilter,
    string? Gstin,
    string? Address,
    bool IsDripCompany,
    bool IsActive
);

public record ManufacturingCompanyIn(
    string Name,
    string? TechnicalRepresentativeName,
    string? LayoutPreparedBy,
    string? Mobile,
    string? CmlPipe,
    string? CmlSubMainLine,
    string? CmlLateral,
    string? CmlFilter,
    string? CmlSandFilter,
    string? Gstin,
    string? Address,
    bool IsDripCompany = false,
    bool IsActive = true
);
