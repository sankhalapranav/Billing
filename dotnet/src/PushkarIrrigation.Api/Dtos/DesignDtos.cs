namespace PushkarIrrigation.Api.Dtos;

public record DesignIn(
    string OrientationMode = "auto",
    double ScaleCmToM = 10.0,
    int SubmainCount = 1,
    string SubmainDirection = "vertical",
    double LateralMaxLengthM = 60.0,
    int ControlValveCount = 1,
    int FlushValveCount = 1,
    double? WaterSourceLatitude = null,
    double? WaterSourceLongitude = null
);

public record DesignOut(
    int Id,
    int SchemeFileId,
    string OrientationMode,
    double ScaleCmToM,
    int SubmainCount,
    string SubmainDirection,
    double LateralMaxLengthM,
    int ControlValveCount,
    int FlushValveCount,
    string Status,
    double? SuggestedLateralLengthM,
    int? EstimatedPlants,
    int? EstimatedDrippers,
    double? WaterSourceLatitude,
    double? WaterSourceLongitude
);

/// <summary>
/// The "Fill from calculation" numbers -- Drip installation area /
/// Suggested lateral / Estimated plants, exactly what the reference
/// recording's own summary row shows after "Use this as the plot area".
/// </summary>
public record DesignSummaryOut(double AreaHa, double SuggestedLateralLengthM, int EstimatedPlants, int EstimatedDrippers);
