using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// The "Tax Invoice: Generate tax invoice after PR/Sanction; auto-
/// generate Annexure 5/6/7" step of the 15-stage farmer-case workflow
/// (see PORT_STATUS.md's Wave 89 section) -- proves QuotationsController.
/// ConvertToInvoice refuses a scheme-linked quotation before PR/Sanction
/// is recorded, allows it once recorded and auto-generates all three
/// Annexures as FarmerDocument rows plus advances the case status, and
/// that a plain cash quotation (no SchemeFileId) is never gated at all.
/// </summary>
public class TaxInvoiceGateTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public TaxInvoiceGateTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name)
    {
        var response = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, "9000000097", null, null, null));
        var farmer = (await response.Content.ReadFromJsonAsync<FarmerOut>())!;
        return farmer.Id;
    }

    private async Task<int> GetPocraSchemeIdAsync()
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        return schemes.Single(s => s.Code == "POCRA").Id;
    }

    private async Task<int> CreateQuotationAsync(int farmerId, int? schemeFileId, int? schemeId)
    {
        var payload = new QuotationIn(
            SchemeFileId: schemeFileId, SchemeId: schemeId, FarmerId: farmerId, Date: "2026-09-21",
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(null, "Drip line", 10, "m", 5000)]
        );
        var response = await _client.PostAsJsonAsync("/api/quotations", payload);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<QuotationOut>())!.Id;
    }

    [Fact]
    public async Task ConvertToInvoiceOnASchemeLinkedQuotationWithoutPresanctionReturnsBadRequest()
    {
        var farmerId = await CreateFarmerAsync("Gate Test Farmer 1");
        var schemeId = await GetPocraSchemeIdAsync();
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        var quotationId = await CreateQuotationAsync(farmerId, schemeFile.Id, schemeId);

        var response = await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-invoice", null);
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task ConvertToInvoiceOnAPlainCashQuotationIsNeverGated()
    {
        var farmerId = await CreateFarmerAsync("Gate Test Farmer 2");

        var quotationId = await CreateQuotationAsync(farmerId, null, null);

        var response = await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-invoice", null);
        response.EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task ConvertToInvoiceAfterPresanctionAutoGeneratesAllThreeAnnexuresAndAdvancesTheCase()
    {
        var farmerId = await CreateFarmerAsync("Gate Test Farmer 3");
        var schemeId = await GetPocraSchemeIdAsync();
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        using var presanctionContent = new MultipartFormDataContent
        {
            { new StringContent("PS-GATE-1"), "presanctionNumber" },
            { new StringContent("2026-09-20"), "presanctionDate" },
        };
        var presanctionResponse = await _client.PostAsync($"/api/scheme-files/{schemeFile.Id}/presanction", presanctionContent);
        presanctionResponse.EnsureSuccessStatusCode();

        var quotationId = await CreateQuotationAsync(farmerId, schemeFile.Id, schemeId);

        var response = await _client.PostAsync($"/api/quotations/{quotationId}/convert-to-invoice", null);
        response.EnsureSuccessStatusCode();

        var updatedFile = await _client.GetFromJsonAsync<SchemeFileOut>($"/api/scheme-files/{schemeFile.Id}");
        Assert.Equal("annexures", updatedFile!.Status);

        var docs = await _client.GetFromJsonAsync<List<FarmerDocumentOut>>($"/api/farmers/{farmerId}/documents?schemeFileId={schemeFile.Id}");
        Assert.Contains(docs!, d => d.DocType == "annexure_5");
        Assert.Contains(docs!, d => d.DocType == "annexure_6");
        Assert.Contains(docs!, d => d.DocType == "annexure_7");

        var timeline = await _client.GetFromJsonAsync<List<CaseStatusHistoryOut>>($"/api/scheme-files/{schemeFile.Id}/timeline");
        Assert.Contains(timeline!, h => h.Status == "tax_invoice");
        Assert.Contains(timeline!, h => h.Status == "annexures");
    }
}
