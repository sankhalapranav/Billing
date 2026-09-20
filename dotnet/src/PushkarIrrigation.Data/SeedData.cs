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
        SeedCatalog(db);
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

    private sealed record CatalogProduct(string SizeSpec, string Unit, double RateRupees);
    private sealed record CatalogCategory(string Name, string Section, CatalogProduct[] Products);

    // Direct port of Python's `_seed_catalog` -- same category names,
    // sizes, units, and rates, confirmed against REFERENCE_ANALYSIS.md
    // §6/§7 there. Idempotent the same way: re-running never duplicates
    // a (name, section) category or a (category, size_spec) product,
    // and re-backfills ComponentCategory on every run so an existing
    // database picks up a mapping fix without being recreated.
    private static readonly CatalogCategory[] Catalog =
    [
        new("Pipe", "fixed_cost", [
            new("90mm X 4 KG", "m", 0), new("75mm X 4 KG", "m", 130), new("63mm X 4 KG", "m", 90), new("50mm X 4 KG", "m", 0),
        ]),
        new("Lateral", "fixed_cost", [
            new("12mm X 4 X 40cm X 2 Class", "m", 12.5), new("12mm X 4 X 50cm X 2 Class", "m", 12.5),
            new("12mm X 4 X 60cm X 2 Class", "m", 12.5), new("12mm X 4 X 40cm X 3 Class", "m", 13.5),
            new("12mm X 4 X 50cm X 3 Class", "m", 13.5), new("12mm X 4 X 60cm X 3 Class", "m", 13.5),
            new("16mm X 4 X 40cm", "m", 0), new("16mm X 4 X 50cm", "m", 0), new("16mm X 4 X 60cm", "m", 0),
        ]),
        new("Filter", "fixed_cost", [
            new("Plastic 2.5 inch", "No.", 4053), new("Plastic 3 inch", "No.", 0),
            new("Metal 2.5 Inch", "No.", 0), new("Metal 3 inch", "No.", 0),
        ]),
        new("Sand Filter", "fixed_cost", [
            new("Metal Body 40 Meter Cube", "No.", 0), new("Metal Body 50 Meter Cube", "No.", 0),
            new("Plastic Body 40 Meter Cube", "No.", 0), new("Plastic Body 50 Meter Cube", "No.", 0),
        ]),
        new("Control Ball Valve", "fixed_cost", [
            new("90mm", "No.", 0), new("75mm", "No.", 0), new("63mm", "No.", 851), new("50mm", "No.", 0),
        ]),
        new("Flush Valve", "fixed_cost", [new("63mm", "No.", 0), new("75mm", "No.", 0)]),
        new("HDPE Pipe", "fixed_cost", [new("Custom", "m", 0)]),
        new("Riser Pipe", "fixed_cost", [new("Custom", "No.", 0)]),
        new("Nozzle", "fixed_cost", [new("Custom", "No.", 0)]),
        new("Sprinkler Assembly", "fixed_cost", [new("Custom", "No.", 0)]),
        new("Grommet & Take Off", "pvc_fittings", [new("12mm", "No.", 0), new("16mm", "No.", 0)]),
        new("End Cap", "pvc_fittings", [new("12mm", "No.", 0), new("16mm", "No.", 0)]),
        new("Joiner", "pvc_fittings", [new("12mm", "No.", 0), new("16mm", "No.", 0)]),
        new("Elbow", "pvc_fittings", [new("63mm", "No.", 0), new("75mm", "No.", 0)]),
        new("Tee", "pvc_fittings", [new("63mm", "No.", 0), new("75mm", "No.", 0)]),
        new("Reducer", "pvc_fittings", [new("63mm X 75mm", "No.", 0), new("75mm X 90mm", "No.", 0)]),
        new("FTA", "pvc_fittings", [new("75mm", "No.", 0)]),
        new("Solvent Cement", "pvc_fittings", [new("500ml", "No.", 0)]),
    ];

    // Honest catalog -> BIS-category mapping for Annexure 5(A)/D/Stock
    // Book: only categories that correspond cleanly to a fixed
    // component are mapped; everything else stays unmapped rather than
    // guessed.
    private static readonly Dictionary<string, string> ComponentCategoryByName = new()
    {
        ["Pipe"] = "pvc_pipe",
        ["Lateral"] = "lateral",
        ["Filter"] = "filter",
        ["Sand Filter"] = "filter",
    };

    private static void SeedCatalog(AppDbContext db)
    {
        for (var order = 0; order < Catalog.Length; order++)
        {
            var catalogCategory = Catalog[order];
            var category = db.ProductCategories.FirstOrDefault(c => c.Name == catalogCategory.Name && c.Section == catalogCategory.Section);
            var mappedComponentCategory = ComponentCategoryByName.GetValueOrDefault(catalogCategory.Name);
            if (category is null)
            {
                category = new ProductCategory
                {
                    Name = catalogCategory.Name,
                    Section = catalogCategory.Section,
                    SortOrder = order,
                    ComponentCategory = mappedComponentCategory,
                };
                db.ProductCategories.Add(category);
                db.SaveChanges(); // assign category.Id before adding products below
            }
            else
            {
                // Backfill on a re-run too, so an existing database
                // picks up the mapping without needing to be recreated.
                category.ComponentCategory = mappedComponentCategory;
            }

            for (var sOrder = 0; sOrder < catalogCategory.Products.Length; sOrder++)
            {
                var catalogProduct = catalogCategory.Products[sOrder];
                var exists = db.Products.Any(p => p.CategoryId == category.Id && p.SizeSpec == catalogProduct.SizeSpec);
                if (exists) continue;
                db.Products.Add(new Product
                {
                    CategoryId = category.Id,
                    SizeSpec = catalogProduct.SizeSpec,
                    Unit = catalogProduct.Unit,
                    DefaultRatePaise = (long)Math.Round(catalogProduct.RateRupees * 100),
                    SortOrder = sOrder,
                });
            }
        }
    }
}
