using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for CaseStatusLedger against a real SQLite file
/// (same convention as SeedDataLocationsTests) -- proves TransitionTo
/// both sets SchemeFile.Status and records a CaseStatusHistory row in
/// one call, never one without the other.
/// </summary>
public class CaseStatusLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_case_status_test_{Guid.NewGuid():N}.db");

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

    private async Task<int> CreateSchemeFileAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Timeline Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "TEST", NameEn = "Test Scheme", NameMr = "Test Scheme" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var file = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(file);
        await db.SaveChangesAsync();
        return file.Id;
    }

    [Fact]
    public async Task NewSchemeFileStartsAtQuotationPrepared()
    {
        using var db = OpenContext();
        var id = await CreateSchemeFileAsync(db);
        var file = await db.SchemeFiles.FindAsync(id);
        Assert.Equal(CaseStages.QuotationPrepared, file!.Status);
    }

    [Fact]
    public async Task TransitionToSetsStatusAndRecordsAHistoryRow()
    {
        using var db = OpenContext();
        var id = await CreateSchemeFileAsync(db);

        var history = await CaseStatusLedger.TransitionTo(db, id, CaseStages.CustomerFixed, "shop-owner", "Farmer confirmed purchase");

        var file = await db.SchemeFiles.FindAsync(id);
        Assert.Equal(CaseStages.CustomerFixed, file!.Status);
        Assert.Equal(CaseStages.CustomerFixed, history.Status);
        Assert.Equal("shop-owner", history.UserName);
        Assert.Equal("Farmer confirmed purchase", history.Note);
    }

    [Fact]
    public async Task TimelineAccumulatesEveryTransitionInOrder()
    {
        using var db = OpenContext();
        var id = await CreateSchemeFileAsync(db);

        await CaseStatusLedger.TransitionTo(db, id, CaseStages.CustomerFixed, "a");
        await CaseStatusLedger.TransitionTo(db, id, CaseStages.Documents, "b");
        await CaseStatusLedger.TransitionTo(db, id, CaseStages.Payment, "c");

        var timeline = await CaseStatusLedger.GetTimeline(db, id);
        Assert.Equal(3, timeline.Count);
        Assert.Equal([CaseStages.CustomerFixed, CaseStages.Documents, CaseStages.Payment], timeline.Select(h => h.Status));
    }

    [Fact]
    public async Task TransitioningToAnUnknownStageThrows()
    {
        using var db = OpenContext();
        var id = await CreateSchemeFileAsync(db);

        await Assert.ThrowsAsync<CaseStatusLedger.CaseStatusValidationError>(
            () => CaseStatusLedger.TransitionTo(db, id, "not_a_real_stage", "a"));
    }

    [Fact]
    public async Task TransitioningAnUnknownSchemeFileThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<CaseStatusLedger.CaseStatusValidationError>(
            () => CaseStatusLedger.TransitionTo(db, 999999, CaseStages.CustomerFixed, "a"));
    }
}
