namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Genuinely new -- the "Subsidy: Track subsidy receipt. POCRA: 80% in
/// one payment; MahaDBT: 25% + 55%." step of the 15-stage farmer-case
/// workflow (see Domain.Workflow.CaseStages / PORT_STATUS.md's Wave 89
/// section). One row per instalment in a case's disbursement schedule --
/// Percentage/Label describe the schedule itself (what SubsidyInstallmentLedger.
/// GenerateSchedule assigns from the scheme's code), AmountPaise/
/// ReceivedDate/Status are filled in only once the shop actually records
/// that money landed, same "the shop enters what actually happened, the
/// app doesn't compute a figure it can't verify" convention PaymentLedger
/// already established for Payment.AmountPaise.
/// </summary>
public class SubsidyInstallment : EntityBase
{
    public int SchemeFileId { get; set; }
    public int InstallmentNumber { get; set; }
    public string Label { get; set; } = "";
    public double Percentage { get; set; }
    public long? AmountPaise { get; set; }
    public string? ReceivedDate { get; set; }
    public string Status { get; set; } = "pending"; // pending / received
    public string? Note { get; set; }
}
