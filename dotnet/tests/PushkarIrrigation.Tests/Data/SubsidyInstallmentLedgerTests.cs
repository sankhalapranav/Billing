using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for SubsidyInstallmentLedger against a real SQLite
/// file (same convention as PaymentLedgerTests/DeliveryChallanLedgerTests)
/// -- proves the POCRA-vs-everything-else schedule split, idempotency of
/// GenerateSchedule, and the non-regressing status nudge into
/// CaseStages.SubsidyReceived once every instalment is received.
/// </summary>
public class SubsidyInstallmentLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_subsidy_installment_test_{Guid.NewGuid():N}.db");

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

    private static async Task<int> SeedSchemeFileAsync(AppDbContext db, string schemeCode)
    {
        db.Farmers.Add(new Farmer { Name = "Subsidy Test Farmer" });
        db.Schemes.Add(new Scheme { Code = schemeCode, NameEn = schemeCode, NameMr = schemeCode });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = $"{schemeCode}/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();
        return schemeFile.Id;
    }

    [Fact]
    public async Task GenerateScheduleForPocraCreatesOneSinglePaymentInstallment()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "POCRA");

        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);

        Assert.Single(schedule);
        Assert.Equal(100, schedule[0].Percentage);
    }

    [Fact]
    public async Task GenerateScheduleForAnyOtherSchemeCreatesTheMahaDbtTwoInstallmentSplit()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "PMKSY");

        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);

        Assert.Equal(2, schedule.Count);
        Assert.Equal(25, schedule[0].Percentage);
        Assert.Equal(55, schedule[1].Percentage);
    }

    [Fact]
    public async Task GenerateScheduleIsIdempotent()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "PMKSY");

        var first = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);
        var second = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);

        Assert.Equal(first.Select(i => i.Id), second.Select(i => i.Id));
        Assert.Equal(2, await db.SubsidyInstallments.CountAsync());
    }

    [Fact]
    public async Task RecordReceiptSetsAmountDateAndStatus()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "POCRA");
        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);

        var updated = await SubsidyInstallmentLedger.RecordReceipt(db, schedule[0].Id, 50000, "2026-09-21", "shop-owner", "Received via bank");

        Assert.Equal(50000, updated.AmountPaise);
        Assert.Equal("2026-09-21", updated.ReceivedDate);
        Assert.Equal("received", updated.Status);
    }

    [Fact]
    public async Task RecordReceiptTransitionsTheCaseOnceEveryInstallmentIsReceived()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "PMKSY");
        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);

        await SubsidyInstallmentLedger.RecordReceipt(db, schedule[0].Id, 25000, "2026-09-21", "shop-owner");
        var schemeFileMidway = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.NotEqual(CaseStages.SubsidyReceived, schemeFileMidway!.Status);

        await SubsidyInstallmentLedger.RecordReceipt(db, schedule[1].Id, 55000, "2026-09-22", "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.SubsidyReceived, schemeFile!.Status);
    }

    [Fact]
    public async Task RecordReceiptNeverMovesACaseBackwardIfItHasAlreadyProgressedPastSubsidyReceived()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "POCRA");
        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);
        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.CaseClosed, "shop-owner");

        await SubsidyInstallmentLedger.RecordReceipt(db, schedule[0].Id, 50000, "2026-09-21", "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.CaseClosed, schemeFile!.Status);
    }

    [Fact]
    public async Task RecordReceiptOfZeroOrNegativeAmountThrows()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db, "POCRA");
        var schedule = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);

        await Assert.ThrowsAsync<SubsidyInstallmentLedger.SubsidyInstallmentValidationError>(
            () => SubsidyInstallmentLedger.RecordReceipt(db, schedule[0].Id, 0, "2026-09-21", "shop-owner"));
    }

    [Fact]
    public async Task GenerateScheduleOnAnUnknownSchemeFileThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<SubsidyInstallmentLedger.SubsidyInstallmentValidationError>(
            () => SubsidyInstallmentLedger.GenerateSchedule(db, 999999));
    }

    [Fact]
    public async Task RecordReceiptOnAnUnknownInstallmentThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<SubsidyInstallmentLedger.SubsidyInstallmentValidationError>(
            () => SubsidyInstallmentLedger.RecordReceipt(db, 999999, 100, "2026-09-21", "shop-owner"));
    }
}
