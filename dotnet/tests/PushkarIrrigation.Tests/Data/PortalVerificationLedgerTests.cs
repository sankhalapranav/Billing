using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for PortalVerificationLedger against a real SQLite
/// file (same convention as PaymentLedgerTests/DeliveryChallanLedgerTests)
/// -- proves the field updates, the two status nudges
/// (PortalUpload/OfficerVerification), that a rejected verification never
/// advances the case, and the non-regression guards.
/// </summary>
public class PortalVerificationLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_portal_verification_test_{Guid.NewGuid():N}.db");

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

    private static async Task<int> SeedSchemeFileAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Portal Verification Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "TEST", NameEn = "Test Scheme", NameMr = "Test Scheme" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();
        return schemeFile.Id;
    }

    [Fact]
    public async Task RecordPortalUploadSetsFieldsAndTransitionsTheCase()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db);

        await PortalVerificationLedger.RecordPortalUpload(db, schemeFileId, "MHDBT-12345", "2026-09-21", "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal("MHDBT-12345", schemeFile!.PortalApplicationNumber);
        Assert.Equal("2026-09-21", schemeFile.PortalUploadDate);
        Assert.Equal(CaseStages.PortalUpload, schemeFile.Status);
    }

    [Fact]
    public async Task RecordOfficerVerificationWithVerifiedStatusTransitionsTheCase()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db);

        await PortalVerificationLedger.RecordOfficerVerification(db, schemeFileId, "K. Patil", "2026-09-22", "verified", "shop-owner", "All good");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal("K. Patil", schemeFile!.OfficerName);
        Assert.Equal("verified", schemeFile.VerificationStatus);
        Assert.Equal(CaseStages.OfficerVerification, schemeFile.Status);
    }

    [Fact]
    public async Task RecordOfficerVerificationWithRejectedStatusNeverAdvancesTheCase()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db);

        await PortalVerificationLedger.RecordOfficerVerification(db, schemeFileId, "K. Patil", "2026-09-22", "rejected", "shop-owner", "Missing bank passbook");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal("rejected", schemeFile!.VerificationStatus);
        Assert.Equal("Missing bank passbook", schemeFile.VerificationRemarks);
        Assert.Equal(CaseStages.QuotationPrepared, schemeFile.Status);
    }

    [Fact]
    public async Task RecordOfficerVerificationWithAnUnknownStatusThrows()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db);

        await Assert.ThrowsAsync<PortalVerificationLedger.PortalVerificationValidationError>(
            () => PortalVerificationLedger.RecordOfficerVerification(db, schemeFileId, "K. Patil", "2026-09-22", "maybe", "shop-owner"));
    }

    [Fact]
    public async Task NeitherRecordingMovesACaseBackwardIfItHasAlreadyProgressedFurther()
    {
        using var db = OpenContext();
        var schemeFileId = await SeedSchemeFileAsync(db);
        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.CaseClosed, "shop-owner");

        await PortalVerificationLedger.RecordPortalUpload(db, schemeFileId, "MHDBT-12345", "2026-09-21", "shop-owner");
        await PortalVerificationLedger.RecordOfficerVerification(db, schemeFileId, "K. Patil", "2026-09-22", "verified", "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.CaseClosed, schemeFile!.Status);
    }

    [Fact]
    public async Task RecordPortalUploadOnAnUnknownSchemeFileThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<PortalVerificationLedger.PortalVerificationValidationError>(
            () => PortalVerificationLedger.RecordPortalUpload(db, 999999, "MHDBT-1", "2026-09-21", "shop-owner"));
    }
}
