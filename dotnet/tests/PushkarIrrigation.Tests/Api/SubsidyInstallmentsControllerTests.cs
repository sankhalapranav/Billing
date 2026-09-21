using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// API-level tests for the Subsidy instalment-tracking step of the
/// 15-stage farmer-case workflow (see PORT_STATUS.md's Wave 89 section)
/// -- the actual schedule/receipt logic is unit-tested directly against
/// SubsidyInstallmentLedger in SubsidyInstallmentLedgerTests; this file
/// proves the HTTP surface on top of it, including that POCRA and
/// PMKSY (this port's own seeded, MahaDBT-portal scheme) really do get
/// different schedules end to end.
/// </summary>
public class SubsidyInstallmentsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SubsidyInstallmentsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateSchemeFileAsync(string schemeCode)
    {
        var farmerResponse = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn($"Subsidy Test Farmer {schemeCode}", "9000000098", null, null, null));
        var farmer = (await farmerResponse.Content.ReadFromJsonAsync<FarmerOut>())!;

        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeId = schemes.Single(s => s.Code == schemeCode).Id;

        var fileResponse = await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmer.Id, schemeId));
        var file = (await fileResponse.Content.ReadFromJsonAsync<SchemeFileOut>())!;
        return file.Id;
    }

    [Fact]
    public async Task GenerateForPocraCreatesOneSinglePaymentInstallment()
    {
        var schemeFileId = await CreateSchemeFileAsync("POCRA");

        var response = await _client.PostAsync($"/api/scheme-files/{schemeFileId}/subsidy-installments/generate", null);
        response.EnsureSuccessStatusCode();
        var schedule = (await response.Content.ReadFromJsonAsync<List<SubsidyInstallmentOut>>())!;

        Assert.Single(schedule);
        Assert.Equal(100, schedule[0].Percentage);
    }

    [Fact]
    public async Task GenerateForPmksyCreatesTheMahaDbtTwoInstallmentSplit()
    {
        var schemeFileId = await CreateSchemeFileAsync("PMKSY");

        var response = await _client.PostAsync($"/api/scheme-files/{schemeFileId}/subsidy-installments/generate", null);
        response.EnsureSuccessStatusCode();
        var schedule = (await response.Content.ReadFromJsonAsync<List<SubsidyInstallmentOut>>())!;

        Assert.Equal(2, schedule.Count);
        Assert.Equal(25, schedule[0].Percentage);
        Assert.Equal(55, schedule[1].Percentage);
    }

    [Fact]
    public async Task RecordReceiptForEveryInstallmentMarksTheCaseSubsidyReceived()
    {
        var schemeFileId = await CreateSchemeFileAsync("POCRA");
        var generateResponse = await _client.PostAsync($"/api/scheme-files/{schemeFileId}/subsidy-installments/generate", null);
        var schedule = (await generateResponse.Content.ReadFromJsonAsync<List<SubsidyInstallmentOut>>())!;

        var receiptResponse = await _client.PostAsJsonAsync($"/api/subsidy-installments/{schedule[0].Id}/receipt?userName=shop-owner",
            new SubsidyReceiptIn(50000, "2026-09-21", "Received via bank"));
        receiptResponse.EnsureSuccessStatusCode();
        var updated = (await receiptResponse.Content.ReadFromJsonAsync<SubsidyInstallmentOut>())!;
        Assert.Equal("received", updated.Status);
        Assert.Equal(50000, updated.AmountPaise);

        var schemeFile = await _client.GetFromJsonAsync<SchemeFileOut>($"/api/scheme-files/{schemeFileId}");
        Assert.Equal("subsidy_received", schemeFile!.Status);
    }

    [Fact]
    public async Task RecordReceiptOfZeroReturnsBadRequest()
    {
        var schemeFileId = await CreateSchemeFileAsync("POCRA");
        var generateResponse = await _client.PostAsync($"/api/scheme-files/{schemeFileId}/subsidy-installments/generate", null);
        var schedule = (await generateResponse.Content.ReadFromJsonAsync<List<SubsidyInstallmentOut>>())!;

        var response = await _client.PostAsJsonAsync($"/api/subsidy-installments/{schedule[0].Id}/receipt", new SubsidyReceiptIn(0, "2026-09-21", null));
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task GenerateForAnUnknownSchemeFileReturns404()
    {
        var response = await _client.PostAsync("/api/scheme-files/999999/subsidy-installments/generate", null);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task RecordReceiptForAnUnknownInstallmentReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/subsidy-installments/999999/receipt", new SubsidyReceiptIn(100, "2026-09-21", null));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
