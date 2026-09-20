namespace PushkarIrrigation.Domain.Billing;

/// <summary>
/// The fixed nine micro-irrigation component categories tracked by
/// Annexure 5(A) (Purchase Register) and Annexure D (Sales Register),
/// copied verbatim -- codes, BIS standard numbers and grouping -- from
/// the real government Parishisht 5(अ)/ड forms. Direct port of the
/// Python backend's app/services/bis_categories.py -- same codes, same
/// labels, same grouping, not re-derived.
/// </summary>
public sealed record BisCategory(
    string Code,
    string Label,
    string? BisNote,
    string Unit,
    string Group, // "drip" or "sprinkler"
    string LabelMr,
    string UnitMr = "संख्या"
);

public static class BisCategories
{
    public static readonly IReadOnlyList<BisCategory> All =
    [
        new("pvc_pipe", "PVC pipe", null, "m", "drip", "पीव्हीसी पाईप", "मी."),
        new("lateral", "Lateral", "BIS 12786, metre", "m", "drip", "Lateral BIS 12786", "मी."),
        new("emitter_online", "Emitter (online)", "BIS 13487", "No.", "drip", "Emitter (Online) BIS 13487"),
        new("emitter_inline", "Emitter (inline)", "BIS 13488", "No.", "drip", "Emitting Pipe (Inline) BIS 13488"),
        new("filter", "Filter", "BIS 12785", "No.", "drip", "Filter BIS 12785"),
        new("dripper", "Dripper", null, "No.", "drip", "Dripper"),
        new("sprinkler_pipe_1", "Sprinkler pipe (polyethylene)", "BIS 14151 Part-I", "No.", "sprinkler",
            "Sprinkler Pipes Part-I Polyethylene Pipes BIS 14151 (Part-I)"),
        new("sprinkler_pipe_2", "Sprinkler pipe (QCPP)", "BIS 14151 Part-II", "No.", "sprinkler",
            "Sprinkler Pipes Part-II Polyethylene Pipes (QCPP) BIS 14151 (Part-II)"),
        new("rotating_nozzle", "Rotating sprinkler nozzle", "BIS 12232", "No.", "sprinkler", "Rotating Sprinkler Nozzle BIS 12232"),
    ];

    public static readonly IReadOnlyList<string> Codes = All.Select(c => c.Code).ToList();

    public static readonly IReadOnlyList<string> SprinklerCodes = All.Where(c => c.Group == "sprinkler").Select(c => c.Code).ToList();

    // Stock Book collapses the three sprinkler columns into one, matching
    // the reference app's own Stock Book table (unlike Purchase/Sales,
    // which keep them separate).
    public static readonly IReadOnlyList<BisCategory> StockBookCategories =
        All.Where(c => c.Group == "drip")
            .Append(new BisCategory("sprinkler_set", "Sprinkler set", null, "No.", "sprinkler", "Sprinkler Set"))
            .ToList();

    public static Dictionary<string, double> ZeroByCategory() => Codes.ToDictionary(c => c, _ => 0.0);
}
