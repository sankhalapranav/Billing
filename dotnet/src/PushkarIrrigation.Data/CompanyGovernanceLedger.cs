using Microsoft.EntityFrameworkCore;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's non-negotiable company/
/// GST governance rule (section 25): a dealer's single GST registration
/// (Settings.Gstin -- this shop only ever has one) can represent at most
/// two *active* drip-irrigation companies at a time. A ManufacturingCompany
/// only ever counts against the cap once it's both IsDripCompany and
/// IsActive -- a non-drip company (equipment supplier, etc.) or one
/// that's been deactivated never blocks anything. Called from
/// ManufacturingCompaniesController.Create/Update (API) and
/// ManufacturingCompanies.razor's own AddCompanyAsync/SaveEditAsync
/// (MAUI, direct DB) before either one actually flips a company to
/// active-drip, so the rule holds no matter which client made the
/// change.
/// </summary>
public static class CompanyGovernanceLedger
{
    public sealed class CompanyGovernanceError(string message) : Exception(message);

    public const int MaxActiveDripCompanies = 2;

    /// <summary>Throws when activating this company as a drip company
    /// would push the count of active drip companies over the cap.
    /// excludeCompanyId is the company being edited (so it doesn't count
    /// itself twice) -- pass null when creating a brand-new one.</summary>
    public static async Task EnsureDripCompanyCapNotExceeded(AppDbContext db, bool isDripCompany, bool isActive, int? excludeCompanyId = null)
    {
        if (!isDripCompany || !isActive) return;

        var query = db.ManufacturingCompanies.Where(c => c.IsDripCompany && c.IsActive);
        if (excludeCompanyId is int id) query = query.Where(c => c.Id != id);
        var activeCount = await query.CountAsync();

        if (activeCount >= MaxActiveDripCompanies)
            throw new CompanyGovernanceError(
                $"Only {MaxActiveDripCompanies} drip companies can be active under this GST registration at a time -- deactivate one first");
    }
}
