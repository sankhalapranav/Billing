using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// CRUD for the interactive "ग्राफ आराखडा" canvas (FieldPlotCanvas
/// razor component, see FieldPlot.cs's own doc comment for the data
/// model this sits on). Shared between the canvas page and
/// FieldLayoutDocument.cs's PDF export, same "one copy of the logic"
/// convention as DeliveryChallanLedger/PaymentLedger.
/// </summary>
public static class FieldPlotLedger
{
    /// <summary>Plot 1 through a SchemeFile's first-ever save: before
    /// any FieldPlot row exists, this synthesizes one in memory (never
    /// persisted here) from the SchemeFile's own legacy
    /// RowSpacingM/PlantSpacingM/PlotLengthM/PlotWidthM/CropId fields --
    /// see FieldPlot.cs's own doc comment for why. Every other missing
    /// plot number (2-6, or plot 1 once SchemeFile carries no legacy
    /// data either) comes back as a fresh blank plot with Id 0, which
    /// SaveAsync below turns into a real row on first save.</summary>
    public static async Task<FieldPlot> GetOrInitAsync(AppDbContext db, int schemeFileId, int plotNumber)
    {
        var existing = await db.FieldPlots
            .Include(p => p.Elements)
            .FirstOrDefaultAsync(p => p.SchemeFileId == schemeFileId && p.PlotNumber == plotNumber);
        if (existing is not null) return existing;

        var plot = new FieldPlot { SchemeFileId = schemeFileId, PlotNumber = plotNumber };

        if (plotNumber == 1)
        {
            var file = await db.SchemeFiles.FindAsync(schemeFileId);
            if (file is not null)
            {
                plot.CropId = file.CropId;
                plot.RowSpacingM = file.RowSpacingM;
                plot.PlantSpacingM = file.PlantSpacingM;
                plot.LengthM = file.PlotLengthM;
                plot.WidthM = file.PlotWidthM;
            }

            if (file?.LandParcelId is int landParcelId)
            {
                var parcel = await db.LandParcels.FindAsync(landParcelId);
                plot.GroupNo = parcel?.SurveyGatNo;
            }
        }

        return plot;
    }

    /// <summary>Which of Plot 1-6 already have a saved row -- drives
    /// which tab labels the canvas page bolds, without loading every
    /// plot's full element list just to light up a tab.</summary>
    public static async Task<HashSet<int>> SavedPlotNumbersAsync(AppDbContext db, int schemeFileId) =>
        (await db.FieldPlots.Where(p => p.SchemeFileId == schemeFileId).Select(p => p.PlotNumber).ToListAsync()).ToHashSet();

    /// <summary>Full-replace save: the canvas always holds the complete
    /// current element list client-side (nothing streams in
    /// incrementally), so persisting is simplest as "delete this plot's
    /// old elements, insert the new list" rather than a diff -- same
    /// shape QuotationItem/BoqItem editors in this app already use for
    /// their own line-item lists.</summary>
    public static async Task<FieldPlot> SaveAsync(AppDbContext db, FieldPlot plot, List<FieldPlotElement> elements)
    {
        if (plot.Id == 0)
        {
            db.FieldPlots.Add(plot);
            await db.SaveChangesAsync();
        }
        else
        {
            var existing = await db.FieldPlots.FindAsync(plot.Id);
            if (existing is null) throw new InvalidOperationException("Field plot not found");

            existing.GroupNo = plot.GroupNo;
            existing.CropId = plot.CropId;
            existing.IrrigationType = plot.IrrigationType;
            existing.DrippersPerPlant = plot.DrippersPerPlant;
            existing.ScaleCmPerM = plot.ScaleCmPerM;
            existing.LateralDirection = plot.LateralDirection;
            existing.RowSpacingM = plot.RowSpacingM;
            existing.PlantSpacingM = plot.PlantSpacingM;
            existing.LengthM = plot.LengthM;
            existing.WidthM = plot.WidthM;
            existing.RotationDeg = plot.RotationDeg;
            existing.IsLocked = plot.IsLocked;
            plot = existing;

            var oldElements = await db.FieldPlotElements.Where(e => e.FieldPlotId == plot.Id).ToListAsync();
            db.FieldPlotElements.RemoveRange(oldElements);
        }

        var sortOrder = 0;
        foreach (var element in elements)
        {
            element.Id = 0;
            element.FieldPlotId = plot.Id;
            element.SortOrder = sortOrder++;
            db.FieldPlotElements.Add(element);
        }

        await db.SaveChangesAsync();
        plot.Elements = elements;
        return plot;
    }
}
