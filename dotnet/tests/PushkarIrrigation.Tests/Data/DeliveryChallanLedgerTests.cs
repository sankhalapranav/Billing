using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for DeliveryChallanLedger against a real SQLite
/// file (same convention as PaymentLedgerTests/CustomerFixedLedgerTests)
/// -- proves Create snapshots the scheme file's current BoqItem rows
/// into the challan, a later BOQ edit doesn't retroactively change an
/// already-generated challan, and the case-status nudge into
/// CaseStages.DeliveryChallan never moves a case backward.
/// </summary>
public class DeliveryChallanLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_delivery_challan_test_{Guid.NewGuid():N}.db");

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

    private static async Task<int> SeedSchemeFileWithBoqItemsAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Delivery Challan Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "TEST", NameEn = "Test Scheme", NameMr = "Test Scheme" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();

        db.BoqItems.Add(new BoqItem { SchemeFileId = schemeFile.Id, Name = "16mm Lateral", BatchNo = "B-001", CmlNo = "CML-100", Quantity = 200, Unit = "m", SortOrder = 0 });
        db.BoqItems.Add(new BoqItem { SchemeFileId = schemeFile.Id, Name = "Control Valve", BatchNo = "B-002", CmlNo = "CML-200", Quantity = 4, Unit = "No.", SortOrder = 1 });
        await db.SaveChangesAsync();

        return schemeFile.Id;
    }

    [Fact]
    public async Task CreateSnapshotsTheSchemeFilesCurrentBoqItemsAndAssignsAChallanNumber()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileWithBoqItemsAsync(db);

        var challan = await DeliveryChallanLedger.Create(db, schemeFileId, "shop-owner", "MH-19-AB-1234");

        Assert.Matches(@"^DC/\d{4}-\d{2}/\d{4}$", challan.ChallanNumber);
        Assert.Equal("MH-19-AB-1234", challan.VehicleNo);
        Assert.Equal(2, challan.Items.Count);
        Assert.Contains(challan.Items, i => i.Name == "16mm Lateral" && i.BatchNo == "B-001" && i.CmlNo == "CML-100" && i.Quantity == 200);
        Assert.Contains(challan.Items, i => i.Name == "Control Valve" && i.Quantity == 4);
    }

    [Fact]
    public async Task CreateTransitionsTheCaseToDeliveryChallan()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileWithBoqItemsAsync(db);

        await DeliveryChallanLedger.Create(db, schemeFileId, "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.DeliveryChallan, schemeFile!.Status);

        var timeline = await CaseStatusLedger.GetTimeline(db, schemeFileId);
        Assert.Single(timeline);
        Assert.Equal(CaseStages.DeliveryChallan, timeline[0].Status);
    }

    [Fact]
    public async Task CreateNeverMovesACaseBackwardIfItHasAlreadyProgressedPastDeliveryChallan()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileWithBoqItemsAsync(db);
        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.Payment, "shop-owner");

        await DeliveryChallanLedger.Create(db, schemeFileId, "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.Payment, schemeFile!.Status);
    }

    [Fact]
    public async Task ALaterBoqEditDoesNotRetroactivelyChangeAnAlreadyGeneratedChallan()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileWithBoqItemsAsync(db);
        var challan = await DeliveryChallanLedger.Create(db, schemeFileId, "shop-owner");

        var boqItem = await db.BoqItems.FirstAsync(b => b.Name == "16mm Lateral");
        boqItem.Quantity = 999;
        await db.SaveChangesAsync();

        var reloaded = await DeliveryChallanLedger.Get(db, challan.Id);
        Assert.Equal(200, reloaded!.Items.First(i => i.Name == "16mm Lateral").Quantity);
    }

    [Fact]
    public async Task ListForSchemeFileReturnsMostRecentFirst()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileWithBoqItemsAsync(db);

        var first = await DeliveryChallanLedger.Create(db, schemeFileId, "a");
        var second = await DeliveryChallanLedger.Create(db, schemeFileId, "b");

        var list = await DeliveryChallanLedger.ListForSchemeFile(db, schemeFileId);
        Assert.Equal(2, list.Count);
        Assert.Equal(second.Id, list[0].Id);
        Assert.Equal(first.Id, list[1].Id);
    }

    [Fact]
    public async Task CreateOnAnUnknownSchemeFileThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<DeliveryChallanLedger.DeliveryChallanValidationError>(
            () => DeliveryChallanLedger.Create(db, 999999, "shop-owner"));
    }
}
