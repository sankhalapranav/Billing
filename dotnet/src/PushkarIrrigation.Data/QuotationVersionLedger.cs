using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's "V1 -> V2 -> V3" quotation
/// history and "once customer is fixed, the agreed rates must be locked"
/// rule (section 9). A Quotation is freely editable (in place, via the
/// existing QuotationsController.Update / Quotations.razor) right up
/// until it's locked -- Lock() is called by CustomerFixedLedger the
/// instant a case reaches CustomerFixed, and by OrderLedger the instant
/// a cash quotation (no SchemeFile) is turned into an Order, since both
/// are the same real-world moment: the customer has committed. After
/// that, any further change has to go through CreateNextVersion, which
/// leaves the old version's own numbers untouched for audit/history and
/// starts a fresh, again-editable version carrying the new numbers.
/// </summary>
public static class QuotationVersionLedger
{
    public sealed class QuotationVersionError(string message) : Exception(message);

    public sealed record ItemEdit(int? ProductId, string Description, string? SizeSpec, double Quantity, string Unit, long RatePaise, double DiscountPct, int SortOrder);

    public sealed record VersionEdits(double? AreaHa, double CgstPct, double SgstPct, double SubsidyPct, long FileExpensePaise, long AmountDepositedPaise, List<ItemEdit> Items);

    /// <summary>Marks a quotation locked -- idempotent, safe to call on an
    /// already-locked quotation. Does not save; caller's own
    /// SaveChangesAsync (already happening for the state change that
    /// triggered this) covers it.</summary>
    public static void Lock(Quotation quotation) => quotation.IsLocked = true;

    /// <summary>Creates the next version in the chain: copies identity
    /// fields (Farmer/SchemeFile/Scheme/Project/bank details/
    /// ApplicationId) from the current version untouched, applies the
    /// given edits to items and the tax/expense/deposit fields, marks
    /// the old version superseded, and leaves the new version unlocked
    /// so it can be edited freely until it, too, gets locked.</summary>
    public static async Task<Quotation> CreateNextVersion(AppDbContext db, int quotationId, VersionEdits edits, string userName)
    {
        var current = await db.Quotations.Include(q => q.Items).FirstOrDefaultAsync(q => q.Id == quotationId);
        if (current is null) throw new QuotationVersionError("Quotation not found");
        if (current.SupersededByQuotationId is not null)
            throw new QuotationVersionError("This quotation has already been superseded by a later version");

        var rootId = current.RootQuotationId ?? current.Id;
        var nextVersion = new Quotation
        {
            SchemeFileId = current.SchemeFileId,
            SchemeId = current.SchemeId,
            ProjectId = current.ProjectId,
            FarmerId = current.FarmerId,
            QuotationNumber = $"{BaseNumber(current)}-V{current.VersionNumber + 1}",
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            CropId = current.CropId,
            SpacingLabel = current.SpacingLabel,
            IrrigationSetType = current.IrrigationSetType,
            AreaHa = edits.AreaHa,
            CgstPct = edits.CgstPct,
            SgstPct = edits.SgstPct,
            SubsidyPct = edits.SubsidyPct,
            FileExpensePaise = edits.FileExpensePaise,
            AmountDepositedPaise = edits.AmountDepositedPaise,
            Status = "open",
            ApplicationId = current.ApplicationId,
            BankName = current.BankName,
            BankBranch = current.BankBranch,
            BankAccountNo = current.BankAccountNo,
            BankIfscCode = current.BankIfscCode,
            VersionNumber = current.VersionNumber + 1,
            RootQuotationId = rootId,
            IsLocked = false,
        };

        foreach (var item in edits.Items)
        {
            nextVersion.Items.Add(new QuotationItem
            {
                ProductId = item.ProductId,
                Description = item.Description,
                SizeSpec = item.SizeSpec,
                Quantity = item.Quantity,
                Unit = item.Unit,
                RatePaise = item.RatePaise,
                DiscountPct = item.DiscountPct,
                SortOrder = item.SortOrder,
            });
        }

        QuotationsRecomputeTotals(nextVersion);
        db.Quotations.Add(nextVersion);
        await db.SaveChangesAsync();

        AuditLogger.RecordIfChanged(db, userName, "Quotation", current.Id, current.QuotationNumber, "SupersededByQuotationId", null, nextVersion.QuotationNumber);
        current.SupersededByQuotationId = nextVersion.Id;
        await db.SaveChangesAsync();

        return nextVersion;
    }

    /// <summary>The base quotation number a version chain shares -- V1's
    /// own number stripped of any "-V{n}" suffix a later version already
    /// carries, so "PSH/2026-27/0001" -&gt; V2 -&gt; V3 never accumulates
    /// into "PSH/2026-27/0001-V2-V3".</summary>
    private static string BaseNumber(Quotation q)
    {
        var idx = q.QuotationNumber.LastIndexOf("-V", StringComparison.Ordinal);
        return idx > 0 && q.VersionNumber > 1 ? q.QuotationNumber[..idx] : q.QuotationNumber;
    }

    /// <summary>Whole version chain (all versions sharing one root),
    /// oldest first.</summary>
    public static async Task<List<Quotation>> GetHistory(AppDbContext db, int quotationId)
    {
        var quotation = await db.Quotations.FindAsync(quotationId);
        if (quotation is null) throw new QuotationVersionError("Quotation not found");

        var rootId = quotation.RootQuotationId ?? quotation.Id;
        return await db.Quotations.Include(q => q.Items)
            .Where(q => q.Id == rootId || q.RootQuotationId == rootId)
            .OrderBy(q => q.VersionNumber)
            .ToListAsync();
    }

    /// <summary>Same QuotationEngine totals recompute
    /// QuotationsController/Quotations.razor's own Create/Update paths
    /// use -- duplicated rather than shared across the API/Data boundary
    /// since QuotationsController's own copy is private and this is the
    /// only other place that needs it.</summary>
    private static void QuotationsRecomputeTotals(Quotation q)
    {
        var lineItems = q.Items.Select(i => new PushkarIrrigation.Domain.Billing.QuotationEngine.LineItem(i.Quantity, i.RatePaise, i.DiscountPct)).ToList();
        var totals = PushkarIrrigation.Domain.Billing.QuotationEngine.ComputeTotals(lineItems, q.CgstPct, q.SgstPct, q.SubsidyPct, q.FileExpensePaise);
        q.SubtotalPaise = totals.SubtotalPaise;
        q.CgstPaise = totals.CgstPaise;
        q.SgstPaise = totals.SgstPaise;
        q.GrandTotalPaise = totals.GrandTotalPaise;
        q.SubsidyPaise = totals.SubsidyPaise;
        q.FarmerPayablePaise = totals.FarmerPayablePaise;
        foreach (var item in q.Items)
            item.AmountPaise = PushkarIrrigation.Domain.Billing.QuotationEngine.RoundToPaise(item.Quantity * item.RatePaise * (1.0 - item.DiscountPct / 100.0));
    }
}
