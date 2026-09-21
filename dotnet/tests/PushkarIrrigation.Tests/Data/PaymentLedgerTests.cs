using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Direct unit tests for PaymentLedger against a real SQLite file (same
/// convention as CaseStatusLedgerTests/CustomerFixedLedgerTests) --
/// covers the case-status nudge (Record moves a linked SchemeFile case
/// into CaseStages.Payment, but never backward) that the API-level
/// InvoicesControllerTests can't easily reach since CreateQuotationAsync
/// there never links a SchemeFile.
/// </summary>
public class PaymentLedgerTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_payment_test_{Guid.NewGuid():N}.db");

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

    private static async Task<(int invoiceId, int schemeFileId)> SeedInvoiceLinkedToASchemeFileAsync(AppDbContext db, long totalPaise)
    {
        db.Farmers.Add(new Farmer { Name = "Payment Test Farmer" });
        db.Schemes.Add(new Scheme { Code = "TEST", NameEn = "Test Scheme", NameMr = "Test Scheme" });
        await db.SaveChangesAsync();
        var farmer = db.Farmers.First();
        var scheme = db.Schemes.First();

        var schemeFile = new SchemeFile { FarmerId = farmer.Id, SchemeId = scheme.Id, FileNumber = "TEST/2026/001", FinancialYear = "2026-27" };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();

        var invoice = new Invoice
        {
            FarmerId = farmer.Id, SchemeFileId = schemeFile.Id, InvoiceNumber = "PSH/2026-27/0001", Date = "2026-09-21",
            TotalPaise = totalPaise, BalancePaise = totalPaise, PaidPaise = 0, Status = "unpaid",
        };
        db.Invoices.Add(invoice);
        await db.SaveChangesAsync();

        return (invoice.Id, schemeFile.Id);
    }

    [Fact]
    public async Task RecordUpdatesInvoicePaidAndBalanceAndAddsAPaymentRow()
    {
        using var db = OpenContext();
        var (invoiceId, _) = await SeedInvoiceLinkedToASchemeFileAsync(db, 50000);

        var payment = await PaymentLedger.Record(db, invoiceId, 20000, "Cash", "shop-owner");

        var invoice = await db.Invoices.FindAsync(invoiceId);
        Assert.Equal(20000, invoice!.PaidPaise);
        Assert.Equal(30000, invoice.BalancePaise);
        Assert.Equal("partial", invoice.Status);
        Assert.Equal(20000, payment.AmountPaise);
        Assert.Equal("shop-owner", payment.RecordedBy);
    }

    [Fact]
    public async Task RecordForTheFullBalanceMarksTheInvoicePaid()
    {
        using var db = OpenContext();
        var (invoiceId, _) = await SeedInvoiceLinkedToASchemeFileAsync(db, 50000);

        await PaymentLedger.Record(db, invoiceId, 50000, "Cash", "shop-owner");

        var invoice = await db.Invoices.FindAsync(invoiceId);
        Assert.Equal(0, invoice!.BalancePaise);
        Assert.Equal("paid", invoice.Status);
    }

    [Fact]
    public async Task RecordExceedingTheBalanceThrows()
    {
        using var db = OpenContext();
        var (invoiceId, _) = await SeedInvoiceLinkedToASchemeFileAsync(db, 50000);

        await Assert.ThrowsAsync<PaymentLedger.PaymentValidationError>(
            () => PaymentLedger.Record(db, invoiceId, 50001, "Cash", "shop-owner"));
    }

    [Fact]
    public async Task RecordOfZeroOrNegativeAmountThrows()
    {
        using var db = OpenContext();
        var (invoiceId, _) = await SeedInvoiceLinkedToASchemeFileAsync(db, 50000);

        await Assert.ThrowsAsync<PaymentLedger.PaymentValidationError>(() => PaymentLedger.Record(db, invoiceId, 0, "Cash", "a"));
    }

    [Fact]
    public async Task RecordOnAnUnknownInvoiceThrows()
    {
        using var db = OpenContext();
        await Assert.ThrowsAsync<PaymentLedger.PaymentValidationError>(
            () => PaymentLedger.Record(db, 999999, 100, "Cash", "shop-owner"));
    }

    [Fact]
    public async Task RecordNudgesALinkedSchemeFileCaseIntoThePaymentStage()
    {
        using var db = OpenContext();
        var (invoiceId, schemeFileId) = await SeedInvoiceLinkedToASchemeFileAsync(db, 50000);

        await PaymentLedger.Record(db, invoiceId, 20000, "Cash", "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.Payment, schemeFile!.Status);

        var timeline = await CaseStatusLedger.GetTimeline(db, schemeFileId);
        Assert.Single(timeline);
        Assert.Equal(CaseStages.Payment, timeline[0].Status);
    }

    [Fact]
    public async Task RecordNeverMovesACaseBackwardIfItHasAlreadyProgressedPastPayment()
    {
        using var db = OpenContext();
        var (invoiceId, schemeFileId) = await SeedInvoiceLinkedToASchemeFileAsync(db, 50000);
        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.TaxInvoice, "shop-owner");

        await PaymentLedger.Record(db, invoiceId, 20000, "Cash", "shop-owner");

        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        Assert.Equal(CaseStages.TaxInvoice, schemeFile!.Status);

        // Still only the one TaxInvoice transition -- Record must not have
        // added a second (Payment) entry once the case had already moved past it.
        var timeline = await CaseStatusLedger.GetTimeline(db, schemeFileId);
        Assert.Single(timeline);
    }
}
