namespace PushkarIrrigation.Domain.Design;

/// <summary>
/// The area/spacing arithmetic half of the Python backend's
/// app/services/design_engine.py -- the numbers the reference recording's
/// own "Material &amp; layout" step shows in its summary row (Drip
/// installation area / Suggested lateral / Estimated plants) and feeds
/// into "Use calculated counts".
///
/// The other half of design_engine.py -- generate_design's polygon
/// clipping (rotating the field, banding it into row lines via Shapely,
/// splitting runs longer than lateral_max_length_m) to actually draw
/// individual lateral/submain lines for the printable schematic -- is
/// deliberately NOT ported in this pass. It needs a real 2D geometry
/// library (Shapely has no direct .NET equivalent already in this
/// project) and only feeds the schematic *drawing*, not the material
/// quantities: every number a BOQ line needs (suggested lateral length,
/// estimated plants/drippers, takeoff count) is derivable from area +
/// spacing alone, which this class does compute, faithfully. See
/// PORT_STATUS.md for this deferral.
/// </summary>
public static class DesignEngine
{
    public sealed record Summary(
        double AreaM2,
        double SuggestedLateralLengthM,
        int EstimatedPlants,
        int EstimatedDrippers
    );

    /// <summary>
    /// suggested_lateral_length = area / row_spacing
    /// estimated_plants   = ceil(area / (row_spacing * plant_spacing))
    /// estimated_drippers = floor(area / (row_spacing * plant_spacing))
    /// -- identical to generate_design's own tail computation in the
    /// Python original, just without requiring a field polygon to get there.
    /// </summary>
    public static Summary ComputeSummary(double areaHa, double rowSpacingM, double plantSpacingM)
    {
        var areaM2 = areaHa * 10_000.0;
        if (rowSpacingM <= 0) return new Summary(Math.Round(areaM2, 2), 0.0, 0, 0);

        var suggestedLateral = areaM2 / rowSpacingM;
        var estimatedPlants = plantSpacingM > 0 ? (int)Math.Ceiling(areaM2 / (rowSpacingM * plantSpacingM)) : 0;
        var estimatedDrippers = plantSpacingM > 0 ? (int)Math.Floor(areaM2 / (rowSpacingM * plantSpacingM)) : 0;

        return new Summary(
            AreaM2: Math.Round(areaM2, 2),
            SuggestedLateralLengthM: Math.Round(suggestedLateral, 2),
            EstimatedPlants: estimatedPlants,
            EstimatedDrippers: estimatedDrippers
        );
    }

    /// <summary>
    /// Approximates the Python original's takeoff_count (one Grommet &amp;
    /// Take Off / End Cap / Joiner per generated lateral *segment*) as the
    /// number of lateral_max_length_m-long runs the suggested lateral
    /// length would split into -- a reasonable stand-in given
    /// ComputeSummary has no field polygon to count actual row bands from.
    /// </summary>
    public static int EstimateTakeoffCount(double suggestedLateralLengthM, double lateralMaxLengthM) =>
        lateralMaxLengthM > 0 ? (int)Math.Ceiling(suggestedLateralLengthM / lateralMaxLengthM) : 0;
}
