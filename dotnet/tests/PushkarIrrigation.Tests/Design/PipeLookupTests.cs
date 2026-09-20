using PushkarIrrigation.Domain.Design;
using Xunit;

namespace PushkarIrrigation.Tests.Design;

/// <summary>
/// Cross-checked against the embedded CSV's own row for area_ha=0.20
/// (identical bytes to backend/app/data/drip_pipe_lookup.csv's first
/// data row): "0.20,48,0,0,0,1333,1667,1-50mm,0,0,1-50mm".
/// </summary>
public class PipeLookupTests
{
    [Fact]
    public void LooksUpTheExactMatchingRow()
    {
        var result = PipeLookup.Lookup(0.20, "1.20x0.60");

        Assert.Equal(0.20, result.AreaHa);
        Assert.Equal(48, result.PipeLengthsM["50mm"]);
        Assert.Equal(0, result.PipeLengthsM["63mm"]);
        Assert.Equal(1667, result.LateralLengthM);
        Assert.Single(result.ControlValves);
        Assert.Equal(new PipeLookup.ValveSpec(1, "50mm"), result.ControlValves[0]);
        Assert.Equal(new PipeLookup.ValveSpec(1, "50mm"), result.FlushValve);
    }

    [Fact]
    public void UsesTheOtherLateralSpacingColumn()
    {
        var result = PipeLookup.Lookup(0.20, "1.50x0.60");
        Assert.Equal(1333, result.LateralLengthM);
    }

    [Fact]
    public void ClampsAreaOutsideTheTablesRange()
    {
        var low = PipeLookup.Lookup(0.01, "1.20x0.60");
        Assert.Equal(0.20, low.AreaHa);

        var high = PipeLookup.Lookup(50, "1.20x0.60");
        Assert.Equal(5.00, high.AreaHa);
    }

    [Fact]
    public void RejectsAnUnknownLateralSpacing()
    {
        Assert.Throws<ArgumentException>(() => PipeLookup.Lookup(1.0, "9.99x9.99"));
    }
}
