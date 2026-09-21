namespace PushkarIrrigation.Api.Dtos;

public record CurrentStockOut(int ProductId, string Category, string SizeSpec, string Unit, double Balance);

public record StockMovementOut(string MovementType, string ReferenceType, int? ReferenceId, double Quantity, double BalanceAfter, string MovedAt);
