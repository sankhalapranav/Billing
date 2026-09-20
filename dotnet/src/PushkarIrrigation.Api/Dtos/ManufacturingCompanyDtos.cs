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
    string? Address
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
    string? Address
);
