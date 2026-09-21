using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of app/routers/papers.py's GET .../papers/all and
/// GET .../papers/{paper_type} -- see PapersController.cs's own doc
/// comment for why this returns a real PDF instead of Python's HTML.
/// These are the first tests in this port to actually exercise
/// PdfFonts.RegisterMarathiFont() end-to-end through a real HTTP
/// request, not just the font pipeline in isolation
/// (PdfFontsTests.cs) -- Program.cs registers the font at startup, and
/// TestApiFactory boots the real Program.cs.
/// </summary>
public class PapersControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public PapersControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync() =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Papers Test Farmer", "9000000002", null, "12345678901", null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> CreateSchemeFileAsync()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!.Single(s => s.Code == "POCRA").Id;
        var response = await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: 1.21, RowSpacingM: 1.2, PlantSpacingM: 0.6));
        return (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!.Id;
    }

    /// <summary>Same as CreateSchemeFileAsync, plus a real LandParcel
    /// with 4 corners (NW/NE/SE/SW, a real small rectangle near Pune) --
    /// the exact-4-corners case BuildFieldSchematicSvg needs to actually
    /// draw the schematic rather than fall back to the data table.</summary>
    private async Task<int> CreateSchemeFileWithFourCornersAsync()
    {
        var farmerId = await CreateFarmerAsync();
        var parcelResponse = await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmerId));
        var parcelId = (await parcelResponse.Content.ReadFromJsonAsync<LandParcelOut>())!.Id;

        await _client.PutAsJsonAsync($"/api/land-parcels/{parcelId}/corners", new List<LandParcelCornerIn>
        {
            new("North-west", 18.5300, 73.8500),
            new("North-east", 18.5300, 73.8520),
            new("South-east", 18.5285, 73.8520),
            new("South-west", 18.5285, 73.8500),
        });

        var schemeId = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!.Single(s => s.Code == "POCRA").Id;
        var response = await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, LandParcelId: parcelId, IrrigationAreaHa: 1.21, RowSpacingM: 1.2, PlantSpacingM: 0.6));
        return (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!.Id;
    }

    [Fact]
    public async Task AllPapersReturnsARealMultiPagePdf()
    {
        var fileId = await CreateSchemeFileAsync();

        var response = await _client.GetAsync($"/api/scheme-files/{fileId}/papers/all");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 2000, "Combined Annexure 5+6+7 PDF should be a substantial multi-page document");
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Theory]
    [InlineData("annexure-5")]
    [InlineData("annexure-6")]
    [InlineData("annexure-7")]
    public async Task SinglePaperReturnsARealPdf(string paperType)
    {
        var fileId = await CreateSchemeFileAsync();

        var response = await _client.GetAsync($"/api/scheme-files/{fileId}/papers/{paperType}");
        response.EnsureSuccessStatusCode();
        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 500);
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Fact]
    public async Task Annexure6WithFourCornersRendersARealSchematicNotJustTheDataTable()
    {
        var fileId = await CreateSchemeFileWithFourCornersAsync();

        var response = await _client.GetAsync($"/api/scheme-files/{fileId}/papers/annexure-6");
        response.EnsureSuccessStatusCode();
        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));

        // A PDF with an embedded SVG schematic is substantially bigger
        // than one with just the plain-text geometry line the fewer-
        // than-4-corners fallback produces (see the Theory-based
        // SinglePaperReturnsARealPdf test above, which asserts only
        // "> 500" for a corner-less scheme file's own Annexure 6).
        Assert.True(bytes.Length > 3000, $"Expected a substantially larger PDF with the schematic embedded, got {bytes.Length} bytes");
    }

    [Fact]
    public async Task UnknownPaperTypeReturns404()
    {
        var fileId = await CreateSchemeFileAsync();
        var response = await _client.GetAsync($"/api/scheme-files/{fileId}/papers/annexure-99");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task UnknownSchemeFileReturns404()
    {
        var response = await _client.GetAsync("/api/scheme-files/999999/papers/all");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
