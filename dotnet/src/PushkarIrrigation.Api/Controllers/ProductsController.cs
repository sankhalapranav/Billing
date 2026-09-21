using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/products.py.</summary>
[ApiController]
[Route("api/products")]
public class ProductsController(AppDbContext db) : ControllerBase
{
    private static ProductOut ToDto(Product p) => new(
        p.Id, p.CategoryId, p.SizeSpec, p.Unit, p.GovtRatePaise, p.DefaultRatePaise, p.SortOrder, p.IsActive,
        p.Brand, p.Model, p.Hsn, p.GstPct, p.MrpPaise, p.WarrantyMonths, p.SerialNumberRequired,
        p.MinStockOverride, p.SubsidyEligible, p.SubsidySchemeName, p.SubsidyPct, p.MaxSubsidyAmountPaise
    );

    [HttpGet("categories")]
    public async Task<List<ProductCategoryOut>> ListCategories()
    {
        var categories = await db.ProductCategories
            .Include(c => c.Products)
            .OrderBy(c => c.SortOrder)
            .ToListAsync();

        return categories.Select(c => new ProductCategoryOut(
            c.Id, c.Name, c.Section, c.SortOrder, c.ComponentCategory,
            c.Products.OrderBy(p => p.SortOrder).Select(ToDto).ToList()
        )).ToList();
    }

    [HttpGet]
    public async Task<List<ProductOut>> List(int? category)
    {
        var query = db.Products.Where(p => p.IsActive);
        if (category is not null) query = query.Where(p => p.CategoryId == category);
        var products = await query.OrderBy(p => p.SortOrder).ToListAsync();
        return products.Select(ToDto).ToList();
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<ProductOut>> Update(int id, long defaultRatePaise, long? govtRatePaise = null, string userName = "api")
    {
        var product = await db.Products.FindAsync(id);
        if (product is null) return NotFound("Product not found");

        // Flagship AuditLog example (see PORT_STATUS.md/AuditLogger.cs):
        // "Pranav / Updated product rate / 16mm Class 2 / ₹7.80 → ₹8.00".
        // Recorded before the field is overwritten, so OldValue is the
        // value actually being replaced, not a stale re-read.
        AuditLogger.RecordIfChanged(db, userName, "Product", product.Id, product.SizeSpec,
            "DefaultRatePaise", product.DefaultRatePaise.ToString(), defaultRatePaise.ToString());
        product.DefaultRatePaise = defaultRatePaise;
        if (govtRatePaise is not null) product.GovtRatePaise = govtRatePaise;
        await db.SaveChangesAsync();
        return ToDto(product);
    }

    // New vs. the Python original: Agricultural Equipment products need
    // a full create/edit form (Brand/Model/HSN/GST/MRP/Warranty/Subsidy
    // config/...), not just a rate update -- see EquipmentIn's own doc
    // comment for why this is a separate pair of endpoints rather than
    // widening Update above.
    [HttpPost("equipment")]
    public async Task<ProductOut> CreateEquipment(EquipmentIn payload)
    {
        var product = new Product { CategoryId = payload.CategoryId, SizeSpec = payload.SizeSpec, Unit = payload.Unit };
        ApplyEquipmentFields(product, payload);
        db.Products.Add(product);
        await db.SaveChangesAsync();
        return ToDto(product);
    }

    [HttpPut("{id:int}/equipment")]
    public async Task<ActionResult<ProductOut>> UpdateEquipment(int id, EquipmentIn payload, string userName = "api")
    {
        var product = await db.Products.FindAsync(id);
        if (product is null) return NotFound("Product not found");

        AuditLogger.RecordIfChanged(db, userName, "Product", product.Id, product.SizeSpec,
            "DefaultRatePaise", product.DefaultRatePaise.ToString(), payload.DefaultRatePaise.ToString());
        ApplyEquipmentFields(product, payload);
        await db.SaveChangesAsync();
        return ToDto(product);
    }

    private static void ApplyEquipmentFields(Product product, EquipmentIn payload)
    {
        product.SizeSpec = payload.SizeSpec;
        product.Unit = payload.Unit;
        product.DefaultRatePaise = payload.DefaultRatePaise;
        product.GovtRatePaise = payload.GovtRatePaise;
        product.Brand = payload.Brand;
        product.Model = payload.Model;
        product.Hsn = payload.Hsn;
        product.GstPct = payload.GstPct;
        product.MrpPaise = payload.MrpPaise;
        product.WarrantyMonths = payload.WarrantyMonths;
        product.SerialNumberRequired = payload.SerialNumberRequired;
        product.MinStockOverride = payload.MinStockOverride;
        product.SubsidyEligible = payload.SubsidyEligible;
        product.SubsidySchemeName = payload.SubsidySchemeName;
        product.SubsidyPct = payload.SubsidyPct;
        product.MaxSubsidyAmountPaise = payload.MaxSubsidyAmountPaise;
    }

    // New vs. the Python original: the reference recording's Scheme
    // Settings "Material List" screen has up/down reorder arrows per row
    // ("the order the material list prints in on every scheme file") --
    // Product.SortOrder already existed for exactly this, just with no
    // way to change it. Swaps within the same category only, same
    // convention as GovernmentRecordsLinksController's own reorder pair.
    [HttpPost("{id:int}/move-up")]
    public async Task<IActionResult> MoveUp(int id) => await Swap(id, moveUp: true);

    [HttpPost("{id:int}/move-down")]
    public async Task<IActionResult> MoveDown(int id) => await Swap(id, moveUp: false);

    private async Task<IActionResult> Swap(int id, bool moveUp)
    {
        var product = await db.Products.FindAsync(id);
        if (product is null) return NotFound("Product not found");

        var siblings = db.Products.Where(p => p.CategoryId == product.CategoryId);
        var neighbor = moveUp
            ? await siblings.Where(p => p.SortOrder < product.SortOrder).OrderByDescending(p => p.SortOrder).FirstOrDefaultAsync()
            : await siblings.Where(p => p.SortOrder > product.SortOrder).OrderBy(p => p.SortOrder).FirstOrDefaultAsync();
        if (neighbor is null) return Ok(); // already at that end -- a no-op, not an error

        (product.SortOrder, neighbor.SortOrder) = (neighbor.SortOrder, product.SortOrder);
        await db.SaveChangesAsync();
        return Ok();
    }
}
