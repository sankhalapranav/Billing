using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// API-level tests for the Delivery Challan step of the 15-stage
/// farmer-case workflow (see PORT_STATUS.md's Wave 89 section) -- the
/// actual snapshot/status-nudge logic is unit-tested directly against
/// DeliveryChallanLedger in DeliveryChallanLedgerTests; this file proves
/// the HTTP surface (routes, DTOs, 404s) on top of it.
/// </summary>
public class DeliveryChallansControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public DeliveryChallansControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateSchemeFileWithBoqItemsAsync()
    {
        var farmerResponse = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Challan Test Farmer", "9000000099", null, null, null));
        var farmer = (await farmerResponse.Content.ReadFromJsonAsync<FarmerOut>())!;

        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeId = schemes.Single(s => s.Code == "POCRA").Id;

        var fileResponse = await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmer.Id, schemeId));
        var file = (await fileResponse.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var boqResponse = await _client.PutAsJsonAsync($"/api/scheme-files/{file.Id}/boq", new List<BoqItemIn>
        {
            new("16mm Lateral", 200, "m", "pvc_fittings", BatchNo: "B-001", CmlNo: "CML-100"),
        });
        boqResponse.EnsureSuccessStatusCode();

        return file.Id;
    }

    [Fact]
    public async Task CreateGeneratesAChallanWithASnapshotOfTheCurrentBoqItems()
    {
        var schemeFileId = await CreateSchemeFileWithBoqItemsAsync();

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{schemeFileId}/delivery-challans?userName=shop-owner",
            new DeliveryChallanIn("MH-19-AB-1234", "Handled with care"));
        response.EnsureSuccessStatusCode();
        var challan = (await response.Content.ReadFromJsonAsync<DeliveryChallanOut>())!;

        Assert.Matches(@"^DC/\d{4}-\d{2}/\d{4}$", challan.ChallanNumber);
        Assert.Equal("MH-19-AB-1234", challan.VehicleNo);
        Assert.Single(challan.Items);
        Assert.Equal("16mm Lateral", challan.Items[0].Name);
        Assert.Equal("B-001", challan.Items[0].BatchNo);
        Assert.Equal("CML-100", challan.Items[0].CmlNo);

        var schemeFile = await _client.GetFromJsonAsync<SchemeFileOut>($"/api/scheme-files/{schemeFileId}");
        Assert.Equal("delivery_challan", schemeFile!.Status);
    }

    [Fact]
    public async Task ListReturnsEveryChallanGeneratedForTheSchemeFile()
    {
        var schemeFileId = await CreateSchemeFileWithBoqItemsAsync();
        await _client.PostAsJsonAsync($"/api/scheme-files/{schemeFileId}/delivery-challans", new DeliveryChallanIn(null, null));
        await _client.PostAsJsonAsync($"/api/scheme-files/{schemeFileId}/delivery-challans", new DeliveryChallanIn(null, null));

        var list = await _client.GetFromJsonAsync<List<DeliveryChallanOut>>($"/api/scheme-files/{schemeFileId}/delivery-challans");
        Assert.Equal(2, list!.Count);
    }

    [Fact]
    public async Task PdfGeneratesARealPdf()
    {
        var schemeFileId = await CreateSchemeFileWithBoqItemsAsync();
        var createResponse = await _client.PostAsJsonAsync($"/api/scheme-files/{schemeFileId}/delivery-challans", new DeliveryChallanIn(null, null));
        var challan = (await createResponse.Content.ReadFromJsonAsync<DeliveryChallanOut>())!;

        var response = await _client.GetAsync($"/api/delivery-challans/{challan.Id}/pdf");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 500, "PDF should be a real, non-trivial document, not an empty stub");
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Fact]
    public async Task CreateForAnUnknownSchemeFileReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/scheme-files/999999/delivery-challans", new DeliveryChallanIn(null, null));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task PdfForAnUnknownChallanReturns404()
    {
        var response = await _client.GetAsync("/api/delivery-challans/999999/pdf");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
