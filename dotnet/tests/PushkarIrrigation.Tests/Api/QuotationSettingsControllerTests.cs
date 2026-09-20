using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of backend/tests/test_quotation_settings.py's GET/PUT singleton
/// and defaults cases.
///
/// Each test method gets its own fresh TestApiFactory/database (xUnit
/// creates a new test class instance per method by default) rather than
/// sharing one via IClassFixture -- QuotationSettings is a real mutable
/// singleton, and a shared database would make "defaults" assertions
/// depend on method execution order, which xUnit does not guarantee.
/// </summary>
public class QuotationSettingsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public QuotationSettingsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task GetInitializesARowWithSaneDefaults()
    {
        var settings = await _client.GetFromJsonAsync<QuotationSettingsOut>("/api/quotation-settings");
        Assert.Equal(2.5, settings!.DefaultCgstPct);
        Assert.Equal(2.5, settings.DefaultSgstPct);
        Assert.Equal(0, settings.DefaultFileExpensePaise);
        Assert.Null(settings.TermsText);
        // No default crop/spacing seeded -- this app ships to other
        // dealers who don't all plant the same crop, same reasoning as
        // Scheme Settings' blank jurisdiction_town in the Python backend.
        Assert.Null(settings.DefaultCropId);
        Assert.Null(settings.DefaultSpacingLabel);
    }

    [Fact]
    public async Task PutUpdatesAndPersists()
    {
        var payload = new QuotationSettingsIn(
            TermsText: "Custom terms line one.\nCustom terms line two.",
            DefaultCropId: null,
            DefaultSpacingLabel: "1.20x0.60",
            DefaultIrrigationSetType: "Inline",
            DefaultCgstPct: 6,
            DefaultSgstPct: 6,
            DefaultFileExpensePaise: 50000
        );
        var updateResponse = await _client.PutAsJsonAsync("/api/quotation-settings", payload);
        updateResponse.EnsureSuccessStatusCode();
        var updated = (await updateResponse.Content.ReadFromJsonAsync<QuotationSettingsOut>())!;

        Assert.Equal("Custom terms line one.\nCustom terms line two.", updated.TermsText);
        Assert.Equal("Inline", updated.DefaultIrrigationSetType);
        Assert.Equal(6, updated.DefaultCgstPct);
        Assert.Equal(50000, updated.DefaultFileExpensePaise);

        var fetched = await _client.GetFromJsonAsync<QuotationSettingsOut>("/api/quotation-settings");
        Assert.Equal(50000, fetched!.DefaultFileExpensePaise);
    }
}
