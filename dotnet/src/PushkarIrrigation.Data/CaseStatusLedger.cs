using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The one place a SchemeFile's own case-workflow Status is ever
/// changed -- genuinely new, no Python precedent (see CaseStages.cs and
/// CaseStatusHistory.cs's own doc comments). Called by both
/// SchemeFilesController (API) and SchemeFiles.razor (MAUI, direct DB),
/// same "one copy of the logic" pattern ReturnsLedger/LocationUpsert
/// already established, so status changes are always recorded in the
/// timeline and never just silently set on the entity.
/// </summary>
public static class CaseStatusLedger
{
    public sealed class CaseStatusValidationError(string message) : Exception(message);

    /// <summary>Sets SchemeFile.Status and records the change as a
    /// CaseStatusHistory row in one call -- never one without the
    /// other, so the timeline is always a complete, honest record of
    /// what actually happened on this case.</summary>
    public static async Task<CaseStatusHistory> TransitionTo(AppDbContext db, int schemeFileId, string status, string userName, string? note = null)
    {
        if (!CaseStages.IsKnown(status))
            throw new CaseStatusValidationError($"'{status}' is not a known case stage");

        var file = await db.SchemeFiles.FindAsync(schemeFileId);
        if (file is null) throw new CaseStatusValidationError("Scheme file not found");

        file.Status = status;
        file.LastSavedAt = DateTime.UtcNow.ToString("O");

        var history = new CaseStatusHistory
        {
            SchemeFileId = schemeFileId,
            Status = status,
            Note = note,
            UserName = userName,
            AtUtc = DateTime.UtcNow,
        };
        db.CaseStatusHistories.Add(history);
        await db.SaveChangesAsync();
        return history;
    }

    /// <summary>The full timeline for one case, oldest first -- what a
    /// farmer profile's "complete workflow timeline" reads directly.</summary>
    public static Task<List<CaseStatusHistory>> GetTimeline(AppDbContext db, int schemeFileId) =>
        db.CaseStatusHistories.Where(h => h.SchemeFileId == schemeFileId).OrderBy(h => h.AtUtc).ToListAsync();
}
