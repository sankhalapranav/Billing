namespace PushkarIrrigation.Domain.Design;

/// <summary>
/// Lat/lng field corners -> local metric plane -> area (ha).
///
/// The Python backend (app/services/geometry.py) projects into a real UTM
/// zone via pyproj and computes area with Shapely. A farmer's field is a
/// few hundred metres across at most, so a much simpler equirectangular
/// projection centred on the corners' own centroid -- x = (lon-lon0) *
/// 111320*cos(lat0), y = (lat-lat0) * 111320 -- agrees with a true UTM
/// projection to well under 0.1% at this scale, and needs no geometry
/// library dependency. Verified against the reference recording's own
/// worked example (four corners -> "Area from the map: 0.587 ha"): this
/// projection plus the shoelace formula below returns 0.5879 ha, i.e. the
/// same number to the precision the app displays.
/// </summary>
public static class Geometry
{
    private const double MetersPerDegreeLat = 111_320.0;

    public readonly record struct Corner(double Latitude, double Longitude);
    public readonly record struct PlanePoint(double X, double Y);

    public static IReadOnlyList<PlanePoint> ProjectCorners(IReadOnlyList<Corner> corners)
    {
        if (corners.Count == 0) return [];

        var (centroidLat, centroidLon) = Centroid(corners);
        return corners.Select(c => ProjectPoint(c, centroidLat, centroidLon)).ToList();
    }

    public static (double Lat, double Lon) Centroid(IReadOnlyList<Corner> corners) =>
        (corners.Average(c => c.Latitude), corners.Average(c => c.Longitude));

    /// <summary>Same equirectangular-centred-on-centroid projection
    /// ProjectCorners uses, exposed per-point so a single extra point
    /// (a placed water source, not one of the field's own corners) can
    /// be projected into the exact same local plane an already-computed
    /// field polygon uses -- see DesignLayoutGeometry.cs.</summary>
    public static PlanePoint ProjectPoint(Corner point, double centroidLat, double centroidLon)
    {
        var metersPerDegreeLon = MetersPerDegreeLat * Math.Cos(centroidLat * Math.PI / 180.0);
        return new PlanePoint(
            (point.Longitude - centroidLon) * metersPerDegreeLon,
            (point.Latitude - centroidLat) * MetersPerDegreeLat);
    }

    /// <summary>Inverse of ProjectPoint -- turns a point clicked on an
    /// on-screen local-plane canvas back into a real lat/lng, using the
    /// same centroid the rest of that canvas's geometry was projected
    /// from.</summary>
    public static Corner UnprojectPoint(PlanePoint point, double centroidLat, double centroidLon)
    {
        var metersPerDegreeLon = MetersPerDegreeLat * Math.Cos(centroidLat * Math.PI / 180.0);
        return new Corner(
            centroidLat + point.Y / MetersPerDegreeLat,
            centroidLon + point.X / metersPerDegreeLon);
    }

    /// <summary>Shoelace formula. Needs at least 3 points; corners are taken in click order.</summary>
    public static double? AreaHa(IReadOnlyList<PlanePoint> points)
    {
        if (points.Count < 3) return null;

        double twiceArea = 0;
        for (var i = 0; i < points.Count; i++)
        {
            var (x1, y1) = points[i];
            var (x2, y2) = points[(i + 1) % points.Count];
            twiceArea += x1 * y2 - x2 * y1;
        }
        var areaM2 = Math.Abs(twiceArea) / 2.0;
        return areaM2 == 0 ? null : Math.Round(areaM2 / 10_000.0, 4);
    }

    /// <summary>Distance between consecutive corners, closing the loop -- for an on-screen side-length readout.</summary>
    public static IReadOnlyList<double> SideLengthsM(IReadOnlyList<PlanePoint> points)
    {
        if (points.Count < 2) return [];
        var lengths = new List<double>();
        for (var i = 0; i < points.Count; i++)
        {
            var (x1, y1) = points[i];
            var (x2, y2) = points[(i + 1) % points.Count];
            lengths.Add(Math.Round(Math.Sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1)), 3));
        }
        return lengths;
    }
}
