using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>Port of backend/tests/test_manufacturing_company_cml.py's
/// round-trip case, plus this port's own delete-guard tests (Purchases
/// weren't ported yet when this class was first written -- see
/// Delete's own doc comment in the controller).</summary>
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

    [Fact]
    public async Task DeletingACompanyWithAPurchaseAgainstItIsRefused()
    {
        var company = (await (await _client.PostAsJsonAsync(
            "/api/manufacturing-companies",
            new ManufacturingCompanyIn("In-Use Test Co", null, null, null, null, null, null, null, null, null, null)
        )).Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;
        var supplier = (await (await _client.PostAsJsonAsync(
            "/api/suppliers", new SupplierIn("Guard Test Supplier", null, null, null, null, null)
        )).Content.ReadFromJsonAsync<SupplierOut>())!;
        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(
            supplier.Id, company.Id, "GUARD-1", "2026-09-21", "2026-27", new()));

        var deleteResponse = await _client.DeleteAsync($"/api/manufacturing-companies/{company.Id}");
        Assert.Equal(HttpStatusCode.BadRequest, deleteResponse.StatusCode);

        var listed = await _client.GetFromJsonAsync<List<ManufacturingCompanyOut>>("/api/manufacturing-companies");
        Assert.Contains(listed!, c => c.Id == company.Id);
    }

    private static ManufacturingCompanyIn DripCompanyPayload(string name, bool isDripCompany = true, bool isActive = true) => new(
        name, null, null, null, null, null, null, null, null, null, null, isDripCompany, isActive
    );

    /// <summary>
    /// Wave M -- spec section 25's non-negotiable "a GST registration
    /// can represent at most 2 active drip companies at a time" rule.
    /// </summary>
    [Fact]
    public async Task ANonDripOrInactiveCompanyIsNeverGated()
    {
        var response = await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Plain Co", isDripCompany: false));
        response.EnsureSuccessStatusCode();

        var inactiveResponse = await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Inactive Drip Co", isDripCompany: true, isActive: false));
        inactiveResponse.EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task AThirdActiveDripCompanyIsRefused()
    {
        (await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co 1"))).EnsureSuccessStatusCode();
        (await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co 2"))).EnsureSuccessStatusCode();

        var response = await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co 3"));
        Assert.Equal(HttpStatusCode.Conflict, response.StatusCode);
    }

    [Fact]
    public async Task DeactivatingOneDripCompanyMakesRoomForAnother()
    {
        var first = (await (await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co A")))
            .Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;
        (await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co B"))).EnsureSuccessStatusCode();

        var deactivate = await _client.PutAsJsonAsync($"/api/manufacturing-companies/{first.Id}", DripCompanyPayload("Drip Co A", isActive: false));
        deactivate.EnsureSuccessStatusCode();

        var response = await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co C"));
        response.EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task UpdatingACompanyDoesNotCountItselfTwice()
    {
        var company = (await (await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co Self")))
            .Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;
        (await _client.PostAsJsonAsync("/api/manufacturing-companies", DripCompanyPayload("Drip Co Other"))).EnsureSuccessStatusCode();

        // Re-saving the same already-active drip company (e.g. editing
        // its mobile number) must not be blocked by its own count.
        var response = await _client.PutAsJsonAsync($"/api/manufacturing-companies/{company.Id}", DripCompanyPayload("Drip Co Self"));
        response.EnsureSuccessStatusCode();
    }
}
