namespace PushkarIrrigation.Api.Dtos;

public record ProductOut(
    int Id,
    int CategoryId,
    string SizeSpec,
    string Unit,
    long? GovtRatePaise,
    long DefaultRatePaise,
    int SortOrder,
    bool IsActive
);

public record ProductCategoryOut(
    int Id,
    string Name,
    string Section,
    int SortOrder,
    string? ComponentCategory,
    List<ProductOut> Products
);
