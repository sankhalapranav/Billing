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

    // Set only when this Invoice came from OrderLedger.ConvertToInvoice
    // (Wave K) -- the traceability chain the spec's own section 40
    // asks for (Purchase -> Stock -> Batch/Serial -> Delivery -> Farmer
    // -> Invoice). Null for the direct Quotation.ConvertToInvoice path,
    // which never goes through an Order at all.
    public int? OrderId { get; set; }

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

    // Which purchased batch this line's stock-out was taken from --
    // chosen at Convert-to-Invoice time (StockLedger.Batches lists what's
    // still available), never at Quotation time: a Quotation doesn't
    // reduce stock and has no real batch to commit to yet. Null when the
    // linked Product has never had a batch-tracked purchase (e.g. a BOQ
    // "Lateral" line, which is catalog-linked by class/flow-rate only,
    // same honest gap BoqEngine already documents) or when ProductId
    // itself is null (a free-text line). Printed as the Tax Invoice's own
    // Batch No. column.
    public string? BatchNo { get; set; }
}

/// <summary>Genuinely new -- Invoice.PaidPaise had no Python precedent
/// and, before this wave, no code anywhere ever set it to anything but
/// 0 at creation (see PORT_STATUS.md's Core Application Flow audit,
/// which flagged it as a confirmed dead field). One append-only row per
/// instalment a farmer pays toward an invoice; PaymentLedger.Record is
/// the only place these are ever created, and the only place
/// Invoice.PaidPaise/BalancePaise/Status are ever updated after
/// creation.</summary>
public class Payment : EntityBase
{
    public int InvoiceId { get; set; }
    public string Date { get; set; } = "";
    public long AmountPaise { get; set; } = 0;
    public string Method { get; set; } = "Cash";
    public string? Note { get; set; }
    public string RecordedBy { get; set; } = "";
}
