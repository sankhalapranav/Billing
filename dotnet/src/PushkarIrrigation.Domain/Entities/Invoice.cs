namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's Invoice (app/models/billing.py). Created by
/// converting a Quotation, same as the Python router's own
/// convert-to-invoice endpoint. SchemeFileId is kept, nullable, for
/// schema parity, but nothing here reads it yet -- SchemeFile isn't
/// ported (see PORT_STATUS.md). StockMovement (post_invoice_stock_out
/// in the Python original) is deferred for the same reason.</summary>
public class Invoice : EntityBase
{
    public int? QuotationId { get; set; }
    public int? SchemeFileId { get; set; }
    public int FarmerId { get; set; }
    public string InvoiceNumber { get; set; } = "";
    public string Date { get; set; } = "";
    public long SubtotalPaise { get; set; } = 0;
    public long CgstPaise { get; set; } = 0;
    public long SgstPaise { get; set; } = 0;
    public long TotalPaise { get; set; } = 0;
    public long PaidPaise { get; set; } = 0;
    public long BalancePaise { get; set; } = 0;
    public string Status { get; set; } = "unpaid";

    public List<InvoiceItem> Items { get; set; } = new();
}

public class InvoiceItem : EntityBase
{
    public int InvoiceId { get; set; }
    public int? ProductId { get; set; }
    public string Description { get; set; } = "";
    public double Quantity { get; set; } = 0.0;
    public string Unit { get; set; } = "No.";
    public long RatePaise { get; set; } = 0;
    public long AmountPaise { get; set; } = 0;
}
