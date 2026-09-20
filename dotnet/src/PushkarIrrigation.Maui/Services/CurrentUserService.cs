using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Auth;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Maui.Services;

/// <summary>
/// The MAUI app's own login gate. Python's multi-user accounts run over
/// a served, multi-client web app, so a real cookie-backed session
/// (ported faithfully in AuthController, for API parity/testability)
/// makes sense there. This app is a single local desktop process --
/// there's no separate client/server boundary to carry a session
/// across -- so the practical equivalent of "who's using the app right
/// now" is this one in-memory holder, registered as a singleton so it
/// survives for the whole app run. Checks the password directly against
/// the DB (same AuthService.VerifyPassword the API controller uses),
/// same as every other MAUI page talking to the database directly
/// rather than over HTTP.
/// </summary>
public class CurrentUserService(IDbContextFactory<AppDbContext> dbFactory)
{
    public User? Current { get; private set; }
    public bool IsLoggedIn => Current is not null;

    public event Action? Changed;

    public async Task<string?> LoginAsync(string username, string password)
    {
        await using var db = await dbFactory.CreateDbContextAsync();
        var user = await db.Users.FirstOrDefaultAsync(u => u.Username == username);
        if (user is null || !AuthService.VerifyPassword(password, user.PasswordHash))
            return "Incorrect username or password";
        if (!user.IsActive)
            return "Incorrect username or password";

        Current = user;
        Changed?.Invoke();
        return null;
    }

    public void Logout()
    {
        Current = null;
        Changed?.Invoke();
    }
}
