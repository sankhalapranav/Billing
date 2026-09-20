using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Idempotent seed data -- port of the Python backend's seed.py, ported
/// piece by piece as each table is ported. Only `_seed_settings` and
/// `_seed_quotation_settings` exist so far.
/// </summary>
public static class SeedData
{
    public static void Seed(AppDbContext db)
    {
        SeedSettings(db);
        SeedQuotationSettings(db);
        db.SaveChanges();
    }

    /// <summary>
    /// Deliberately blank shop identity: this app is distributed to
    /// other dealers, each running it for their own shop, not just the
    /// one it was originally built for -- shipping a real business's
    /// name/mobile/address as the seeded default would mean every new
    /// install starts out printing someone else's shop details on its
    /// papers until the new owner notices and changes them. Direct port
    /// of Python's `_seed_settings` -- same values, same reasoning.
    /// </summary>
    private static void SeedSettings(AppDbContext db)
    {
        if (db.Settings.Any()) return;
        db.Settings.Add(new Settings
        {
            ShopName = "",
            Mobile = null,
            Address = null,
            Gstin = null,
            DefaultCgstPct = 6.0,
            DefaultSgstPct = 6.0,
            FyStartMonth = 4,
            InvoicePrefix = "INV",
            UiLanguage = "mr",
        });
    }

    /// <summary>
    /// Generic GST-split defaults only -- no default crop/spacing
    /// seeded, same reasoning as Scheme Settings' blank jurisdiction
    /// town in the Python backend: this app ships to other dealers who
    /// don't all plant the same crop at the same spacing.
    /// </summary>
    private static void SeedQuotationSettings(AppDbContext db)
    {
        if (db.QuotationSettings.Any()) return;
        db.QuotationSettings.Add(new QuotationSettings
        {
            DefaultCgstPct = 2.5,
            DefaultSgstPct = 2.5,
            DefaultFileExpensePaise = 0,
        });
    }
}
