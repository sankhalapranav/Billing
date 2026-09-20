using System.Globalization;
using System.Text.RegularExpressions;

namespace PushkarIrrigation.Domain.Design;

/// <summary>
/// Direct port of the Python backend's app/services/pipe_lookup.py: an
/// area-based lookup into the dealer's own reference table (identical
/// bytes to backend/app/data/drip_pipe_lookup.csv, embedded here rather
/// than the Data project's SeedAssets convention because -- unlike the
/// LGD location data -- this table is pure calculation input with no
/// database row of its own, so it belongs next to Geometry.cs/DesignEngine.cs
/// as plain Domain logic).
///
/// This is a *different, complementary* calculation path from
/// DesignEngine's area/spacing arithmetic: it needs nothing but Area (ha)
/// and a lateral-spacing choice, matching how the shop already estimates
/// jobs before (or instead of) drawing the field on the map. The table
/// runs 0.20-5.00 ha in 0.01 ha steps; a requested area is rounded to the
/// nearest 0.01 ha and clamped into that range, same approximate-match
/// convention as the Python original.
/// </summary>
public static partial class PipeLookup
{
    public sealed record ValveSpec(int Count, string SizeMm);

    public sealed record Result(
        double AreaHa,
        IReadOnlyDictionary<string, double> PipeLengthsM,
        double LateralLengthM,
        string LateralSpacingLabel,
        IReadOnlyList<ValveSpec> ControlValves,
        ValveSpec? FlushValve
    );

    private static readonly Dictionary<string, string> LateralSpacingColumns = new()
    {
        ["1.50x0.60"] = "lat_150x060",
        ["1.20x0.60"] = "lat_120x060",
    };

    public static IReadOnlyCollection<string> LateralSpacings => LateralSpacingColumns.Keys;

    private static List<Dictionary<string, string>>? _table;

    private static List<Dictionary<string, string>> LoadTable()
    {
        if (_table is not null) return _table;

        const string resourceName = "PushkarIrrigation.Domain.Design.drip_pipe_lookup.csv";
        using var stream = typeof(PipeLookup).Assembly.GetManifestResourceStream(resourceName)
            ?? throw new InvalidOperationException($"Embedded resource not found: {resourceName}");
        using var reader = new StreamReader(stream);

        var header = (reader.ReadLine() ?? "").Split(',');
        var rows = new List<Dictionary<string, string>>();
        string? line;
        while ((line = reader.ReadLine()) is not null)
        {
            if (line.Length == 0) continue;
            var cells = line.Split(',');
            var row = new Dictionary<string, string>();
            for (var i = 0; i < header.Length && i < cells.Length; i++)
                row[header[i]] = cells[i];
            rows.Add(row);
        }
        _table = rows;
        return rows;
    }

    [GeneratedRegex(@"^(\d+)-(\d+)mm$")]
    private static partial Regex ValveCellPattern();

    private static ValveSpec? ParseValve(string cell)
    {
        cell = cell.Trim();
        if (cell is "" or "0") return null;
        var m = ValveCellPattern().Match(cell);
        return m.Success ? new ValveSpec(int.Parse(m.Groups[1].Value), $"{m.Groups[2].Value}mm") : null;
    }

    public static Result Lookup(double areaHa, string lateralSpacing)
    {
        if (!LateralSpacingColumns.TryGetValue(lateralSpacing, out var latColumn))
            throw new ArgumentException(
                $"Unknown lateral spacing '{lateralSpacing}'; expected one of {string.Join(", ", LateralSpacingColumns.Keys)}");

        var table = LoadTable();
        var minArea = double.Parse(table[0]["area_ha"], CultureInfo.InvariantCulture);
        var maxArea = double.Parse(table[^1]["area_ha"], CultureInfo.InvariantCulture);
        var clamped = Math.Min(Math.Max(areaHa, minArea), maxArea);
        var target = Math.Round(Math.Round(clamped / 0.01) * 0.01, 2);

        var row = table.MinBy(r => Math.Abs(double.Parse(r["area_ha"], CultureInfo.InvariantCulture) - target))!;

        double D(string key) => double.Parse(row[key], CultureInfo.InvariantCulture);

        var pipeLengths = new Dictionary<string, double>
        {
            ["50mm"] = D("p50mm"),
            ["63mm"] = D("p63mm"),
            ["75mm"] = D("p75mm"),
            ["90mm"] = D("p90mm"),
        };
        var controlValves = new[] { ParseValve(row["cv1"]), ParseValve(row["cv2"]), ParseValve(row["cv3"]) }
            .Where(v => v is not null).Select(v => v!).ToList();
        var flush = ParseValve(row["flash_valve"]);

        return new Result(
            AreaHa: D("area_ha"),
            PipeLengthsM: pipeLengths,
            LateralLengthM: D(latColumn),
            LateralSpacingLabel: lateralSpacing,
            ControlValves: controlValves,
            FlushValve: flush
        );
    }
}
