namespace PushkarIrrigation.Api.Dtos;

public record SalesReportRow(string InvoiceNumber, string Date, string FarmerName, decimal TotalRupees);
public record PurchaseReportRow(string BillNo, string BillDate, string SupplierName, decimal TotalRupees);
public record FarmersReportRow(string Name, string? Mobile, string Village);
public record QuotationsReportRow(string QuotationNumber, string Date, string Status, decimal GrandTotalRupees);

public record DesignMaterialsReportRow(string Name, double Quantity, string Unit, decimal AmountRupees);

/// <summary>Port of reports.py's stock report -- delegates to the same
/// current_stock logic StockController.Current exposes directly (see
/// StockLedger.CurrentStock), columns matching the Python original.</summary>
public record StockReportRow(string Category, string SizeSpec, string Unit, double Balance);

public record SchemeDashboardVillageRow(string Village, int Count, double AreaHa);

/// <summary>
/// One row of the reference recording's own "Held on the Register"
/// table -- a manufacturer's current closing stock balance (this
/// financial year) across all nine fixed BIS component categories,
/// straight from PurchaseLedger.PurchaseRegister's own ClosingBalances.
/// Not scoped to this scheme specifically (it's a cross-link into the
/// stock ledger, same as the reference app's own "Stock Book" button
/// next to this table) -- every manufacturer with any purchase
/// activity this financial year gets a row.
/// </summary>
public record HeldOnRegisterRow(
    string Make,
    double PvcPipe,
    double Lateral,
    double EmitterOnline,
    double EmitterInline,
    double Filter,
    double Dripper,
    double SprinklerPipePolyethylene,
    double SprinklerPipeQcpp,
    double RotatingNozzle
);

public record SchemeDashboardOut(
    int FilesCount,
    double AreaCoveredHa,
    Dictionary<string, int> StageCounts,
    List<SchemeDashboardVillageRow> ByVillage,
    List<HeldOnRegisterRow> HeldOnRegister
);
