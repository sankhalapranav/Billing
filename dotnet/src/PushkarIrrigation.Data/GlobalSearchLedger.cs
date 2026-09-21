using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's global search: farmer/
/// mobile/application/gat/shivar/quotation/order/delivery-challan/
/// invoice/batch/CML/serial, all from one query box. Replaces
/// Search.razor's own earlier inline queries (farmer/scheme-file/
/// quotation only -- see git history) with one shared implementation
/// covering every category the spec names, used by both Search.razor
/// (MAUI, direct DB) and SearchController (API), same "one ledger, two
/// callers" convention as every other ledger in this port.
/// </summary>
public static class GlobalSearchLedger
{
    public const int Limit = 25;

    public sealed record Results(
        List<Farmer> Farmers,
        List<LandParcel> Lands,
        List<SchemeFile> SchemeFiles,
        List<Quotation> Quotations,
        List<Order> Orders,
        List<DeliveryChallan> DeliveryChallans,
        List<Invoice> Invoices,
        List<string> Batches,
        List<ManufacturingCompany> CmlCompanies,
        List<ProductSerial> Serials
    );

    public static async Task<Results> Search(AppDbContext db, string query)
    {
        if (string.IsNullOrWhiteSpace(query))
            return new Results([], [], [], [], [], [], [], [], [], []);
        var q = query.Trim();

        var farmers = await db.Farmers
            .Where(f => f.Name.Contains(q) || (f.Mobile != null && f.Mobile.Contains(q)))
            .OrderBy(f => f.Name).Take(Limit).ToListAsync();

        var lands = await db.LandParcels
            .Where(l => (l.SurveyGatNo != null && l.SurveyGatNo.Contains(q)) || (l.Shivar != null && l.Shivar.Contains(q)))
            .OrderByDescending(l => l.Id).Take(Limit).ToListAsync();

        var schemeFiles = await db.SchemeFiles
            .Where(sf => sf.FileNumber.Contains(q) ||
                db.Farmers.Any(farmer => farmer.Id == sf.FarmerId && (farmer.Name.Contains(q) || (farmer.Mobile != null && farmer.Mobile.Contains(q)))))
            .OrderByDescending(sf => sf.Id).Take(Limit).ToListAsync();

        var quotations = await db.Quotations
            .Where(x => x.QuotationNumber.Contains(q) ||
                db.Farmers.Any(farmer => farmer.Id == x.FarmerId && (farmer.Name.Contains(q) || (farmer.Mobile != null && farmer.Mobile.Contains(q)))))
            .OrderByDescending(x => x.Id).Take(Limit).ToListAsync();

        var orders = await db.Orders.Where(o => o.OrderNumber.Contains(q)).OrderByDescending(o => o.Id).Take(Limit).ToListAsync();

        var deliveryChallans = await db.DeliveryChallans.Where(c => c.ChallanNumber.Contains(q)).OrderByDescending(c => c.Id).Take(Limit).ToListAsync();

        var invoices = await db.Invoices.Where(i => i.InvoiceNumber.Contains(q)).OrderByDescending(i => i.Id).Take(Limit).ToListAsync();

        var batches = await db.PurchaseItems
            .Where(p => p.BatchNo != null && p.BatchNo.Contains(q))
            .Select(p => p.BatchNo!).Distinct().Take(Limit).ToListAsync();

        var cmlCompanies = await db.ManufacturingCompanies.Where(c =>
            (c.CmlPipe != null && c.CmlPipe.Contains(q)) ||
            (c.CmlSubMainLine != null && c.CmlSubMainLine.Contains(q)) ||
            (c.CmlLateral != null && c.CmlLateral.Contains(q)) ||
            (c.CmlFilter != null && c.CmlFilter.Contains(q)) ||
            (c.CmlSandFilter != null && c.CmlSandFilter.Contains(q))
        ).OrderBy(c => c.Name).Take(Limit).ToListAsync();

        var serials = await db.ProductSerials
            .Where(s => s.SerialNumber.Contains(q) || (s.EngineNumber != null && s.EngineNumber.Contains(q)) || (s.ChassisNumber != null && s.ChassisNumber.Contains(q)))
            .OrderByDescending(s => s.Id).Take(Limit).ToListAsync();

        return new Results(farmers, lands, schemeFiles, quotations, orders, deliveryChallans, invoices, batches, cmlCompanies, serials);
    }
}
