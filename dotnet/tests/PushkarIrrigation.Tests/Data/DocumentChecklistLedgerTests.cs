using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for DocumentChecklistLedger against a real SQLite
/// file (same convention as PaymentLedgerTests/DeliveryChallanLedgerTests)
/// -- proves the required-document set, the farmer-level-vs-case-scoped
/// matching rule, and the non-regressing status nudge into
/// CaseStages.Documents.
/// </summary>
public class DocumentChecklistLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_doc_checklist_test_{Guid.NewGuid():N}.db");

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
        db.Farmers.Add(new Farmer { Name = "Document Checklist Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "TEST", NameEn = "Test Scheme", NameMr = "Test Scheme" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();

        return (farmer.Id, schemeFile.Id);
    }

    [Fact]
    public async Task MissingRequiredDocumentsListsAllSixWhenNoneAreUploaded()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);

        var missing = await DocumentChecklistLedger.MissingRequiredDocuments(db, farmerId, schemeFileId);
        Assert.Equal(6, missing.Count);
        Assert.Contains("Bank Passbook", missing);
        Assert.Contains("Cheque 1", missing);
        Assert.Contains("Cheque 2", missing);
    }

    [Fact]
    public async Task ACaseScopedDocumentOnlyCountsForItsOwnCase()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);
        db.SchemeFiles.Add(new SchemeFile { FarmerId = farmerId, SchemeId = db.Schemes.First().Id, FileNumber = "TEST/2026/002", FinancialYear = "2026-27" });
        await db.SaveChangesAsync();
        var otherSchemeFileId = db.SchemeFiles.First(f => f.Id != schemeFileId).Id;

        db.FarmerDocuments.Add(new FarmerDocument { FarmerId = farmerId, SchemeFileId = otherSchemeFileId, DocType = DocumentChecklistLedger.BankPassbook, FilePath = "x" });
        await db.SaveChangesAsync();

        var missing = await DocumentChecklistLedger.MissingRequiredDocuments(db, farmerId, schemeFileId);
        Assert.Contains("Bank Passbook", missing);
    }

    [Fact]
    public async Task AFarmerLevelDocumentWithNoSchemeFileCountsForEveryCase()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);

        db.FarmerDocuments.Add(new FarmerDocument { FarmerId = farmerId, SchemeFileId = null, DocType = DocumentChecklistLedger.Aadhaar, FilePath = "x" });
        await db.SaveChangesAsync();

        var missing = await DocumentChecklistLedger.MissingRequiredDocuments(db, farmerId, schemeFileId);
        Assert.DoesNotContain("Aadhaar Card", missing);
    }

    [Fact]
    public async Task MarkCompleteThrowsWhileDocumentsAreStillMissing()
    {
        using var db = OpenContext();
        var (_, schemeFileId) = await SeedSchemeFileAsync(db);

        await Assert.ThrowsAsync<DocumentChecklistLedger.DocumentChecklistValidationError>(
            () => DocumentChecklistLedger.MarkComplete(db, schemeFileId, "shop-owner"));
    }

    [Fact]
    public async Task MarkCompleteTransitionsTheCaseOnceEveryRequiredDocumentIsUploaded()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);
        foreach (var docType in DocumentChecklistLedger.RequiredDocTypeLabels.Keys)
            db.FarmerDocuments.Add(new FarmerDocument { FarmerId = farmerId, SchemeFileId = schemeFileId, DocType = docType, FilePath = "x" });
        await db.SaveChangesAsync();

        await DocumentChecklistLedger.MarkComplete(db, schemeFileId, "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.Documents, schemeFile!.Status);
    }

    [Fact]
    public async Task MarkCompleteNeverMovesACaseBackwardIfItHasAlreadyProgressedPastDocuments()
    {
        using var db = OpenContext();
        var (farmerId, schemeFileId) = await SeedSchemeFileAsync(db);
        foreach (var docType in DocumentChecklistLedger.RequiredDocTypeLabels.Keys)
            db.FarmerDocuments.Add(new FarmerDocument { FarmerId = farmerId, SchemeFileId = schemeFileId, DocType = docType, FilePath = "x" });
        await db.SaveChangesAsync();
        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.Payment, "shop-owner");

        await DocumentChecklistLedger.MarkComplete(db, schemeFileId, "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.Payment, schemeFile!.Status);
    }

    [Fact]
    public async Task MarkCompleteOnAnUnknownSchemeFileThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<DocumentChecklistLedger.DocumentChecklistValidationError>(
            () => DocumentChecklistLedger.MarkComplete(db, 999999, "shop-owner"));
    }
}
