namespace PushkarIrrigation.Api.Dtos;

public record FarmerOut(
    int Id,
    string Name,
    string? Mobile,
    string? AltMobile,
    string? AadhaarNumber,
    string? FarmerIdentityNumber,
    string Category,
    string? Address,
    int? DistrictId,
    int? TalukaId,
    int? VillageId
);

public record FarmerIn(
    string Name,
    string? Mobile,
    string? AltMobile,
    string? AadhaarNumber,
    string? FarmerIdentityNumber,
    string Category = "General",
    string? Address = null,
    int? DistrictId = null,
    int? TalukaId = null,
    int? VillageId = null
);
