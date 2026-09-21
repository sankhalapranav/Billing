using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Design;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/boq.py: a scheme file's editable Material List
/// (BoqItem rows, split Fixed Cost / PVC Fittings), plus the two ways the
/// reference recording fills it automatically -- from the dealer's own
/// area lookup table (no map needed) and from the design engine's
/// calculated counts (needs a recalculated Design first).
///
/// FromAreaLookup auto-links Pipe/Control Ball Valve/Flush Valve rows to
/// a real catalog Product via CatalogMatcher (same exact-match rule
/// QuotationsController.MaterialsByArea already uses), since
/// PipeLookup.Result carries a real millimetre size for each of those --
/// Lateral stays unlinked (no honest dripper-class size to match on,
/// same reasoning as MaterialsByArea's own Lateral line). UseCalculated
/// (the design-engine path) still comes back with RatePaise=0/ProductId
/// null for every row -- Design has no pipe/valve size fields at all
/// (see Design.cs's own doc comment), so there's no honest size to match
/// on there either; auto-linking without one would mean guessing, not
/// matching.
/// </summary>
[ApiController]
[Route("api/scheme-files/{fileId:int}/boq")]
public class BoqController(AppDbContext db) : ControllerBase
{
    private static BoqItemOut ToDto(BoqItem b) => new(
        b.Id, b.SchemeFileId, b.DesignId, b.ProductId, b.Name, b.BatchNo, b.CmlNo, b.SizeSpec,
        b.Quantity, b.Unit, b.GovtRatePaise, b.RatePaise, b.AmountPaise, b.Section, b.SortOrder
    );

    [HttpGet]
    public async Task<List<BoqItemOut>> Get(int fileId)
    {
        var items = await db.BoqItems.Where(b => b.SchemeFileId == fileId)
            .OrderBy(b => b.Section).ThenBy(b => b.SortOrder).ToListAsync();
        return items.Select(ToDto).ToList();
    }

    [HttpPut]
    public async Task<ActionResult<List<BoqItemOut>>> Replace(int fileId, List<BoqItemIn> items)
    {
        if (await db.SchemeFiles.FindAsync(fileId) is null) return NotFound("Scheme file not found");

        db.BoqItems.RemoveRange(db.BoqItems.Where(b => b.SchemeFileId == fileId));
        var rows = items.Select(i => new BoqItem
        {
            SchemeFileId = fileId,
            ProductId = i.ProductId,
            Name = i.Name,
            BatchNo = i.BatchNo,
            CmlNo = i.CmlNo,
            SizeSpec = i.SizeSpec,
            Quantity = i.Quantity,
            Unit = i.Unit,
            GovtRatePaise = i.GovtRatePaise,
            RatePaise = i.RatePaise,
            AmountPaise = (long)Math.Round(i.Quantity * i.RatePaise),
            Section = i.Section,
            SortOrder = i.SortOrder,
        }).ToList();
        db.BoqItems.AddRange(rows);
        await db.SaveChangesAsync();
        return rows.Select(ToDto).ToList();
    }

    /// <summary>
    /// Fills the Fixed Cost pipe/lateral/valve rows straight from Area
    /// (ha) + a lateral spacing choice -- no field polygon required.
    /// Existing PVC Fittings rows are left untouched, same as the Python
    /// original.
    /// </summary>
    [HttpPost("from-area-lookup")]
    public async Task<ActionResult<List<BoqItemOut>>> FromAreaLookup(int fileId, string lateralSpacing)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(fileId);
        if (schemeFile is null) return NotFound("Scheme file not found");

        var areaHa = schemeFile.IrrigationAreaHa;
        if (schemeFile.LandParcelId is int parcelId)
        {
            var parcel = await db.LandParcels.FindAsync(parcelId);
            if (parcel?.AreaMapHa is > 0) areaHa = parcel.AreaMapHa;
        }
        if (areaHa is not (> 0)) return BadRequest("Set the Drip Installation Area (ha) first.");

        PipeLookup.Result lookup;
        try
        {
            lookup = PipeLookup.Lookup(areaHa.Value, lateralSpacing);
        }
        catch (ArgumentException e)
        {
            return BadRequest(e.Message);
        }

        db.BoqItems.RemoveRange(db.BoqItems.Where(b => b.SchemeFileId == fileId && b.Section == "fixed_cost"));

        var sortOrder = 0;
        var rows = new List<BoqItem>();
        foreach (var line in BoqEngine.SuggestFromPipeLookup(lookup))
        {
            var product = line.CatalogCategory is not null
                ? await CatalogMatcher.FindProductAsync(db, line.CatalogCategory, line.CatalogSize!)
                : null;
            var ratePaise = product?.DefaultRatePaise ?? 0;
            rows.Add(new BoqItem
            {
                SchemeFileId = fileId,
                ProductId = product?.Id,
                Name = line.CategoryName,
                SizeSpec = line.CatalogSize,
                Quantity = line.Quantity,
                Unit = line.Unit,
                GovtRatePaise = product?.GovtRatePaise,
                RatePaise = ratePaise,
                AmountPaise = (long)Math.Round(line.Quantity * ratePaise),
                Section = line.Section,
                SortOrder = sortOrder++,
            });
        }
        db.BoqItems.AddRange(rows);
        await db.SaveChangesAsync();
        return await Get(fileId);
    }

    /// <summary>
    /// Fills the whole Material List (Fixed Cost + PVC Fittings) from the
    /// scheme file's own Design -- it must have been recalculated first
    /// (POST .../design then .../recalculate), same precondition the
    /// Python original enforces.
    /// </summary>
    [HttpPost("use-calculated")]
    public async Task<ActionResult<List<BoqItemOut>>> UseCalculated(int fileId)
    {
        if (await db.SchemeFiles.FindAsync(fileId) is null) return NotFound("Scheme file not found");

        var design = await db.Designs.FirstOrDefaultAsync(d => d.SchemeFileId == fileId);
        if (design?.SuggestedLateralLengthM is null)
            return BadRequest("No design generated yet for this file.");

        var takeoffCount = DesignEngine.EstimateTakeoffCount(design.SuggestedLateralLengthM.Value, design.LateralMaxLengthM);
        var suggestions = BoqEngine.SuggestFromDesign(
            totalLateralLengthM: design.SuggestedLateralLengthM.Value,
            submainLengthM: 0,
            mainlineLengthM: 0,
            controlValveCount: design.ControlValveCount,
            flushValveCount: design.FlushValveCount,
            takeoffCount: takeoffCount
        );

        db.BoqItems.RemoveRange(db.BoqItems.Where(b => b.SchemeFileId == fileId));
        var rows = suggestions.Select((s, i) => new BoqItem
        {
            SchemeFileId = fileId,
            DesignId = design.Id,
            Name = s.CategoryName,
            Quantity = s.Quantity,
            Unit = s.Unit,
            Section = s.Section,
            SortOrder = i,
        }).ToList();
        db.BoqItems.AddRange(rows);
        await db.SaveChangesAsync();
        return rows.Select(ToDto).ToList();
    }
}
