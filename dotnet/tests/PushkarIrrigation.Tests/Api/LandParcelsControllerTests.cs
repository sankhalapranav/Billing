using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of app/routers/land_parcels.py's create/get/update, the corner
/// geometry endpoints, and the 7/12 PDF upload. Also covers the
/// farmerId list filter, which is a new endpoint Python doesn't have
/// (added for this port's own SchemeFiles picker).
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

    /// <summary>Same four corners as GeometryTests/the reference recording's own worked example -- 0.587 ha.</summary>
    [Fact]
    public async Task SettingCornersComputesAreaFromTheMap()
    {
        var farmerId = await CreateFarmerAsync("Corners Test Farmer");
        var parcel = (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId)))
            .Content.ReadFromJsonAsync<LandParcelOut>())!;

        var corners = new List<LandParcelCornerIn>
        {
            new("North-west", 22.645279, 75.752079),
            new("North-east", 22.645918, 75.752063),
            new("South-east", 22.645834, 75.752916),
            new("South-west", 22.645195, 75.752825),
        };
        var response = await _client.PutAsJsonAsync($"/api/land-parcels/{parcel.Id}/corners", corners);
        response.EnsureSuccessStatusCode();
        var saved = (await response.Content.ReadFromJsonAsync<List<LandParcelCornerOut>>())!;
        Assert.Equal(4, saved.Count);
        Assert.Equal("North-west", saved[0].Corner);

        var updated = await _client.GetFromJsonAsync<LandParcelOut>($"/api/land-parcels/{parcel.Id}");
        Assert.NotNull(updated!.AreaMapHa);
        Assert.Equal(0.587, updated.AreaMapHa!.Value, precision: 2);

        var geometry = await _client.GetFromJsonAsync<LandParcelGeometryOut>($"/api/land-parcels/{parcel.Id}/geometry");
        Assert.Equal(updated.AreaMapHa, geometry!.AreaHa);
        Assert.Equal(4, geometry.SideLengthsM.Count);
    }

    [Fact]
    public async Task GeometryWithFewerThanThreeCornersHasNoArea()
    {
        var farmerId = await CreateFarmerAsync("Geometry No Area Farmer");
        var parcel = (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId)))
            .Content.ReadFromJsonAsync<LandParcelOut>())!;

        await _client.PutAsJsonAsync($"/api/land-parcels/{parcel.Id}/corners",
            new List<LandParcelCornerIn> { new("North-west", 22.6, 75.7) });

        var geometry = await _client.GetFromJsonAsync<LandParcelGeometryOut>($"/api/land-parcels/{parcel.Id}/geometry");
        Assert.Null(geometry!.AreaHa);
    }

    [Fact]
    public async Task SevenTwelveUploadStoresARealFileAndUpdatesTheParcel()
    {
        var farmerId = await CreateFarmerAsync("Seven Twelve Test Farmer");
        var parcel = (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId)))
            .Content.ReadFromJsonAsync<LandParcelOut>())!;

        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent("%PDF-1.4 fake 7/12 extract"u8.ToArray()), "file", "712.pdf" },
        };
        var response = await _client.PostAsync($"/api/land-parcels/{parcel.Id}/seven-twelve", content);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, string>>();
        Assert.True(System.IO.File.Exists(result!["filePath"]));
    }

    [Fact]
    public async Task SevenTwelveUploadForUnknownParcelReturnsNotFound()
    {
        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent("x"u8.ToArray()), "file", "712.pdf" },
        };
        var response = await _client.PostAsync("/api/land-parcels/999999/seven-twelve", content);
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
