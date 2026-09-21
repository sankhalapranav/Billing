using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Pdf;

namespace PushkarIrrigation.Data;

/// <summary>
/// The PaperContext-loading logic PapersController.BuildContextAsync
/// already had, extracted here so Wave H's auto-generated Annexure
/// 5/6/7 (see TaxInvoiceGate.cs) can build the same context from the
/// invoice-conversion flow without duplicating it a third time --
/// PapersController now calls this too. FarmerFiling.razor's own
/// SavePapersPdfAsync keeps its own copy for now (same MAUI-direct-DB
/// duplication convention already documented across this port, e.g.
/// QuotationsController.ConvertToInvoice / Quotations.razor's
/// DoConvertToInvoiceAsync) -- not touched here to avoid regressing a
/// working, already-tested feature outside this wave's scope.
/// </summary>
public static class PapersContextBuilder
{
    public static async Task<PaperContext?> BuildAsync(AppDbContext db, int schemeFileId)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) return null;

        var farmer = await db.Farmers.FindAsync(schemeFile.FarmerId);
        var parcel = schemeFile.LandParcelId is int parcelId
            ? await db.LandParcels.Include(p => p.Corners).FirstOrDefaultAsync(p => p.Id == parcelId)
            : null;
        var crop = schemeFile.CropId is int cropId ? await db.Crops.FindAsync(cropId) : null;
        var company = schemeFile.ManufacturingCompanyId is int companyId
            ? await db.ManufacturingCompanies.FindAsync(companyId)
            : null;
        var design = await db.Designs.FirstOrDefaultAsync(d => d.SchemeFileId == schemeFileId);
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
            var item = await db.BoqItems.FirstOrDefaultAsync(b => b.SchemeFileId == schemeFileId && b.Name == name);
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
}
