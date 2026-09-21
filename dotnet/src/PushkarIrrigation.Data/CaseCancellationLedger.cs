using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// Wave Q's audit-trail hardening: replaces the old SchemeFiles Delete
/// button (an unguarded hard delete that cascade-destroyed the entire
/// CaseStatusHistory timeline plus every SubsidyInstallment and
/// DeliveryChallan for the case, with no confirmation, no reason, and
/// no audit trail) with a real Cancel action. Nothing is ever removed
/// from the database -- a cancelled case keeps its full history exactly
/// as it was, marked IsCancelled with a mandatory reason recorded to
/// AuditLog, so a normal user can never permanently destroy a
/// farmer's case data by mistake.
/// </summary>
public static class CaseCancellationLedger
{
    public sealed class CaseCancellationError(string message) : Exception(message);

    public static async Task<SchemeFile> Cancel(AppDbContext db, int schemeFileId, string reason, string userName)
    {
        if (string.IsNullOrWhiteSpace(reason))
            throw new CaseCancellationError("A reason is required to cancel a case");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new CaseCancellationError("Scheme file not found");
        if (schemeFile.IsCancelled) throw new CaseCancellationError("This case is already cancelled");
        if (schemeFile.Status == CaseStages.CaseClosed) throw new CaseCancellationError("A closed case can't be cancelled");

        AuditLogger.RecordAction(db, userName, "SchemeFile", schemeFile.Id, schemeFile.FileNumber, "cancel", schemeFile.Status, schemeFile.Status, reason);

        schemeFile.IsCancelled = true;
        schemeFile.CancelledReason = reason.Trim();
        schemeFile.CancelledAt = DateTime.UtcNow.ToString("O");
        schemeFile.CancelledBy = userName;
        await db.SaveChangesAsync();

        return schemeFile;
    }

    /// <summary>The reverse of Cancel -- reopens a cancelled case,
    /// clearing the cancellation fields. Its own AuditLog row (Action
    /// "reverse") keeps the original cancel row intact, so the full
    /// history (cancelled, then reversed, with both reasons) is
    /// preserved rather than overwritten.</summary>
    public static async Task<SchemeFile> Reverse(AppDbContext db, int schemeFileId, string reason, string userName)
    {
        if (string.IsNullOrWhiteSpace(reason))
            throw new CaseCancellationError("A reason is required to reverse a cancellation");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new CaseCancellationError("Scheme file not found");
        if (!schemeFile.IsCancelled) throw new CaseCancellationError("This case isn't cancelled");

        AuditLogger.RecordAction(db, userName, "SchemeFile", schemeFile.Id, schemeFile.FileNumber, "reverse", schemeFile.CancelledReason, null, reason);

        schemeFile.IsCancelled = false;
        schemeFile.CancelledReason = null;
        schemeFile.CancelledAt = null;
        schemeFile.CancelledBy = null;
        await db.SaveChangesAsync();

        return schemeFile;
    }
}
