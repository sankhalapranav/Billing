namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Genuinely new -- the real data model behind the interactive
/// "ग्राफ आराखडा" canvas (see FieldPlotCanvas.razor and
/// wwwroot/js/fieldPlotCanvas.js), one level deeper than the first
/// pass's SchemeFile.PlotLengthM/PlotWidthM (which drove only an
/// auto-generated rectangle, no placed components, one plot per
/// filing). The reference AgriFlow app supports up to 6 named plots
/// per filing (Plot 1-6), each with its own crop/spacing/dimensions
/// and its own set of placed components (wells, valves, filters,
/// pumps) and pipe runs (mainline/sub-main/lateral) -- that's what
/// PlotNumber and the FieldPlotElement collection below are for.
///
/// SchemeFile.PlotLengthM/PlotWidthM/RowSpacingM/PlantSpacingM are
/// deliberately left as they are, not removed -- FieldPlotCanvasLedger
/// (PushkarIrrigation.Data) synthesizes a Plot 1 row from them the
/// first time a SchemeFile with no FieldPlot rows yet is opened, so a
/// filing that only ever used the first pass's simple length/width
/// fields keeps working without a forced migration step.
/// </summary>
public class FieldPlot : EntityBase
{
    public int SchemeFileId { get; set; }

    // 1-6, matching the reference's own Plot 1..Plot 6 tabs.
    public int PlotNumber { get; set; } = 1;

    public string? GroupNo { get; set; } // गट नं. -- a plot's own survey/gat number, which can differ from the filing's main one
    public int? CropId { get; set; }
    public string IrrigationType { get; set; } = "online"; // ऑनलाईन / ऑफलाईन
    public int DrippersPerPlant { get; set; } = 1;
    public double ScaleCmPerM { get; set; } = 10.0; // "Scale: 1 cm = X m" -- print/display scale, not a physical quantity
    public string LateralDirection { get; set; } = "vertical"; // उभ्या ओळी / आडव्या ओळी
    public double? RowSpacingM { get; set; }
    public double? PlantSpacingM { get; set; }
    public double? LengthM { get; set; } // उ./द. -- north-south
    public double? WidthM { get; set; } // प./पू. -- east-west
    public int RotationDeg { get; set; } = 0; // "दिशा बदल" -- rotates the drawing in 90-degree steps
    public bool IsLocked { get; set; } = false; // "प्लॉट फिक्स करा" -- locks the canvas against further edits

    public List<FieldPlotElement> Elements { get; set; } = new();
}

/// <summary>
/// One placed item on a FieldPlot's canvas: either a point component
/// (ElementType one of PointElementTypes below, X/Y set, X2/Y2 null) or
/// a pipe run (ElementType one of LineElementTypes, all four
/// coordinates set). Coordinates are in plot-local metres from the
/// plot's own south-west corner -- the same frame FieldPlotCanvas.razor
/// draws against and FieldLayoutDocument.cs prints against, so neither
/// needs to know about the page's pixel scale.
/// </summary>
public class FieldPlotElement : EntityBase
{
    public int FieldPlotId { get; set; }
    public string ElementType { get; set; } = "";
    public double X { get; set; }
    public double Y { get; set; }
    public double? X2 { get; set; }
    public double? Y2 { get; set; }
    public int SortOrder { get; set; }
}

/// <summary>
/// The component palette FieldPlotCanvas.razor's toolbar offers --
/// matches a curated subset of the reference app's own icon row (वीहिर/
/// बोअर/तलाव/बायपास/व्हेंचुरी/फर्टी.टँक/कॉक/फ्लश/स्क्रीन/सँड/डिस्क/
/// एंड कनेक्टर/हायड्रंट/पंप and more) -- the full reference list runs to
/// roughly 30 icons; this is the subset judged most load-bearing for a
/// real layout sketch, not a mechanical 1:1 copy of every icon,
/// precisely because there is no spec for the other ones' exact
/// behaviour/print symbol. Code is English/ASCII (stored data, DB
/// column), Label is the Marathi button text actually shown.
/// </summary>
public static class FieldPlotElementTypes
{
    public sealed record PointType(string Code, string LabelMr, string LabelEn);

    public static readonly PointType[] PointTypes =
    {
        new("well", "विहीर", "Well"),
        new("borewell", "बोअर", "Borewell"),
        new("pond", "तलाव", "Pond"),
        new("pump", "पंप", "Pump"),
        new("bypass", "बायपास", "Bypass"),
        new("venturi", "व्हेंचुरी", "Venturi"),
        new("fert_tank", "फर्टि. टँक", "Fertilizer Tank"),
        new("cock", "कॉक", "Cock"),
        new("flush", "फ्लश", "Flush"),
        new("screen_filter", "स्क्रीन", "Screen Filter"),
        new("sand_filter", "सँड", "Sand Filter"),
        new("disc_filter", "डिस्क", "Disc Filter"),
        new("end_connector", "एंड कनेक्टर", "End Connector"),
        new("hydrant", "हायड्रंट", "Hydrant"),
    };

    public static readonly PointType[] LineTypes =
    {
        new("mainline", "मुख्य पाईप", "Mainline"),
        new("submain", "उप-मुख्य", "Sub-main"),
        new("lateral", "लॅटरल", "Lateral"),
    };

    public static bool IsLine(string elementType) => LineTypes.Any(t => t.Code == elementType);
}
