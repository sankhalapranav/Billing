using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Genuinely new -- the customer's own full-architecture spec's Project
/// layer (see Project.cs's own doc comment). Proves the core cardinality
/// the spec calls for: one land can carry several Projects, and a
/// Project (once created) can be linked from a SchemeFile and a
/// Quotation.
/// </summary>
public class ProjectsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public ProjectsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> CreateLandParcelAsync(int farmerId, string? shivar = null) =>
        (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId, Shivar: shivar, SurveyGatNo: "125")))
            .Content.ReadFromJsonAsync<LandParcelOut>())!.Id;

    [Fact]
    public async Task LandParcelRoundTripsItsShivar()
    {
        var farmerId = await CreateFarmerAsync("Shivar Test Farmer");
        var response = await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId, Shivar: "Shahapur", SurveyGatNo: "125"));
        response.EnsureSuccessStatusCode();
        var parcel = (await response.Content.ReadFromJsonAsync<LandParcelOut>())!;
        Assert.Equal("Shahapur", parcel.Shivar);
    }

    [Fact]
    public async Task CreateAndGetRoundTrip()
    {
        var farmerId = await CreateFarmerAsync("Project Test Farmer");
        var landId = await CreateLandParcelAsync(farmerId, "Shahapur");

        var response = await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "Cotton Drip Project 2026-27"));
        response.EnsureSuccessStatusCode();
        var created = (await response.Content.ReadFromJsonAsync<ProjectOut>())!;

        Assert.Equal("Cotton Drip Project 2026-27", created.Name);
        Assert.Equal("active", created.Status);
        Assert.Matches(@"^\d{4}-\d{2}$", created.FinancialYear);

        var fetched = await _client.GetFromJsonAsync<ProjectOut>($"/api/projects/{created.Id}");
        Assert.Equal(created.Id, fetched!.Id);
    }

    [Fact]
    public async Task OneLandCanCarryMultipleProjects()
    {
        var farmerId = await CreateFarmerAsync("Multi Project Test Farmer");
        var landId = await CreateLandParcelAsync(farmerId, "Wakadi");

        await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "Cotton Drip 2026-27"));
        await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "Banana Equipment 2027-28"));

        var list = await _client.GetFromJsonAsync<List<ProjectOut>>($"/api/projects?landParcelId={landId}");
        Assert.Equal(2, list!.Count);
    }

    [Fact]
    public async Task CreateWithALandParcelBelongingToAnotherFarmerReturnsBadRequest()
    {
        var farmerId = await CreateFarmerAsync("Project Owner Farmer");
        var otherFarmerId = await CreateFarmerAsync("Other Farmer");
        var landId = await CreateLandParcelAsync(otherFarmerId);

        var response = await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "Mismatched Project"));
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task CloseSetsStatusToClosed()
    {
        var farmerId = await CreateFarmerAsync("Close Project Test Farmer");
        var landId = await CreateLandParcelAsync(farmerId);
        var created = (await (await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "To Be Closed")))
            .Content.ReadFromJsonAsync<ProjectOut>())!;

        var response = await _client.PostAsync($"/api/projects/{created.Id}/close", null);
        response.EnsureSuccessStatusCode();
        var closed = (await response.Content.ReadFromJsonAsync<ProjectOut>())!;
        Assert.Equal("closed", closed.Status);
    }

    [Fact]
    public async Task SchemeFileCanLinkToAProject()
    {
        var farmerId = await CreateFarmerAsync("Scheme File Project Link Farmer");
        var landId = await CreateLandParcelAsync(farmerId);
        var project = (await (await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "Linked Project")))
            .Content.ReadFromJsonAsync<ProjectOut>())!;

        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeId = schemes.Single(s => s.Code == "POCRA").Id;

        var response = await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId, ProjectId: project.Id));
        response.EnsureSuccessStatusCode();
        var schemeFile = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;
        Assert.Equal(project.Id, schemeFile.ProjectId);
    }

    [Fact]
    public async Task QuotationCanLinkToAProject()
    {
        var farmerId = await CreateFarmerAsync("Quotation Project Link Farmer");
        var landId = await CreateLandParcelAsync(farmerId);
        var project = (await (await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmerId, landId, "Quoted Project")))
            .Content.ReadFromJsonAsync<ProjectOut>())!;

        var payload = new QuotationIn(
            SchemeFileId: null, SchemeId: null, FarmerId: farmerId, Date: "2026-09-21",
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(null, "Drip line", 10, "m", 5000)],
            ProjectId: project.Id
        );
        var response = await _client.PostAsJsonAsync("/api/quotations", payload);
        response.EnsureSuccessStatusCode();
        var quote = (await response.Content.ReadFromJsonAsync<QuotationOut>())!;
        Assert.Equal(project.Id, quote.ProjectId);
    }

    [Fact]
    public async Task CreateForAnUnknownFarmerReturnsNotFound()
    {
        var response = await _client.PostAsJsonAsync("/api/projects", new ProjectIn(999999, 1, "Nobody's Project"));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task GetForAnUnknownProjectReturnsNotFound()
    {
        var response = await _client.GetAsync("/api/projects/999999");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
