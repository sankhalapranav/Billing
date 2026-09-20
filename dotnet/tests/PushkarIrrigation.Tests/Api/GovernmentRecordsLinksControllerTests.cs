using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of app/routers/land_parcels.py's govt_router GET (same route,
/// api/govt-record-links, filtered to is_active, ordered by
/// sort_order). SeedData ports the exact 4 rows from seed.py's own
/// _seed_govt_links -- real bilingual labels and real Maharashtra
/// land-records URLs, not placeholders. POST/PUT/soft-DELETE/reorder
/// are new -- see GovernmentRecordsLinksController.cs's own doc comment.
/// </summary>
public class GovernmentRecordsLinksControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public GovernmentRecordsLinksControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task SeededListMatchesPythonsSeedExactly()
    {
        var links = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links"))!;
        var ordered = links.OrderBy(l => l.SortOrder).ToList();

        Assert.Equal(4, ordered.Count);
        Assert.Equal(
            ["Digital 7/12", "View 7/12 Online — FREE", "Find Survey / CTS Number", "View Land Records"],
            ordered.Select(l => l.LabelEn));
        Assert.Equal("डिजिटल ७/१२", ordered[0].LabelMr);
        Assert.Equal("https://digitalsatbara.mahabhumi.gov.in/dslr", ordered[0].Url);
        Assert.Equal("https://mahabhunakasha.mahabhumi.gov.in/", ordered[2].Url);
    }

    [Fact]
    public async Task CreateAppendsAtTheEnd()
    {
        var created = await (await _client.PostAsJsonAsync(
            "/api/govt-record-links", new GovernmentRecordsLinkIn("New Link", "नवीन लिंक", "https://example.test"))
        ).Content.ReadFromJsonAsync<GovernmentRecordsLinkOut>();

        var links = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links");
        Assert.Equal(5, links!.Count);
        Assert.Equal(created!.Id, links.OrderBy(l => l.SortOrder).Last().Id);
    }

    [Fact]
    public async Task UpdateChangesLabelsAndUrl()
    {
        var links = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links");
        var first = links!.First();

        var response = await _client.PutAsJsonAsync(
            $"/api/govt-record-links/{first.Id}", new GovernmentRecordsLinkIn("Updated", "अद्ययावत", "https://example.test/updated"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<GovernmentRecordsLinkOut>())!;

        Assert.Equal("Updated", updated.LabelEn);
        Assert.Equal("अद्ययावत", updated.LabelMr);
        Assert.Equal("https://example.test/updated", updated.Url);
    }

    [Fact]
    public async Task DeleteIsSoftAndHidesTheRowFromTheList()
    {
        var links = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links");
        var first = links!.First();

        var response = await _client.DeleteAsync($"/api/govt-record-links/{first.Id}");
        response.EnsureSuccessStatusCode();

        var remaining = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links");
        Assert.Equal(3, remaining!.Count);
        Assert.DoesNotContain(remaining, l => l.Id == first.Id);
    }

    [Fact]
    public async Task MoveDownThenMoveUpSwapsSortOrderAndRoundTrips()
    {
        var links = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links"))!
            .OrderBy(l => l.SortOrder).ToList();
        var first = links[0];
        var second = links[1];

        (await _client.PostAsync($"/api/govt-record-links/{first.Id}/move-down", null)).EnsureSuccessStatusCode();
        var afterDown = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links"))!;
        Assert.Equal(second.SortOrder, afterDown.First(l => l.Id == first.Id).SortOrder);
        Assert.Equal(first.SortOrder, afterDown.First(l => l.Id == second.Id).SortOrder);

        (await _client.PostAsync($"/api/govt-record-links/{first.Id}/move-up", null)).EnsureSuccessStatusCode();
        var restored = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/govt-record-links"))!;
        Assert.Equal(first.SortOrder, restored.First(l => l.Id == first.Id).SortOrder);
        Assert.Equal(second.SortOrder, restored.First(l => l.Id == second.Id).SortOrder);
    }
}
