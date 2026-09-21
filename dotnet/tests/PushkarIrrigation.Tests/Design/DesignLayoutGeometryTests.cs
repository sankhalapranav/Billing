using PushkarIrrigation.Domain.Design;
using Xunit;
using DesignEntity = PushkarIrrigation.Domain.Entities.Design;

namespace PushkarIrrigation.Tests.Design;

public class DesignLayoutGeometryTests
{
    // A plain 100m x 60m rectangle, corners already in the local plane --
    // no need to round-trip through lat/lng for these cases, since
    // SubmainLines/ValveMarkers operate on already-projected points.
    private static readonly DesignLayoutGeometry.Bounds Bounds = new(MinX: 0, MaxX: 100, MinY: 0, MaxY: 60);

    [Fact]
    public void VerticalSubmainsAreEvenlySpacedAcrossTheWidth()
    {
        var lines = DesignLayoutGeometry.SubmainLines(Bounds, submainCount: 3, direction: "vertical");

        Assert.Equal(3, lines.Count);
        // 4 equal gaps across width 100 -> lines at 25, 50, 75.
        Assert.Equal(25, lines[0].Start.X, precision: 6);
        Assert.Equal(50, lines[1].Start.X, precision: 6);
        Assert.Equal(75, lines[2].Start.X, precision: 6);
        // A vertical line spans the full height, start at MinY, end at MaxY.
        Assert.All(lines, l => Assert.Equal(Bounds.MinY, l.Start.Y, precision: 6));
        Assert.All(lines, l => Assert.Equal(Bounds.MaxY, l.End.Y, precision: 6));
    }

    [Fact]
    public void HorizontalSubmainsRunAcrossTheWidthAtEvenlySpacedHeights()
    {
        var lines = DesignLayoutGeometry.SubmainLines(Bounds, submainCount: 2, direction: "horizontal");

        Assert.Equal(2, lines.Count);
        Assert.Equal(20, lines[0].Start.Y, precision: 6); // 3 equal gaps across height 60 -> 20, 40
        Assert.Equal(40, lines[1].Start.Y, precision: 6);
        Assert.All(lines, l => Assert.Equal(Bounds.MinX, l.Start.X, precision: 6));
        Assert.All(lines, l => Assert.Equal(Bounds.MaxX, l.End.X, precision: 6));
    }

    [Fact]
    public void SubmainCountBelowOneIsClampedToOneLine()
    {
        var lines = DesignLayoutGeometry.SubmainLines(Bounds, submainCount: 0, direction: "vertical");
        Assert.Single(lines);
    }

    [Fact]
    public void ValveMarkersAreCappedToTheirOwnCountEvenWithMoreSubmains()
    {
        var lines = DesignLayoutGeometry.SubmainLines(Bounds, submainCount: 4, direction: "vertical");

        var controlValves = DesignLayoutGeometry.ControlValveMarkers(lines, controlValveCount: 2);
        var flushValves = DesignLayoutGeometry.FlushValveMarkers(lines, flushValveCount: 1);

        Assert.Equal(2, controlValves.Count);
        Assert.Single(flushValves);
        // Control valve sits at each submain's own inlet end (MinY);
        // flush valve at its far end (MaxY).
        Assert.All(controlValves, p => Assert.Equal(Bounds.MinY, p.Y, precision: 6));
        Assert.All(flushValves, p => Assert.Equal(Bounds.MaxY, p.Y, precision: 6));
    }

    [Fact]
    public void ZeroValveCountProducesNoMarkers()
    {
        var lines = DesignLayoutGeometry.SubmainLines(Bounds, submainCount: 3, direction: "vertical");
        Assert.Empty(DesignLayoutGeometry.ControlValveMarkers(lines, controlValveCount: 0));
        Assert.Empty(DesignLayoutGeometry.FlushValveMarkers(lines, flushValveCount: 0));
    }

    [Fact]
    public void WaterSourceFallsBackToTheBoundingBoxCornerWhenNeverPlaced()
    {
        // Same fixed approximation AnnexureDocuments.BuildFieldSchematicSvg
        // has always used -- a Design with no WaterSourceLatitude/
        // Longitude set must render identically to before this feature
        // existed.
        var point = DesignLayoutGeometry.WaterSourcePoint(Bounds, corners: [], design: null);
        Assert.Equal(Bounds.MinX, point.X, precision: 6);
        Assert.Equal(Bounds.MinY, point.Y, precision: 6);
    }

    [Fact]
    public void WaterSourceUsesTheRealPlacedPositionWhenSet()
    {
        var corners = new[]
        {
            new Geometry.Corner(22.645279, 75.752079),
            new Geometry.Corner(22.645918, 75.752063),
            new Geometry.Corner(22.645834, 75.752916),
            new Geometry.Corner(22.645195, 75.752825),
        };
        var projectedCorners = Geometry.ProjectCorners(corners);
        var bounds = DesignLayoutGeometry.FieldBounds(projectedCorners);

        // Place the water source exactly at the first corner's own real
        // lat/lng -- the returned local point should land on that same
        // corner's own already-projected position, not the bounding-box
        // fallback.
        var design = new DesignEntity { WaterSourceLatitude = corners[0].Latitude, WaterSourceLongitude = corners[0].Longitude };
        var point = DesignLayoutGeometry.WaterSourcePoint(bounds, corners, design);

        Assert.Equal(projectedCorners[0].X, point.X, precision: 6);
        Assert.Equal(projectedCorners[0].Y, point.Y, precision: 6);
        Assert.NotEqual((bounds.MinX, bounds.MinY), (point.X, point.Y));
    }
}
