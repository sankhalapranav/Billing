namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Genuinely new -- the customer's own full-architecture spec's Order
/// stage: "Convert Quotation to Order... automatically carry Farmer,
/// Land, Project, Company, Product, Specification, Quantity, Rate,
/// Discount, GST, Scheme. No duplicate data entry" (section 10), and
/// "Once customer is fixed, the agreed rates must be locked. Changes in
/// the master product price later must NOT change the accepted
/// quotation" (section 9) -- OrderLedger.ConvertToOrder copies each
/// line's rate/discount at conversion time onto OrderItem, never
/// re-read from Product afterward, so a later Product price change
/// never touches an already-placed order. Quotation itself never moves
/// stock (section 11/26); Order doesn't either -- only a
/// DeliveryChallan actually posts a StockMovement (see
/// DeliveryChallanLedger.CreateFromOrder), same "Stock Out reduces
/// stock, nothing upstream of it does" rule the spec states directly.
/// </summary>
public class Order : EntityBase
{
    public int QuotationId { get; set; }
    public int FarmerId { get; set; }
    public int? ProjectId { get; set; }
    public int? SchemeFileId { get; set; }
    public string OrderNumber { get; set; } = "";
    public string Date { get; set; } = "";
    public long SubtotalPaise { get; set; }
    public long CgstPaise { get; set; }
    public long SgstPaise { get; set; }
    public long GrandTotalPaise { get; set; }
    public long SubsidyPaise { get; set; }
    public long FarmerPayablePaise { get; set; }
    public string Status { get; set; } = "open"; // open / delivered / invoiced / cancelled

    public List<OrderItem> Items { get; set; } = new();
}

public class OrderItem : EntityBase
{
    public int OrderId { get; set; }
    public int? ProductId { get; set; }
    public string Description { get; set; } = "";
    public string? SizeSpec { get; set; }
    public double Quantity { get; set; }
    public string Unit { get; set; } = "No.";

    // Locked at ConvertToOrder time -- never re-read from Product
    // afterward (section 9's own "accepted rates must be locked" rule).
    public long RatePaise { get; set; }
    public double DiscountPct { get; set; }
    public long AmountPaise { get; set; }

    // "One order can have multiple Delivery Challans... Ordered Qty,
    // Delivered Qty, Remaining Qty" (section 25) -- incremented by
    // DeliveryChallanLedger.CreateFromOrder, never decremented (a
    // return/replacement is its own separate flow, not implemented in
    // this wave -- see PORT_STATUS.md).
    public double DeliveredQuantity { get; set; }
}
