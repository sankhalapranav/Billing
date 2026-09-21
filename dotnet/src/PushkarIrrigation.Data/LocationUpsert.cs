using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Port of app/routers/locations.py's create_district/create_taluka/
/// create_village -- shared here so LocationsController (API) and
/// FarmerFiling.razor's own "+ Add new district/taluka/village" inline
/// affordance (MAUI, direct DB) run the exact same get-or-create logic
/// instead of two copies of it.
/// </summary>
public static class LocationUpsert
{
    /// <summary>The bulk-seeded taluka/village master falls back to the
    /// English spelling for NameMr wherever no verified Marathi name was
    /// found (see SeedData's own location-seeding doc comment).
    /// Re-"+ Add"-ing that same name with the real Marathi spelling should
    /// fix that placeholder in place rather than silently doing nothing
    /// just because NameEn already matched.</summary>
    private static void UpgradePlaceholderMr(District existing, string nameMr) =>
        UpgradePlaceholderMr(existing.NameEn, existing.NameMr, nameMr, v => existing.NameMr = v);

    private static void UpgradePlaceholderMr(Taluka existing, string nameMr) =>
        UpgradePlaceholderMr(existing.NameEn, existing.NameMr, nameMr, v => existing.NameMr = v);

    private static void UpgradePlaceholderMr(Village existing, string nameMr) =>
        UpgradePlaceholderMr(existing.NameEn, existing.NameMr, nameMr, v => existing.NameMr = v);

    private static void UpgradePlaceholderMr(string nameEn, string existingNameMr, string payloadNameMr, Action<string> setNameMr)
    {
        if (existingNameMr == nameEn && !string.IsNullOrEmpty(payloadNameMr) && payloadNameMr != existingNameMr)
            setNameMr(payloadNameMr);
    }

    public static async Task<District> UpsertDistrict(AppDbContext db, string nameEn, string nameMr)
    {
        var existing = await db.Districts.FirstOrDefaultAsync(d => d.NameEn == nameEn);
        if (existing is not null)
        {
            UpgradePlaceholderMr(existing, nameMr);
            await db.SaveChangesAsync();
            return existing;
        }
        var district = new District { NameEn = nameEn, NameMr = nameMr };
        db.Districts.Add(district);
        await db.SaveChangesAsync();
        return district;
    }

    public static async Task<Taluka?> UpsertTaluka(AppDbContext db, int districtId, string nameEn, string nameMr)
    {
        if (!await db.Districts.AnyAsync(d => d.Id == districtId)) return null;

        var existing = await db.Talukas.FirstOrDefaultAsync(t => t.DistrictId == districtId && t.NameEn == nameEn);
        if (existing is not null)
        {
            UpgradePlaceholderMr(existing, nameMr);
            await db.SaveChangesAsync();
            return existing;
        }
        var taluka = new Taluka { DistrictId = districtId, NameEn = nameEn, NameMr = nameMr };
        db.Talukas.Add(taluka);
        await db.SaveChangesAsync();
        return taluka;
    }

    public static async Task<Village?> UpsertVillage(AppDbContext db, int talukaId, string nameEn, string nameMr)
    {
        if (!await db.Talukas.AnyAsync(t => t.Id == talukaId)) return null;

        var existing = await db.Villages.FirstOrDefaultAsync(v => v.TalukaId == talukaId && v.NameEn == nameEn);
        if (existing is not null)
        {
            UpgradePlaceholderMr(existing, nameMr);
            await db.SaveChangesAsync();
            return existing;
        }
        var village = new Village { TalukaId = talukaId, NameEn = nameEn, NameMr = nameMr };
        db.Villages.Add(village);
        await db.SaveChangesAsync();
        return village;
    }
}
