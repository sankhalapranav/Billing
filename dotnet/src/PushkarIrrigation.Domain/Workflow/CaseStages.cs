namespace PushkarIrrigation.Domain.Workflow;

/// <summary>
/// The full farmer-case workflow, as specified directly by the
/// customer: Quotation Prepared -> Customer Fixed -> Delivery Challan ->
/// Documents -> Application -> Payment -> Stock Out -> PR/Sanction ->
/// Tax Invoice -> Annexures -> Portal Upload -> Officer Verification ->
/// Subsidy Received -> Final Settlement -> Case Closed. Genuinely new --
/// replaces SchemeFile's old 5-bucket dashboard-only status list
/// (being_prepared/presanction_received/set_installed/subsidy_claimed/
/// subsidy_received), which the customer's own spec supersedes. This is
/// a breaking change to the Status string vocabulary, not a migration
/// of old values -- acceptable pre-launch (no real production data on
/// this port yet), and self-healing going forward since every new
/// SchemeFile is created at Stages.QuotationPrepared.
///
/// Still what SchemeFile.cs's own doc comment already said: a plain
/// string with no enforced state machine -- CaseStatusLedger.TransitionTo
/// validates the target is one of these known values and records a
/// CaseStatusHistory row, but doesn't forbid skipping or going backward
/// (a real shop sometimes has to correct a stage), same "carried over
/// as-is, not tightened" philosophy as before.
/// </summary>
public static class CaseStages
{
    public const string QuotationPrepared = "quotation_prepared";
    public const string CustomerFixed = "customer_fixed";
    public const string DeliveryChallan = "delivery_challan";
    public const string Documents = "documents";
    public const string Application = "application";
    public const string Payment = "payment";
    public const string StockOut = "stock_out";
    public const string PrSanction = "pr_sanction";
    public const string TaxInvoice = "tax_invoice";
    public const string Annexures = "annexures";
    public const string PortalUpload = "portal_upload";
    public const string OfficerVerification = "officer_verification";
    public const string SubsidyReceived = "subsidy_received";
    public const string FinalSettlement = "final_settlement";
    public const string CaseClosed = "case_closed";

    /// <summary>In workflow order -- also the order a status dropdown or
    /// dashboard stage-count bucket list should display them in.</summary>
    public static readonly IReadOnlyList<string> Ordered =
    [
        QuotationPrepared, CustomerFixed, DeliveryChallan, Documents, Application, Payment, StockOut,
        PrSanction, TaxInvoice, Annexures, PortalUpload, OfficerVerification, SubsidyReceived,
        FinalSettlement, CaseClosed,
    ];

    public static readonly IReadOnlyDictionary<string, string> LabelsEn = new Dictionary<string, string>
    {
        [QuotationPrepared] = "Quotation Prepared",
        [CustomerFixed] = "Customer Fixed",
        [DeliveryChallan] = "Delivery Challan",
        [Documents] = "Documents",
        [Application] = "Application",
        [Payment] = "Payment",
        [StockOut] = "Stock Out",
        [PrSanction] = "PR / Sanction",
        [TaxInvoice] = "Tax Invoice",
        [Annexures] = "Annexures",
        [PortalUpload] = "Portal Upload",
        [OfficerVerification] = "Agriculture Officer Verification",
        [SubsidyReceived] = "Subsidy Received",
        [FinalSettlement] = "Final Settlement",
        [CaseClosed] = "Case Closed",
    };

    public static bool IsKnown(string status) => LabelsEn.ContainsKey(status);

    /// <summary>Position in Ordered, or -1 for an unknown status -- lets a
    /// caller guard against auto-advancing a case backward (e.g.
    /// PaymentLedger only nudges a case into Payment if it hasn't already
    /// moved past that stage).</summary>
    public static int IndexOf(string status) => Ordered.ToList().IndexOf(status);
}
