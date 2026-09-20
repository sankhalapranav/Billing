namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's Quotation (app/models/billing.py), including
/// this session's own FileExpensePaise/AmountDepositedPaise addition
/// (TEST_REPORT.md §4af item 1).</summary>
public class Quotation : EntityBase
{
    public int? SchemeFileId { get; set; }
    public int? SchemeId { get; set; }
    public int FarmerId { get; set; }
    public string QuotationNumber { get; set; } = "";
    public string Date { get; set; } = "";
    public int? CropId { get; set; }
    public string? SpacingLabel { get; set; }
    public string? IrrigationSetType { get; set; }

    // Set on a Quick Quotation (no scheme file / land parcel exists yet
    // to read an area from) so the printed paper still has a real area
    // to show, instead of a blank dash.
    public double? AreaHa { get; set; }

    public double CgstPct { get; set; } = 2.5;
    public double SgstPct { get; set; } = 2.5;
    public double SubsidyPct { get; set; } = 0.0;

    // A one-time paperwork/filing charge some shops pass on to the
    // farmer, on top of the material cost -- not GST-taxed, so it sits
    // outside subtotal/cgst/sgst and is added straight onto what the
    // farmer owes.
    public long FileExpensePaise { get; set; } = 0;

    // What the farmer has actually paid toward this quotation so far --
    // tracked separately from FarmerPayablePaise (what they owe), since
    // a quotation is often paid in more than one instalment.
    public long AmountDepositedPaise { get; set; } = 0;

    public long SubtotalPaise { get; set; } = 0;
    public long CgstPaise { get; set; } = 0;
    public long SgstPaise { get; set; } = 0;
    public long GrandTotalPaise { get; set; } = 0;
    public long SubsidyPaise { get; set; } = 0;
    public long FarmerPayablePaise { get; set; } = 0;
    public string Status { get; set; } = "open";
    public string? ExpiresAt { get; set; }

    public List<QuotationItem> Items { get; set; } = new();
}

public class QuotationItem : EntityBase
{
    public int QuotationId { get; set; }
    public int? ProductId { get; set; }
    public string Description { get; set; } = "";
    public double Quantity { get; set; } = 0.0;
    public string Unit { get; set; } = "No.";
    public long RatePaise { get; set; } = 0;
    public long AmountPaise { get; set; } = 0;
    public int SortOrder { get; set; } = 0;
}
