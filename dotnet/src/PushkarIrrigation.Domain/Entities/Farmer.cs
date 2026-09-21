namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Port of Python's Farmer (app/models/farmers.py). DistrictId/TalukaId/
/// VillageId are kept as plain nullable ints for now, not real EF
/// relationships -- the District/Taluka/Village location master (36
/// districts / 355 talukas / 44,595 villages) hasn't been ported yet.
/// This is a known, deliberate gap in this first vertical slice, not an
/// oversight -- see the .NET port's own PORT_STATUS.md.
/// </summary>
public class Farmer : EntityBase
{
    public string Name { get; set; } = "";
    public string? Mobile { get; set; }
    public string? AltMobile { get; set; }
    public string? AadhaarNumber { get; set; }
    public string? FarmerIdentityNumber { get; set; }
    public string Category { get; set; } = "General";
    public string? Address { get; set; }
    public int? DistrictId { get; set; }
    public int? TalukaId { get; set; }
    public int? VillageId { get; set; }
}

/// <summary>
/// Port of Python's FarmerDocument (app/models/farmers.py) -- an
/// uploaded file (presanction letter, 7/12 extract, or any other
/// doc_type) linked to a farmer and, when it came from a specific
/// filing, that SchemeFile too.
/// </summary>
public class FarmerDocument : EntityBase
{
    public int FarmerId { get; set; }
    public int? SchemeFileId { get; set; }
    public string DocType { get; set; } = "";
    public string FilePath { get; set; } = "";
    public string Status { get; set; } = "uploaded";
}
