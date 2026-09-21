using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>Writes one AuditLog row per changed field -- genuinely new,
/// not a Python port. Deliberately called explicitly at specific
/// mutation call sites (currently: ProductsController.Update's rate
/// fields, the flagship example this feature was asked for) rather than
/// swept automatically across every SaveChanges via a ChangeTracker
/// hook -- an automatic sweep would also log every housekeeping write
/// (UpdatedAt touches, seed-time inserts, migration bootstrapping) and
/// bury the changes a dealer actually cares about. Call
/// RecordIfChanged before the field itself is overwritten on the
/// tracked entity, and call SaveChangesAsync once after every field for
/// a given mutation has been recorded (Add doesn't hit the database
/// until then, so this doesn't add an extra round trip).</summary>
public static class AuditLogger
{
    public static void RecordIfChanged(
        AppDbContext db,
        string userName,
        string module,
        int entityId,
        string entityLabel,
        string fieldName,
        string? oldValue,
        string? newValue)
    {
        if (oldValue == newValue) return;
        db.AuditLogs.Add(new AuditLog
        {
            UserName = userName,
            Action = "update",
            Module = module,
            EntityId = entityId,
            EntityLabel = entityLabel,
            FieldName = fieldName,
            OldValue = oldValue,
            NewValue = newValue,
        });
    }
}
