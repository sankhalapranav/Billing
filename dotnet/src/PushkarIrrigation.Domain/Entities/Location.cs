namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Port of Python's District (app/models/core.py). Seeded from India's
/// Local Government Directory (LGD) data, same as the Python backend's
/// own seed.py -- see PushkarIrrigation.Data/SeedAssets/mh_districts.csv
/// and SeedData.cs's own SeedLocations.
/// </summary>
public class District : EntityBase
{
    public string NameEn { get; set; } = "";
    public string NameMr { get; set; } = "";
    public string? LgdCode { get; set; }
    public string State { get; set; } = "Maharashtra";

    public List<Taluka> Talukas { get; set; } = new();
}

/// <summary>Port of Python's Taluka (app/models/core.py).</summary>
public class Taluka : EntityBase
{
    public int DistrictId { get; set; }
    public string NameEn { get; set; } = "";
    public string NameMr { get; set; } = "";
    public string? LgdCode { get; set; }

    public List<Village> Villages { get; set; } = new();
}

/// <summary>Port of Python's Village (app/models/core.py). No District
/// FK directly -- same as the Python model, resolve via Taluka.</summary>
public class Village : EntityBase
{
    public int TalukaId { get; set; }
    public string NameEn { get; set; } = "";
    public string NameMr { get; set; } = "";
    public string? LgdCode { get; set; }
    public string? BhunakashaCode { get; set; }
}

/// <summary>Port of Python's Crop (app/models/core.py).</summary>
public class Crop : EntityBase
{
    public string NameEn { get; set; } = "";
    public string NameMr { get; set; } = "";
    public double DefaultRowSpacingM { get; set; } = 1.2;
    public double DefaultPlantSpacingM { get; set; } = 0.6;
}
