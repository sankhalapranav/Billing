namespace PushkarIrrigation.Api.Dtos;

public record OrderItemOut(int Id, int? ProductId, string Description, string? SizeSpec, double Quantity, string Unit, long RatePaise, double DiscountPct, long AmountPaise, double DeliveredQuantity, double RemainingQuantity);

public record OrderOut(
    int Id, int QuotationId, int FarmerId, int? ProjectId, int? SchemeFileId, string OrderNumber, string Date,
    long SubtotalPaise, long CgstPaise, long SgstPaise, long GrandTotalPaise, long SubsidyPaise, long FarmerPayablePaise,
    string Status, List<OrderItemOut> Items
);

public record AvailabilityOut(double Physical, double Reserved, double Available);
