using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of backend/tests/test_subsidy_rates.py -- the biggest single
/// gap found when the real React SchemeSettings.tsx was actually
/// checked against what this port had built for its own Scheme
/// Settings page: SchemeSubsidyRate already existed in the domain/DB
/// (used by SchemeFilesController to pick the active rate at file
/// creation), but no endpoint to list or add a revision was ever
/// ported. Rates are added, never edited -- the newest becomes active
/// and older ones retire, so a file claimed under an old revision
/// keeps its own numbers.
/// </summary>
public class SubsidyRatesControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SubsidyRatesControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> GetPmksySchemeIdAsync()
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        return schemes.Single(s => s.Code == "PMKSY").Id;
    }

    [Fact]
    public async Task AddingASubsidyRateMakesItTheActiveOneAndRetiresTheOld()
    {
        var schemeId = await GetPmksySchemeIdAsync();

        var first = (await (await _client.PostAsJsonAsync(
            $"/api/schemes/{schemeId}/subsidy-rates",
            new SubsidyRateIn("2026-01", 90, 80, 75, 2.0, "2026-01-01"))
        ).Content.ReadFromJsonAsync<SubsidyRateOut>())!;
        Assert.True(first.IsActive);

        var second = (await (await _client.PostAsJsonAsync(
            $"/api/schemes/{schemeId}/subsidy-rates",
            new SubsidyRateIn("2026-06", 90, 82, 77, 2.0, "2026-06-01"))
        ).Content.ReadFromJsonAsync<SubsidyRateOut>())!;
        Assert.True(second.IsActive);

        var rates = (await _client.GetFromJsonAsync<List<SubsidyRateOut>>($"/api/schemes/{schemeId}/subsidy-rates"))!;
        var firstNow = rates.Single(r => r.Id == first.Id);
        Assert.False(firstNow.IsActive); // retired, never edited
        Assert.True(rates.Single(r => r.Id == second.Id).IsActive);
    }

    [Fact]
    public async Task SubsidyRateForUnknownSchemeReturns404()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/schemes/999999/subsidy-rates",
            new SubsidyRateIn("x", 90, 80, 75, 2.0, "2026-01-01"));
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
