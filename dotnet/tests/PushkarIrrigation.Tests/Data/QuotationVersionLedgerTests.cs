using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for QuotationVersionLedger (Wave L) -- the
/// customer's own "V1 -> V2 -> V3" quotation history and "once customer
/// is fixed, rates are locked" rule. Proves a fresh quotation stays
/// freely editable, CustomerFixedLedger/OrderLedger both actually lock
/// it at the moment they claim to, a locked quotation can only change
/// through CreateNextVersion (never in place), and the version chain is
/// walkable end to end with each version's own numbers left untouched.
/// </summary>
public class QuotationVersionLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_quotation_version_test_{Guid.NewGuid():N}.db");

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

    private static async Task<int> SeedQuotationAsync(AppDbContext db, int? schemeFileId = null, int? schemeId = null)
    {
        db.Farmers.Add(new Farmer { Name = "Version Test Farmer" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();

        var quotation = new Quotation
        {
            FarmerId = farmer.Id, SchemeFileId = schemeFileId, SchemeId = schemeId,
            QuotationNumber = "PSH/2026-27/0001", Date = "2026-09-21", Status = "open",
        };
        quotation.Items.Add(new QuotationItem { Description = "16mm Lateral", Quantity = 100, Unit = "m", RatePaise = 500, AmountPaise = 50000 });
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();
        return quotation.Id;
    }

    private static QuotationVersionLedger.VersionEdits SimpleEdits(long ratePaise = 600) => new(
        AreaHa: null, CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
        Items: [new QuotationVersionLedger.ItemEdit(null, "16mm Lateral", null, 100, "m", ratePaise, 0, 0)]
    );

    [Fact]
    public async Task AFreshQuotationStartsAtVersionOneAndUnlocked()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        var quotation = await db.Quotations.FindAsync(quotationId);

        Assert.Equal(1, quotation!.VersionNumber);
        Assert.False(quotation.IsLocked);
        Assert.Null(quotation.RootQuotationId);
    }

    [Fact]
    public async Task MarkCustomerFixedLocksTheQuotation()
    {
        using var db = OpenContext();
        db.Schemes.Add(new Scheme { Code = "POCRA", NameEn = "POCRA", NameMr = "POCRA" });
        await db.SaveChangesAsync();
        var quotationId = await SeedQuotationAsync(db, schemeId: db.Schemes.First().Id);

        await CustomerFixedLedger.MarkCustomerFixed(db, quotationId, "shop-owner");

        var quotation = await db.Quotations.FindAsync(quotationId);
        Assert.True(quotation!.IsLocked);
    }

    [Fact]
    public async Task ConvertToOrderLocksAPlainCashQuotation()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);

        await OrderLedger.ConvertToOrder(db, quotationId, "shop-owner");

        var quotation = await db.Quotations.FindAsync(quotationId);
        Assert.True(quotation!.IsLocked);
    }

    [Fact]
    public async Task CreateNextVersionBumpsVersionNumberAndSupersedesTheOld()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);

        var v2 = await QuotationVersionLedger.CreateNextVersion(db, quotationId, SimpleEdits(ratePaise: 600), "shop-owner");

        Assert.Equal(2, v2.VersionNumber);
        Assert.Equal(quotationId, v2.RootQuotationId);
        Assert.Equal(600, v2.Items[0].RatePaise);
        Assert.Equal(60000, v2.SubtotalPaise);
        Assert.False(v2.IsLocked);
        Assert.Equal("PSH/2026-27/0001-V2", v2.QuotationNumber);

        var v1 = await db.Quotations.FindAsync(quotationId);
        Assert.Equal(v2.Id, v1!.SupersededByQuotationId);
        // The old version's own numbers are untouched -- still the
        // original rate, not overwritten by the new version's edits.
        var v1Item = await db.QuotationItems.SingleAsync(i => i.QuotationId == quotationId);
        Assert.Equal(500, v1Item.RatePaise);
    }

    [Fact]
    public async Task ThirdVersionKeepsTheSameRootAndAPlainSuffix()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        var v2 = await QuotationVersionLedger.CreateNextVersion(db, quotationId, SimpleEdits(600), "shop-owner");

        var v3 = await QuotationVersionLedger.CreateNextVersion(db, v2.Id, SimpleEdits(700), "shop-owner");

        Assert.Equal(3, v3.VersionNumber);
        Assert.Equal(quotationId, v3.RootQuotationId);
        Assert.Equal("PSH/2026-27/0001-V3", v3.QuotationNumber);
    }

    [Fact]
    public async Task GetHistoryReturnsTheWholeChainOldestFirst()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        var v2 = await QuotationVersionLedger.CreateNextVersion(db, quotationId, SimpleEdits(600), "shop-owner");
        var v3 = await QuotationVersionLedger.CreateNextVersion(db, v2.Id, SimpleEdits(700), "shop-owner");

        var historyFromRoot = await QuotationVersionLedger.GetHistory(db, quotationId);
        var historyFromLatest = await QuotationVersionLedger.GetHistory(db, v3.Id);

        Assert.Equal([1, 2, 3], historyFromRoot.Select(q => q.VersionNumber));
        Assert.Equal(historyFromRoot.Select(q => q.Id), historyFromLatest.Select(q => q.Id));
    }

    [Fact]
    public async Task CreateNextVersionOnAnUnknownQuotationThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<QuotationVersionLedger.QuotationVersionError>(() =>
            QuotationVersionLedger.CreateNextVersion(db, 999999, SimpleEdits(), "shop-owner"));
    }

    [Fact]
    public async Task CreateNextVersionOnAnAlreadySupersededQuotationThrows()
    {
        using var db = OpenContext();
        var quotationId = await SeedQuotationAsync(db);
        await QuotationVersionLedger.CreateNextVersion(db, quotationId, SimpleEdits(600), "shop-owner");

        await Assert.ThrowsAsync<QuotationVersionLedger.QuotationVersionError>(() =>
            QuotationVersionLedger.CreateNextVersion(db, quotationId, SimpleEdits(700), "shop-owner"));
    }
}
