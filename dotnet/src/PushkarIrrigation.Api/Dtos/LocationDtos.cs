namespace PushkarIrrigation.Api.Dtos;

public record DistrictOut(int Id, string NameMr, string NameEn);

public record TalukaOut(int Id, int DistrictId, string NameMr, string NameEn);

public record VillageOut(int Id, int TalukaId, string NameMr, string NameEn);

public record DistrictCreateIn(string NameEn, string NameMr);

public record TalukaCreateIn(int DistrictId, string NameEn, string NameMr);

public record VillageCreateIn(int TalukaId, string NameEn, string NameMr);
