using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Closure: Once subsidy/payment is received and all documents are
/// complete, mark the farmer Case Closed" step of the 15-stage
/// farmer-case workflow (see PORT_STATUS.md's Wave 89 section) -- the
/// last of the nine waves implementing it. GetBlockers reuses
/// DocumentChecklistLedger/SubsidyInstallmentLedger's own data rather
/// than re-deriving completeness rules, and additionally requires every
/// Invoice actually billed against this case (Invoice.SchemeFileId) to
/// be fully paid -- the spec's own "subsidy/payment received" covers
/// both halves of what a farmer owes and is owed. Close is a one-way
/// door: once CaseClosed, calling it again is a no-op rather than
/// re-recording the same transition, and there is deliberately no
/// "reopen" here (a shop that needs to correct a closed case can still
/// use the plain status dropdown on SchemeFiles.razor, same as
/// correcting any other stage -- see CaseStages.cs's own doc comment on
/// why this workflow was never a strictly enforced state machine).
/// </summary>
public static class CaseClosureLedger
{
    public sealed class CaseClosureValidationError(string message) : Exception(message);

    public sealed record CaseSummary(long TotalPaidPaise, long TotalSubsidyReceivedPaise, bool DocumentsComplete, bool SubsidyFullyReceived, bool AllInvoicesPaid, List<string> Blockers);

    public static async Task<CaseSummary> GetSummary(AppDbContext db, int schemeFileId)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new CaseClosureValidationError("Scheme file not found");

        var blockers = new List<string>();

        var missingDocs = await DocumentChecklistLedger.MissingRequiredDocuments(db, schemeFile.FarmerId, schemeFileId);
        if (missingDocs.Count > 0)
            blockers.Add($"{missingDocs.Count} document(s) still missing: {string.Join(", ", missingDocs)}");

        var installments = await SubsidyInstallmentLedger.ListForSchemeFile(db, schemeFileId);
        var subsidyFullyReceived = installments.Count > 0 && installments.All(i => i.Status == "received");
        if (installments.Count == 0)
            blockers.Add("Subsidy schedule not generated yet");
        else if (!subsidyFullyReceived)
            blockers.Add($"{installments.Count(i => i.Status != "received")} subsidy instalment(s) still pending");
        var totalSubsidyReceivedPaise = installments.Where(i => i.Status == "received").Sum(i => i.AmountPaise ?? 0);

        var invoices = await db.Invoices.Where(i => i.SchemeFileId == schemeFileId).ToListAsync();
        var allInvoicesPaid = invoices.Count > 0 && invoices.All(i => i.Status == "paid");
        if (invoices.Count == 0)
            blockers.Add("No Tax Invoice has been billed against this case yet");
        else if (!allInvoicesPaid)
            blockers.Add($"{invoices.Count(i => i.Status != "paid")} invoice(s) still have a pending balance");
        var totalPaidPaise = invoices.Sum(i => i.PaidPaise);

        return new CaseSummary(totalPaidPaise, totalSubsidyReceivedPaise, missingDocs.Count == 0, subsidyFullyReceived, allInvoicesPaid, blockers);
    }

    public static async Task Close(AppDbContext db, int schemeFileId, string userName)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new CaseClosureValidationError("Scheme file not found");
        if (schemeFile.Status == CaseStages.CaseClosed) return;

        var summary = await GetSummary(db, schemeFileId);
        if (summary.Blockers.Count > 0)
            throw new CaseClosureValidationError($"Cannot close case: {string.Join("; ", summary.Blockers)}");

        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.FinalSettlement))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.FinalSettlement, userName, "All closure conditions met");
        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.CaseClosed, userName, "Case closed");
    }
}
