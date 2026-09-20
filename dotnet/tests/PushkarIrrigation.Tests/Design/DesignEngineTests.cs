using PushkarIrrigation.Domain.Design;
using Xunit;

namespace PushkarIrrigation.Tests.Design;

/// <summary>
/// Cross-checked against the reference recording's own printed quotation
/// (REFERENCE_ANALYSIS.md's worked example: 1.21 ha, spacing 1.20 x 0.60 m,
/// crop कापूस): the print preview shows a Lateral line of "10,083" m,
/// i.e. 12,100 m2 / 1.2 m = 10,083.33 m rounded for print -- matching
/// SuggestedLateralLengthM exactly.
/// </summary>
public class DesignEngineTests
{
    [Fact]
    public void MatchesTheReferenceQuotationsPrintedLateralFigure()
    {
        var summary = DesignEngine.ComputeSummary(areaHa: 1.21, rowSpacingM: 1.20, plantSpacingM: 0.60);

        Assert.Equal(12100, summary.AreaM2, precision: 0);
        Assert.Equal(10083.33, summary.SuggestedLateralLengthM, precision: 2);
        Assert.Equal(16806, summary.EstimatedPlants);
        Assert.Equal(16805, summary.EstimatedDrippers);
    }

    [Fact]
    public void ZeroRowSpacingDoesNotDivideByZero()
    {
        var summary = DesignEngine.ComputeSummary(areaHa: 1.0, rowSpacingM: 0, plantSpacingM: 0.6);
        Assert.Equal(0, summary.SuggestedLateralLengthM);
        Assert.Equal(0, summary.EstimatedPlants);
    }

    [Fact]
    public void EstimatesTakeoffCountFromMaxRunLength()
    {
        Assert.Equal(169, DesignEngine.EstimateTakeoffCount(suggestedLateralLengthM: 10083.33, lateralMaxLengthM: 60));
    }
}
