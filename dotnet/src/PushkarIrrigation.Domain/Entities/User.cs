namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's User (app/models/auth.py).</summary>
public class User : EntityBase
{
    public string Username { get; set; } = "";
    public string Name { get; set; } = "";
    public string PasswordHash { get; set; } = "";
    public string Role { get; set; } = "operator"; // "owner" or "operator"
    public bool IsActive { get; set; } = true;
}

/// <summary>
/// Port of Python's UserSession (app/models/auth.py) -- DB-backed, not
/// in-memory, so an app restart mid-shift doesn't silently sign
/// everyone out.
/// </summary>
public class UserSession : EntityBase
{
    public string Token { get; set; } = "";
    public int UserId { get; set; }
    public DateTime ExpiresAt { get; set; }
}
