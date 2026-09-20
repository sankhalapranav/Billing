using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Minimal port of app/routers/farmers.py -- only what
/// Quotations needs to be end-to-end functional (create/list/get).
/// Land parcels, documents, and the full Farmer Files workflow are not
/// ported yet -- see PORT_STATUS.md.</summary>
[ApiController]
[Route("api/farmers")]
public class FarmersController(AppDbContext db) : ControllerBase
{
    private static FarmerOut ToDto(Farmer f) => new(
        f.Id, f.Name, f.Mobile, f.AltMobile, f.AadhaarNumber, f.FarmerIdentityNumber,
        f.Category, f.Address, f.DistrictId, f.TalukaId, f.VillageId
    );

    [HttpGet]
    public async Task<List<FarmerOut>> List() =>
        await db.Farmers.OrderBy(f => f.Name).Select(f => ToDto(f)).ToListAsync();

    [HttpGet("{id:int}")]
    public async Task<ActionResult<FarmerOut>> Get(int id)
    {
        var farmer = await db.Farmers.FindAsync(id);
        return farmer is null ? NotFound("Farmer not found") : ToDto(farmer);
    }

    [HttpPost]
    public async Task<FarmerOut> Create(FarmerIn payload)
    {
        var farmer = new Farmer
        {
            Name = payload.Name,
            Mobile = payload.Mobile,
            AltMobile = payload.AltMobile,
            AadhaarNumber = payload.AadhaarNumber,
            FarmerIdentityNumber = payload.FarmerIdentityNumber,
            Category = payload.Category,
            Address = payload.Address,
            DistrictId = payload.DistrictId,
            TalukaId = payload.TalukaId,
            VillageId = payload.VillageId,
        };
        db.Farmers.Add(farmer);
        await db.SaveChangesAsync();
        return ToDto(farmer);
    }
}
