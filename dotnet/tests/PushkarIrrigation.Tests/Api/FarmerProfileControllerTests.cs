using System.Net;
using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Wave O -- the customer's own full-architecture spec's "Farmer 360
/// profile": one aggregated read of everything a farmer has (lands,
/// projects, applications, quotations, orders, deliveries, documents,
/// invoices, payments, subsidy, a merged case-status timeline) via
/// FarmerProfileLedger (PushkarIrrigation.Data), exposed as GET
/// /api/farmers/{id}/profile. Purely read-side -- these tests build up
/// one real farmer's data through every one of the underlying real
/// endpoints, then prove the aggregation actually reflects it.
/// </summary>
public class FarmerProfileControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public FarmerProfileControllerTests() => _client = _factory.CreateClient();
    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task ProfileForAnUnknownFarmerReturns404()
    {
        var response = await _client.GetAsync("/api/farmers/999999/profile");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task ProfileForABrandNewFarmerHasEveryListEmpty()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Empty Profile Farmer", null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;

        var profile = await _client.GetFromJsonAsync<FarmerProfileOut>($"/api/farmers/{farmer.Id}/profile");

        Assert.Equal(farmer.Id, profile!.Farmer.Id);
        Assert.Empty(profile.Lands);
        Assert.Empty(profile.Projects);
        Assert.Empty(profile.SchemeFiles);
        Assert.Empty(profile.Quotations);
        Assert.Empty(profile.Orders);
        Assert.Empty(profile.Deliveries);
        Assert.Empty(profile.Documents);
        Assert.Empty(profile.Invoices);
        Assert.Empty(profile.Payments);
        Assert.Empty(profile.SubsidyInstallments);
        Assert.Empty(profile.Timeline);
    }

    [Fact]
    public async Task ProfileAggregatesEverythingAcrossTheWholeApp()
    {
        var farmer = (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn("Full Profile Farmer", "9000000199", null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!;

        // Land + Project.
        var land = (await (await _client.PostAsJsonAsync("/api/land-parcels", new LandParcelIn(farmer.Id, Shivar: "Wadgaon", SurveyGatNo: "77/2")))
            .Content.ReadFromJsonAsync<LandParcelOut>())!;
        var project = (await (await _client.PostAsJsonAsync("/api/projects", new ProjectIn(farmer.Id, land.Id, "Full Profile Project")))
            .Content.ReadFromJsonAsync<ProjectOut>())!;

        // SchemeFile (application) + subsidy installments.
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeId = schemes.Single(s => s.Code == "POCRA").Id;
        var schemeFile = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmer.Id, schemeId, ProjectId: project.Id)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        var schedule = (await (await _client.PostAsync($"/api/scheme-files/{schemeFile.Id}/subsidy-installments/generate", null))
            .Content.ReadFromJsonAsync<List<SubsidyInstallmentOut>>())!;

        // Quotation -> Invoice -> Payment.
        var quotationPayload = new QuotationIn(
            SchemeFileId: schemeFile.Id, SchemeId: schemeId, FarmerId: farmer.Id, Date: "2026-09-21",
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(null, "Drip line", 100, "m", 500)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload)).Content.ReadFromJsonAsync<QuotationOut>())!;

        using var presanctionContent = new MultipartFormDataContent
        {
            { new StringContent("PS-PROFILE-1"), "presanctionNumber" },
            { new StringContent("2026-09-20"), "presanctionDate" },
        };
        await _client.PostAsync($"/api/scheme-files/{schemeFile.Id}/presanction", presanctionContent);

        var invoice = (await (await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null))
            .Content.ReadFromJsonAsync<InvoiceOut>())!;
        await _client.PostAsJsonAsync($"/api/invoices/{invoice.Id}/payments?userName=shop-owner", new PaymentIn(20000, "Cash", null, "Part payment"));

        // A separate Order-driven quotation (so Orders/Deliveries show up too).
        var orderQuotation = (await (await _client.PostAsJsonAsync("/api/quotations",
            quotationPayload with { SchemeFileId = null, SchemeId = null, Items = [new QuotationItemIn(null, "Order line", 5, "No.", 1000)] }))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        var order = (await (await _client.PostAsync($"/api/quotations/{orderQuotation.Id}/convert-to-order", null))
            .Content.ReadFromJsonAsync<OrderOut>())!;

        // A document.
        using var docContent = new MultipartFormDataContent
        {
            { new ByteArrayContent("%PDF-1.4 fake"u8.ToArray()), "file", "aadhaar.pdf" },
        };
        await _client.PostAsync($"/api/farmers/{farmer.Id}/documents?docType=aadhaar&schemeFileId={schemeFile.Id}", docContent);

        var profile = await _client.GetFromJsonAsync<FarmerProfileOut>($"/api/farmers/{farmer.Id}/profile");

        Assert.Single(profile!.Lands);
        Assert.Equal("Wadgaon", profile.Lands[0].Shivar);

        Assert.Single(profile.Projects);
        Assert.Equal("Full Profile Project", profile.Projects[0].Name);

        Assert.Single(profile.SchemeFiles);
        Assert.Equal(schemeFile.FileNumber, profile.SchemeFiles[0].FileNumber);

        Assert.Equal(2, profile.Quotations.Count);
        Assert.Contains(profile.Quotations, q => q.Id == quotation.Id && q.Status == "billed");
        Assert.Contains(profile.Quotations, q => q.Id == orderQuotation.Id && q.Status == "ordered");

        Assert.Single(profile.Orders);
        Assert.Equal(order.Id, profile.Orders[0].Id);

        Assert.Single(profile.Invoices);
        Assert.Equal(20000, profile.Invoices[0].PaidPaise);

        Assert.Single(profile.Payments);
        Assert.Equal(invoice.Id, profile.Payments[0].InvoiceId);
        Assert.Equal(20000, profile.Payments[0].AmountPaise);

        Assert.Equal(schedule.Count, profile.SubsidyInstallments.Count);
        Assert.All(profile.SubsidyInstallments, s => Assert.Equal(schemeFile.Id, s.SchemeFileId));

        // The presanctioned Convert-to-Invoice above also auto-generates
        // Annexure 5/6/7 as FarmerDocument rows (Wave H) -- so this is
        // the uploaded aadhaar doc plus those three.
        Assert.Equal(4, profile.Documents.Count);
        Assert.Contains(profile.Documents, d => d.DocType == "aadhaar" && d.SchemeFileId == schemeFile.Id);
        Assert.Contains(profile.Documents, d => d.DocType == "annexure_5");

        // Timeline should have at least the presanction + tax-invoice
        // transitions recorded against this one scheme file.
        Assert.NotEmpty(profile.Timeline);
        Assert.All(profile.Timeline, t => Assert.Equal(schemeFile.Id, t.SchemeFileId));
        Assert.Contains(profile.Timeline, t => t.Status == "tax_invoice");
    }
}
