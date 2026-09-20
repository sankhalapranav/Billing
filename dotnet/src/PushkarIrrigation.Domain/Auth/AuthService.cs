using System.Security.Cryptography;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Domain.Auth;

/// <summary>
/// Port of Python's app/services/auth.py -- PBKDF2-HMAC-SHA256 with a
/// random salt and 260,000 iterations (OWASP's current minimum
/// recommendation), stdlib-only on both sides. Hash format doesn't need
/// to be byte-compatible with the Python app (separate deployment,
/// separate database) -- matching the same algorithm and iteration
/// count is a security-parity choice, not a literal format port.
/// </summary>
public static class AuthService
{
    private const int Pbkdf2Iterations = 260_000;
    public const int SessionLifetimeDays = 30;

    // Same starter account as Python's seed.py::_seed_admin_user -- a
    // published, guessable credential since it's in this project's own
    // source, so HasDefaultPassword below drives a persistent
    // change-your-password nudge, same as the blank shop_name banner.
    public const string SeededAdminUsername = "admin";
    public const string SeededAdminPassword = "admin123";

    public static string HashPassword(string password)
    {
        var salt = RandomNumberGenerator.GetBytes(16);
        var digest = Rfc2898DeriveBytes.Pbkdf2(password, salt, Pbkdf2Iterations, HashAlgorithmName.SHA256, 32);
        return $"{Convert.ToHexString(salt).ToLowerInvariant()}${Convert.ToHexString(digest).ToLowerInvariant()}";
    }

    public static bool VerifyPassword(string password, string stored)
    {
        var parts = stored.Split('$', 2);
        if (parts.Length != 2) return false;
        try
        {
            var salt = Convert.FromHexString(parts[0]);
            var expected = Convert.FromHexString(parts[1]);
            var candidate = Rfc2898DeriveBytes.Pbkdf2(password, salt, Pbkdf2Iterations, HashAlgorithmName.SHA256, expected.Length);
            return CryptographicOperations.FixedTimeEquals(candidate, expected);
        }
        catch (FormatException)
        {
            return false;
        }
    }

    public static bool HasDefaultPassword(User user) =>
        user.Username == SeededAdminUsername && VerifyPassword(SeededAdminPassword, user.PasswordHash);

    public static string GenerateSessionToken() => Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))
        .Replace('+', '-').Replace('/', '_').TrimEnd('=');
}
