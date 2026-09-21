namespace PushkarIrrigation.Api.Dtos;

public record DeliveryChallanItemOut(int Id, int? OrderItemId, int? ProductId, string Name, string? BatchNo, string? CmlNo, string? SizeSpec, double Quantity, string Unit);

public record DeliveryChallanOut(int Id, int? SchemeFileId, int? OrderId, string ChallanNumber, string Date, string? VehicleNo, string? Note, string RecordedBy, List<DeliveryChallanItemOut> Items);

public record DeliveryChallanIn(string? VehicleNo, string? Note);

public record DeliveryLineIn(int OrderItemId, double Quantity, string? BatchNo);

public record DeliveryChallanFromOrderIn(List<DeliveryLineIn> Lines, string? VehicleNo = null, string? Note = null);
