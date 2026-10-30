using System.Globalization;
using System.Text;
using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// First slice of the "Plot/Graph field-layout designer" gap flagged
/// against the reference AgriFlow app's own "ग्राफ आराखडा" (auto-
/// generated field graph) and "संकल्प आराखडा" (layout sketch) screens
/// -- a full interactive canvas (draggable valves/laterals, satellite
/// GPS plot import, zoom/pan) is a genuinely separate, much larger
/// feature and is NOT what this class does; see PORT_STATUS.md for
/// that scope split.
///
/// What this class DOES do, for real: auto-draws a to-scale rectangle
/// sketch of the plot from data this port already collects on
/// SchemeFile (RowSpacingM/PlantSpacingM/PlotLengthM/PlotWidthM, the
/// same fields FarmerFiling's own Step 1 "Material &amp; layout" section
/// already edits), with lateral lines spaced at RowSpacingM, a spacing
/// table, and a blank irrigation-schedule table for the dealer to fill
/// by hand -- matching the reference's own printed "संकल्प आराखडा"
/// page (a plain sheet, no green header band -- that band is this
/// app's own print-document chrome on EVERY other paper here, but the
/// reference's own equivalent sheet doesn't carry one, so this one
/// doesn't either).
///
/// The rectangle is drawn as inline SVG (QuestPDF's own
/// IContainer.Svg(string) -- see SvgExtensions in the QuestPDF package)
/// rather than freeform Skia canvas calls, which this QuestPDF version
/// no longer exposes as a public SkiaSharp-based API (see this class's
/// own git history/PORT_STATUS.md entry for why -- checked, not
/// assumed).
/// </summary>
public class FieldLayoutDocument(SchemeFile file, Farmer? farmer, Crop? crop, string? village) : IDocument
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

                col.Item().AlignCenter().Text("संकल्प आराखडा / Layout Sketch").FontSize(16).Bold();
                col.Item().AlignCenter().Text(farmer?.Name ?? "").FontSize(11);
                col.Item().AlignCenter().Text(CropLine).FontSize(10);

                col.Item().PaddingVertical(8).Element(DrawSketch);

                col.Item().Row(row =>
                {
                    row.RelativeItem().Element(SpacingTable);
                    row.ConstantItem(16);
                    row.RelativeItem().Element(ScheduleTable);
                });

                col.Item().PaddingTop(14).Text($"दिनांक : {file.ApplicationDate ?? ""}    ठिकाण: {village ?? ""}");
                col.Item().PaddingTop(20).Text("सही :");
            });
        });
    }

    private string CropLine => crop is null ? "" : $"{crop.NameMr}, {crop.NameEn}";

    private void DrawSketch(IContainer container)
    {
        var lengthM = file.PlotLengthM ?? 0;
        var widthM = file.PlotWidthM ?? 0;

        if (lengthM <= 0 || widthM <= 0)
        {
            container.Background("#f7f7f7").Padding(20).AlignCenter().Text(
                "Plot length/width not set for this filing yet -- enter them on the Material & layout step to draw a to-scale sketch.")
                .Italic().FontColor(Colors.Grey.Darken1);
            return;
        }

        container.MaxHeight(380).Svg(BuildSvg(lengthM, widthM, file.RowSpacingM ?? 0));
    }

    /// <summary>Pure function, no QuestPDF/IO dependency -- easy to unit
    /// test the geometry (corner coordinates, lateral-line count/spacing)
    /// independently of PDF rendering.</summary>
    public static string BuildSvg(double lengthM, double widthM, double rowSpacingM)
    {
        const double maxSizePx = 320;
        var scale = maxSizePx / Math.Max(lengthM, widthM);
        var rectW = widthM * scale;
        var rectH = lengthM * scale;
        var marginX = 60.0;
        var marginY = 40.0;
        var viewW = rectW + marginX * 2;
        var viewH = rectH + marginY * 2;

        var inv = CultureInfo.InvariantCulture;
        var sb = new StringBuilder();
        sb.Append(CultureInfo.InvariantCulture, $"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {viewW.ToString(inv)} {viewH.ToString(inv)}' font-family='sans-serif'>");

        // Plot boundary.
        sb.Append(CultureInfo.InvariantCulture,
            $"<rect x='{marginX.ToString(inv)}' y='{marginY.ToString(inv)}' width='{rectW.ToString(inv)}' height='{rectH.ToString(inv)}' fill='#eaf6ef' stroke='#1f3d2e' stroke-width='1.5' />");

        // Lateral lines, evenly spaced across the length (north-south)
        // at rowSpacingM intervals, each spanning the full width --
        // matches the reference sketch's own horizontal blue lines.
        if (rowSpacingM > 0)
        {
            var step = rowSpacingM * scale;
            for (var y = marginY + step; y < marginY + rectH; y += step)
            {
                sb.Append(CultureInfo.InvariantCulture,
                    $"<line x1='{marginX.ToString(inv)}' y1='{y.ToString(inv)}' x2='{(marginX + rectW).ToString(inv)}' y2='{y.ToString(inv)}' stroke='#2563eb' stroke-width='1' />");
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
    }

    private void SpacingTable(IContainer container)
    {
        container.Table(table =>
        {
            table.ColumnsDefinition(c => { c.RelativeColumn(2); c.RelativeColumn(1); });
            Row("दोन ओळींतील अंतर (मी.)", file.RowSpacingM);
            Row("दोन झाडांतील अंतर (मी.)", file.PlantSpacingM);
            Row("दोन लॅटरलमधील अंतर (मी.)", file.RowSpacingM);
            Row("दोन ड्रीपर/नोझेलमध्ये अंतर (मी.)", file.PlantSpacingM);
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
