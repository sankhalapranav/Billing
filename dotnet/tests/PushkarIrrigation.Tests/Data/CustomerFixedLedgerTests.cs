using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for CustomerFixedLedger against a real SQLite file
/// (same convention as CaseStatusLedgerTests) -- proves a scheme-linked
/// quotation grows a real SchemeFile case on first "Customer Fixed", a
/// second call reuses the same case instead of creating another one, and
/// a plain cash quotation (no SchemeId) is correctly refused rather than
/// silently creating a case for it.
/// </summary>
public class CustomerFixedLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_customer_fixed_test_{Guid.NewGuid():N}.db");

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

    private static async Task<(int farmerId, int schemeId)> SeedFarmerAndSchemeAsync(AppDbContext db)
    {
        db.Farmers.Add(new Farmer { Name = "Quick Quotation Farmer" });
        db.Schemes.Add(new Scheme { Code = "TEST", NameEn = "Test Scheme", NameMr = "Test Scheme" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();
        return (farmer.Id, scheme.Id);
    }

    [Fact]
    public async Task MarkCustomerFixedOnASchemeLinkedQuotationCreatesASchemeFileAndTransitionsIt()
    {
        using var db = OpenContext();
        var (farmerId, schemeId) = await SeedFarmerAndSchemeAsync(db);
        db.Quotations.Add(new Quotation { FarmerId = farmerId, SchemeId = schemeId, QuotationNumber = "PSH/2026-27/0001", Date = "2026-09-21" });
        await db.SaveChangesAsync();
        var quotationId = db.Quotations.First().Id;

        var schemeFileId = await CustomerFixedLedger.MarkCustomerFixed(db, quotationId, "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.NotNull(schemeFile);
        Assert.Equal(farmerId, schemeFile!.FarmerId);
        Assert.Equal(schemeId, schemeFile.SchemeId);
        Assert.Equal(CaseStages.CustomerFixed, schemeFile.Status);

        var quotation = await db.Quotations.FindAsync(quotationId);
        Assert.Equal(schemeFileId, quotation!.SchemeFileId);

        var timeline = await CaseStatusLedger.GetTimeline(db, schemeFileId);
        Assert.Single(timeline);
        Assert.Equal(CaseStages.CustomerFixed, timeline[0].Status);
        Assert.Equal("shop-owner", timeline[0].UserName);
    }

    [Fact]
    public async Task MarkCustomerFixedOnAQuotationAlreadyLinkedToASchemeFileReusesItInsteadOfCreatingAnother()
    {
        using var db = OpenContext();
        var (farmerId, schemeId) = await SeedFarmerAndSchemeAsync(db);
        db.SchemeFiles.Add(new SchemeFile { FarmerId = farmerId, SchemeId = schemeId, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" });
        await db.SaveChangesAsync();
        var existingSchemeFileId = db.SchemeFiles.First().Id;

        db.Quotations.Add(new Quotation { FarmerId = farmerId, SchemeFileId = existingSchemeFileId, QuotationNumber = "PSH/2026-27/0002", Date = "2026-09-21" });
        await db.SaveChangesAsync();
        var quotationId = db.Quotations.First(q => q.SchemeFileId == existingSchemeFileId).Id;

        var schemeFileId = await CustomerFixedLedger.MarkCustomerFixed(db, quotationId, "shop-owner");

        Assert.Equal(existingSchemeFileId, schemeFileId);
        Assert.Equal(1, await db.SchemeFiles.CountAsync());
    }

    [Fact]
    public async Task MarkCustomerFixedOnACashQuotationWithNoSchemeThrows()
    {
        using var db = OpenContext();
        db.Farmers.Add(new Farmer { Name = "Cash Sale Farmer" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        db.Quotations.Add(new Quotation { FarmerId = farmer.Id, QuotationNumber = "PSH/2026-27/0003", Date = "2026-09-21" });
        await db.SaveChangesAsync();
        var quotationId = db.Quotations.First().Id;

        await Assert.ThrowsAsync<CustomerFixedLedger.CustomerFixedValidationError>(
            () => CustomerFixedLedger.MarkCustomerFixed(db, quotationId, "shop-owner"));

        Assert.Equal(0, await db.SchemeFiles.CountAsync());
    }

    [Fact]
    public async Task MarkCustomerFixedOnAnUnknownQuotationThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<CustomerFixedLedger.CustomerFixedValidationError>(
            () => CustomerFixedLedger.MarkCustomerFixed(db, 999999, "shop-owner"));
    }
}
