using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Design;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/designs.py's create-or-replace-design and
/// recalculate endpoints -- generate_design's polygon-clipping half
/// (individual lateral/submain line geometry, for the printable
/// schematic) is not ported; see Design.cs's own doc comment and
/// PORT_STATUS.md. Recalculate here only produces the area/spacing
/// numbers (Suggested Lateral, Estimated Plants/Drippers), which is
/// everything the Material List needs.
/// </summary>
[ApiController]
[Route("api")]
public class DesignsController(AppDbContext db) : ControllerBase
{
    private static DesignOut ToDto(Design d) => new(
        d.Id, d.SchemeFileId, d.OrientationMode, d.ScaleCmToM, d.SubmainCount, d.SubmainDirection,
        d.LateralMaxLengthM, d.ControlValveCount, d.FlushValveCount, d.Status,
        d.SuggestedLateralLengthM, d.EstimatedPlants, d.EstimatedDrippers,
        d.WaterSourceLatitude, d.WaterSourceLongitude
    );

    [HttpGet("scheme-files/{fileId:int}/design")]
    public async Task<ActionResult<DesignOut>> Get(int fileId)
    {
        var design = await db.Designs.FirstOrDefaultAsync(d => d.SchemeFileId == fileId);
        return design is null ? NotFound("No design created for this file yet") : ToDto(design);
    }

    [HttpPost("scheme-files/{fileId:int}/design")]
    public async Task<ActionResult<DesignOut>> CreateOrReplace(int fileId, DesignIn payload)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(fileId);
        if (schemeFile is null) return NotFound("Scheme file not found");

        var design = await db.Designs.FirstOrDefaultAsync(d => d.SchemeFileId == fileId);
        if (design is null)
        {
            design = new Design { SchemeFileId = fileId };
            db.Designs.Add(design);
        }

        design.OrientationMode = payload.OrientationMode;
        design.ScaleCmToM = payload.ScaleCmToM;
        design.SubmainCount = payload.SubmainCount;
        design.SubmainDirection = payload.SubmainDirection;
        design.LateralMaxLengthM = payload.LateralMaxLengthM;
        design.ControlValveCount = payload.ControlValveCount;
        design.FlushValveCount = payload.FlushValveCount;
        if (payload.WaterSourceLatitude is not null) design.WaterSourceLatitude = payload.WaterSourceLatitude;
        if (payload.WaterSourceLongitude is not null) design.WaterSourceLongitude = payload.WaterSourceLongitude;

        await db.SaveChangesAsync();
        return ToDto(design);
    }

    /// <summary>
    /// Area comes from the field's own marked corners when there are
    /// any (LandParcel.AreaMapHa, "Area from the map"), falling back to
    /// the typed Drip Installation Area on the scheme file -- same
    /// precedence the reference recording shows (the map figure is what
    /// drives the recompute once it exists).
    /// </summary>
    [HttpPost("designs/{designId:int}/recalculate")]
    public async Task<ActionResult<DesignSummaryOut>> Recalculate(int designId)
    {
        var design = await db.Designs.FindAsync(designId);
        if (design is null) return NotFound("Design not found");

        var schemeFile = await db.SchemeFiles.FindAsync(design.SchemeFileId);
        if (schemeFile is null) return NotFound("Scheme file not found");

        if (schemeFile.RowSpacingM is not (> 0) || schemeFile.PlantSpacingM is not (> 0))
            return BadRequest("Row spacing and plant spacing must be set first.");

        double? areaHa = schemeFile.IrrigationAreaHa;
        if (schemeFile.LandParcelId is int parcelId)
        {
            var parcel = await db.LandParcels.FindAsync(parcelId);
            if (parcel?.AreaMapHa is > 0) areaHa = parcel.AreaMapHa;
        }
        if (areaHa is not (> 0))
            return BadRequest("Set the Drip Installation Area (ha) first, or mark the field's corners on the map.");

        var summary = DesignEngine.ComputeSummary(areaHa.Value, schemeFile.RowSpacingM!.Value, schemeFile.PlantSpacingM!.Value);

        design.SuggestedLateralLengthM = summary.SuggestedLateralLengthM;
        design.EstimatedPlants = summary.EstimatedPlants;
        design.EstimatedDrippers = summary.EstimatedDrippers;
        design.Status = "generated";
        await db.SaveChangesAsync();

        return new DesignSummaryOut(areaHa.Value, summary.SuggestedLateralLengthM, summary.EstimatedPlants, summary.EstimatedDrippers);
    }
}
