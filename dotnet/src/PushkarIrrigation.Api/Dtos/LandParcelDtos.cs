namespace PushkarIrrigation.Api.Dtos;

public record LandParcelIn(
    int FarmerId,
    int? DistrictId = null,
    int? TalukaId = null,
    int? VillageId = null,
    string? Shivar = null,
    string? SurveyGatNo = null,
    string? Subdivision = null,
    double? Area712Ha = null,
    double? AreaMapHa = null,
    bool JointHolding = false
);

public record LandParcelOut(
    int Id,
    int FarmerId,
    int? DistrictId,
    int? TalukaId,
    int? VillageId,
    string? Shivar,
    string? SurveyGatNo,
    string? Subdivision,
    double? Area712Ha,
    double? AreaMapHa,
    bool JointHolding
);

/// <summary>One field corner as placed on the map, in click order (NW/NE/SE/SW by convention, not enforced).</summary>
public record LandParcelCornerIn(string Corner, double Latitude, double Longitude);

public record LandParcelCornerOut(int Id, string Corner, double Latitude, double Longitude, int Sequence);

/// <summary>
/// The "Area from the map" readout -- Geometry.AreaHa/SideLengthsM
/// applied to whatever corners are currently saved. Null AreaHa means
/// fewer than 3 corners are placed yet.
/// </summary>
public record LandParcelGeometryOut(double? AreaHa, List<double> SideLengthsM);
