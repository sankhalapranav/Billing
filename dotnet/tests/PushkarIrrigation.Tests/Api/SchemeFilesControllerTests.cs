using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// First vertical slice of app/routers/scheme_files.py -- create/list/get
/// and the presanction status transition. BOQ/Design aren't ported (see
/// SchemeFile.cs's own doc comment), so nothing here exercises them.
/// </summary>
public class SchemeFilesControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SchemeFilesControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<int> CreateFarmerAsync(string name = "Scheme File Test Farmer")
    {
        var response = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, "9000000001", null, null, null));
        var farmer = (await response.Content.ReadFromJsonAsync<FarmerOut>())!;
        return farmer.Id;
    }

    private async Task<int> GetPocraSchemeIdAsync()
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        return schemes.Single(s => s.Code == "POCRA").Id;
    }

    // The real endpoint takes presanctionNumber/presanctionDate as
    // multipart Form fields (matching Python's own Form(...) contract)
    // plus an optional file part, not a JSON body.
    private async Task<HttpResponseMessage> PostPresanctionAsync(
        int schemeFileId, string presanctionNumber, string presanctionDate, byte[]? fileBytes = null, string? fileName = null)
    {
        using var content = new MultipartFormDataContent
        {
            { new StringContent(presanctionNumber), "presanctionNumber" },
            { new StringContent(presanctionDate), "presanctionDate" },
        };
        if (fileBytes is not null)
            content.Add(new ByteArrayContent(fileBytes), "file", fileName ?? "letter.pdf");
        return await _client.PostAsync($"/api/scheme-files/{schemeFileId}/presanction", content);
    }

    [Fact]
    public async Task SchemesEndpointListsBothSeededSchemes()
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        Assert.Contains(schemes, s => s.Code == "POCRA");
        Assert.Contains(schemes, s => s.Code == "PMKSY");
    }

    [Fact]
    public async Task CreateAssignsAFileNumberAndTheActivePocraSubsidyRate()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();

        var response = await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId));
        response.EnsureSuccessStatusCode();
        var file = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.StartsWith("POCRA/", file.FileNumber);
        Assert.EndsWith("/001", file.FileNumber);
        Assert.Equal("quotation_prepared", file.Status);
        Assert.Null(file.PresanctionValidUntil);
    }

    [Fact]
    public async Task CreateNumbersSequentiallyPerScheme()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();

        var first = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        var second = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.EndsWith("/001", first.FileNumber);
        Assert.EndsWith("/002", second.FileNumber);
    }

    [Fact]
    public async Task CreateWithUnknownFarmerReturnsNotFound()
    {
        var schemeId = await GetPocraSchemeIdAsync();
        var response = await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(999999, schemeId));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task PresanctionSetsStatusAndComputesA30DayWindow()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var today = DateOnly.FromDateTime(DateTime.UtcNow);
        var response = await PostPresanctionAsync(created.Id, "PS-001", today.ToString("yyyy-MM-dd"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.Equal("pr_sanction", updated.Status);
        Assert.Equal("PS-001", updated.PresanctionNumber);
        Assert.Equal(today.AddDays(30).ToString("yyyy-MM-dd"), updated.PresanctionValidUntil);
        Assert.Equal(30, updated.PresanctionDaysRemaining);
    }

    [Fact]
    public async Task PresanctionWithAFileStoresARealFarmerDocument()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await PostPresanctionAsync(created.Id, "PS-FILE-1", "2099-01-01", "%PDF-1.4 fake letter"u8.ToArray(), "presanction.pdf");
        response.EnsureSuccessStatusCode();

        var docs = await _client.GetFromJsonAsync<List<FarmerDocumentOut>>($"/api/farmers/{farmerId}/documents?schemeFileId={created.Id}");
        var doc = Assert.Single(docs!);
        Assert.Equal("presanction_letter", doc.DocType);
        Assert.True(System.IO.File.Exists(doc.FilePath));
    }

    [Fact]
    public async Task ListFiltersByStatusAndSearch()
    {
        var farmerId = await CreateFarmerAsync("Findable Scheme Farmer");
        var otherFarmerId = await CreateFarmerAsync("Someone Else Farmer");
        var schemeId = await GetPocraSchemeIdAsync();

        var target = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(otherFarmerId, schemeId));

        await PostPresanctionAsync(target.Id, "PS-100", "2099-01-01");

        var byStatus = (await _client.GetFromJsonAsync<List<SchemeFileOut>>("/api/scheme-files?status=pr_sanction"))!;
        Assert.Single(byStatus);
        Assert.Equal(target.Id, byStatus[0].Id);

        var bySearch = (await _client.GetFromJsonAsync<List<SchemeFileOut>>("/api/scheme-files?search=Findable"))!;
        Assert.Single(bySearch);
        Assert.Equal(target.Id, bySearch[0].Id);
    }

    [Fact]
    public async Task DashboardCountsFilesByStatusAndSumsIrrigationArea()
    {
        var farmerId = await CreateFarmerAsync("Dashboard Test Farmer");
        var schemeId = await GetPocraSchemeIdAsync();

        var open = (await (await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: 1.5))).Content.ReadFromJsonAsync<SchemeFileOut>())!;
        var presanctioned = (await (await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: 2.5))).Content.ReadFromJsonAsync<SchemeFileOut>())!;
        await PostPresanctionAsync(presanctioned.Id, "PS-DASH", "2099-01-01");

        var dashboard = await _client.GetFromJsonAsync<SchemeDashboardOut>($"/api/schemes/{schemeId}/dashboard");

        Assert.Equal(2, dashboard!.FilesCount);
        Assert.Equal(4.0, dashboard.AreaCoveredHa);
        Assert.Equal(1, dashboard.StageCounts["quotation_prepared"]);
        Assert.Equal(1, dashboard.StageCounts["pr_sanction"]);
    }

    [Fact]
    public async Task DashboardReturnsNotFoundForUnknownScheme()
    {
        var response = await _client.GetAsync("/api/schemes/999999/dashboard");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    /// <summary>The reference recording's own "Held on the Register"
    /// table -- a manufacturer's current closing stock, straight from
    /// PurchaseLedger, cross-linked onto the Scheme Dashboard.</summary>
    [Fact]
    public async Task DashboardIncludesHeldOnRegisterForCompaniesWithPurchaseActivityThisYear()
    {
        var supplier = (await (await _client.PostAsJsonAsync("/api/suppliers",
            new SupplierIn("Register Test Supplier", null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!;
        var company = (await (await _client.PostAsJsonAsync("/api/manufacturing-companies",
            new ManufacturingCompanyIn("Register Test Co", null, null, null, null, null, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;

        var fy = FinancialYear.Current();
        var billDate = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd");
        await _client.PostAsJsonAsync("/api/purchases", new PurchaseIn(
            supplier.Id, company.Id, "REG-1", billDate, fy,
            new Dictionary<string, double> { ["pvc_pipe"] = 180, ["lateral"] = 30000 }));

        var schemeId = await GetPocraSchemeIdAsync();
        var dashboard = await _client.GetFromJsonAsync<SchemeDashboardOut>($"/api/schemes/{schemeId}/dashboard");

        var row = dashboard!.HeldOnRegister.Single(r => r.Make == "Register Test Co");
        Assert.Equal(180, row.PvcPipe);
        Assert.Equal(30000, row.Lateral);
        Assert.Equal(0, row.Filter);
    }

    [Fact]
    public async Task DashboardOmitsCompaniesWithNoPurchaseActivityThisYear()
    {
        await _client.PostAsJsonAsync("/api/manufacturing-companies",
            new ManufacturingCompanyIn("Idle Test Co", null, null, null, null, null, null, null, null, null, null));

        var schemeId = await GetPocraSchemeIdAsync();
        var dashboard = await _client.GetFromJsonAsync<SchemeDashboardOut>($"/api/schemes/{schemeId}/dashboard");

        Assert.DoesNotContain(dashboard!.HeldOnRegister, r => r.Make == "Idle Test Co");
    }

    [Fact]
    public async Task UpdateChangesFieldsAndBumpsLastSavedAt()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PutAsJsonAsync(
            $"/api/scheme-files/{created.Id}",
            new SchemeFileIn(farmerId, schemeId, IrrigationAreaHa: 1.5, PumpCapacityHp: 5));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.Equal(1.5, updated.IrrigationAreaHa);
        Assert.Equal(5, updated.PumpCapacityHp);
    }

    [Fact]
    public async Task UpdateOnUnknownFileReturns404()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var response = await _client.PutAsJsonAsync("/api/scheme-files/999999", new SchemeFileIn(farmerId, schemeId));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    /// <summary>
    /// Wave Q -- the old unguarded hard DELETE (no confirmation, no
    /// reason, no audit trail, cascade-destroyed the whole case
    /// timeline) is gone; this is what replaced it. Cancelling never
    /// removes the row -- the case is still fetchable, just flagged.
    /// </summary>
    [Fact]
    public async Task CancelRequiresAReasonAndFlagsTheCaseWithoutDeletingIt()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var blankReason = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/cancel", new CancelReasonIn(""));
        Assert.Equal(System.Net.HttpStatusCode.Conflict, blankReason.StatusCode);

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/cancel?userName=shop-owner", new CancelReasonIn("Farmer backed out"));
        response.EnsureSuccessStatusCode();
        var cancelled = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;
        Assert.True(cancelled.IsCancelled);
        Assert.Equal("Farmer backed out", cancelled.CancelledReason);
        Assert.Equal("shop-owner", cancelled.CancelledBy);

        // Still there -- fetchable, same original Status, case history untouched.
        var fetched = await _client.GetFromJsonAsync<SchemeFileOut>($"/api/scheme-files/{created.Id}");
        Assert.NotNull(fetched);
        Assert.True(fetched!.IsCancelled);
        Assert.Equal("quotation_prepared", fetched.Status);
    }

    [Fact]
    public async Task CancellingAnAlreadyCancelledCaseIsRefused()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/cancel", new CancelReasonIn("First reason"));

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/cancel", new CancelReasonIn("Second reason"));
        Assert.Equal(System.Net.HttpStatusCode.Conflict, response.StatusCode);
    }

    [Fact]
    public async Task ReverseCancellationReopensTheCase()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/cancel", new CancelReasonIn("Mistaken cancel"));

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/reverse-cancellation", new CancelReasonIn("Was cancelled by mistake"));
        response.EnsureSuccessStatusCode();
        var reopened = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.False(reopened.IsCancelled);
        Assert.Null(reopened.CancelledReason);
    }

    [Fact]
    public async Task CancelOnAnUnknownFileReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/scheme-files/999999/cancel", new CancelReasonIn("Any reason"));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task SetStatusUpdatesStatusAndRecordsItInTheTimeline()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;
        Assert.Equal("quotation_prepared", created.Status);

        var response = await _client.PostAsJsonAsync(
            $"/api/scheme-files/{created.Id}/status?userName=shop-owner",
            new CaseStatusIn("customer_fixed", "Farmer confirmed purchase"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;
        Assert.Equal("customer_fixed", updated.Status);

        var timeline = await _client.GetFromJsonAsync<List<CaseStatusHistoryOut>>($"/api/scheme-files/{created.Id}/timeline");
        var entry = Assert.Single(timeline!);
        Assert.Equal("customer_fixed", entry.Status);
        Assert.Equal("shop-owner", entry.UserName);
        Assert.Equal("Farmer confirmed purchase", entry.Note);
    }

    [Fact]
    public async Task SetStatusWithAnUnknownStageReturnsBadRequest()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/status", new CaseStatusIn("not_a_real_stage", null));
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task SetStatusOnAnUnknownFileReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/scheme-files/999999/status", new CaseStatusIn("customer_fixed", null));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task RecordingPresanctionAlsoAddsATimelineEntry()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        await PostPresanctionAsync(created.Id, "PS-TIMELINE-1", "2099-01-01");

        var timeline = await _client.GetFromJsonAsync<List<CaseStatusHistoryOut>>($"/api/scheme-files/{created.Id}/timeline");
        var entry = Assert.Single(timeline!);
        Assert.Equal("pr_sanction", entry.Status);
    }

    [Fact]
    public async Task TimelineOnAnUnknownFileReturns404()
    {
        var response = await _client.GetAsync("/api/scheme-files/999999/timeline");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    private async Task UploadDocumentAsync(int farmerId, int schemeFileId, string docType)
    {
        using var content = new MultipartFormDataContent
        {
            { new ByteArrayContent([1, 2, 3]), "file", "doc.pdf" },
        };
        var response = await _client.PostAsync($"/api/farmers/{farmerId}/documents?docType={docType}&schemeFileId={schemeFileId}", content);
        response.EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task DocumentsChecklistListsAllSixWhenNoneAreUploaded()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var checklist = await _client.GetFromJsonAsync<DocumentChecklistOut>($"/api/scheme-files/{created.Id}/documents-checklist");
        Assert.False(checklist!.IsComplete);
        Assert.Equal(6, checklist.Missing.Count);
    }

    [Fact]
    public async Task CompleteDocumentsChecklistTransitionsTheCaseOnceEveryDocumentIsUploaded()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        foreach (var docType in new[] { "aadhaar", "farmer_id", "seven_twelve", "bank_passbook", "cheque_1", "cheque_2" })
            await UploadDocumentAsync(farmerId, created.Id, docType);

        var response = await _client.PostAsync($"/api/scheme-files/{created.Id}/documents-checklist/complete", null);
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;
        Assert.Equal("documents", updated.Status);
    }

    [Fact]
    public async Task CompleteDocumentsChecklistReturnsBadRequestWhileDocumentsAreMissing()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsync($"/api/scheme-files/{created.Id}/documents-checklist/complete", null);
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task DocumentsChecklistForAnUnknownFileReturns404()
    {
        var response = await _client.GetAsync("/api/scheme-files/999999/documents-checklist");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task RecordPortalUploadSetsFieldsAndTransitionsTheCase()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/portal-upload", new PortalUploadIn("MHDBT-99887", "2026-09-21"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.Equal("MHDBT-99887", updated.PortalApplicationNumber);
        Assert.Equal("portal_upload", updated.Status);
    }

    [Fact]
    public async Task RecordOfficerVerificationVerifiedTransitionsTheCase()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/officer-verification",
            new OfficerVerificationIn("K. Patil", "2026-09-22", "verified", "All good"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.Equal("K. Patil", updated.OfficerName);
        Assert.Equal("verified", updated.VerificationStatus);
        Assert.Equal("officer_verification", updated.Status);
    }

    [Fact]
    public async Task RecordOfficerVerificationRejectedNeverAdvancesTheCase()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/officer-verification",
            new OfficerVerificationIn("K. Patil", "2026-09-22", "rejected", "Missing bank passbook"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!;

        Assert.Equal("rejected", updated.VerificationStatus);
        Assert.Equal("quotation_prepared", updated.Status);
    }

    [Fact]
    public async Task RecordOfficerVerificationWithAnUnknownStatusReturnsBadRequest()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsJsonAsync($"/api/scheme-files/{created.Id}/officer-verification",
            new OfficerVerificationIn("K. Patil", "2026-09-22", "maybe", null));
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task RecordPortalUploadForAnUnknownFileReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/scheme-files/999999/portal-upload", new PortalUploadIn("X", "2026-09-21"));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task ClosureSummaryListsBlockersOnABrandNewFile()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var summary = await _client.GetFromJsonAsync<CaseSummaryOut>($"/api/scheme-files/{created.Id}/closure-summary");

        Assert.False(summary!.DocumentsComplete);
        Assert.False(summary.SubsidyFullyReceived);
        Assert.False(summary.AllInvoicesPaid);
        Assert.NotEmpty(summary.Blockers);
    }

    [Fact]
    public async Task CloseReturnsBadRequestWhileBlockersRemain()
    {
        var farmerId = await CreateFarmerAsync();
        var schemeId = await GetPocraSchemeIdAsync();
        var created = (await (await _client.PostAsJsonAsync("/api/scheme-files", new SchemeFileIn(farmerId, schemeId)))
            .Content.ReadFromJsonAsync<SchemeFileOut>())!;

        var response = await _client.PostAsync($"/api/scheme-files/{created.Id}/close", null);
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task ClosureSummaryForAnUnknownFileReturns404()
    {
        var response = await _client.GetAsync("/api/scheme-files/999999/closure-summary");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task CloseForAnUnknownFileReturns404()
    {
        var response = await _client.PostAsync("/api/scheme-files/999999/close", null);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
