using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Tax Invoice: Generate tax invoice after PR/Sanction; auto-
/// generate Annexure 5/6/7" step of the 15-stage farmer-case workflow
/// (see PORT_STATUS.md's Wave 89 section). EnsurePresanctionRecorded is
/// the gate: a quotation linked to a SchemeFile case can't convert to
/// an Invoice until that case's own PresanctionDate is recorded -- a
/// plain quotation with no case (SchemeFileId null, same "cash sale,
/// never gets a case" rule CustomerFixedLedger established) is never
/// gated, so Convert to Invoice keeps working exactly as before for
/// every quotation that isn't part of a subsidy case. AdvanceToTaxInvoiceStage/
/// AdvanceToAnnexuresStage are the two status nudges either
/// QuotationsController.ConvertToInvoice (API) or Quotations.razor's
/// own DoConvertToInvoiceAsync (MAUI) calls once the Invoice -- and,
/// where applicable, the Annexure PDFs -- actually exist; generating
/// and saving those PDF bytes as FarmerDocument rows is left to the
/// caller, since where they get written to disk differs by host (API's
/// UploadPaths vs. MAUI's own local uploads folder).
/// </summary>
public static class TaxInvoiceGate
{
    public sealed class TaxInvoiceValidationError(string message) : Exception(message);

    public static async Task EnsurePresanctionRecorded(AppDbContext db, Quotation quotation)
    {
        if (quotation.SchemeFileId is not int schemeFileId) return;
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) return;
        if (string.IsNullOrWhiteSpace(schemeFile.PresanctionDate))
            throw new TaxInvoiceValidationError("Cannot generate a Tax Invoice before PR/Sanction is recorded for this case");
    }

    public static async Task AdvanceToTaxInvoiceStage(AppDbContext db, int schemeFileId, string userName)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) return;
        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.TaxInvoice))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.TaxInvoice, userName, "Tax Invoice generated");
    }

    public static async Task AdvanceToAnnexuresStage(AppDbContext db, int schemeFileId, string userName)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) return;
        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.Annexures))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.Annexures, userName, "Annexure 5/6/7 auto-generated");
    }
}
