using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Genuinely new vs. the Python original -- see GovernmentRecordsLink.cs's
/// own doc comment. SeedData seeds the 4 labelled rows the reference
/// recording shows (Digital 7/12, View 7/12 Online, Find Survey/CTS
/// Number, View Land Records) with blank URLs.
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
    public async Task SeededListHasTheFourReferenceLabelsInOrderWithBlankUrls()
    {
        var links = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links"))!;
        Assert.Equal(
            ["Digital 7/12", "View 7/12 Online", "Find Survey/CTS Number", "View Land Records"],
            links.OrderBy(l => l.SortOrder).Select(l => l.Label));
        Assert.All(links, l => Assert.Equal("", l.Url));
    }

    [Fact]
    public async Task CreateAppendsAtTheEnd()
    {
        var created = await (await _client.PostAsJsonAsync(
            "/api/government-records-links", new GovernmentRecordsLinkIn("New Link", "https://example.test"))
        ).Content.ReadFromJsonAsync<GovernmentRecordsLinkOut>();

        var links = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links");
        Assert.Equal(5, links!.Count);
        Assert.Equal(created!.Id, links.OrderBy(l => l.SortOrder).Last().Id);
    }

    [Fact]
    public async Task UpdateChangesLabelAndUrl()
    {
        var links = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links");
        var first = links!.First();

        var response = await _client.PutAsJsonAsync(
            $"/api/government-records-links/{first.Id}", new GovernmentRecordsLinkIn("Updated", "https://example.test/updated"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<GovernmentRecordsLinkOut>())!;

        Assert.Equal("Updated", updated.Label);
        Assert.Equal("https://example.test/updated", updated.Url);
    }

    [Fact]
    public async Task DeleteRemovesTheRow()
    {
        var links = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links");
        var first = links!.First();

        var response = await _client.DeleteAsync($"/api/government-records-links/{first.Id}");
        response.EnsureSuccessStatusCode();

        var remaining = await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links");
        Assert.Equal(3, remaining!.Count);
        Assert.DoesNotContain(remaining, l => l.Id == first.Id);
    }

    [Fact]
    public async Task MoveDownThenMoveUpSwapsSortOrderAndRoundTrips()
    {
        var links = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links"))!
            .OrderBy(l => l.SortOrder).ToList();
        var first = links[0];
        var second = links[1];

        (await _client.PostAsync($"/api/government-records-links/{first.Id}/move-down", null)).EnsureSuccessStatusCode();
        var afterDown = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links"))!;
        Assert.Equal(second.SortOrder, afterDown.First(l => l.Id == first.Id).SortOrder);
        Assert.Equal(first.SortOrder, afterDown.First(l => l.Id == second.Id).SortOrder);

        (await _client.PostAsync($"/api/government-records-links/{first.Id}/move-up", null)).EnsureSuccessStatusCode();
        var restored = (await _client.GetFromJsonAsync<List<GovernmentRecordsLinkOut>>("/api/government-records-links"))!;
        Assert.Equal(first.SortOrder, restored.First(l => l.Id == first.Id).SortOrder);
        Assert.Equal(second.SortOrder, restored.First(l => l.Id == second.Id).SortOrder);
    }
}
