namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Genuinely new -- spec section 40's Purchase -> Batch/Serial ->
/// Delivery -> Farmer -> Invoice -> Warranty traceability chain for
/// serial-tracked equipment. Product.SerialNumberRequired existed
/// before this wave as a plain checkbox nothing ever read or enforced;
/// this is what actually activates it. One row per physical unit,
/// created at Purchase time (SerialLedger.RecordSerialsForPurchase,
/// one row per unit on a PurchaseItem whose Quantity must match the
/// serial count when the product requires them) and consumed at
/// Invoice time (SerialLedger.AssignToInvoiceItem), which stamps
/// FarmerId/SoldOn/WarrantyExpiresOn onto this same row -- so the whole
/// chain (which purchase it came in on, who it was sold to, when its
/// warranty runs out) is walkable from a single serial number without
/// joining through a separate warranty table.
/// </summary>
public class ProductSerial : EntityBase
{
    public int ProductId { get; set; }
    public int PurchaseItemId { get; set; }
    public string SerialNumber { get; set; } = "";
    public string? EngineNumber { get; set; }
    public string? ChassisNumber { get; set; }
    public string Status { get; set; } = "in_stock"; // in_stock / sold

    public int? InvoiceItemId { get; set; }
    public int? FarmerId { get; set; }
    public string? SoldOn { get; set; }
    public string? WarrantyExpiresOn { get; set; }
}
