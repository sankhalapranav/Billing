using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Subsidy: Track subsidy receipt. POCRA: 80% in one payment;
/// MahaDBT: 25% + 55%." step of the 15-stage farmer-case workflow (see
/// PORT_STATUS.md's Wave 89 section). This codebase's own SeedData.cs
/// already establishes that PMKSY runs through MahaDBT's own portal
/// (its own doc comment: "confirmed against a real filled MahaDBT
/// set") while POCRA has its own separate portal (dbt.mahapocra.gov.in)
/// -- so the split is keyed off Scheme.Code, not a new MahaDBT scheme
/// row. GenerateSchedule only assigns the schedule shape (how many
/// instalments, what each is nominally worth); RecordReceipt is where
/// the shop enters what actually arrived, same "shop enters ground
/// truth, the app doesn't compute a figure it can't verify" convention
/// PaymentLedger established for Payment.AmountPaise.
/// </summary>
public static class SubsidyInstallmentLedger
{
    public sealed class SubsidyInstallmentValidationError(string message) : Exception(message);

    public static async Task<List<SubsidyInstallment>> GenerateSchedule(AppDbContext db, int schemeFileId)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new SubsidyInstallmentValidationError("Scheme file not found");

        var existing = await db.SubsidyInstallments.Where(i => i.SchemeFileId == schemeFileId).OrderBy(i => i.InstallmentNumber).ToListAsync();
        if (existing.Count > 0) return existing;

        var scheme = await db.Schemes.FindAsync(schemeFile.SchemeId);
        var installments = scheme?.Code == "POCRA"
            ? new List<SubsidyInstallment>
              {
                  new() { SchemeFileId = schemeFileId, InstallmentNumber = 1, Label = "Subsidy (single payment)", Percentage = 100 },
              }
            : new List<SubsidyInstallment>
              {
                  new() { SchemeFileId = schemeFileId, InstallmentNumber = 1, Label = "1st Installment (25%)", Percentage = 25 },
                  new() { SchemeFileId = schemeFileId, InstallmentNumber = 2, Label = "2nd Installment (55%)", Percentage = 55 },
              };

        db.SubsidyInstallments.AddRange(installments);
        await db.SaveChangesAsync();
        return installments;
    }

    public static Task<List<SubsidyInstallment>> ListForSchemeFile(AppDbContext db, int schemeFileId) =>
        db.SubsidyInstallments.Where(i => i.SchemeFileId == schemeFileId).OrderBy(i => i.InstallmentNumber).ToListAsync();

    /// <summary>Records the amount and date an instalment actually
    /// arrived. Once every instalment for the case is received, nudges
    /// the case into CaseStages.SubsidyReceived -- same non-regression
    /// guard PaymentLedger/DeliveryChallanLedger/DocumentChecklistLedger
    /// already established.</summary>
    public static async Task<SubsidyInstallment> RecordReceipt(AppDbContext db, int installmentId, long amountPaise, string receivedDate, string userName, string? note = null)
    {
        if (amountPaise <= 0) throw new SubsidyInstallmentValidationError("Amount must be greater than zero");

        var installment = await db.SubsidyInstallments.FindAsync(installmentId);
        if (installment is null) throw new SubsidyInstallmentValidationError("Subsidy instalment not found");

        installment.AmountPaise = amountPaise;
        installment.ReceivedDate = receivedDate;
        installment.Status = "received";
        installment.Note = note;
        await db.SaveChangesAsync();

        var schemeFileId = installment.SchemeFileId;
        var allReceived = await db.SubsidyInstallments.Where(i => i.SchemeFileId == schemeFileId).AllAsync(i => i.Status == "received");
        if (allReceived)
        {
            var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
            if (schemeFile is not null && CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.SubsidyReceived))
                await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.SubsidyReceived, userName, "Every subsidy instalment received");
        }

        return installment;
    }
}
