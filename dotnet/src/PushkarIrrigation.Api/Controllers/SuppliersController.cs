using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of the suppliers_router half of app/routers/purchases.py.</summary>
[ApiController]
[Route("api/suppliers")]
public class SuppliersController(AppDbContext db) : ControllerBase
{
    private static SupplierOut ToDto(Supplier s) =>
        new(s.Id, s.Name, s.Mobile, s.Gstin, s.Address, s.State, s.ContactPerson);

    [HttpGet]
    public async Task<List<SupplierOut>> List(string? search)
    {
        var query = db.Suppliers.AsQueryable();
        if (!string.IsNullOrWhiteSpace(search))
            query = query.Where(s => s.Name.Contains(search));
        var suppliers = await query.OrderBy(s => s.Name).ToListAsync();
        return suppliers.Select(ToDto).ToList();
    }

    [HttpPost]
    public async Task<SupplierOut> Create(SupplierIn payload)
    {
        var supplier = new Supplier
        {
            Name = payload.Name,
            Mobile = payload.Mobile,
            Gstin = payload.Gstin,
            Address = payload.Address,
            State = payload.State,
            ContactPerson = payload.ContactPerson,
        };
        db.Suppliers.Add(supplier);
        await db.SaveChangesAsync();
        return ToDto(supplier);
    }
}
