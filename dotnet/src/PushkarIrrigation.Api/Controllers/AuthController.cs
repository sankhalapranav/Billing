using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Auth;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/auth.py. Python resolves the current user from a
/// cookie via app-wide middleware and guards every other router with
/// `Depends(current_user)`; this port's other controllers don't carry
/// that guard yet -- see PORT_STATUS.md's own note on this. The MAUI
/// app doesn't call this controller for its own login gate either
/// (Blazor Hybrid is a single local process, not a served multi-client
/// web app, so `CurrentUserService` checks the password directly
/// against the DB) -- this controller exists for API parity/
/// testability, matching Python's own contract exactly.
/// </summary>
[ApiController]
[Route("api/auth")]
public class AuthController(AppDbContext db) : ControllerBase
{
    private const string SessionCookieName = "session_token";

    private static UserOut ToUserDto(User u) => new(u.Id, u.Username, u.Name, u.Role, u.IsActive);
    private static MeOut ToMeDto(User u) => new(u.Id, u.Username, u.Name, u.Role, u.IsActive, AuthService.HasDefaultPassword(u));

    private void StartSession(User user)
    {
        var session = new UserSession
        {
            Token = AuthService.GenerateSessionToken(),
            UserId = user.Id,
            ExpiresAt = DateTime.UtcNow.AddDays(AuthService.SessionLifetimeDays),
        };
        db.UserSessions.Add(session);
        db.SaveChanges();
        Response.Cookies.Append(SessionCookieName, session.Token, new CookieOptions
        {
            HttpOnly = true,
            SameSite = SameSiteMode.Lax,
            Secure = Environment.GetEnvironmentVariable("PUSHKAR_SECURE_COOKIES") is "1" or "true" or "yes",
            MaxAge = TimeSpan.FromDays(AuthService.SessionLifetimeDays),
            Path = "/",
        });
    }

    private async Task<User?> CurrentUserAsync()
    {
        if (!Request.Cookies.TryGetValue(SessionCookieName, out var token) || string.IsNullOrEmpty(token))
            return null;

        var session = await db.UserSessions.FirstOrDefaultAsync(s => s.Token == token);
        if (session is null) return null;
        if (session.ExpiresAt < DateTime.UtcNow)
        {
            db.UserSessions.Remove(session);
            await db.SaveChangesAsync();
            return null;
        }

        var user = await db.Users.FindAsync(session.UserId);
        // A deactivated account's existing sessions stop working
        // immediately, not just future logins.
        return user is { IsActive: true } ? user : null;
    }

    [HttpPost("login")]
    public async Task<ActionResult<MeOut>> Login(LoginIn payload)
    {
        var user = await db.Users.FirstOrDefaultAsync(u => u.Username == payload.Username);
        if (user is null || !AuthService.VerifyPassword(payload.Password, user.PasswordHash) || !user.IsActive)
            return Unauthorized("Incorrect username or password");

        StartSession(user);
        return ToMeDto(user);
    }

    [HttpPost("register")]
    public async Task<ActionResult<MeOut>> Register(UserRegisterIn payload)
    {
        if (await db.Users.AnyAsync(u => u.Username == payload.Username))
            return BadRequest("That username is already taken");
        if (payload.Password.Length < 6)
            return BadRequest("Password must be at least 6 characters");

        // Public self-signup can only ever create an "operator" account
        // -- UserRegisterIn has no role field at all, matching Python's
        // own UserRegisterIn. Granting "owner" stays an owner-only
        // action via POST /auth/users.
        var user = new User
        {
            Username = payload.Username,
            Name = payload.Name,
            PasswordHash = AuthService.HashPassword(payload.Password),
            Role = "operator",
        };
        db.Users.Add(user);
        await db.SaveChangesAsync();
        StartSession(user);
        return ToMeDto(user);
    }

    [HttpPost("logout")]
    public async Task<IActionResult> Logout()
    {
        if (Request.Cookies.TryGetValue(SessionCookieName, out var token) && !string.IsNullOrEmpty(token))
        {
            var session = await db.UserSessions.FirstOrDefaultAsync(s => s.Token == token);
            if (session is not null)
            {
                db.UserSessions.Remove(session);
                await db.SaveChangesAsync();
            }
        }
        Response.Cookies.Delete(SessionCookieName, new CookieOptions { Path = "/" });
        return Ok(new { ok = true });
    }

    [HttpGet("me")]
    public async Task<ActionResult<MeOut>> Me()
    {
        var user = await CurrentUserAsync();
        if (user is null) return Unauthorized("Not authenticated");
        return ToMeDto(user);
    }

    [HttpPut("change-password")]
    public async Task<IActionResult> ChangePassword(ChangePasswordIn payload)
    {
        var current = await CurrentUserAsync();
        if (current is null) return Unauthorized("Not authenticated");

        if (!AuthService.VerifyPassword(payload.CurrentPassword, current.PasswordHash))
            return BadRequest("Current password is incorrect");
        if (payload.NewPassword.Length < 6)
            return BadRequest("New password must be at least 6 characters");

        current.PasswordHash = AuthService.HashPassword(payload.NewPassword);
        await db.SaveChangesAsync();
        return Ok(new { ok = true });
    }

    private async Task<(User? Owner, ActionResult? Error)> RequireOwnerAsync()
    {
        var user = await CurrentUserAsync();
        if (user is null) return (null, Unauthorized("Not authenticated"));
        if (user.Role != "owner") return (null, StatusCode(403, "Only an owner account can manage users"));
        return (user, null);
    }

    [HttpGet("users")]
    public async Task<ActionResult<List<UserOut>>> ListUsers()
    {
        var (_, error) = await RequireOwnerAsync();
        if (error is not null) return error;
        return await db.Users.OrderBy(u => u.Id).Select(u => ToUserDto(u)).ToListAsync();
    }

    [HttpPost("users")]
    public async Task<ActionResult<UserOut>> CreateUser(UserCreateIn payload)
    {
        var (_, error) = await RequireOwnerAsync();
        if (error is not null) return error;

        if (await db.Users.AnyAsync(u => u.Username == payload.Username))
            return BadRequest("That username is already taken");
        if (payload.Password.Length < 6)
            return BadRequest("Password must be at least 6 characters");
        if (!RolePermissions.KnownRoles.Contains(payload.Role))
            return BadRequest($"Role must be one of: {string.Join(", ", RolePermissions.KnownRoles)}");

        var user = new User
        {
            Username = payload.Username,
            Name = payload.Name,
            PasswordHash = AuthService.HashPassword(payload.Password),
            Role = payload.Role,
        };
        db.Users.Add(user);
        await db.SaveChangesAsync();
        return ToUserDto(user);
    }

    [HttpPut("users/{userId:int}/deactivate")]
    public async Task<ActionResult<UserOut>> DeactivateUser(int userId)
    {
        var (owner, error) = await RequireOwnerAsync();
        if (error is not null) return error;

        var user = await db.Users.FindAsync(userId);
        if (user is null) return NotFound("User not found");
        if (user.Id == owner!.Id) return BadRequest("You can't deactivate your own account");

        var otherActiveOwnerExists = await db.Users.AnyAsync(u => u.Role == "owner" && u.IsActive && u.Id != user.Id);
        if (user.Role == "owner" && !otherActiveOwnerExists)
            return BadRequest("Can't deactivate the last active owner account -- that would lock everyone out");

        user.IsActive = false;
        await db.SaveChangesAsync();
        return ToUserDto(user);
    }

    [HttpPut("users/{userId:int}/activate")]
    public async Task<ActionResult<UserOut>> ActivateUser(int userId)
    {
        var (_, error) = await RequireOwnerAsync();
        if (error is not null) return error;

        var user = await db.Users.FindAsync(userId);
        if (user is null) return NotFound("User not found");
        user.IsActive = true;
        await db.SaveChangesAsync();
        return ToUserDto(user);
    }
}
