namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's ProductCategory (app/models/catalog.py).
/// Section gained a third value, "equipment", genuinely new vs. the
/// Python original -- Agricultural Equipment (Power Weeder, Brush
/// Cutter, ...) has no Python-source category taxonomy to port from,
/// unlike "fixed_cost"/"pvc_fittings" which are real BIS/Annexure
/// categories. A category with Section == "equipment" is shown on the
/// Equipment screen instead of Products, and its own Products carry
/// the equipment-only fields below (Brand/Model/subsidy config/...).</summary>
public class ProductCategory : EntityBase
{
    public string Name { get; set; } = "";
    public string Section { get; set; } = "fixed_cost"; // fixed_cost / pvc_fittings / equipment

    public int SortOrder { get; set; } = 0;

    // One of app.services.bis_categories.BIS_CATEGORY_CODES, when this
    // catalog category corresponds honestly to one of the nine fixed
    // Annexure 5(A)/D component categories (e.g. "Pipe" -> "pvc_pipe").
    // Left null rather than guessed for categories with no clean match.
    public string? ComponentCategory { get; set; }

    public List<Product> Products { get; set; } = new();
}

/// <summary>Port of Python's Product (app/models/catalog.py), extended
/// with fields that only apply to Agricultural Equipment rows (Section
/// == "equipment" on the owning ProductCategory) -- all additive and
/// nullable/defaulted so every existing drip-catalog Product row and
/// every existing test is unaffected. Genuinely new vs. the Python
/// original, not a port: this app has no Equipment concept at all.
/// Equipment deliberately reuses this same Product/StockLedger/
/// PurchaseItem/StockMovement machinery rather than a parallel entity
/// and a second stock engine -- its stock numbers are exactly as real
/// and tested as the drip catalog's, not a shallow duplicate.</summary>
public class Product : EntityBase
{
    public int CategoryId { get; set; }

    // Genuinely new -- the Category -> Company -> Item -> Batch
    // cascade (spec section 12). Nullable/additive: a product row from
    // before this field existed, or one that simply has no single
    // manufacturer behind it (a fixed-cost or generic item), stays
    // exactly as it was -- only the cascading pickers need it set.
    public int? ManufacturingCompanyId { get; set; }
    public string SizeSpec { get; set; } = "";
    public string Unit { get; set; } = "No.";
    public long? GovtRatePaise { get; set; }
    public long DefaultRatePaise { get; set; } = 0;
    public int SortOrder { get; set; } = 0;
    public bool IsActive { get; set; } = true;

    // Equipment-only fields (see class doc comment). Left null/default
    // for every drip-catalog Product.
    public string? Brand { get; set; }
    public string? Model { get; set; }
    public string? Hsn { get; set; }
    public double GstPct { get; set; } = 0.0;
    public long? MrpPaise { get; set; }
    public int? WarrantyMonths { get; set; }
    public bool SerialNumberRequired { get; set; } = false;

    // Per-product low-stock threshold override -- StockLedger.LowStock
    // falls back to its own global LowStockThreshold constant when this
    // is null, same as before for every product that doesn't set one.
    public double? MinStockOverride { get; set; }

    // Subsidy configuration lives on the product itself, not hardcoded
    // anywhere in code -- set from Scheme Master values by whoever
    // enters the product, and read back by
    // EquipmentSubsidyCalculator.Calculate at sale time. SubsidySchemeName
    // is a plain label, not a foreign key: this port's own Scheme entity
    // (SchemeFile.cs) models a *farmer subsidy scheme* (PoCRA/PMKSY, tied
    // to a SchemeFile/LandParcel), a different real-world concept from an
    // *equipment subsidy scheme* (e.g. a state Krishi Yantrikaran scheme
    // for a Power Weeder) -- conflating the two FKs would be a false, not
    // an honest, relationship.
    public bool SubsidyEligible { get; set; } = false;
    public string? SubsidySchemeName { get; set; }
    public double? SubsidyPct { get; set; }
    public long? MaxSubsidyAmountPaise { get; set; }
}
