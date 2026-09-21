namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's Quotation (app/models/billing.py), including
/// this session's own FileExpensePaise/AmountDepositedPaise addition
/// (TEST_REPORT.md §4af item 1).</summary>
public class Quotation : EntityBase
{
    public int? SchemeFileId { get; set; }
    public int? SchemeId { get; set; }

    // Genuinely new -- lets a quotation attach to a Project (see
    // Project.cs's own doc comment) before any SchemeFile/application
    // exists, or for a plain cash sale that never grows one at all.
    public int? ProjectId { get; set; }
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

    // Party & Bank Details -- shown on the reference recording's own
    // quotation form (Application ID, Bank Name/Branch/Account No./
    // IFSC Code), stored per-quotation since a farmer's own bank
    // details can change between filings. Genuinely new vs. the Python
    // original: neither app/models/billing.py nor farmers.py has any
    // of these fields, so this isn't a straight port -- Customer Name/
    // Mobile/Village/Survey No. from that same section are NOT
    // duplicated here, since they're already available live via
    // Farmer/LandParcel and copying them would risk going stale.
    public string? ApplicationId { get; set; }
    public string? BankName { get; set; }
    public string? BankBranch { get; set; }
    public string? BankAccountNo { get; set; }
    public string? BankIfscCode { get; set; }

    // Genuinely new -- spec section 8's "V1 -> V2 -> V3" quotation
    // history and section 9's "once customer is fixed, rates must be
    // locked" rule (see QuotationVersionLedger's own doc comment).
    // VersionNumber starts at 1; RootQuotationId is null on the first
    // version of a chain and points to that first version's own Id on
    // every version after it, so the whole chain is findable from any
    // one version. SupersededByQuotationId is set on an old version the
    // instant a newer one replaces it (null on the current version).
    public int VersionNumber { get; set; } = 1;
    public int? RootQuotationId { get; set; }
    public int? SupersededByQuotationId { get; set; }
    public bool IsLocked { get; set; } = false;

    public List<QuotationItem> Items { get; set; } = new();
}

public class QuotationItem : EntityBase
{
    public int QuotationId { get; set; }
    public int? ProductId { get; set; }
    public string Description { get; set; } = "";
    public string? SizeSpec { get; set; }
    public double Quantity { get; set; } = 0.0;
    public string Unit { get; set; } = "No.";
    public long RatePaise { get; set; } = 0;

    // Discount %, applied to qty*rate before it becomes AmountPaise --
    // the reference recording's own BOQ table has a Discount% column
    // per row; genuinely new vs. the Python original, which has none.
    public double DiscountPct { get; set; } = 0.0;
    public long AmountPaise { get; set; } = 0;
    public int SortOrder { get; set; } = 0;
}
