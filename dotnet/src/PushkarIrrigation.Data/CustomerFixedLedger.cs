using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The bridge between a Quotation and the 15-stage farmer-case workflow
/// (see CaseStatusLedger / PORT_STATUS.md's Wave 89 section): the first
/// time a scheme-linked quotation's customer confirms the purchase, this
/// creates the SchemeFile case behind it (a plain cash quotation with no
/// SchemeId never gets one -- it goes straight to Convert to Invoice as
/// before this wave), links the quotation to it, and transitions the case
/// to CustomerFixed. A quotation already linked to a SchemeFile (picked
/// from the "Scheme File (optional)" dropdown, or fixed once already)
/// just transitions that existing case instead of creating a second one.
/// Shared between Quotations.razor (MAUI, direct DB) and any future API
/// controller wanting the same behaviour, same "one copy of the logic"
/// convention as ReturnsLedger/CaseStatusLedger.
/// </summary>
public static class CustomerFixedLedger
{
    public sealed class CustomerFixedValidationError(string message) : Exception(message);

    /// <summary>Same "{schemeCode}/{year}/{seq:000}" numbering as
    /// SchemeFilesController.Create / SchemeFiles.razor's own
    /// CreateAsync.</summary>
    private static async Task<string> NextSchemeFileNumberAsync(AppDbContext db, Scheme scheme)
    {
        var year = DateTime.Now.Year;
        var prefix = $"{scheme.Code}/{year}/";
        var count = await db.SchemeFiles.CountAsync(f => f.FileNumber.StartsWith(prefix));
        return $"{prefix}{count + 1:D3}";
    }

    /// <summary>Returns the SchemeFile id the quotation is now linked to.
    /// Throws when the quotation doesn't exist, or has neither an
    /// existing SchemeFileId nor a SchemeId to create one from.</summary>
    public static async Task<int> MarkCustomerFixed(AppDbContext db, int quotationId, string userName)
    {
        var quotation = await db.Quotations.FindAsync(quotationId);
        if (quotation is null) throw new CustomerFixedValidationError("Quotation not found");

        int schemeFileId;
        if (quotation.SchemeFileId is int existingId)
        {
            schemeFileId = existingId;
        }
        else
        {
            if (quotation.SchemeId is not int schemeId)
                throw new CustomerFixedValidationError("Quotation has no Scheme -- nothing to case-track for a cash sale");

            var scheme = await db.Schemes.FindAsync(schemeId);
            if (scheme is null) throw new CustomerFixedValidationError("Scheme not found");

            var subsidyRate = await db.SchemeSubsidyRates
                .Where(r => r.SchemeId == schemeId && r.IsActive)
                .OrderByDescending(r => r.EffectiveFrom)
                .FirstOrDefaultAsync();

            var schemeFile = new SchemeFile
            {
                FarmerId = quotation.FarmerId,
                SchemeId = schemeId,
                ProjectId = quotation.ProjectId,
                FileNumber = await NextSchemeFileNumberAsync(db, scheme),
                FinancialYear = FinancialYear.Current(),
                SubsidyRateId = subsidyRate?.Id,
                LastSavedAt = DateTime.UtcNow.ToString("O"),
            };
            db.SchemeFiles.Add(schemeFile);
            await db.SaveChangesAsync();

            quotation.SchemeFileId = schemeFile.Id;
            await db.SaveChangesAsync();
            schemeFileId = schemeFile.Id;
        }

        await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.CustomerFixed, userName,
            $"Customer fixed from quotation {quotation.QuotationNumber}");

        // Wave 100 (Wave L): the moment the customer is fixed, this
        // quotation's rates are locked -- any further change now has to
        // go through QuotationVersionLedger.CreateNextVersion instead of
        // editing this one in place.
        QuotationVersionLedger.Lock(quotation);
        await db.SaveChangesAsync();

        return schemeFileId;
    }
}
