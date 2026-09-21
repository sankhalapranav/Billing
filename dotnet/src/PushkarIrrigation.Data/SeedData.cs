using System.Text;
using PushkarIrrigation.Domain.Auth;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Idempotent seed data -- port of the Python backend's seed.py, ported
/// piece by piece as each table is ported.
/// </summary>
public static class SeedData
{
    /// <summary>
    /// <paramref name="seedLocations"/> defaults to true for every real
    /// run (API and MAUI alike). PushkarIrrigation.Tests' own
    /// TestApiFactory passes false: nothing under test touches
    /// District/Taluka/Village yet, and parsing + inserting ~45,000 rows
    /// on every one of that factory's several per-test-class fresh
    /// databases turned a ~6s test run into over a minute for no
    /// benefit -- Python's own tests/conftest.py avoids the equivalent
    /// cost differently, by seeding once per test *session* rather than
    /// once per test class. Skip it here rather than restructure this
    /// port's own (deliberately more isolated) per-class fixture to
    /// match.
    /// </summary>
    public static void Seed(AppDbContext db, bool seedLocations = true)
    {
        SeedSettings(db);
        SeedQuotationSettings(db);
        SeedCatalog(db);
        SeedEquipment(db);
        SeedCrops(db);
        SeedSchemes(db);
        SeedGovernmentRecordsLinks(db);
        SeedAdminUser(db);
        db.SaveChanges();
        if (seedLocations) SeedLocations(db); // its own transaction/SaveChanges -- see below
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

    // Starter/demo Agricultural Equipment catalog -- genuinely new, not
    // a Python port (this app has no equipment concept at all), and
    // explicitly demo data, not researched real market prices: a dealer
    // is expected to correct rates/GST/subsidy config to their own
    // actual numbers, same spirit as every other seeded rate in this
    // catalog that's 0 pending a real figure. Power Weeder is marked
    // subsidy-eligible against a plainly-labeled example scheme/
    // percentage, illustrating the subsidy fields end to end without
    // claiming to be a real, currently-verified government rate --
    // contrast with QuotationEngine's own drip subsidy rates, which
    // *are* the Python app's real, dealer-confirmed PMKSY/PoCRA figures.
    private sealed record EquipmentSeed(
        string SizeSpec, string Unit, double RateRupees, string Brand, double GstPct,
        bool SubsidyEligible = false, string? SubsidySchemeName = null, double? SubsidyPct = null, long? MaxSubsidyAmountPaise = null);

    private static readonly (string Category, EquipmentSeed[] Items)[] EquipmentCatalog =
    [
        ("Power Weeder", [
            new EquipmentSeed("4 HP Petrol", "No.", 28000, "Demo Brand", 12,
                SubsidyEligible: true, SubsidySchemeName: "Krishi Yantrikaran (example -- confirm with Scheme Master)", SubsidyPct: 40, MaxSubsidyAmountPaise: 4000000),
        ]),
        ("Brush Cutter", [new EquipmentSeed("2-Stroke Petrol", "No.", 9500, "Demo Brand", 12)]),
        ("Chaff Cutter", [new EquipmentSeed("3 HP Electric", "No.", 22000, "Demo Brand", 12)]),
        ("Water Pump", [new EquipmentSeed("5 HP Monoblock", "No.", 12500, "Demo Brand", 18)]),
    ];

    private static void SeedEquipment(AppDbContext db)
    {
        var order = 1000; // after the drip catalog's own sort orders
        foreach (var (categoryName, items) in EquipmentCatalog)
        {
            var category = db.ProductCategories.FirstOrDefault(c => c.Name == categoryName && c.Section == "equipment");
            if (category is null)
            {
                category = new ProductCategory { Name = categoryName, Section = "equipment", SortOrder = order++ };
                db.ProductCategories.Add(category);
                db.SaveChanges();
            }
            for (var sOrder = 0; sOrder < items.Length; sOrder++)
            {
                var item = items[sOrder];
                if (db.Products.Any(p => p.CategoryId == category.Id && p.SizeSpec == item.SizeSpec)) continue;
                db.Products.Add(new Product
                {
                    CategoryId = category.Id,
                    SizeSpec = item.SizeSpec,
                    Unit = item.Unit,
                    DefaultRatePaise = (long)Math.Round(item.RateRupees * 100),
                    SortOrder = sOrder,
                    Brand = item.Brand,
                    GstPct = item.GstPct,
                    SubsidyEligible = item.SubsidyEligible,
                    SubsidySchemeName = item.SubsidySchemeName,
                    SubsidyPct = item.SubsidyPct,
                    MaxSubsidyAmountPaise = item.MaxSubsidyAmountPaise,
                });
            }
        }
    }

    // Direct port of Python's `_seed_crops` -- same six crops, same
    // English/Marathi names and default row/plant spacing (metres),
    // used as the quotation/scheme design's starting point, not
    // hand-guessed.
    private static readonly (string NameEn, string NameMr, double RowSpacingM, double PlantSpacingM)[] Crops =
    [
        ("Cotton", "कापूस", 1.2, 0.6),
        ("Sugarcane", "ऊस", 1.5, 0.6),
        ("Banana", "केळी", 1.8, 1.5),
        ("Pomegranate", "डाळिंब", 4.5, 3.0),
        ("Onion", "कांदा", 0.45, 0.1),
        ("Soybean", "सोयाबीन", 0.45, 0.05),
    ];

    private static void SeedCrops(AppDbContext db)
    {
        foreach (var (nameEn, nameMr, rowSpacing, plantSpacing) in Crops)
        {
            var crop = db.Crops.FirstOrDefault(c => c.NameEn == nameEn);
            if (crop is null)
            {
                db.Crops.Add(new Crop
                {
                    NameEn = nameEn,
                    NameMr = nameMr,
                    DefaultRowSpacingM = rowSpacing,
                    DefaultPlantSpacingM = plantSpacing,
                });
            }
        }
    }

    /// <summary>
    /// Direct port of Python's `_seed_schemes` -- same two schemes, same
    /// English/Marathi text (the Marathi transcribed verbatim from a
    /// real MahaDBT-generated Annexure 5, not translated/guessed), same
    /// PoCRA subsidy rate and both schemes' SchemeSettings. PMKSY's own
    /// subsidy rate is deliberately NOT seeded here either, same as
    /// Python: it couldn't be sourced from an official page (government
    /// domains network-blocked in this build environment) -- entering a
    /// fabricated percentage would be worse than leaving it for the shop
    /// to type in by hand once a verified rate is available.
    /// </summary>
    private static void SeedSchemes(AppDbContext db)
    {
        var pocra = db.Schemes.FirstOrDefault(s => s.Code == "POCRA");
        if (pocra is null)
        {
            pocra = new Scheme
            {
                Code = "POCRA",
                NameMr = "नानाजी देशमुख कृषि संजीवनी प्रकल्प",
                NameEn = "Nanaji Deshmukh Krishi Sanjivani Prakalp",
                DescriptionMr = "सूक्ष्म सिंचन घटक · महाराष्ट्र शासन · जागतिक बँक सहाय्यित",
                DescriptionEn = "Micro-irrigation component · Government of Maharashtra · World Bank assisted",
                AuthorityNote = "Drip and sprinkler. 90 / 80 / 75 % subsidy across the project's 21 districts.",
                ReferenceUrl = "https://dbt.mahapocra.gov.in",
                IsBuilt = true,
                IsActive = true,
            };
            db.Schemes.Add(pocra);
            db.SaveChanges(); // assign pocra.Id before the rows below reference it
        }

        if (!db.SchemeSubsidyRates.Any(r => r.SchemeId == pocra.Id && r.RevisionLabel == "2024-06"))
        {
            db.SchemeSubsidyRates.Add(new SchemeSubsidyRate
            {
                SchemeId = pocra.Id,
                RevisionLabel = "2024-06",
                ScStPct = 90.0,
                SmallFarmerPct = 80.0,
                OtherPct = 75.0,
                SmallFarmerThresholdHa = 2.0,
                IsActive = true,
                EffectiveFrom = "2024-06-01",
            });
        }

        if (!db.SchemeSettings.Any(s => s.SchemeId == pocra.Id))
        {
            db.SchemeSettings.Add(new SchemeSettings
            {
                SchemeId = pocra.Id,
                HsnNo = "8424",
                FinancialYear = FinancialYear.Current(),
                JurisdictionTown = null,
                CgstPct = 2.5,
                SgstPct = 2.5,
            });
        }

        var pmksy = db.Schemes.FirstOrDefault(s => s.Code == "PMKSY");
        if (pmksy is null)
        {
            pmksy = new Scheme
            {
                Code = "PMKSY",
                NameMr = "प्रधानमंत्री कृषि सिंचाई योजना — प्रति थेंब अधिक पीक",
                NameEn = "Pradhan Mantri Krishi Sinchayee Yojana — Per Drop More Crop",
                DescriptionMr = "सूक्ष्म सिंचन · केंद्र पुरस्कृत",
                DescriptionEn = "Micro-irrigation · Centrally sponsored",
                AuthorityNote =
                    "Runs on PoCRA's own paper layout (Annexure 5/6/7 + tax invoice), confirmed " +
                    "against a real filled MahaDBT set. Subsidy-rate categories/percentages " +
                    "couldn't be sourced from an official page in this build environment " +
                    "(government domains are network-blocked here) -- no subsidy rate is seeded; " +
                    "enter the current MahaDBT-approved % by hand on each quotation until a " +
                    "verified rate is added under Scheme Settings.",
                IsBuilt = true,
                IsActive = true,
            };
            db.Schemes.Add(pmksy);
            db.SaveChanges(); // assign pmksy.Id before SchemeSettings below references it
        }
        else
        {
            // Backfill on a re-run too, same as Python -- a database
            // seeded before this scheme was enabled picks up the
            // corrected name/is_built without needing to be recreated.
            pmksy.NameMr = "प्रधानमंत्री कृषि सिंचाई योजना — प्रति थेंब अधिक पीक";
            pmksy.IsBuilt = true;
        }

        if (!db.SchemeSettings.Any(s => s.SchemeId == pmksy.Id))
        {
            db.SchemeSettings.Add(new SchemeSettings
            {
                SchemeId = pmksy.Id,
                HsnNo = "8424",
                FinancialYear = FinancialYear.Current(),
                JurisdictionTown = null,
                CgstPct = 2.5,
                SgstPct = 2.5,
            });
        }
    }

    /// <summary>
    /// Direct port of Python's seed.py::_seed_govt_links -- the exact
    /// same 4 rows, bilingual labels and real Maharashtra land-records
    /// URLs, not reproduced from memory but copied from that function.
    /// </summary>
    private static void SeedGovernmentRecordsLinks(AppDbContext db)
    {
        if (db.GovernmentRecordsLinks.Any()) return;

        (string LabelEn, string LabelMr, string Url)[] links =
        [
            ("Digital 7/12", "डिजिटल ७/१२", "https://digitalsatbara.mahabhumi.gov.in/dslr"),
            ("View 7/12 Online — FREE", "७/१२ ऑनलाईन पहा — मोफत", "https://bhulekh.mahabhumi.gov.in/"),
            ("Find Survey / CTS Number", "सर्वे / सिटीएस क्रमांक शोधा", "https://mahabhunakasha.mahabhumi.gov.in/"),
            ("View Land Records", "जमीन अभिलेख पहा", "https://bhulekh.mahabhumi.gov.in/"),
        ];
        for (var i = 0; i < links.Length; i++)
        {
            var (labelEn, labelMr, url) = links[i];
            db.GovernmentRecordsLinks.Add(new GovernmentRecordsLink
            {
                LabelEn = labelEn, LabelMr = labelMr, Url = url, SortOrder = i + 1, IsActive = true,
            });
        }
    }

    /// <summary>
    /// Port of Python's seed.py::_seed_admin_user -- a starter account
    /// so the app is usable immediately after install. Never a real
    /// credential; the login page should say so, same as the Python app.
    /// </summary>
    private static void SeedAdminUser(AppDbContext db)
    {
        if (db.Users.Any(u => u.Username == AuthService.SeededAdminUsername)) return;
        db.Users.Add(new User
        {
            Username = AuthService.SeededAdminUsername,
            Name = "Admin",
            PasswordHash = AuthService.HashPassword(AuthService.SeededAdminPassword),
            Role = "owner",
            IsActive = true,
        });
    }

    private const string LocationDataNamespace = "PushkarIrrigation.Data.SeedAssets";

    /// <summary>
    /// Parses one CSV line, quote-aware (a handful of Maharashtra
    /// village names contain a literal comma inside the LGD dataset's
    /// own quoted field, e.g. "घाटशावली,") -- a naive Split(',') would
    /// silently corrupt those rows. No escaped-quote ("") handling
    /// needed: none appear anywhere in this dataset.
    /// </summary>
    private static List<string> ParseCsvLine(string line)
    {
        var fields = new List<string>();
        var sb = new StringBuilder();
        var inQuotes = false;
        foreach (var c in line)
        {
            if (inQuotes)
            {
                if (c == '"') inQuotes = false;
                else sb.Append(c);
            }
            else if (c == '"') inQuotes = true;
            else if (c == ',')
            {
                fields.Add(sb.ToString());
                sb.Clear();
            }
            else sb.Append(c);
        }
        fields.Add(sb.ToString());
        return fields;
    }

    private static IEnumerable<List<string>> ReadEmbeddedCsvRows(string fileName)
    {
        var resourceName = $"{LocationDataNamespace}.{fileName}";
        using var stream = typeof(SeedData).Assembly.GetManifestResourceStream(resourceName)
            ?? throw new InvalidOperationException($"Embedded resource not found: {resourceName}");
        using var reader = new StreamReader(stream, Encoding.UTF8);
        reader.ReadLine(); // header row
        string? line;
        while ((line = reader.ReadLine()) is not null)
        {
            if (line.Length == 0) continue;
            yield return ParseCsvLine(line);
        }
    }

    /// <summary>
    /// Direct port of Python's `_seed_locations` -- same source data
    /// (India's Local Government Directory, mirrored under
    /// SeedAssets/mh_*.csv, identical bytes to the Python backend's own
    /// backend/app/data/mh_*.csv), same one-time guard (skip once
    /// Village already looks fully seeded, since re-scanning ~45,000
    /// rows on every app launch would be needlessly slow). See
    /// Location.cs's own doc comments and PORT_STATUS.md for the
    /// Marathi-name-fallback caveat this dataset carries (a taluka
    /// headquarters with no matching village in the dataset gets its
    /// English name as a placeholder name_mr, same as the Python
    /// original -- not silently different here).
    ///
    /// Simplified vs. the Python version in one way: this always
    /// inserts straight through rather than Python's per-row
    /// (parent_id, name_en) duplicate check for a partial/resumed
    /// import. That check only ever matters if a previous run was
    /// interrupted mid-way (this port's guard means normal runs either
    /// skip entirely or start from empty), so it's not carried over.
    /// </summary>
    private static void SeedLocations(AppDbContext db)
    {
        if (db.Villages.Count() >= 40000) return;

        using var tx = db.Database.BeginTransaction();

        var districtIdByLgd = new Dictionary<string, int>();
        foreach (var row in ReadEmbeddedCsvRows("mh_districts.csv"))
        {
            var (lgdCode, nameEn, nameMr) = (row[0], row[1], row[2]);
            var district = db.Districts.FirstOrDefault(d => d.NameEn == nameEn);
            if (district is null)
            {
                district = new District { LgdCode = lgdCode, NameEn = nameEn, NameMr = nameMr };
                db.Districts.Add(district);
                db.SaveChanges(); // assign district.Id before talukas reference it below
            }
            districtIdByLgd[lgdCode] = district.Id;
        }

        var talukaIdByLgd = new Dictionary<string, int>();
        var talukaBatch = new List<Taluka>();
        foreach (var row in ReadEmbeddedCsvRows("mh_talukas.csv"))
        {
            var (lgdCode, districtLgd, nameEn, nameMr) = (row[0], row[1], row[2], row[3]);
            if (!districtIdByLgd.TryGetValue(districtLgd, out var districtId)) continue;
            talukaBatch.Add(new Taluka { LgdCode = lgdCode, DistrictId = districtId, NameEn = nameEn, NameMr = nameMr });
        }
        db.Talukas.AddRange(talukaBatch);
        db.SaveChanges();
        foreach (var t in talukaBatch)
            if (t.LgdCode is not null) talukaIdByLgd[t.LgdCode] = t.Id;
        db.ChangeTracker.Clear();

        const int villageBatchSize = 2000;
        var villageBatch = new List<Village>(villageBatchSize);
        foreach (var row in ReadEmbeddedCsvRows("mh_villages.csv"))
        {
            var (lgdCode, talukaLgd, nameEn, nameMr) = (row[0], row[1], row[2], row[3]);
            if (!talukaIdByLgd.TryGetValue(talukaLgd, out var talukaId)) continue;
            villageBatch.Add(new Village { LgdCode = lgdCode, TalukaId = talukaId, NameEn = nameEn, NameMr = nameMr });
            if (villageBatch.Count >= villageBatchSize)
            {
                db.Villages.AddRange(villageBatch);
                db.SaveChanges();
                db.ChangeTracker.Clear();
                villageBatch.Clear();
            }
        }
        if (villageBatch.Count > 0)
        {
            db.Villages.AddRange(villageBatch);
            db.SaveChanges();
            db.ChangeTracker.Clear();
        }

        tx.Commit();
    }
}
