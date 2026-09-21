namespace PushkarIrrigation.Api.Dtos;

public record ProjectIn(int FarmerId, int LandParcelId, string Name, int? CropId = null, string? FinancialYear = null, string? Note = null);

public record ProjectOut(int Id, int FarmerId, int LandParcelId, string Name, int? CropId, string FinancialYear, string Status, string? Note);
