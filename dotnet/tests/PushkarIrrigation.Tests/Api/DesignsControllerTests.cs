using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of app/routers/designs.py's create-or-replace-design and
/// recalculate -- the polygon-clipping half (line geometry for the
/// printable schematic) isn't ported, see DesignsController's own doc
/// comment. Recalculate's numbers are cross-checked against the same
/// 1.21 ha / 1.20x0.60 m worked example DesignEngineTests uses.
/// </summary>
public class DesignsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public DesignsControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> GetPocraSchemeIdAsync() =>
        (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!.Single(s => s.Code == "POCRA").Id;

    private async Task<int> CreateSchemeFileAsync(double? irrigationAreaHa = 1.21, double? rowSpacingM = 1.20, double? plantSpacingM = 0.60)
    {
        var farmerId = await CreateFarmerAsync("Design Test Farmer " + Guid.NewGuid());
        var schemeId = await GetPocraSchemeIdAsync();
        var response = await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: irrigationAreaHa, RowSpacingM: rowSpacingM, PlantSpacingM: plantSpacingM));
        return (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!.Id;
    }

    [Fact]
    public async Task CreateThenRecalculateMatchesTheReferenceWorkedExample()
    {
        var fileId = await CreateSchemeFileAsync();

        var createResponse = await _client.PostAsJsonAsync($"/api/scheme-files/{fileId}/design", new DesignIn());
        createResponse.EnsureSuccessStatusCode();
        var design = (await createResponse.Content.ReadFromJsonAsync<DesignOut>())!;
        Assert.Equal(fileId, design.SchemeFileId);

        var recalcResponse = await _client.PostAsync($"/api/designs/{design.Id}/recalculate", null);
        recalcResponse.EnsureSuccessStatusCode();
        var summary = (await recalcResponse.Content.ReadFromJsonAsync<DesignSummaryOut>())!;

        Assert.Equal(1.21, summary.AreaHa);
        Assert.Equal(10083.33, summary.SuggestedLateralLengthM, precision: 2);
        Assert.Equal(16806, summary.EstimatedPlants);
    }

    [Fact]
    public async Task LandParcelMapAreaTakesPrecedenceOverTypedArea()
    {
        var farmerId = await CreateFarmerAsync("Design Map Precedence Farmer");
        var parcel = (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId)))
            .Content.ReadFromJsonAsync<LandParcelOut>())!;
        await _client.PutAsJsonAsync($"/api/land-parcels/{parcel.Id}/corners", new List<LandParcelCornerIn>
        {
            new("North-west", 22.645279, 75.752079),
            new("North-east", 22.645918, 75.752063),
            new("South-east", 22.645834, 75.752916),
            new("South-west", 22.645195, 75.752825),
        });

        var schemeId = await GetPocraSchemeIdAsync();
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files",
                new SchemeFileIn(farmerId, schemeId, LandParcelId: parcel.Id, IrrigationAreaHa: 5.0, RowSpacingM: 1.2, PlantSpacingM: 0.6)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var design = (await (await _client.PostAsJsonAsync($"/api/scheme-files/{schemeFile.Id}/design", new DesignIn()))
            .Content.ReadFromJsonAsync<DesignOut>())!;
        var summary = (await (await _client.PostAsync($"/api/designs/{design.Id}/recalculate", null))
            .Content.ReadFromJsonAsync<DesignSummaryOut>())!;

        Assert.Equal(0.587, summary.AreaHa, precision: 2);
    }

    [Fact]
    public async Task RecalculateWithoutSpacingReturnsBadRequest()
    {
        var fileId = await CreateSchemeFileAsync(rowSpacingM: null, plantSpacingM: null);
        var design = (await (await _client.PostAsJsonAsync($"/api/scheme-files/{fileId}/design", new DesignIn()))
            .Content.ReadFromJsonAsync<DesignOut>())!;

        var response = await _client.PostAsync($"/api/designs/{design.Id}/recalculate", null);
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task WaterSourcePositionPersistsAcrossCreateOrReplaceCalls()
    {
        // Real position, genuinely new -- see Design.cs's own doc
        // comment on WaterSourceLatitude/Longitude. A later save that
        // doesn't include a water source position must not silently
        // clear the one already placed (DesignIn's own fields are
        // optional/nullable precisely so a client that's never touched
        // the layout canvas can't accidentally wipe it).
        var fileId = await CreateSchemeFileAsync();

        var placed = (await (await _client.PostAsJsonAsync($"/api/scheme-files/{fileId}/design",
            new DesignIn(WaterSourceLatitude: 22.645500, WaterSourceLongitude: 75.752400)))
            .Content.ReadFromJsonAsync<DesignOut>())!;
        Assert.Equal(22.645500, placed.WaterSourceLatitude);
        Assert.Equal(75.752400, placed.WaterSourceLongitude);

        var savedAgainWithoutTouchingWaterSource = (await (await _client.PostAsJsonAsync(
            $"/api/scheme-files/{fileId}/design", new DesignIn(SubmainCount: 3)))
            .Content.ReadFromJsonAsync<DesignOut>())!;
        Assert.Equal(22.645500, savedAgainWithoutTouchingWaterSource.WaterSourceLatitude);
        Assert.Equal(3, savedAgainWithoutTouchingWaterSource.SubmainCount);
    }
}
