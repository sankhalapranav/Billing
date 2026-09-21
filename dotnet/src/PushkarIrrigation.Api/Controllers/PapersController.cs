using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Pdf;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/papers.py -- GET .../papers/all and
/// GET .../papers/{paper_type}. Python returns HTML for in-browser
/// printing; this returns a QuestPDF-rendered PDF directly, the same
/// convention this port already uses for Quotation/Tax Invoice
/// (Python's own HTML-print route for those has no .NET equivalent
/// either -- a PDF download is strictly more useful for a desktop app
/// with no browser print dialog to hook into). Only Annexure 5/6/7 are
/// served here -- Python's render_tax_invoice (the BOQ-item-driven,
/// bilingual variant used inside the Papers bundle) isn't ported; the
/// Tax Invoice PDF for a real, billed Invoice already exists on the
/// Invoices page and covers the same practical need once a scheme file
/// reaches that stage.
/// </summary>
[ApiController]
[Route("api/scheme-files/{fileId:int}/papers")]
public class PapersController(AppDbContext db) : ControllerBase
{
    private static readonly string[] AllPaperTypes = ["annexure-6", "annexure-5", "annexure-7"];

    private async Task<PaperContext?> BuildContextAsync(int fileId)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(fileId);
        if (schemeFile is null) return null;

        var farmer = await db.Farmers.FindAsync(schemeFile.FarmerId);
        var parcel = schemeFile.LandParcelId is int parcelId
            ? await db.LandParcels.Include(p => p.Corners).FirstOrDefaultAsync(p => p.Id == parcelId)
            : null;
        var crop = schemeFile.CropId is int cropId ? await db.Crops.FindAsync(cropId) : null;
        var company = schemeFile.ManufacturingCompanyId is int companyId
            ? await db.ManufacturingCompanies.FindAsync(companyId)
            : null;
        var design = await db.Designs.FirstOrDefaultAsync(d => d.SchemeFileId == fileId);
        var scheme = await db.Schemes.FindAsync(schemeFile.SchemeId);

        string? villageName = null, talukaName = null, districtName = null;
        if (parcel is not null)
        {
            if (parcel.VillageId is int villageId) villageName = (await db.Villages.FindAsync(villageId))?.NameEn;
            if (parcel.TalukaId is int talukaId) talukaName = (await db.Talukas.FindAsync(talukaId))?.NameEn;
            if (parcel.DistrictId is int districtId) districtName = (await db.Districts.FindAsync(districtId))?.NameEn;
        }
        villageName ??= farmer?.Address;

        async Task<string> BoqQtyAsync(string name)
        {
            var item = await db.BoqItems.FirstOrDefaultAsync(b => b.SchemeFileId == fileId && b.Name == name);
            return item is null ? "-" : item.Quantity.ToString("0.####");
        }

        return new PaperContext(
            schemeFile, farmer, parcel, crop, company, design,
            SchemeNameMr: scheme?.NameMr,
            VillageName: villageName, TalukaName: talukaName, DistrictName: districtName,
            ControlValveQty: await BoqQtyAsync("Control Ball Valve"),
            FlushValveQty: await BoqQtyAsync("Flush Valve")
        );
    }

    [HttpGet("all")]
    public async Task<IActionResult> All(int fileId)
    {
        var ctx = await BuildContextAsync(fileId);
        if (ctx is null) return NotFound("Scheme file not found");
        var bytes = AnnexureDocuments.Generate(ctx, AllPaperTypes);
        return File(bytes, "application/pdf", $"papers-{ctx.SchemeFile.FileNumber.Replace('/', '-')}.pdf");
    }

    [HttpGet("{paperType}")]
    public async Task<IActionResult> Single(int fileId, string paperType)
    {
        if (paperType is not ("annexure-5" or "annexure-6" or "annexure-7"))
            return NotFound("Unknown paper type");

        var ctx = await BuildContextAsync(fileId);
        if (ctx is null) return NotFound("Scheme file not found");
        var bytes = AnnexureDocuments.Generate(ctx, [paperType]);
        return File(bytes, "application/pdf", $"{paperType}-{ctx.SchemeFile.FileNumber.Replace('/', '-')}.pdf");
    }
}
