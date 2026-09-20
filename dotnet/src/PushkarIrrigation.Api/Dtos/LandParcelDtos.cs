namespace PushkarIrrigation.Api.Dtos;

public record LandParcelIn(
    int FarmerId,
    int? DistrictId = null,
    int? TalukaId = null,
    int? VillageId = null,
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
    string? SurveyGatNo,
    string? Subdivision,
    double? Area712Ha,
    double? AreaMapHa,
    bool JointHolding
);
