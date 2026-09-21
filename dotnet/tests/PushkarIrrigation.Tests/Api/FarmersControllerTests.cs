using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>Covers the two gaps found comparing against the real app's
/// PUT /farmers/{id} and its GET ?search= filter -- Farmers.razor was
/// previously add-only.</summary>
public class FarmersControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public FarmersControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task UpdateChangesFarmerFields()
    {
        var created = (await (await _client.PostAsJsonAsync(
            "/api/farmers", new FarmerIn("Ramesh Patil", "9876543210", null, null, null))
        ).Content.ReadFromJsonAsync<FarmerOut>())!;

        var response = await _client.PutAsJsonAsync(
            $"/api/farmers/{created.Id}", new FarmerIn("Ramesh R. Patil", "9999999999", null, "1234-5678-9012", "F-001"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<FarmerOut>())!;

        Assert.Equal("Ramesh R. Patil", updated.Name);
        Assert.Equal("9999999999", updated.Mobile);
        Assert.Equal("F-001", updated.FarmerIdentityNumber);
    }

    [Fact]
    public async Task UpdateOnUnknownFarmerReturns404()
    {
        var response = await _client.PutAsJsonAsync(
            "/api/farmers/999999", new FarmerIn("X", null, null, null, null));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task SearchFiltersByNameOrMobile()
    {
        await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Suresh Jadhav", "9111111111", null, null, null));
        await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Mahesh Kale", "9222222222", null, null, null));

        var byName = await _client.GetFromJsonAsync<List<FarmerOut>>("/api/farmers?search=Suresh");
        Assert.Single(byName!);
        Assert.Equal("Suresh Jadhav", byName![0].Name);

        var byMobile = await _client.GetFromJsonAsync<List<FarmerOut>>("/api/farmers?search=9222222222");
        Assert.Single(byMobile!);
        Assert.Equal("Mahesh Kale", byMobile![0].Name);
    }

    [Fact]
    public async Task DocumentUploadStoresARealFileAndListsBackByDocType()
    {
        var farmer = (await (await _client.PostAsJsonAsync(
            "/api/farmers", new FarmerIn("Document Test Farmer", null, null, null, null))
        ).Content.ReadFromJsonAsync<FarmerOut>())!;

        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent("%PDF-1.4 fake aadhaar scan"u8.ToArray()), "file", "aadhaar.pdf" },
        };
        var response = await _client.PostAsync($"/api/farmers/{farmer.Id}/documents?docType=aadhaar", content);
        response.EnsureSuccessStatusCode();
        var uploaded = (await response.Content.ReadFromJsonAsync<FarmerDocumentOut>())!;

        Assert.Equal("aadhaar", uploaded.DocType);
        Assert.Equal("uploaded", uploaded.Status);
        Assert.True(System.IO.File.Exists(uploaded.FilePath));

        var docs = await _client.GetFromJsonAsync<List<FarmerDocumentOut>>($"/api/farmers/{farmer.Id}/documents");
        Assert.Single(docs!);
        Assert.Equal(uploaded.Id, docs![0].Id);
    }

    [Fact]
    public async Task DocumentUploadForUnknownFarmerReturnsNotFound()
    {
        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent("x"u8.ToArray()), "file", "x.pdf" },
        };
        var response = await _client.PostAsync("/api/farmers/999999/documents?docType=aadhaar", content);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
