using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of app/routers/land_parcels.py's create/get/update -- corner
/// geometry and 7/12 upload aren't ported (see LandParcelsController's
/// own doc comment). Also covers the farmerId list filter, which is a
/// new endpoint Python doesn't have (added for this port's own
/// SchemeFiles picker).
/// </summary>
public class LandParcelsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public LandParcelsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    [Fact]
    public async Task CreateAndGetRoundTrip()
    {
        var farmerId = await CreateFarmerAsync("Land Parcel Test Farmer");

        var response = await _client.PostAsJsonAsync("/api/land-parcels",
            new LandParcelIn(farmerId, SurveyGatNo: "123/4", Area712Ha: 1.5));
        response.EnsureSuccessStatusCode();
        var created = (await response.Content.ReadFromJsonAsync<LandParcelOut>())!;

        Assert.Equal("123/4", created.SurveyGatNo);
        Assert.Equal(1.5, created.Area712Ha);

        var fetched = await _client.GetFromJsonAsync<LandParcelOut>($"/api/land-parcels/{created.Id}");
        Assert.Equal(created.Id, fetched!.Id);
        Assert.Equal(farmerId, fetched.FarmerId);
    }

    [Fact]
    public async Task CreateWithUnknownFarmerReturnsNotFound()
    {
        var response = await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(999999));
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task UpdateOverwritesFields()
    {
        var farmerId = await CreateFarmerAsync("Land Parcel Update Farmer");
        var created = (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId, SurveyGatNo: "1/1")))
            .Content.ReadFromJsonAsync<LandParcelOut>())!;

        var response = await _client.PutAsJsonAsync($"/api/land-parcels/{created.Id}",
            new LandParcelIn(farmerId, SurveyGatNo: "2/2", AreaMapHa: 2.25, JointHolding: true));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<LandParcelOut>())!;

        Assert.Equal("2/2", updated.SurveyGatNo);
        Assert.Equal(2.25, updated.AreaMapHa);
        Assert.True(updated.JointHolding);
    }

    [Fact]
    public async Task ListFiltersByFarmer()
    {
        var farmerA = await CreateFarmerAsync("Land Parcel Farmer A");
        var farmerB = await CreateFarmerAsync("Land Parcel Farmer B");
        await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerA, SurveyGatNo: "A-1"));
        await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerB, SurveyGatNo: "B-1"));

        var forA = (await _client.GetFromJsonAsync<List<LandParcelOut>>($"/api/land-parcels?farmerId={farmerA}"))!;
        Assert.Single(forA);
        Assert.Equal("A-1", forA[0].SurveyGatNo);
    }
}
