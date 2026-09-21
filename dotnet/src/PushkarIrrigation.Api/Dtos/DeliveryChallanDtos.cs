namespace PushkarIrrigation.Api.Dtos;

public record DeliveryChallanItemOut(int Id, string Name, string? BatchNo, string? CmlNo, string? SizeSpec, double Quantity, string Unit);

public record DeliveryChallanOut(int Id, int SchemeFileId, string ChallanNumber, string Date, string? VehicleNo, string? Note, string RecordedBy, List<DeliveryChallanItemOut> Items);

public record DeliveryChallanIn(string? VehicleNo, string? Note);
