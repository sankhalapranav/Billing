namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Genuinely new -- the "Delivery Challan: Generate with farmer details,
/// items delivered, CML No. and Batch No." step of the 15-stage
/// farmer-case workflow (see Domain.Workflow.CaseStages / PORT_STATUS.md's
/// Wave 89 section), no Python precedent. Items are a snapshot copied
/// from the SchemeFile's own BoqItem rows at the moment the challan is
/// created (DeliveryChallanLedger.Create), not a live reference -- so a
/// later BOQ edit never silently rewrites a challan that's already been
/// printed and handed to the farmer, same "flat row, not a view"
/// philosophy CaseStatusHistory/AuditLog already established.
/// </summary>
public class DeliveryChallan : EntityBase
{
    public int SchemeFileId { get; set; }
    public string ChallanNumber { get; set; } = "";
    public string Date { get; set; } = "";
    public string? VehicleNo { get; set; }
    public string? Note { get; set; }
    public string RecordedBy { get; set; } = "";

    public List<DeliveryChallanItem> Items { get; set; } = new();
}

public class DeliveryChallanItem : EntityBase
{
    public int DeliveryChallanId { get; set; }
    public string Name { get; set; } = "";
    public string? BatchNo { get; set; }
    public string? CmlNo { get; set; }
    public string? SizeSpec { get; set; }
    public double Quantity { get; set; }
    public string Unit { get; set; } = "No.";
    public int SortOrder { get; set; }
}
