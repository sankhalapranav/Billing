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
        p.Id, p.CategoryId, p.SizeSpec, p.Unit, p.GovtRatePaise, p.DefaultRatePaise, p.SortOrder, p.IsActive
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
    public async Task<ActionResult<ProductOut>> Update(int id, long defaultRatePaise, long? govtRatePaise = null)
    {
        var product = await db.Products.FindAsync(id);
        if (product is null) return NotFound("Product not found");
        product.DefaultRatePaise = defaultRatePaise;
        if (govtRatePaise is not null) product.GovtRatePaise = govtRatePaise;
        await db.SaveChangesAsync();
        return ToDto(product);
    }
}
