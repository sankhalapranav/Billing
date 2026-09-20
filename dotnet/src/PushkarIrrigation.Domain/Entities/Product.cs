namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's ProductCategory (app/models/catalog.py).</summary>
public class ProductCategory : EntityBase
{
    public string Name { get; set; } = "";
    public string Section { get; set; } = "fixed_cost"; // fixed_cost / pvc_fittings

    public int SortOrder { get; set; } = 0;

    // One of app.services.bis_categories.BIS_CATEGORY_CODES, when this
    // catalog category corresponds honestly to one of the nine fixed
    // Annexure 5(A)/D component categories (e.g. "Pipe" -> "pvc_pipe").
    // Left null rather than guessed for categories with no clean match.
    public string? ComponentCategory { get; set; }

    public List<Product> Products { get; set; } = new();
}

/// <summary>Port of Python's Product (app/models/catalog.py).</summary>
public class Product : EntityBase
{
    public int CategoryId { get; set; }
    public string SizeSpec { get; set; } = "";
    public string Unit { get; set; } = "No.";
    public long? GovtRatePaise { get; set; }
    public long DefaultRatePaise { get; set; } = 0;
    public int SortOrder { get; set; } = 0;
    public bool IsActive { get; set; } = true;
}
