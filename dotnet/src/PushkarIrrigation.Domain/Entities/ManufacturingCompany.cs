namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Port of Python's ManufacturingCompany (app/models/core.py), including
/// this session's own expansion from 3 to 5 CML fields plus contact
/// fields (matching the reference recording's Scheme Settings screen --
/// see TEST_REPORT.md §4af item 3).
/// </summary>
public class ManufacturingCompany : EntityBase
{
    public string Name { get; set; } = "";
    public string? TechnicalRepresentativeName { get; set; }
    public string? LayoutPreparedBy { get; set; }
    public string? Mobile { get; set; }
    public string? CmlPipe { get; set; }

    // A pipe's own submain run is sometimes certified separately from the
    // main line by the company -- kept distinct from CmlPipe (which
    // covers the main line), matching the Python model's own comment.
    public string? CmlSubMainLine { get; set; }
    public string? CmlLateral { get; set; }
    public string? CmlFilter { get; set; }
    public string? CmlSandFilter { get; set; }
    public string? Gstin { get; set; }
    public string? Address { get; set; }

    // Genuinely new -- spec section 25's non-negotiable "a GST
    // registration can represent at most 2 active drip-irrigation
    // companies at a time" rule (see CompanyGovernanceLedger's own doc
    // comment). Both default to the pre-existing, ungoverned behaviour
    // (IsDripCompany false, IsActive true) so every company row from
    // before this field existed keeps working exactly as it did --
    // only a company explicitly marked as a drip company is ever
    // counted against the cap.
    public bool IsDripCompany { get; set; } = false;
    public bool IsActive { get; set; } = true;
}
