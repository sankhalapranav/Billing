namespace PushkarIrrigation.Api.Dtos;

public record InvoiceItemOut(int Id, int? ProductId, string Description, double Quantity, string Unit, long RatePaise, long AmountPaise);

/// <summary>Port of Python's InvoiceOut (app/schemas.py). Invoices in this
/// port are only created by converting a Quotation (see
/// InvoicesController.ConvertFromQuotation) -- same as the Python
/// backend, which has no direct POST /invoices either.</summary>
public record InvoiceOut(
    int Id,
    int? QuotationId,
    int? OrderId,
    int? SchemeFileId,
    int FarmerId,
    string InvoiceNumber,
    string Date,
    long SubtotalPaise,
    long CgstPaise,
    long SgstPaise,
    long TotalPaise,
    long PaidPaise,
    long BalancePaise,
    string Status,
    List<InvoiceItemOut> Items
);

public record PaymentIn(long AmountPaise, string Method, string? Date, string? Note);

public record PaymentOut(int Id, int InvoiceId, string Date, long AmountPaise, string Method, string? Note, string RecordedBy);
