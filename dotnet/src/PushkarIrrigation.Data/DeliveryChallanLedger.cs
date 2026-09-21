using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Delivery Challan: Generate with farmer details, items delivered,
/// CML No. and Batch No." step of the 15-stage farmer-case workflow (see
/// PORT_STATUS.md's Wave 89 section). Create is the only place a
/// DeliveryChallan is ever made -- it snapshots the SchemeFile's current
/// BoqItem rows into DeliveryChallanItem rows (so the challan stays
/// accurate to what was actually handed over, even if the BOQ is edited
/// afterward) and nudges the case into CaseStages.DeliveryChallan, same
/// non-regressing guard PaymentLedger already established for
/// CaseStages.Payment. Shared between a future API controller and
/// SchemeFiles.razor (MAUI, direct DB), same "one copy of the logic"
/// convention as CaseStatusLedger/CustomerFixedLedger/PaymentLedger.
/// </summary>
public static class DeliveryChallanLedger
{
    public sealed class DeliveryChallanValidationError(string message) : Exception(message);

    /// <summary>Same "{prefix}/{fy}/{seq:0000}" numbering convention as
    /// quotations/invoices, prefixed "DC" instead of the shop's own
    /// invoice prefix so a Delivery Challan number is never confused with
    /// a Quotation or Tax Invoice number.</summary>
    private static async Task<string> NextChallanNumberAsync(AppDbContext db)
    {
        var fy = Domain.Billing.FinancialYear.Current();
        var stub = $"DC/{fy}/";
        var count = await db.DeliveryChallans.CountAsync(c => c.ChallanNumber.StartsWith(stub));
        return $"{stub}{count + 1:D4}";
    }

    public static async Task<DeliveryChallan> Create(AppDbContext db, int schemeFileId, string recordedBy, string? vehicleNo = null, string? note = null)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new DeliveryChallanValidationError("Scheme file not found");

        var boqItems = await db.BoqItems.Where(b => b.SchemeFileId == schemeFileId).OrderBy(b => b.SortOrder).ToListAsync();

        var challan = new DeliveryChallan
        {
            SchemeFileId = schemeFileId,
            ChallanNumber = await NextChallanNumberAsync(db),
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            VehicleNo = vehicleNo,
            Note = note,
            RecordedBy = recordedBy,
        };

        var sortOrder = 0;
        foreach (var item in boqItems)
        {
            challan.Items.Add(new DeliveryChallanItem
            {
                Name = item.Name,
                BatchNo = item.BatchNo,
                CmlNo = item.CmlNo,
                SizeSpec = item.SizeSpec,
                Quantity = item.Quantity,
                Unit = item.Unit,
                SortOrder = sortOrder++,
            });
        }

        db.DeliveryChallans.Add(challan);
        await db.SaveChangesAsync();

        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.DeliveryChallan))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.DeliveryChallan, recordedBy, $"Delivery challan {challan.ChallanNumber} generated");

        return challan;
    }

    public static Task<List<DeliveryChallan>> ListForSchemeFile(AppDbContext db, int schemeFileId) =>
        db.DeliveryChallans.Include(c => c.Items).Where(c => c.SchemeFileId == schemeFileId).OrderByDescending(c => c.Id).ToListAsync();

    public static Task<DeliveryChallan?> Get(AppDbContext db, int id) =>
        db.DeliveryChallans.Include(c => c.Items).FirstOrDefaultAsync(c => c.Id == id);
}
