namespace PushkarIrrigation.Api.Dtos;

public record GovernmentRecordsLinkOut(int Id, string LabelEn, string LabelMr, string Url, int SortOrder);

public record GovernmentRecordsLinkIn(string LabelEn, string LabelMr, string Url);
