namespace PushkarIrrigation.Api.Dtos;

public record SubsidyRateOut(
    int Id,
    int SchemeId,
    string RevisionLabel,
    double ScStPct,
    double SmallFarmerPct,
    double OtherPct,
    double SmallFarmerThresholdHa,
    bool IsActive,
    string EffectiveFrom
);

public record SubsidyRateIn(
    string RevisionLabel,
    double ScStPct,
    double SmallFarmerPct,
    double OtherPct,
    double SmallFarmerThresholdHa,
    string EffectiveFrom
);
