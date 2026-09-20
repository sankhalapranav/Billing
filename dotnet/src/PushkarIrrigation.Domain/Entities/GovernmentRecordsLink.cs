namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// The 4 shortcut buttons shown under Land/Farm Details on a scheme file
/// (Digital 7/12, View 7/12 Online, Find Survey/CTS Number, View Land
/// Records in the reference recording) -- genuinely new vs. the Python
/// original, which has no such table at all. Global, not per-scheme:
/// these are generic government record lookups a dealer needs regardless
/// of which scheme a file is under, editable from Scheme Settings.
/// </summary>
public class GovernmentRecordsLink : EntityBase
{
    public string Label { get; set; } = "";
    public string Url { get; set; } = "";
    public int SortOrder { get; set; } = 0;
}
