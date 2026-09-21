using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Design;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/land_parcels.py's create/get/update, corner
/// geometry (PUT .../corners, GET .../geometry), and the 7/12 PDF
/// upload (POST .../seven-twelve) -- a real file on disk, same as
/// Python's own UploadFile + shutil.copyfileobj, with the parcel's
/// SevenTwelvePdfPath updated to point at it.
///
/// One addition beyond a straight port: `List(farmerId)`. Python has
/// no "list parcels for a farmer" endpoint at all -- its own frontend
/// always knows a parcel's id already (created inline during the
/// Farmer Filing wizard this port hasn't built). This port's
/// SchemeFiles screens need a way to offer a farmer's existing
/// parcels in a picker, so this is a genuinely new, small, honestly-
/// scoped endpoint, not a copy of something Python has.
/// </summary>
[ApiController]
[Route("api/land-parcels")]
public class LandParcelsController(AppDbContext db) : ControllerBase
{
    private static LandParcelOut ToDto(LandParcel p) => new(
        p.Id, p.FarmerId, p.DistrictId, p.TalukaId, p.VillageId, p.Shivar,
        p.SurveyGatNo, p.Subdivision, p.Area712Ha, p.AreaMapHa, p.JointHolding
    );

    [HttpGet]
    public async Task<List<LandParcelOut>> List(int? farmerId)
    {
        var query = db.LandParcels.AsQueryable();
        if (farmerId is not null) query = query.Where(p => p.FarmerId == farmerId);
        var parcels = await query.OrderByDescending(p => p.Id).ToListAsync();
        return parcels.Select(ToDto).ToList();
    }

    [HttpGet("{id:int}")]
    public async Task<ActionResult<LandParcelOut>> Get(int id)
    {
        var parcel = await db.LandParcels.FindAsync(id);
        return parcel is null ? NotFound("Land parcel not found") : ToDto(parcel);
    }

    [HttpPost]
    public async Task<ActionResult<LandParcelOut>> Create(LandParcelIn payload)
    {
        var farmer = await db.Farmers.FindAsync(payload.FarmerId);
        if (farmer is null) return NotFound("Farmer not found");

        var parcel = new LandParcel
        {
            FarmerId = payload.FarmerId,
            DistrictId = payload.DistrictId,
            TalukaId = payload.TalukaId,
            VillageId = payload.VillageId,
            Shivar = payload.Shivar,
            SurveyGatNo = payload.SurveyGatNo,
            Subdivision = payload.Subdivision,
            Area712Ha = payload.Area712Ha,
            AreaMapHa = payload.AreaMapHa,
            JointHolding = payload.JointHolding,
        };
        db.LandParcels.Add(parcel);
        await db.SaveChangesAsync();
        return ToDto(parcel);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<LandParcelOut>> Update(int id, LandParcelIn payload)
    {
        var parcel = await db.LandParcels.FindAsync(id);
        if (parcel is null) return NotFound("Land parcel not found");

        parcel.DistrictId = payload.DistrictId;
        parcel.TalukaId = payload.TalukaId;
        parcel.VillageId = payload.VillageId;
        parcel.Shivar = payload.Shivar;
        parcel.SurveyGatNo = payload.SurveyGatNo;
        parcel.Subdivision = payload.Subdivision;
        parcel.Area712Ha = payload.Area712Ha;
        parcel.AreaMapHa = payload.AreaMapHa;
        parcel.JointHolding = payload.JointHolding;
        await db.SaveChangesAsync();
        return ToDto(parcel);
    }

    /// <summary>
    /// Replaces the parcel's full corner list (click order = list order)
    /// and recomputes AreaMapHa from it, same as the reference app's
    /// "Use this as the plot area" step -- the map UI always sends the
    /// complete current set of corners, never a partial patch.
    /// </summary>
    [HttpPut("{id:int}/corners")]
    public async Task<ActionResult<List<LandParcelCornerOut>>> SetCorners(int id, List<LandParcelCornerIn> corners)
    {
        var parcel = await db.LandParcels.Include(p => p.Corners).FirstOrDefaultAsync(p => p.Id == id);
        if (parcel is null) return NotFound("Land parcel not found");

        db.LandParcelCorners.RemoveRange(parcel.Corners);
        parcel.Corners = corners.Select((c, i) => new LandParcelCorner
        {
            LandParcelId = id,
            Corner = c.Corner,
            Latitude = c.Latitude,
            Longitude = c.Longitude,
            Sequence = i,
        }).ToList();

        var points = Geometry.ProjectCorners(corners.Select(c => new Geometry.Corner(c.Latitude, c.Longitude)).ToList());
        parcel.AreaMapHa = Geometry.AreaHa(points);

        await db.SaveChangesAsync();
        return parcel.Corners.Select(c => new LandParcelCornerOut(c.Id, c.Corner, c.Latitude, c.Longitude, c.Sequence)).ToList();
    }

    [HttpGet("{id:int}/geometry")]
    public async Task<ActionResult<LandParcelGeometryOut>> GetGeometry(int id)
    {
        var parcel = await db.LandParcels.Include(p => p.Corners).FirstOrDefaultAsync(p => p.Id == id);
        if (parcel is null) return NotFound("Land parcel not found");

        var ordered = parcel.Corners.OrderBy(c => c.Sequence).ToList();
        var points = Geometry.ProjectCorners(ordered.Select(c => new Geometry.Corner(c.Latitude, c.Longitude)).ToList());

        return new LandParcelGeometryOut(Geometry.AreaHa(points), Geometry.SideLengthsM(points).ToList());
    }

    [HttpPost("{id:int}/seven-twelve")]
    public async Task<ActionResult<object>> UploadSevenTwelve(int id, IFormFile file)
    {
        var parcel = await db.LandParcels.FindAsync(id);
        if (parcel is null) return NotFound("Land parcel not found");

        var dest = Path.Combine(UploadPaths.EnsureDirectory(), $"parcel_{id}_712_{file.FileName}");
        await using (var stream = System.IO.File.Create(dest))
            await file.CopyToAsync(stream);

        parcel.SevenTwelvePdfPath = dest;
        await db.SaveChangesAsync();
        return new { filePath = dest };
    }
}
