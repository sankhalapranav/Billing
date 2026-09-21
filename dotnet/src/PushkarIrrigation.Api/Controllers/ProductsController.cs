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
        p.MinStockOverride, p.SubsidyEligible, p.SubsidySchemeName, p.SubsidyPct, p.MaxSubsidyAmountPaise,
        p.ManufacturingCompanyId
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
    public async Task<List<ProductOut>> List(int? category, int? companyId)
    {
        var query = db.Products.Where(p => p.IsActive);
        if (category is not null) query = query.Where(p => p.CategoryId == category);
        if (companyId is not null) query = query.Where(p => p.ManufacturingCompanyId == companyId);
        var products = await query.OrderBy(p => p.SortOrder).ToListAsync();
        return products.Select(ToDto).ToList();
    }

    /// <summary>The "Company" step of the Category -&gt; Company -&gt;
    /// Item -&gt; Batch cascade (spec section 12): every company that has
    /// at least one active product in the given category, so a picker
    /// only ever offers a choice that actually resolves to a real item
    /// underneath it.</summary>
    [HttpGet("companies")]
    public async Task<List<ManufacturingCompanyOut>> CompaniesForCategory(int categoryId)
    {
        var companyIds = await db.Products
            .Where(p => p.IsActive && p.CategoryId == categoryId && p.ManufacturingCompanyId != null)
            .Select(p => p.ManufacturingCompanyId!.Value)
            .Distinct()
            .ToListAsync();

        var companies = await db.ManufacturingCompanies.Where(c => companyIds.Contains(c.Id)).OrderBy(c => c.Name).ToListAsync();
        return companies.Select(c => new ManufacturingCompanyOut(
            c.Id, c.Name, c.TechnicalRepresentativeName, c.LayoutPreparedBy, c.Mobile,
            c.CmlPipe, c.CmlSubMainLine, c.CmlLateral, c.CmlFilter, c.CmlSandFilter, c.Gstin, c.Address,
            c.IsDripCompany, c.IsActive
        )).ToList();
    }

    /// <summary>Assigns (or clears, with null) the company a product
    /// belongs to -- the one write path for Product.ManufacturingCompanyId
    /// outside the Equipment create/update pair above, since a
    /// drip-catalog product has no create endpoint of its own to carry
    /// it in.</summary>
    [HttpPost("{id:int}/company")]
    public async Task<ActionResult<ProductOut>> SetCompany(int id, int? manufacturingCompanyId)
    {
        var product = await db.Products.FindAsync(id);
        if (product is null) return NotFound("Product not found");
        if (manufacturingCompanyId is int companyId && !await db.ManufacturingCompanies.AnyAsync(c => c.Id == companyId))
            return NotFound("Manufacturing company not found");

        product.ManufacturingCompanyId = manufacturingCompanyId;
        await db.SaveChangesAsync();
        return ToDto(product);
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
        product.ManufacturingCompanyId = payload.ManufacturingCompanyId;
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
