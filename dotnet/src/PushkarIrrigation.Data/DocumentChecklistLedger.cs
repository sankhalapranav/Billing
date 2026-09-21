using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Documents: Upload Aadhaar, Farmer ID, 7/12, Bank Passbook and 2
/// Cheques" step of the 15-stage farmer-case workflow (see
/// PORT_STATUS.md's Wave 89 section). FarmerDocument.DocType was already
/// a free string with no fixed vocabulary (task #43's own
/// presanction_letter is one example) -- this just fixes the required
/// set for a case and checks it, no schema change needed. A document is
/// "present" for a case if it's tagged with that case's own
/// SchemeFileId, OR has no SchemeFileId at all (a farmer-level identity
/// document like Aadhaar/Farmer ID uploaded once and legitimately reused
/// across every case that farmer ever opens) -- Bank Passbook and the 2
/// Cheques are realistically per-case (a farmer might use a different
/// account per scheme), but nothing stops the same convention covering
/// them too if a shop chooses to upload once.
/// </summary>
public static class DocumentChecklistLedger
{
    public sealed class DocumentChecklistValidationError(string message) : Exception(message);

    public const string Aadhaar = "aadhaar";
    public const string FarmerId = "farmer_id";
    public const string SevenTwelve = "seven_twelve";
    public const string BankPassbook = "bank_passbook";
    public const string Cheque1 = "cheque_1";
    public const string Cheque2 = "cheque_2";

    public static readonly IReadOnlyDictionary<string, string> RequiredDocTypeLabels = new Dictionary<string, string>
    {
        [Aadhaar] = "Aadhaar Card",
        [FarmerId] = "Farmer ID",
        [SevenTwelve] = "7/12 Extract",
        [BankPassbook] = "Bank Passbook",
        [Cheque1] = "Cheque 1",
        [Cheque2] = "Cheque 2",
    };

    /// <summary>Doc types already uploaded and applicable to this case --
    /// scoped to this SchemeFile, or farmer-level (SchemeFileId null).</summary>
    public static async Task<HashSet<string>> UploadedDocTypes(AppDbContext db, int farmerId, int schemeFileId)
    {
        var docTypes = await db.FarmerDocuments
            .Where(d => d.FarmerId == farmerId && (d.SchemeFileId == null || d.SchemeFileId == schemeFileId))
            .Select(d => d.DocType)
            .ToListAsync();
        return docTypes.ToHashSet();
    }

    public static async Task<List<string>> MissingRequiredDocuments(AppDbContext db, int farmerId, int schemeFileId)
    {
        var uploaded = await UploadedDocTypes(db, farmerId, schemeFileId);
        return RequiredDocTypeLabels.Where(kv => !uploaded.Contains(kv.Key)).Select(kv => kv.Value).ToList();
    }

    /// <summary>Throws if any required document is still missing;
    /// otherwise nudges the case into CaseStages.Documents, same
    /// non-regression guard PaymentLedger/DeliveryChallanLedger already
    /// established.</summary>
    public static async Task MarkComplete(AppDbContext db, int schemeFileId, string userName)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new DocumentChecklistValidationError("Scheme file not found");

        var missing = await MissingRequiredDocuments(db, schemeFile.FarmerId, schemeFileId);
        if (missing.Count > 0) throw new DocumentChecklistValidationError($"Still missing: {string.Join(", ", missing)}");

        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.Documents))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.Documents, userName, "All required documents uploaded");
    }
}
