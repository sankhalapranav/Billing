using System.Globalization;
using System.Text;
using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// Prints a FieldPlot -- see FieldPlot.cs's own doc comment for the
/// data model (crop/spacing/dimensions, plus any components/pipe runs
/// placed on FieldPlotCanvas.razor's interactive canvas) and
/// fieldPlotCanvas.js for the on-screen drawing side this mirrors.
/// Matches the reference AgriFlow app's own printed "संकल्प आराखडा"
/// page (a plain sheet, no green header band -- that band is this
/// app's own print-document chrome on EVERY other paper here, but the
/// reference's own equivalent sheet doesn't carry one, so this one
/// doesn't either).
///
/// The rectangle is drawn as inline SVG (QuestPDF's own
/// IContainer.Svg(string) -- see SvgExtensions in the QuestPDF package)
/// rather than freeform Skia canvas calls, which this QuestPDF version
/// no longer exposes as a public SkiaSharp-based API (checked, not
/// assumed).
/// </summary>
public class FieldLayoutDocument(FieldPlot plot, Farmer? farmer, Crop? crop, string? village, string? applicationDate) : IDocument
{
    public DocumentMetadata GetMetadata() => DocumentMetadata.Default;

    public void Compose(IDocumentContainer container)
    {
        container.Page(page =>
        {
            page.Size(PageSizes.A4);
            page.Margin(30);
            page.DefaultTextStyle(x => x.FontFamily(PdfFonts.MarathiFontFamily).FontSize(10));

            page.Content().Column(col =>
            {
                col.Spacing(10);

                col.Item().AlignCenter().Text($"संकल्प आराखडा / Layout Sketch -- Plot {plot.PlotNumber}").FontSize(16).Bold();
                col.Item().AlignCenter().Text(farmer?.Name ?? "").FontSize(11);
                col.Item().AlignCenter().Text(CropLine).FontSize(10);

                col.Item().PaddingVertical(8).Element(DrawSketch);
                if (plot.Elements.Count > 0)
                {
                    col.Item().Element(Legend);
                }

                col.Item().Row(row =>
                {
                    row.RelativeItem().Element(SpacingTable);
                    row.ConstantItem(16);
                    row.RelativeItem().Element(ScheduleTable);
                });

                col.Item().PaddingTop(14).Text($"दिनांक : {applicationDate ?? ""}    ठिकाण: {village ?? ""}");
                col.Item().PaddingTop(20).Text("सही :");
            });
        });
    }

    private string CropLine => crop is null ? "" : $"{crop.NameMr}, {crop.NameEn}";

    private void DrawSketch(IContainer container)
    {
        var lengthM = plot.LengthM ?? 0;
        var widthM = plot.WidthM ?? 0;

        if (lengthM <= 0 || widthM <= 0)
        {
            container.Background("#f7f7f7").Padding(20).AlignCenter().Text(
                "Plot length/width not set yet -- enter them on the Graph layout step to draw a to-scale sketch.")
                .Italic().FontColor(Colors.Grey.Darken1);
            return;
        }

        container.MaxHeight(380).Svg(BuildSvg(lengthM, widthM, plot.RowSpacingM ?? 0, plot.Elements));
    }

    /// <summary>Pure function, no QuestPDF/IO dependency -- easy to unit
    /// test the geometry (corner coordinates, lateral-line count/
    /// spacing, placed-element positions) independently of PDF
    /// rendering. Coordinate convention matches fieldPlotCanvas.js:
    /// plot-local metres, origin at the south-west corner, x east,
    /// y north.</summary>
    public static string BuildSvg(double lengthM, double widthM, double rowSpacingM, IReadOnlyList<FieldPlotElement>? elements = null)
    {
        const double maxSizePx = 320;
        var scale = maxSizePx / Math.Max(lengthM, widthM);
        var rectW = widthM * scale;
        var rectH = lengthM * scale;
        var marginX = 60.0;
        var marginY = 40.0;
        var viewW = rectW + marginX * 2;
        var viewH = rectH + marginY * 2;

        // SVG y grows downward; plot y (north) should grow upward.
        (double X, double Y) ToPx(double xM, double yM) => (marginX + xM * scale, marginY + (lengthM - yM) * scale);

        var inv = CultureInfo.InvariantCulture;
        var sb = new StringBuilder();
        sb.Append(CultureInfo.InvariantCulture, $"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {viewW.ToString(inv)} {viewH.ToString(inv)}' font-family='sans-serif'>");

        // Plot boundary.
        sb.Append(CultureInfo.InvariantCulture,
            $"<rect x='{marginX.ToString(inv)}' y='{marginY.ToString(inv)}' width='{rectW.ToString(inv)}' height='{rectH.ToString(inv)}' fill='#eaf6ef' stroke='#1f3d2e' stroke-width='1.5' />");

        // Auto-spaced lateral guide lines at rowSpacingM intervals --
        // drawn faint, under whatever was actually placed on the canvas.
        if (rowSpacingM > 0)
        {
            var step = rowSpacingM * scale;
            for (var y = marginY + step; y < marginY + rectH; y += step)
            {
                sb.Append(CultureInfo.InvariantCulture,
                    $"<line x1='{marginX.ToString(inv)}' y1='{y.ToString(inv)}' x2='{(marginX + rectW).ToString(inv)}' y2='{y.ToString(inv)}' stroke='#bfdbfe' stroke-width='1' />");
            }
        }

        // Placed components and pipe runs, from the interactive canvas.
        foreach (var el in elements ?? Array.Empty<FieldPlotElement>())
        {
            if (el.X2 is double x2 && el.Y2 is double y2)
            {
                var (ax, ay) = ToPx(el.X, el.Y);
                var (bx, by) = ToPx(x2, y2);
                var color = el.ElementType switch { "mainline" => "#1f3d2e", "submain" => "#b45309", _ => "#2563eb" };
                var width = el.ElementType switch { "mainline" => 3, "submain" => 2.5, _ => 2 };
                sb.Append(CultureInfo.InvariantCulture,
                    $"<line x1='{ax.ToString(inv)}' y1='{ay.ToString(inv)}' x2='{bx.ToString(inv)}' y2='{by.ToString(inv)}' stroke='{color}' stroke-width='{width.ToString(inv)}' />");
            }
            else
            {
                var (px, py) = ToPx(el.X, el.Y);
                sb.Append(CultureInfo.InvariantCulture,
                    $"<circle cx='{px.ToString(inv)}' cy='{py.ToString(inv)}' r='8' fill='#0e9f6e' stroke='#0a2e26' stroke-width='1' />");
                sb.Append(PointLabel(px, py, PointShortLabel(el.ElementType)));
            }
        }

        // Dimension labels: North/South (length) and West/East (width).
        var cx = marginX + rectW / 2;
        var cy = marginY + rectH / 2;
        sb.Append(Label(cx, marginY - 10, $"उ. {lengthM:0.##} मी.", "middle"));
        sb.Append(Label(cx, marginY + rectH + 20, $"द. {lengthM:0.##} मी.", "middle"));
        sb.Append(Label(marginX - 10, cy, $"प. {widthM:0.##} मी.", "end"));
        sb.Append(Label(marginX + rectW + 10, cy, $"पू. {widthM:0.##} मी.", "start"));

        sb.Append("</svg>");
        return sb.ToString();

        static string Label(double x, double y, string text, string anchor) =>
            $"<text x='{x.ToString(CultureInfo.InvariantCulture)}' y='{y.ToString(CultureInfo.InvariantCulture)}' font-family='{PdfFonts.MarathiFontFamily}' font-size='11' text-anchor='{anchor}' fill='#1f3d2e'>{System.Security.SecurityElement.Escape(text)}</text>";

        static string PointLabel(double x, double y, string text) =>
            $"<text x='{x.ToString(CultureInfo.InvariantCulture)}' y='{y.ToString(CultureInfo.InvariantCulture)}' font-size='8' font-weight='bold' text-anchor='middle' dominant-baseline='middle' fill='#ffffff'>{System.Security.SecurityElement.Escape(text)}</text>";
    }

    /// <summary>Same short point-marker codes fieldPlotCanvas.js draws
    /// on screen (well/borewell/pond/pump/...) -- kept in sync by hand
    /// since one is JS and the other C#; see FieldPlotElementTypes.cs
    /// for the canonical list these codes come from.</summary>
    private static string PointShortLabel(string elementType) => elementType switch
    {
        "well" => "W",
        "borewell" => "B",
        "pond" => "P",
        "pump" => "PM",
        "bypass" => "BY",
        "venturi" => "V",
        "fert_tank" => "FT",
        "cock" => "C",
        "flush" => "F",
        "screen_filter" => "SF",
        "sand_filter" => "SA",
        "disc_filter" => "D",
        "end_connector" => "EC",
        "hydrant" => "H",
        _ => "?",
    };

    private void Legend(IContainer container)
    {
        container.PaddingTop(2).Row(row =>
        {
            foreach (var t in FieldPlotElementTypes.PointTypes)
            {
                if (!plot.Elements.Any(e => e.ElementType == t.Code)) continue;
                row.AutoItem().PaddingRight(10).Text($"{PointShortLabel(t.Code)} = {t.LabelMr}").FontSize(7);
            }
        });
    }

    private void SpacingTable(IContainer container)
    {
        container.Table(table =>
        {
            table.ColumnsDefinition(c => { c.RelativeColumn(2); c.RelativeColumn(1); });
            Row("दोन ओळींतील अंतर (मी.)", plot.RowSpacingM);
            Row("दोन झाडांतील अंतर (मी.)", plot.PlantSpacingM);
            Row("दोन लॅटरलमधील अंतर (मी.)", plot.RowSpacingM);
            Row("दोन ड्रीपर/नोझेलमध्ये अंतर (मी.)", plot.PlantSpacingM);
            Row("ड्रीपर डिस्चार्ज (लि./तास)", null);

            void Row(string label, double? value)
            {
                table.Cell().Border(0.5f).BorderColor(Colors.Grey.Lighten2).Padding(4).Text(label);
                table.Cell().Border(0.5f).BorderColor(Colors.Grey.Lighten2).Padding(4).AlignRight()
                    .Text(value is { } v ? v.ToString("0.##") : "");
            }
        });
    }

    private static void ScheduleTable(IContainer container)
    {
        container.Column(col =>
        {
            col.Item().Text("सिंचन वेळापत्रक").Bold().FontSize(9);
            col.Item().Table(table =>
            {
                table.ColumnsDefinition(c => { c.RelativeColumn(); c.RelativeColumn(); c.RelativeColumn(); c.RelativeColumn(); });
                foreach (var header in new[] { "शिफ्ट नं.", "वॉल्व्ह नं.", "वॉल्व्ह क्षेत्र (हे.)", "वॉल्व्ह फ्लो मी3/तास" })
                    table.Cell().Border(0.5f).BorderColor(Colors.Grey.Lighten2).Background("#eef4f6").Padding(3).Text(header).FontSize(8).Bold();
                for (var i = 0; i < 3; i++)
                    for (var j = 0; j < 4; j++)
                        table.Cell().Border(0.5f).BorderColor(Colors.Grey.Lighten2).Padding(3).Height(18).Text("");
            });
        });
    }
}
