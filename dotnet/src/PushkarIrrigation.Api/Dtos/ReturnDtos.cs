namespace PushkarIrrigation.Api.Dtos;

public record SalesReturnLineIn(int InvoiceItemId, double Quantity);

public record SalesReturnIn(int InvoiceId, string Date, string? Reason, List<SalesReturnLineIn> Items);

public record SalesReturnItemOut(int Id, int InvoiceItemId, int? ProductId, double Quantity, long RatePaise, long AmountPaise, string? BatchNo);

public record SalesReturnOut(int Id, int InvoiceId, string Date, string? Reason, long TotalPaise, List<SalesReturnItemOut> Items);

public record ReturnableInvoiceItemOut(int InvoiceItemId, int? ProductId, string Description, double OriginalQuantity, double RemainingQuantity, long RatePaise);

public record PurchaseReturnLineIn(int PurchaseItemId, double Quantity);

public record PurchaseReturnIn(int PurchaseId, string Date, string? Reason, List<PurchaseReturnLineIn> Items);

public record PurchaseReturnItemOut(int Id, int PurchaseItemId, int ProductId, double Quantity, long RatePaise, long AmountPaise, string? BatchNo);

public record PurchaseReturnOut(int Id, int PurchaseId, string Date, string? Reason, long TotalPaise, List<PurchaseReturnItemOut> Items);

public record ReturnablePurchaseItemOut(int PurchaseItemId, int ProductId, double OriginalQuantity, double RemainingQuantity, long RatePaise);
