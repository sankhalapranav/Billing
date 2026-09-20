using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// The read side is a port of app/routers/schemes.py's GET .../settings.
/// The PUT is new: the Python original never gained an edit endpoint for
/// SchemeSettings (SeedData/seed.py was the only writer), but the
/// reference recording's own Scheme Settings screen lets a dealer edit
/// HSN No./Financial Year/Jurisdiction/CGST/SGST directly, so this port
/// adds one rather than leaving the screen read-only.
/// </summary>
[ApiController]
[Route("api/schemes/{schemeId:int}/settings")]
public class SchemeSettingsController(AppDbContext db) : ControllerBase
{
    private static SchemeSettingsOut ToDto(SchemeSettings s) =>
        new(s.SchemeId, s.HsnNo, s.FinancialYear, s.JurisdictionTown, s.CgstPct, s.SgstPct);

    [HttpGet]
    public async Task<ActionResult<SchemeSettingsOut>> Get(int schemeId)
    {
        var settings = await db.SchemeSettings.FirstOrDefaultAsync(s => s.SchemeId == schemeId);
        if (settings is null) return NotFound("Scheme settings not found");
        return ToDto(settings);
    }

    [HttpPut]
    public async Task<ActionResult<SchemeSettingsOut>> Update(int schemeId, SchemeSettingsIn payload)
    {
        if (!await db.Schemes.AnyAsync(s => s.Id == schemeId)) return NotFound("Scheme not found");

        var settings = await db.SchemeSettings.FirstOrDefaultAsync(s => s.SchemeId == schemeId);
        if (settings is null)
        {
            settings = new SchemeSettings { SchemeId = schemeId };
            db.SchemeSettings.Add(settings);
        }

        settings.HsnNo = payload.HsnNo;
        settings.FinancialYear = payload.FinancialYear;
        settings.JurisdictionTown = payload.JurisdictionTown;
        settings.CgstPct = payload.CgstPct;
        settings.SgstPct = payload.SgstPct;
        await db.SaveChangesAsync();
        return ToDto(settings);
    }
}
