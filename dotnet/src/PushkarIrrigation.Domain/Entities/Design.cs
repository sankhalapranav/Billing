namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Port of Python's Design (app/models/design.py) -- one per SchemeFile.
/// DesignZone/DesignLine/DesignComponent (the per-line-segment geometry a
/// full polygon-clipping engine would produce) are deliberately not
/// ported: this .NET port's DesignEngine (see
/// PushkarIrrigation.Domain.Design) only computes the area/spacing
/// arithmetic a real field polygon would also produce -- Suggested
/// Lateral, Estimated Plants/Drippers -- not individual lateral/submain
/// line geometry, so there is nothing to store per-line yet. See
/// PORT_STATUS.md.
/// </summary>
public class Design : EntityBase
{
    public int SchemeFileId { get; set; }
    public string OrientationMode { get; set; } = "auto"; // auto/horizontal/vertical/custom
    public double OrientationAngleDeg { get; set; }
    public string WaterSourceType { get; set; } = "well";
    public double ScaleCmToM { get; set; } = 10.0;
    public int SubmainCount { get; set; } = 1;
    public string SubmainDirection { get; set; } = "vertical";
    public double LateralMaxLengthM { get; set; } = 60.0;
    public int ControlValveCount { get; set; } = 1;
    public int FlushValveCount { get; set; } = 1;
    public string Status { get; set; } = "draft";

    // The water source's own real position -- genuinely new, not left
    // unused the way Python's own Design model carries WaterSourceX/Y
    // columns that neither backend's schematic SVG generator has ever
    // read (see AnnexureDocuments.BuildFieldSchematicSvg's own doc
    // comment). Null means "not placed yet" -- every existing filing,
    // and every filing that never touches the interactive layout
    // canvas, stays on the same bounding-box-corner approximation the
    // schematic always used.
    public double? WaterSourceLatitude { get; set; }
    public double? WaterSourceLongitude { get; set; }

    // Persisted from the last recalculate call so printed papers show
    // exactly what the operator saw on screen, not a silent recompute --
    // same reasoning as the Python original's own persisted columns.
    public double? SuggestedLateralLengthM { get; set; }
    public int? EstimatedPlants { get; set; }
    public int? EstimatedDrippers { get; set; }

    public List<DesignElement> Elements { get; set; } = new();
    public List<DesignPipeRun> PipeRuns { get; set; } = new();
}

/// <summary>
/// A manually placed component (well, pump, filter, valve, ...) on
/// DesignCanvas.razor's interactive layout canvas -- the manual-mode
/// counterpart to the automatic SubmainCount/ControlValveCount/
/// FlushValveCount fields above, which DesignLayoutGeometry still
/// auto-derives regardless of whether any DesignElement rows exist
/// (the two layers draw together, they don't replace each other). See
/// DesignElementTypes below for the fixed palette the canvas offers,
/// and AnnexureDocuments.BuildFieldSchematicSvg for how these print.
///
/// Stored as a real lat/lng, same as Design.WaterSourceLatitude/
/// Longitude -- not a plot-local metre offset -- so a placed element
/// projects through the exact same Geometry.ProjectPoint/
/// UnprojectPoint pipeline the field's own corners and the water
/// source already use, with no second coordinate system to keep in
/// sync.
/// </summary>
public class DesignElement : EntityBase
{
    public int DesignId { get; set; }
    public string ElementType { get; set; } = "";
    public double Latitude { get; set; }
    public double Longitude { get; set; }
    public int SortOrder { get; set; }
}

/// <summary>
/// A manually drawn pipe run (mainline/submain/lateral) between two
/// real points on DesignCanvas.razor's canvas -- the freehand
/// counterpart to SubmainCount's auto-generated straight lines (see
/// DesignLayoutGeometry.SubmainLines), for a run that doesn't follow
/// that even-spacing assumption. Both layers draw together.
/// </summary>
public class DesignPipeRun : EntityBase
{
    public int DesignId { get; set; }
    public string PipeType { get; set; } = "lateral"; // mainline / submain / lateral
    public double StartLatitude { get; set; }
    public double StartLongitude { get; set; }
    public double EndLatitude { get; set; }
    public double EndLongitude { get; set; }
    public int SortOrder { get; set; }
}

/// <summary>
/// The component palette DesignCanvas.razor's toolbar offers -- matches
/// a curated subset of the reference AgriFlow app's own icon row
/// (वीहिर/बोअर/तलाव/बायपास/व्हेंचुरी/फर्टी.टँक/कॉक/फ्लश/स्क्रीन/सँड/
/// डिस्क/एंड कनेक्टर/हायड्रंट/पंप and more) -- the full reference list
/// runs to roughly 30 icons; this is the subset judged most
/// load-bearing for a real layout sketch, not a mechanical 1:1 copy of
/// every icon, precisely because there is no spec for the other ones'
/// exact behaviour/print symbol. Code is English/ASCII (stored data,
/// DB column), LabelMr is the Marathi button text actually shown.
/// </summary>
public static class DesignElementTypes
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

    public static bool IsLine(string pipeType) => LineTypes.Any(t => t.Code == pipeType);
}

/// <summary>
/// Port of Python's BoqItem (app/models/catalog.py) -- one editable BOQ
/// row (Fixed Cost or PVC Fittings section) on a scheme file's Material
/// List, whether typed by hand, filled from the area lookup table, or
/// filled from the design engine's calculated counts.
/// </summary>
public class BoqItem : EntityBase
{
    public int SchemeFileId { get; set; }
    public int? DesignId { get; set; }
    public int? ProductId { get; set; }
    public string Name { get; set; } = "";
    public string? BatchNo { get; set; }
    public string? CmlNo { get; set; }
    public string? SizeSpec { get; set; }
    public double Quantity { get; set; }
    public string Unit { get; set; } = "No.";
    public long? GovtRatePaise { get; set; }
    public long RatePaise { get; set; }
    public long AmountPaise { get; set; }
    public string Section { get; set; } = "fixed_cost"; // fixed_cost / pvc_fittings
    public int SortOrder { get; set; }
}
