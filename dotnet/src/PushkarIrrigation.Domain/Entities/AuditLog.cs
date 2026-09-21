namespace PushkarIrrigation.Domain.Entities;

/// <summary>An immutable record of a user changing a tracked field --
/// genuinely new, not a Python port (the Python backend has no audit
/// log at all). Deliberately a flat row, not an event-sourcing system:
/// one row per field change, written by PushkarIrrigation.Data's
/// AuditLogger helper at the specific mutation points that call it
/// (see AuditLogger.cs's own doc comment for which ones, and
/// PORT_STATUS.md for why this isn't wired to every single mutation in
/// the app yet).</summary>
public class AuditLog : EntityBase
{
    public int? UserId { get; set; }
    public string UserName { get; set; } = "";
    public string Action { get; set; } = ""; // e.g. "update"
    public string Module { get; set; } = ""; // e.g. "Product"
    public int EntityId { get; set; }
    public string EntityLabel { get; set; } = ""; // a human-readable name for the changed row, e.g. "16mm Class 2"
    public string FieldName { get; set; } = "";
    public string? OldValue { get; set; }
    public string? NewValue { get; set; }
    public DateTime AtUtc { get; set; } = DateTime.UtcNow;
}
