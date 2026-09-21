namespace PushkarIrrigation.Api.Dtos;

public record ProductSerialOut(int Id, int ProductId, string SerialNumber, string? EngineNumber, string? ChassisNumber, string Status);

public record AssignSerialsIn(List<string> SerialNumbers);

public record SerialTraceOut(
    string SerialNumber, string? EngineNumber, string? ChassisNumber, string Status,
    int ProductId, string ProductSizeSpec,
    int PurchaseId, string PurchaseBillNo, string PurchaseBillDate,
    int? InvoiceId, string? InvoiceNumber, string? InvoiceDate,
    int? FarmerId, string? FarmerName, string? SoldOn, string? WarrantyExpiresOn
);
