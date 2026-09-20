namespace PushkarIrrigation.Api.Dtos;

public record BoqItemIn(
    string Name,
    double Quantity,
    string Unit,
    string Section,
    string? BatchNo = null,
    string? CmlNo = null,
    string? SizeSpec = null,
    long? GovtRatePaise = null,
    long RatePaise = 0,
    int? ProductId = null,
    int SortOrder = 0
);

public record BoqItemOut(
    int Id,
    int SchemeFileId,
    int? DesignId,
    int? ProductId,
    string Name,
    string? BatchNo,
    string? CmlNo,
    string? SizeSpec,
    double Quantity,
    string Unit,
    long? GovtRatePaise,
    long RatePaise,
    long AmountPaise,
    string Section,
    int SortOrder
);
