using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// The GET side ports app/routers/schemes.py's own GET .../settings
/// (SeedData seeds one row per scheme, same as Python's seed.py). PUT is
/// new -- see SchemeSettingsController.cs's own doc comment.
/// </summary>
public class SchemeSettingsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SchemeSettingsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> GetPocraSchemeIdAsync()
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        return schemes.Single(s => s.Code == "POCRA").Id;
    }

    [Fact]
    public async Task GetReturnsSeededDefaultsWithNoDealerSpecificJurisdiction()
    {
        var schemeId = await GetPocraSchemeIdAsync();
        var settings = await _client.GetFromJsonAsync<SchemeSettingsOut>($"/api/schemes/{schemeId}/settings");

        Assert.Equal("8424", settings!.HsnNo);
        Assert.Equal(2.5, settings.CgstPct);
        Assert.Equal(2.5, settings.SgstPct);
        // Same "don't fabricate a dealer-specific value" convention as
        // the Python backend's own seeded jurisdiction_town.
        Assert.Null(settings.JurisdictionTown);
    }

    [Fact]
    public async Task GetOnUnknownSchemeReturns404()
    {
        var response = await _client.GetAsync("/api/schemes/999999/settings");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task PutUpdatesAndPersists()
    {
        var schemeId = await GetPocraSchemeIdAsync();
        var payload = new SchemeSettingsIn(
            HsnNo: "8424",
            FinancialYear: "2026-27",
            JurisdictionTown: "Jamner",
            CgstPct: 6,
            SgstPct: 6
        );

        var updateResponse = await _client.PutAsJsonAsync($"/api/schemes/{schemeId}/settings", payload);
        updateResponse.EnsureSuccessStatusCode();
        var updated = (await updateResponse.Content.ReadFromJsonAsync<SchemeSettingsOut>())!;
        Assert.Equal("Jamner", updated.JurisdictionTown);
        Assert.Equal(6, updated.CgstPct);

        var fetched = await _client.GetFromJsonAsync<SchemeSettingsOut>($"/api/schemes/{schemeId}/settings");
        Assert.Equal("Jamner", fetched!.JurisdictionTown);
        Assert.Equal(6, fetched.SgstPct);
    }

    [Fact]
    public async Task PutOnUnknownSchemeReturns404()
    {
        var payload = new SchemeSettingsIn("8424", "2026-27", null, 2.5, 2.5);
        var response = await _client.PutAsJsonAsync("/api/schemes/999999/settings", payload);
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
