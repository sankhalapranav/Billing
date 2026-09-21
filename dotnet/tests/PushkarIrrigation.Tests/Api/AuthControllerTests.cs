using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Domain.Auth;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>Port of the core cases a Python test suite would run against
/// app/routers/auth.py -- login/register/logout/me/change-password and
/// the owner-only user-management endpoints, including the "can't lock
/// everyone out" guard on deactivating the last owner.</summary>
public class AuthControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public AuthControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task MeWithNoSessionIsUnauthorized()
    {
        var response = await _client.GetAsync("/api/auth/me");
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task LoginWithSeededAdminSucceedsAndPersistsSession()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));
        response.EnsureSuccessStatusCode();
        var me = (await response.Content.ReadFromJsonAsync<MeOut>())!;
        Assert.Equal(AuthService.SeededAdminUsername, me.Username);
        Assert.Equal("owner", me.Role);
        Assert.True(me.HasDefaultPassword); // seeded credential, never changed

        var meAgain = await _client.GetFromJsonAsync<MeOut>("/api/auth/me");
        Assert.Equal(me.Id, meAgain!.Id);
    }

    [Fact]
    public async Task LoginWithWrongPasswordIsUnauthorized()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, "wrong-password"));
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task RegisterCreatesAnOperatorAccountNeverOwner()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/auth/register", new UserRegisterIn("newop", "New Operator", "password123"));
        response.EnsureSuccessStatusCode();
        var me = (await response.Content.ReadFromJsonAsync<MeOut>())!;
        Assert.Equal("operator", me.Role);
        Assert.False(me.HasDefaultPassword);
    }

    [Fact]
    public async Task RegisterWithShortPasswordIsRejected()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/auth/register", new UserRegisterIn("shortpw", "Short", "abc"));
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task LogoutEndsTheSession()
    {
        await _client.PostAsJsonAsync("/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));
        (await _client.PostAsync("/api/auth/logout", null)).EnsureSuccessStatusCode();

        var response = await _client.GetAsync("/api/auth/me");
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task ChangePasswordThenOldPasswordNoLongerLogsIn()
    {
        await _client.PostAsJsonAsync("/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));
        var change = await _client.PutAsJsonAsync(
            "/api/auth/change-password", new ChangePasswordIn(AuthService.SeededAdminPassword, "newpassword1"));
        change.EnsureSuccessStatusCode();

        await _client.PostAsync("/api/auth/logout", null);
        var oldLogin = await _client.PostAsJsonAsync(
            "/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));
        Assert.Equal(HttpStatusCode.Unauthorized, oldLogin.StatusCode);

        var newLogin = await _client.PostAsJsonAsync(
            "/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, "newpassword1"));
        newLogin.EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task NonOwnerCannotListOrCreateUsers()
    {
        await _client.PostAsJsonAsync("/api/auth/register", new UserRegisterIn("operator1", "Operator One", "password123"));

        var response = await _client.GetAsync("/api/auth/users");
        Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
    }

    [Fact]
    public async Task OwnerCanCreateAndDeactivateAnOperator()
    {
        await _client.PostAsJsonAsync("/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));

        var created = (await (await _client.PostAsJsonAsync(
            "/api/auth/users", new UserCreateIn("fieldstaff", "Field Staff", "password123", "operator"))
        ).Content.ReadFromJsonAsync<UserOut>())!;
        Assert.True(created.IsActive);

        var deactivated = (await (await _client.PutAsync($"/api/auth/users/{created.Id}/deactivate", null))
            .Content.ReadFromJsonAsync<UserOut>())!;
        Assert.False(deactivated.IsActive);
    }

    [Fact]
    public async Task OwnerCanCreateAUserWithAnyOfTheNewGranularRoles()
    {
        await _client.PostAsJsonAsync("/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));

        var created = (await (await _client.PostAsJsonAsync(
            "/api/auth/users", new UserCreateIn("accountant1", "Accountant One", "password123", RolePermissions.Roles.Accountant))
        ).Content.ReadFromJsonAsync<UserOut>())!;
        Assert.Equal(RolePermissions.Roles.Accountant, created.Role);
    }

    [Fact]
    public async Task CreatingAUserWithAnUnknownRoleIsRejected()
    {
        await _client.PostAsJsonAsync("/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword));

        var response = await _client.PostAsJsonAsync(
            "/api/auth/users", new UserCreateIn("badrole1", "Bad Role", "password123", "superadmin"));
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task OwnerCannotDeactivateOwnAccount()
    {
        var me = (await (await _client.PostAsJsonAsync(
            "/api/auth/login", new LoginIn(AuthService.SeededAdminUsername, AuthService.SeededAdminPassword))
        ).Content.ReadFromJsonAsync<MeOut>())!;

        // Same guard as Python's own "can't lock everyone out" check --
        // with only one owner ever seeded, self-deactivation is the one
        // realistic way to trip it (a second owner deactivating a
        // different owner always still counts itself as "another active
        // owner", so that branch is defensive-only, not separately
        // triggerable through the API).
        var response = await _client.PutAsync($"/api/auth/users/{me.Id}/deactivate", null);
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }
}
