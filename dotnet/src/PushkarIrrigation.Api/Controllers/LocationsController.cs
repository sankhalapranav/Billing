using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/locations.py. The bulk-seeded District/Taluka/
/// Village master (see SeedData's own location-seeding doc comment)
/// only covers a starter subset of Maharashtra -- the POST endpoints
/// here are a real get-or-create, upgrading an existing row's
/// placeholder Marathi spelling in place (LocationUpsert.cs) rather
/// than either duplicating the row or silently doing nothing when the
/// operator later supplies the real name_mr for a name_en that already
/// exists.
/// </summary>
[ApiController]
[Route("api/locations")]
public class LocationsController(AppDbContext db) : ControllerBase
{
    [HttpGet("districts")]
    public async Task<List<DistrictOut>> ListDistricts() =>
        await db.Districts.OrderBy(d => d.NameEn)
            .Select(d => new DistrictOut(d.Id, d.NameMr, d.NameEn)).ToListAsync();

    [HttpGet("talukas")]
    public async Task<List<TalukaOut>> ListTalukas(int districtId) =>
        await db.Talukas.Where(t => t.DistrictId == districtId).OrderBy(t => t.NameEn)
            .Select(t => new TalukaOut(t.Id, t.DistrictId, t.NameMr, t.NameEn)).ToListAsync();

    [HttpGet("villages")]
    public async Task<List<VillageOut>> ListVillages(int talukaId) =>
        await db.Villages.Where(v => v.TalukaId == talukaId).OrderBy(v => v.NameEn)
            .Select(v => new VillageOut(v.Id, v.TalukaId, v.NameMr, v.NameEn)).ToListAsync();

    [HttpPost("districts")]
    public async Task<DistrictOut> CreateDistrict(DistrictCreateIn payload)
    {
        var district = await LocationUpsert.UpsertDistrict(db, payload.NameEn, payload.NameMr);
        return new DistrictOut(district.Id, district.NameMr, district.NameEn);
    }

    [HttpPost("talukas")]
    public async Task<ActionResult<TalukaOut>> CreateTaluka(TalukaCreateIn payload)
    {
        var taluka = await LocationUpsert.UpsertTaluka(db, payload.DistrictId, payload.NameEn, payload.NameMr);
        if (taluka is null) return NotFound("District not found");
        return new TalukaOut(taluka.Id, taluka.DistrictId, taluka.NameMr, taluka.NameEn);
    }

    [HttpPost("villages")]
    public async Task<ActionResult<VillageOut>> CreateVillage(VillageCreateIn payload)
    {
        var village = await LocationUpsert.UpsertVillage(db, payload.TalukaId, payload.NameEn, payload.NameMr);
        if (village is null) return NotFound("Taluka not found");
        return new VillageOut(village.Id, village.TalukaId, village.NameMr, village.NameEn);
    }
}
