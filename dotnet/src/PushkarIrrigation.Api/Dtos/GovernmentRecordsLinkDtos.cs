namespace PushkarIrrigation.Api.Dtos;

public record GovernmentRecordsLinkOut(int Id, string Label, string Url, int SortOrder);

public record GovernmentRecordsLinkIn(string Label, string Url);
