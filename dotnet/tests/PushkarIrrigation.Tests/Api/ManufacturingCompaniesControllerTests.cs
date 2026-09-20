using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>Port of backend/tests/test_manufacturing_company_cml.py's
/// round-trip and delete-guard-missing cases. The "can't delete if
/// referenced by a Purchase" guard isn't ported yet (Purchases aren't
/// ported) -- see PORT_STATUS.md.</summary>
public class ManufacturingCompaniesControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public ManufacturingCompaniesControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task CmlNumbersAndContactFieldsRoundTrip()
    {
        var payload = new ManufacturingCompanyIn(
            Name: "Extra Fields Test Co",
            TechnicalRepresentativeName: "Rahul Patil",
            LayoutPreparedBy: "Rahul Patil",
            Mobile: "9812345670",
            CmlPipe: "CML/MH/PIPE/010",
            CmlSubMainLine: "CML/MH/SUBMAIN/011",
            CmlLateral: "CML/MH/LAT/012",
            CmlFilter: "CML/MH/FIL/013",
            CmlSandFilter: "CML/MH/SAND/014",
            Gstin: null,
            Address: null
        );
        var created = (await (await _client.PostAsJsonAsync("/api/manufacturing-companies", payload)).Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;

        Assert.Equal("Rahul Patil", created.LayoutPreparedBy);
        Assert.Equal("9812345670", created.Mobile);
        Assert.Equal("CML/MH/SUBMAIN/011", created.CmlSubMainLine);
        Assert.Equal("CML/MH/SAND/014", created.CmlSandFilter);

        var listed = await _client.GetFromJsonAsync<List<ManufacturingCompanyOut>>("/api/manufacturing-companies");
        var match = listed!.First(c => c.Id == created.Id);
        Assert.Equal("CML/MH/SUBMAIN/011", match.CmlSubMainLine);
    }

    [Fact]
    public async Task DeleteAnUnusedCompanyWorks()
    {
        var created = (await (await _client.PostAsJsonAsync(
            "/api/manufacturing-companies",
            new ManufacturingCompanyIn("Unused Test Co", null, null, null, null, null, null, null, null, null, null)
        )).Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;

        var deleteResponse = await _client.DeleteAsync($"/api/manufacturing-companies/{created.Id}");
        Assert.Equal(HttpStatusCode.OK, deleteResponse.StatusCode);

        var listed = await _client.GetFromJsonAsync<List<ManufacturingCompanyOut>>("/api/manufacturing-companies");
        Assert.DoesNotContain(listed!, c => c.Id == created.Id);
    }

    [Fact]
    public async Task DeleteUnknownCompanyReturns404()
    {
        var response = await _client.DeleteAsync("/api/manufacturing-companies/999999");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }
}
