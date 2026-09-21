namespace PushkarIrrigation.Maui.Components.Shared;

/// <summary>
/// A field corner as FieldMap.razor and its callers share it -- promoted
/// from FarmerFiling.razor's own previously-private CornerRow so a
/// reusable map component can take/emit the same shape without a
/// separate conversion step.
/// </summary>
public class MapCorner
{
    public string Label { get; set; } = "";
    public double? Latitude { get; set; }
    public double? Longitude { get; set; }
}
