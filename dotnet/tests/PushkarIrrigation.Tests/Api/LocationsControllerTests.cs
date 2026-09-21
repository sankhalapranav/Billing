using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of the location-creation cases app/routers/locations.py covers --
/// get-or-create by name_en, and upgrading an existing row's placeholder
/// Marathi spelling (name_mr == name_en, the bulk-seed's own fallback) in
/// place rather than duplicating the row or silently ignoring the real
/// spelling.
/// </summary>
public class LocationsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public LocationsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task CreatingANewDistrictAddsIt()
    {
        var district = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Alpha", "टेस्ट डिस्ट्रिक्ट अल्फा")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        Assert.Equal("Test District Alpha", district.NameEn);
        Assert.Equal("टेस्ट डिस्ट्रिक्ट अल्फा", district.NameMr);

        var listed = await _client.GetFromJsonAsync<List<DistrictOut>>("/api/locations/districts");
        Assert.Contains(listed!, d => d.Id == district.Id);
    }

    [Fact]
    public async Task CreatingADistrictWithAnAlreadyUsedNameEnDoesNotDuplicateIt()
    {
        var first = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Beta", "Test District Beta")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        var second = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Beta", "Test District Beta")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        Assert.Equal(first.Id, second.Id);
        var listed = await _client.GetFromJsonAsync<List<DistrictOut>>("/api/locations/districts");
        Assert.Single(listed!, d => d.NameEn == "Test District Beta");
    }

    [Fact]
    public async Task ReAddingAnExistingDistrictWithTheRealMarathiSpellingUpgradesThePlaceholderInPlace()
    {
        var placeholder = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Gamma", "Test District Gamma")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;
        Assert.Equal(placeholder.NameEn, placeholder.NameMr);

        var upgraded = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Gamma", "टेस्ट डिस्ट्रिक्ट गामा")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        Assert.Equal(placeholder.Id, upgraded.Id);
        Assert.Equal("टेस्ट डिस्ट्रिक्ट गामा", upgraded.NameMr);
    }

    [Fact]
    public async Task ReAddingADistrictThatAlreadyHasARealMarathiSpellingDoesNotOverwriteIt()
    {
        var real = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Delta", "टेस्ट डिस्ट्रिक्ट डेल्टा")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        var again = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Delta", "Something Else")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        Assert.Equal(real.Id, again.Id);
        Assert.Equal("टेस्ट डिस्ट्रिक्ट डेल्टा", again.NameMr);
    }

    [Fact]
    public async Task CreatingATalukaAndVillageChainsCorrectlyAndListsScopedToTheirParent()
    {
        var district = (await (await _client.PostAsJsonAsync(
            "/api/locations/districts", new DistrictCreateIn("Test District Chain", "Test District Chain")
        )).Content.ReadFromJsonAsync<DistrictOut>())!;

        var taluka = (await (await _client.PostAsJsonAsync(
            "/api/locations/talukas", new TalukaCreateIn(district.Id, "Test Taluka Chain", "Test Taluka Chain")
        )).Content.ReadFromJsonAsync<TalukaOut>())!;
        Assert.Equal(district.Id, taluka.DistrictId);

        var village = (await (await _client.PostAsJsonAsync(
            "/api/locations/villages", new VillageCreateIn(taluka.Id, "Test Village Chain", "Test Village Chain")
        )).Content.ReadFromJsonAsync<VillageOut>())!;
        Assert.Equal(taluka.Id, village.TalukaId);

        var talukas = await _client.GetFromJsonAsync<List<TalukaOut>>($"/api/locations/talukas?districtId={district.Id}");
        Assert.Single(talukas!, t => t.Id == taluka.Id);

        var villages = await _client.GetFromJsonAsync<List<VillageOut>>($"/api/locations/villages?talukaId={taluka.Id}");
        Assert.Single(villages!, v => v.Id == village.Id);
    }

    [Fact]
    public async Task CreatingATalukaUnderAnUnknownDistrictReturns404()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/locations/talukas", new TalukaCreateIn(999999, "Nowhere Taluka", "Nowhere Taluka"));
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task CreatingAVillageUnderAnUnknownTalukaReturns404()
    {
        var response = await _client.PostAsJsonAsync(
            "/api/locations/villages", new VillageCreateIn(999999, "Nowhere Village", "Nowhere Village"));
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
