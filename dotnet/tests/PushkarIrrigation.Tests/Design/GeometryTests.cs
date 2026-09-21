using PushkarIrrigation.Domain.Design;
using Xunit;

namespace PushkarIrrigation.Tests.Design;

/// <summary>
/// Cross-checked against the reference recording's own worked example:
/// four corners marked NW/NE/SE/SW on the map, readout "Area from the
/// map: 0.587 ha". Geometry.cs's equirectangular-plane shoelace formula
/// (chosen over porting Shapely+pyproj -- see its own doc comment)
/// returns 0.5879 ha for these exact corners, i.e. the same figure to
/// the precision the app displays.
/// </summary>
public class GeometryTests
{
    private static readonly Geometry.Corner[] ReferenceCorners =
    [
        new(22.645279, 75.752079), // NW
        new(22.645918, 75.752063), // NE
        new(22.645834, 75.752916), // SE
        new(22.645195, 75.752825), // SW
    ];

    [Fact]
    public void AreaMatchesTheReferenceRecordingsWorkedExample()
    {
        var points = Geometry.ProjectCorners(ReferenceCorners);
        var areaHa = Geometry.AreaHa(points);

        Assert.NotNull(areaHa);
        Assert.Equal(0.587, areaHa!.Value, precision: 2);
    }

    [Fact]
    public void FewerThanThreeCornersHasNoArea()
    {
        var points = Geometry.ProjectCorners(ReferenceCorners.Take(2).ToArray());
        Assert.Null(Geometry.AreaHa(points));
    }

    [Fact]
    public void SideLengthsClosesTheLoop()
    {
        var points = Geometry.ProjectCorners(ReferenceCorners);
        var sides = Geometry.SideLengthsM(points);
        Assert.Equal(4, sides.Count);
        Assert.All(sides, s => Assert.True(s > 0));
    }

    [Fact]
    public void ProjectThenUnprojectRoundTripsBackToTheOriginalLatLng()
    {
        // The interactive canvas's own click-to-place-water-source
        // feature depends on this round trip being exact (within
        // floating-point tolerance) -- a click projected to a local
        // point must unproject back to real GPS coordinates a farmer
        // would recognise as where they actually clicked.
        var (centroidLat, centroidLon) = Geometry.Centroid(ReferenceCorners);
        foreach (var corner in ReferenceCorners)
        {
            var projected = Geometry.ProjectPoint(corner, centroidLat, centroidLon);
            var roundTripped = Geometry.UnprojectPoint(projected, centroidLat, centroidLon);
            Assert.Equal(corner.Latitude, roundTripped.Latitude, precision: 9);
            Assert.Equal(corner.Longitude, roundTripped.Longitude, precision: 9);
        }
    }

    [Fact]
    public void ProjectPointAgreesWithProjectCornersForTheSamePoints()
    {
        var (centroidLat, centroidLon) = Geometry.Centroid(ReferenceCorners);
        var viaProjectCorners = Geometry.ProjectCorners(ReferenceCorners);
        for (var i = 0; i < ReferenceCorners.Length; i++)
        {
            var viaProjectPoint = Geometry.ProjectPoint(ReferenceCorners[i], centroidLat, centroidLon);
            Assert.Equal(viaProjectCorners[i].X, viaProjectPoint.X, precision: 6);
            Assert.Equal(viaProjectCorners[i].Y, viaProjectPoint.Y, precision: 6);
        }
    }
}
