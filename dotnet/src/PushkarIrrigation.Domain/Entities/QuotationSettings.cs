namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Singleton, same pattern as <see cref="Settings"/> -- what a brand-new
/// quotation opens with, and the terms text printed at the foot of every
/// one. Port of Python's QuotationSettings (app/models/core.py), added
/// this session -- see TEST_REPORT.md §4af item 2.
/// </summary>
public class QuotationSettings : EntityBase
{
    public string? TermsText { get; set; }
    public int? DefaultCropId { get; set; }
    public string? DefaultSpacingLabel { get; set; }
    public string? DefaultIrrigationSetType { get; set; }
    public double DefaultCgstPct { get; set; } = 2.5;
    public double DefaultSgstPct { get; set; } = 2.5;
    public long DefaultFileExpensePaise { get; set; } = 0;
}
