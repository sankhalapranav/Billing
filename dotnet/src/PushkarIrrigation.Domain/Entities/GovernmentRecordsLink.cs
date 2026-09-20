namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Port of Python's GovtRecordLink (app/models/core.py) -- an earlier
/// pass on this port (before actually reading the real React
/// SchemeSettings.tsx/Products.tsx) mistakenly treated the reference
/// video's 4 Land/Farm Details buttons as a genuinely new feature and
/// seeded them with blank URLs "since the correct one can't be
/// guessed" -- but this table, its bilingual labels, and its real,
/// already-verified Maharashtra land-records URLs all already exist in
/// the Python original (SeedData.SeedGovernmentRecordsLinks carries
/// them over exactly, not guessed). Global, not per-scheme, same as
/// Python.
/// </summary>
public class GovernmentRecordsLink : EntityBase
{
    public string LabelMr { get; set; } = "";
    public string LabelEn { get; set; } = "";
    public string Url { get; set; } = "";
    public int SortOrder { get; set; } = 0;
    public bool IsActive { get; set; } = true;
}
