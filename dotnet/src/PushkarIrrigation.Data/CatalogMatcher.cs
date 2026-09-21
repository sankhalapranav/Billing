using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Exact-match catalog product lookup -- extracted from
/// QuotationsController.MaterialsByArea's own local FindProductAsync
/// (the one place in this port that already auto-links a generated
/// material line to a real Product) so BoqController.FromAreaLookup and
/// FarmerFiling.razor's own mirror of it can share the same matching
/// rule instead of duplicating it. Deliberately exact-match, not fuzzy:
/// an active Product whose ProductCategory.Name and SizeSpec both equal
/// the given strings exactly, first match wins. No LIKE/contains logic
/// -- a near-miss should fall through to "no product found" (rate 0,
/// pick by hand) rather than silently linking the wrong size.
/// </summary>
public static class CatalogMatcher
{
    public static async Task<Product?> FindProductAsync(AppDbContext db, string categoryName, string sizeSpec) =>
        await db.Products
            .Where(p => p.IsActive && p.SizeSpec == sizeSpec)
            .Join(db.ProductCategories.Where(c => c.Name == categoryName), p => p.CategoryId, c => c.Id, (p, c) => p)
            .FirstOrDefaultAsync();
}
