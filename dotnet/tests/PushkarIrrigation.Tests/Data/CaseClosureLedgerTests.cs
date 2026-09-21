using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for CaseClosureLedger against a real SQLite file
/// (same convention as every other Ledger*Tests in this Wave 89 series)
/// -- proves each individual blocker (missing documents, subsidy not
/// fully received, no/unpaid invoice), that Close only succeeds once
/// every blocker clears, that it's idempotent once already closed, and
/// that it transitions through FinalSettlement on the way to CaseClosed.
/// </summary>
public class CaseClosureLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_case_closure_test_{Guid.NewGuid():N}.db");

    public void Dispose()
    {
        SqliteConnection.ClearAllPools();
        if (File.Exists(_dbPath)) File.Delete(_dbPath);
    }

    private AppDbContext OpenContext()
    {
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={_dbPath}").Options;
        var db = new AppDbContext(options);
        db.Database.EnsureCreated();
        return db;
    }

    private static async Task<(int farmerId, int schemeFileId)> SeedSchemeFileAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Case Closure Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "POCRA", NameEn = "POCRA", NameMr = "POCRA" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();
        return (farmer.Id, schemeFile.Id);
    }

    /// <summary>Fully satisfies every blocker: all 6 required documents,
    /// a fully-received POCRA subsidy schedule, and one fully-paid
    /// invoice.</summary>
    private static async Task SatisfyEveryClosureConditionAsync(AppDbContext db, int farmerId, int schemeFileId)
    {
        foreach (var docType in DocumentChecklistLedger.RequiredDocTypeLabels.Keys)
            db.FarmerDocuments.Add(new FarmerDocument { FarmerId = farmerId, SchemeFileId = schemeFileId, DocType = docType, FilePath = "x" });
        await db.SaveChangesAsync();

        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);
        await SubsidyInstallmentLedger.RecordReceipt(db, schedule[0].Id, 50000, "2026-09-21", "shop-owner");

        var invoice = new Invoice
        {
            FarmerId = farmerId, SchemeFileId = schemeFileId, InvoiceNumber = "PSH/2026-27/0001", Date = "2026-09-21",
            TotalPaise = 50000, BalancePaise = 0, PaidPaise = 50000, Status = "paid",
        };
        db.Invoices.Add(invoice);
        await db.SaveChangesAsync();
    }

    [Fact]
    public async Task GetSummaryListsMissingDocumentsSubsidyAndInvoiceBlockersWhenNothingIsSatisfied()
    {
        using var db = OpenContext();
        var (_, schemeFileId) = await SeedSchemeFileAsync(db);

        var summary = await CaseClosureLedger.GetSummary(db, schemeFileId);

        Assert.False(summary.DocumentsComplete);
        Assert.False(summary.SubsidyFullyReceived);
        Assert.False(summary.AllInvoicesPaid);
        Assert.Contains(summary.Blockers, b => b.Contains("document"));
        Assert.Contains(summary.Blockers, b => b.Contains("Subsidy schedule"));
        Assert.Contains(summary.Blockers, b => b.Contains("Tax Invoice"));
    }

    [Fact]
    public async Task CloseThrowsWhileAnyBlockerRemains()
    {
        using var db = OpenContext();
        var (_, schemeFileId) = await SeedSchemeFileAsync(db);

        await Assert.ThrowsAsync<CaseClosureLedger.CaseClosureValidationError>(
            () => CaseClosureLedger.Close(db, schemeFileId, "shop-owner"));
    }

    [Fact]
    public async Task CloseSucceedsOnceEveryConditionIsSatisfiedAndTransitionsThroughFinalSettlement()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);
        await SatisfyEveryClosureConditionAsync(db, farmerId, schemeFileId);

        await CaseClosureLedger.Close(db, schemeFileId, "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.CaseClosed, schemeFile!.Status);

        var timeline = await CaseStatusLedger.GetTimeline(db, schemeFileId);
        Assert.Contains(timeline, h => h.Status == CaseStages.FinalSettlement);
        Assert.Contains(timeline, h => h.Status == CaseStages.CaseClosed);
    }

    [Fact]
    public async Task CloseIsIdempotentOnceAlreadyClosed()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);
        await SatisfyEveryClosureConditionAsync(db, farmerId, schemeFileId);
        await CaseClosureLedger.Close(db, schemeFileId, "shop-owner");
        var timelineBefore = await CaseStatusLedger.GetTimeline(db, schemeFileId);

        await CaseClosureLedger.Close(db, schemeFileId, "shop-owner");

        var timelineAfter = await CaseStatusLedger.GetTimeline(db, schemeFileId);
        Assert.Equal(timelineBefore.Count, timelineAfter.Count);
    }

    [Fact]
    public async Task GetSummaryOnAnUnknownSchemeFileThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<CaseClosureLedger.CaseClosureValidationError>(
            () => CaseClosureLedger.GetSummary(db, 999999));
    }
}
