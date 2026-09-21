using DesignEntity = PushkarIrrigation.Domain.Entities.Design;

namespace PushkarIrrigation.Domain.Design;

/// <summary>
/// Pure layout-geometry math shared between the new interactive drip
/// layout canvas (PushkarIrrigation.Maui's DesignCanvas.razor) and
/// AnnexureDocuments.BuildFieldSchematicSvg's own water-source lookup --
/// genuinely new, not a Python port (neither backend has ever drawn
/// individual submain/valve *positions*, only a submain *count* -- see
/// DesignEngine.cs's own doc comment on why real polygon-clipped
/// lateral/submain geometry was deliberately not ported). Deliberately
/// simple, deterministic placement rules, not a real hydraulic layout
/// solver: submain lines evenly spaced across the field's own
/// bounding box (same convention the schematic already uses), control
/// valves along the inlet edge (one per submain's own main-line
/// connection point), flush valves at each submain's far end.
/// </summary>
public static class DesignLayoutGeometry
{
    public readonly record struct Bounds(double MinX, double MaxX, double MinY, double MaxY)
    {
        public double Width => MaxX - MinX;
        public double Height => MaxY - MinY;
    }

    public readonly record struct Line(Geometry.PlanePoint Start, Geometry.PlanePoint End);

    public static Bounds FieldBounds(IReadOnlyList<Geometry.PlanePoint> points) => new(
        MinX: points.Min(p => p.X), MaxX: points.Max(p => p.X),
        MinY: points.Min(p => p.Y), MaxY: points.Max(p => p.Y)
    );

    /// <summary>Evenly-spaced submain lines across the bounding box --
    /// vertical (north-south) lines for "vertical" direction, horizontal
    /// (east-west) for "horizontal", same two values Design.
    /// SubmainDirection has always accepted.</summary>
    public static List<Line> SubmainLines(Bounds bounds, int submainCount, string direction)
    {
        var count = Math.Max(submainCount, 1);
        var lines = new List<Line>(count);
        var vertical = direction != "horizontal";

        for (var i = 0; i < count; i++)
        {
            if (vertical)
            {
                var x = bounds.MinX + bounds.Width * (i + 1) / (double)(count + 1);
                lines.Add(new Line(new Geometry.PlanePoint(x, bounds.MinY), new Geometry.PlanePoint(x, bounds.MaxY)));
            }
            else
            {
                var y = bounds.MinY + bounds.Height * (i + 1) / (double)(count + 1);
                lines.Add(new Line(new Geometry.PlanePoint(bounds.MinX, y), new Geometry.PlanePoint(bounds.MaxX, y)));
            }
        }
        return lines;
    }

    /// <summary>One control valve at each submain line's own inlet end
    /// (the end nearer the water source's own bounding-box corner --
    /// MinY for a vertical submain, MinX for a horizontal one) -- capped
    /// to ControlValveCount so a dealer that's typed a smaller count
    /// than SubmainCount still sees exactly that many markers, not one
    /// per submain regardless.</summary>
    public static List<Geometry.PlanePoint> ControlValveMarkers(List<Line> submainLines, int controlValveCount) =>
        submainLines.Take(Math.Max(controlValveCount, 0)).Select(l => l.Start).ToList();

    /// <summary>One flush valve at each submain line's own far end,
    /// same capping rule as ControlValveMarkers.</summary>
    public static List<Geometry.PlanePoint> FlushValveMarkers(List<Line> submainLines, int flushValveCount) =>
        submainLines.Take(Math.Max(flushValveCount, 0)).Select(l => l.End).ToList();

    /// <summary>The water source's own real position when
    /// Design.WaterSourceLatitude/Longitude are set (projected into the
    /// exact same local plane the field's own corners were projected
    /// into, via the same centroid), else the bounding-box's bottom-left
    /// corner -- the same fixed approximation
    /// AnnexureDocuments.BuildFieldSchematicSvg has always used, so a
    /// filing that's never placed a real water source renders
    /// identically to before this feature existed.</summary>
    public static Geometry.PlanePoint WaterSourcePoint(
        Bounds bounds, IReadOnlyList<Geometry.Corner> corners, double? waterSourceLatitude, double? waterSourceLongitude)
    {
        if (waterSourceLatitude is double lat && waterSourceLongitude is double lon && corners.Count > 0)
        {
            var (centroidLat, centroidLon) = Geometry.Centroid(corners);
            return Geometry.ProjectPoint(new Geometry.Corner(lat, lon), centroidLat, centroidLon);
        }
        return new Geometry.PlanePoint(bounds.MinX, bounds.MinY);
    }

    public static Geometry.PlanePoint WaterSourcePoint(Bounds bounds, IReadOnlyList<Geometry.Corner> corners, DesignEntity? design) =>
        WaterSourcePoint(bounds, corners, design?.WaterSourceLatitude, design?.WaterSourceLongitude);
}
