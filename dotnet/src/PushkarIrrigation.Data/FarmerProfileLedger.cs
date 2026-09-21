using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's "Farmer 360 profile"
/// (one screen showing everything about a farmer -- lands, projects,
/// applications, quotations, orders, deliveries, documents, invoices,
/// payments, subsidy, and a merged case-status timeline across every
/// one of their scheme files). Purely a read-side aggregation -- no new
/// business rules, just one place that gathers what's already spread
/// across a dozen tables so nobody has to go looking for it screen by
/// screen. Shared between FarmersController (API) and FarmerProfile.razor
/// (MAUI, direct DB), same "one copy of the logic" convention as every
/// other ledger in this port.
/// </summary>
public static class FarmerProfileLedger
{
    public sealed record TimelineEntry(int SchemeFileId, string SchemeFileNumber, string Status, string? Note, string UserName, DateTime AtUtc);

    public sealed record Profile(
        Farmer Farmer,
        List<LandParcel> Lands,
        List<Project> Projects,
        List<SchemeFile> SchemeFiles,
        List<Quotation> Quotations,
        List<Order> Orders,
        List<DeliveryChallan> Deliveries,
        List<FarmerDocument> Documents,
        List<Invoice> Invoices,
        List<Payment> Payments,
        List<SubsidyInstallment> SubsidyInstallments,
        List<TimelineEntry> Timeline
    );

    public static async Task<Profile?> GetProfile(AppDbContext db, int farmerId)
    {
        var farmer = await db.Farmers.FindAsync(farmerId);
        if (farmer is null) return null;

        var lands = await db.LandParcels.Where(l => l.FarmerId == farmerId).OrderByDescending(l => l.Id).ToListAsync();
        var projects = await db.Projects.Where(p => p.FarmerId == farmerId).OrderByDescending(p => p.Id).ToListAsync();
        var schemeFiles = await db.SchemeFiles.Where(f => f.FarmerId == farmerId).OrderByDescending(f => f.Id).ToListAsync();
        var quotations = await db.Quotations.Include(q => q.Items).Where(q => q.FarmerId == farmerId).OrderByDescending(q => q.Id).ToListAsync();
        var orders = await db.Orders.Include(o => o.Items).Where(o => o.FarmerId == farmerId).OrderByDescending(o => o.Id).ToListAsync();
        var invoices = await db.Invoices.Include(i => i.Items).Where(i => i.FarmerId == farmerId).OrderByDescending(i => i.Id).ToListAsync();
        var documents = await db.FarmerDocuments.Where(d => d.FarmerId == farmerId).OrderByDescending(d => d.Id).ToListAsync();

        var invoiceIds = invoices.Select(i => i.Id).ToList();
        var payments = await db.Payments.Where(p => invoiceIds.Contains(p.InvoiceId)).OrderByDescending(p => p.Id).ToListAsync();

        var schemeFileIds = schemeFiles.Select(f => f.Id).ToList();
        var orderIds = orders.Select(o => o.Id).ToList();
        var deliveries = await db.DeliveryChallans.Include(c => c.Items)
            .Where(c => (c.SchemeFileId != null && schemeFileIds.Contains(c.SchemeFileId.Value))
                     || (c.OrderId != null && orderIds.Contains(c.OrderId.Value)))
            .OrderByDescending(c => c.Id).ToListAsync();

        var subsidyInstallments = await db.SubsidyInstallments
            .Where(s => schemeFileIds.Contains(s.SchemeFileId))
            .OrderBy(s => s.SchemeFileId).ThenBy(s => s.InstallmentNumber).ToListAsync();

        var schemeFileNumberById = schemeFiles.ToDictionary(f => f.Id, f => f.FileNumber);
        var timeline = (await db.CaseStatusHistories.Where(h => schemeFileIds.Contains(h.SchemeFileId)).ToListAsync())
            .Select(h => new TimelineEntry(h.SchemeFileId, schemeFileNumberById.GetValueOrDefault(h.SchemeFileId, ""), h.Status, h.Note, h.UserName, h.AtUtc))
            .OrderByDescending(t => t.AtUtc)
            .ToList();

        return new Profile(farmer, lands, projects, schemeFiles, quotations, orders, deliveries, documents, invoices, payments, subsidyInstallments, timeline);
    }
}
