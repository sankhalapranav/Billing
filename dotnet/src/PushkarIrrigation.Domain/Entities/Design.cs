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
