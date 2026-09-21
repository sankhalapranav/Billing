using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Portal: Upload all required documents and track verification"
/// and "Agriculture Officer Verification" steps of the 15-stage
/// farmer-case workflow (see PORT_STATUS.md's Wave 89 section).
/// RecordPortalUpload/RecordOfficerVerification are the only places
/// SchemeFile's own PortalApplicationNumber/PortalUploadDate/OfficerName/
/// OfficerVerificationDate/VerificationStatus/VerificationRemarks
/// fields are ever set, same "one chokepoint" convention
/// CaseStatusLedger.TransitionTo already established for Status itself.
/// </summary>
public static class PortalVerificationLedger
{
    public sealed class PortalVerificationValidationError(string message) : Exception(message);

    /// <summary>Nudges the case into CaseStages.PortalUpload -- same
    /// non-regression guard (CaseStages.IndexOf) Payment/DeliveryChallan/
    /// DocumentChecklist/SubsidyInstallment already established.</summary>
    public static async Task RecordPortalUpload(AppDbContext db, int schemeFileId, string applicationNumber, string uploadDate, string userName)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new PortalVerificationValidationError("Scheme file not found");

        schemeFile.PortalApplicationNumber = applicationNumber;
        schemeFile.PortalUploadDate = uploadDate;
        schemeFile.LastSavedAt = DateTime.UtcNow.ToString("O");
        await db.SaveChangesAsync();

        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.PortalUpload))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.PortalUpload, userName, $"Uploaded to portal -- application no. {applicationNumber}");
    }

    /// <summary>A "verified" outcome nudges the case into
    /// CaseStages.OfficerVerification (same non-regression guard as
    /// above). A "rejected" outcome never advances the case -- the shop
    /// needs to fix something and re-submit -- but the remarks are still
    /// saved so the reason is visible.</summary>
    public static async Task RecordOfficerVerification(AppDbContext db, int schemeFileId, string officerName, string verificationDate, string status, string userName, string? remarks = null)
    {
        if (status is not ("verified" or "rejected"))
            throw new PortalVerificationValidationError("Status must be 'verified' or 'rejected'");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new PortalVerificationValidationError("Scheme file not found");

        schemeFile.OfficerName = officerName;
        schemeFile.OfficerVerificationDate = verificationDate;
        schemeFile.VerificationStatus = status;
        schemeFile.VerificationRemarks = remarks;
        schemeFile.LastSavedAt = DateTime.UtcNow.ToString("O");
        await db.SaveChangesAsync();

        if (status == "verified" && CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.OfficerVerification))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.OfficerVerification, userName, $"Verified by {officerName}");
    }
}
