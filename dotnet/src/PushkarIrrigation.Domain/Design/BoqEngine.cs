namespace PushkarIrrigation.Domain.Design;

/// <summary>
/// Direct port of the Python backend's app/services/boq_engine.py:
/// design/lookup totals -> priced BOQ line suggestions (Fixed Cost +
/// PVC Fittings). Mirrors the reference app's "Fill from calculation" /
/// "Use calculated counts" pattern -- quantities are suggested, every row
/// stays a normal editable BOQ line afterward.
/// </summary>
public static class BoqEngine
{
    public sealed record SuggestedLine(string CategoryName, string Section, double Quantity, string Unit);

    public static List<SuggestedLine> SuggestFromDesign(
        double totalLateralLengthM,
        double submainLengthM,
        double mainlineLengthM,
        int controlValveCount,
        int flushValveCount,
        int takeoffCount,
        int filterCount = 1) =>
        [
            new("Main Line 1", "fixed_cost", Math.Round(mainlineLengthM, 1), "m"),
            new("Sub Main Line", "fixed_cost", Math.Round(submainLengthM, 1), "m"),
            new("Lateral", "fixed_cost", Math.Round(totalLateralLengthM, 1), "m"),
            new("Filter", "fixed_cost", filterCount, "No."),
            new("Control Ball Valve", "fixed_cost", controlValveCount, "No."),
            new("Flush Valve", "fixed_cost", flushValveCount, "No."),
            new("Grommet & Take Off", "pvc_fittings", takeoffCount, "No."),
            new("End Cap", "pvc_fittings", takeoffCount, "No."),
            new("Joiner", "pvc_fittings", takeoffCount, "No."),
        ];

    /// <summary>Port of pipe_lookup.py's PipeLookup.Result -> BOQ Fixed Cost lines (the "from-area-lookup" path).</summary>
    public static List<SuggestedLine> SuggestFromPipeLookup(PipeLookup.Result result)
    {
        var lines = new List<SuggestedLine>();
        foreach (var (size, lengthM) in result.PipeLengthsM)
        {
            if (lengthM <= 0) continue;
            lines.Add(new SuggestedLine($"Main / Sub Main Line {size}", "fixed_cost", lengthM, "m"));
        }
        lines.Add(new SuggestedLine($"Lateral (spacing {result.LateralSpacingLabel.Replace('x', ' ')} m)", "fixed_cost", result.LateralLengthM, "m"));
        foreach (var valve in result.ControlValves)
            lines.Add(new SuggestedLine($"Control Ball Valve {valve.SizeMm}", "fixed_cost", valve.Count, "No."));
        if (result.FlushValve is { } flush)
            lines.Add(new SuggestedLine($"Flush Valve {flush.SizeMm}", "fixed_cost", flush.Count, "No."));
        return lines;
    }
}
