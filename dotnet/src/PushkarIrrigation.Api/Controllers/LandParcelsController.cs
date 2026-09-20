using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/land_parcels.py's create/get/update -- corner
/// geometry (PUT .../corners, GET .../geometry) and the 7/12 PDF
/// upload are deliberately not carried over yet, same reasoning as
/// every other file-upload/map-dependent deferral in this port (see
/// PORT_STATUS.md): the Leaflet map UI that would actually place
/// corners doesn't exist here yet either.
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
        p.Id, p.FarmerId, p.DistrictId, p.TalukaId, p.VillageId,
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
        parcel.SurveyGatNo = payload.SurveyGatNo;
        parcel.Subdivision = payload.Subdivision;
        parcel.Area712Ha = payload.Area712Ha;
        parcel.AreaMapHa = payload.AreaMapHa;
        parcel.JointHolding = payload.JointHolding;
        await db.SaveChangesAsync();
        return ToDto(parcel);
    }
}
