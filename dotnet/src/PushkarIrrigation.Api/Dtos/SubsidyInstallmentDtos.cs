namespace PushkarIrrigation.Api.Dtos;

public record SubsidyInstallmentOut(int Id, int SchemeFileId, int InstallmentNumber, string Label, double Percentage, long? AmountPaise, string? ReceivedDate, string Status, string? Note);

public record SubsidyReceiptIn(long AmountPaise, string ReceivedDate, string? Note);
