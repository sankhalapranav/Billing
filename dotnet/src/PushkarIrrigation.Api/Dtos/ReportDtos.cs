namespace PushkarIrrigation.Api.Dtos;

public record SalesReportRow(string InvoiceNumber, string Date, string FarmerName, decimal TotalRupees);
public record PurchaseReportRow(string BillNo, string BillDate, string SupplierName, decimal TotalRupees);
public record FarmersReportRow(string Name, string? Mobile, string Village);
public record QuotationsReportRow(string QuotationNumber, string Date, string Status, decimal GrandTotalRupees);

public record SchemeDashboardVillageRow(string Village, int Count, double AreaHa);

public record SchemeDashboardOut(
    int FilesCount,
    double AreaCoveredHa,
    Dictionary<string, int> StageCounts,
    List<SchemeDashboardVillageRow> ByVillage
);
