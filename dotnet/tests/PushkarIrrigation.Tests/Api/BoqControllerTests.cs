using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>Port of app/routers/boq.py -- see BoqController's own doc comment for what's simplified.</summary>
public class BoqControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public BoqControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> GetPocraSchemeIdAsync() =>
        (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!.Single(s => s.Code == "POCRA").Id;

    private async Task<int> CreateSchemeFileAsync(double? irrigationAreaHa = 1.21, double? rowSpacingM = 1.20, double? plantSpacingM = 0.60)
    {
        var farmerId = await CreateFarmerAsync("Boq Test Farmer " + Guid.NewGuid());
        var schemeId = await GetPocraSchemeIdAsync();
        var response = await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: irrigationAreaHa, RowSpacingM: rowSpacingM, PlantSpacingM: plantSpacingM));
        return (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!.Id;
    }

    [Fact]
    public async Task ReplaceThenGetRoundTripsAndComputesAmount()
    {
        var fileId = await CreateSchemeFileAsync();

        var response = await _client.PutAsJsonAsync($"/api/scheme-files/{fileId}/boq", new List<BoqItemIn>
        {
            new("Lateral", 100, "m", "fixed_cost", RatePaise: 1250),
        });
        response.EnsureSuccessStatusCode();
        var saved = (await response.Content.ReadFromJsonAsync<List<BoqItemOut>>())!;
        Assert.Single(saved);
        Assert.Equal(125000, saved[0].AmountPaise);

        var fetched = await _client.GetFromJsonAsync<List<BoqItemOut>>($"/api/scheme-files/{fileId}/boq");
        Assert.Single(fetched!);
    }

    [Fact]
    public async Task FromAreaLookupFillsFixedCostAndKeepsPvcFittings()
    {
        var fileId = await CreateSchemeFileAsync(irrigationAreaHa: 0.20);

        await _client.PutAsJsonAsync($"/api/scheme-files/{fileId}/boq", new List<BoqItemIn>
        {
            new("End Cap", 5, "No.", "pvc_fittings"),
        });

        var response = await _client.PostAsync($"/api/scheme-files/{fileId}/boq/from-area-lookup?lateralSpacing=1.20x0.60", null);
        response.EnsureSuccessStatusCode();

        var items = (await response.Content.ReadFromJsonAsync<List<BoqItemOut>>())!;
        Assert.Contains(items, i => i.Section == "pvc_fittings" && i.Name == "End Cap");
        var lateral = items.Single(i => i.Section == "fixed_cost" && i.Name.StartsWith("Lateral"));
        Assert.Equal(1667, lateral.Quantity);
    }

    [Fact]
    public async Task FromAreaLookupAutoLinksPipeAndValveProductsButNotLateral()
    {
        // area_ha=0.41 in drip_pipe_lookup.csv -> p63mm=42, p75mm=22,
        // cv1="2-63mm", flash_valve="2-63mm" -- real rate-bearing seeded
        // catalog rows for both a Pipe size and a Control Ball Valve
        // size, unlike the 0.20 ha row the other test above uses (whose
        // only matching sizes happen to seed at rate 0).
        var fileId = await CreateSchemeFileAsync(irrigationAreaHa: 0.41);

        var response = await _client.PostAsync($"/api/scheme-files/{fileId}/boq/from-area-lookup?lateralSpacing=1.20x0.60", null);
        response.EnsureSuccessStatusCode();
        var items = (await response.Content.ReadFromJsonAsync<List<BoqItemOut>>())!;

        var pipe63 = items.Single(i => i.Name == "Main / Sub Main Line 63mm");
        Assert.NotNull(pipe63.ProductId);
        Assert.Equal("63mm X 4 KG", pipe63.SizeSpec);
        Assert.Equal(9000, pipe63.RatePaise); // seeded Pipe/63mm X 4 KG @ Rs 90
        Assert.Equal((long)Math.Round(pipe63.Quantity * 9000), pipe63.AmountPaise);

        var valve63 = items.Single(i => i.Name == "Control Ball Valve 63mm");
        Assert.NotNull(valve63.ProductId);
        Assert.Equal(85100, valve63.RatePaise); // seeded Control Ball Valve/63mm @ Rs 851

        // Lateral is deliberately never auto-linked -- the table only
        // names a spacing, with no honest correspondence to a lateral
        // product's own dripper-class size in the catalog.
        var lateral = items.Single(i => i.Name.StartsWith("Lateral"));
        Assert.Null(lateral.ProductId);
        Assert.Equal(0, lateral.RatePaise);
    }

    [Fact]
    public async Task UseCalculatedRequiresARecalculatedDesignFirst()
    {
        var fileId = await CreateSchemeFileAsync();
        var withoutDesign = await _client.PostAsync($"/api/scheme-files/{fileId}/boq/use-calculated", null);
        Assert.Equal(HttpStatusCode.BadRequest, withoutDesign.StatusCode);

        var design = (await (await _client.PostAsJsonAsync($"/api/scheme-files/{fileId}/design", new DesignIn()))
            .Content.ReadFromJsonAsync<DesignOut>())!;
        await _client.PostAsync($"/api/designs/{design.Id}/recalculate", null);

        var response = await _client.PostAsync($"/api/scheme-files/{fileId}/boq/use-calculated", null);
        response.EnsureSuccessStatusCode();
        var items = (await response.Content.ReadFromJsonAsync<List<BoqItemOut>>())!;

        // BoqEngine rounds Fixed Cost metre quantities to 1 decimal for
        // the printed material list, same as boq_engine.py's own
        // round(total_lateral_length_m, 1) -- one less decimal than
        // DesignSummaryOut's own 10083.33 figure.
        var lateral = items.Single(i => i.Name == "Lateral");
        Assert.Equal(10083.3, lateral.Quantity, precision: 1);
        Assert.Contains(items, i => i.Name == "Grommet & Take Off");
    }
}
