namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Port of the Python backend's `TimestampedBase` (app/models/base.py):
/// every table gets an int id plus created/updated timestamps. UpdatedAt
/// is set by <c>PushkarIrrigation.Data.AppDbContext.SaveChanges</c> on
/// every modified row, matching SQLAlchemy's own onupdate= behaviour --
/// not left to each caller to remember.
/// </summary>
public abstract class EntityBase
{
    public int Id { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}
