namespace PushkarIrrigation.Api.Dtos;

public record LandSummaryOut(int Id, string? Shivar, string? SurveyGatNo);

public record ProjectSummaryOut(int Id, string Name, string Status, string FinancialYear);

public record SchemeFileSummaryOut(int Id, string FileNumber, int SchemeId, string Status, string FinancialYear);

public record QuotationSummaryOut(int Id, string QuotationNumber, string Status, long GrandTotalPaise, int VersionNumber, bool IsLocked);

public record OrderSummaryOut(int Id, string OrderNumber, string Status, long GrandTotalPaise);

public record DeliveryChallanSummaryOut(int Id, string ChallanNumber, string Date);

public record FarmerDocumentSummaryOut(int Id, string DocType, string Status, int? SchemeFileId);

public record InvoiceSummaryOut(int Id, string InvoiceNumber, string Status, long TotalPaise, long PaidPaise, long BalancePaise);

public record PaymentSummaryOut(int Id, int InvoiceId, long AmountPaise, string Method, string Date);

public record SubsidyInstallmentSummaryOut(int Id, int SchemeFileId, int InstallmentNumber, string Label, string Status, long? AmountPaise, string? ReceivedDate);

public record FarmerTimelineEntryOut(int SchemeFileId, string SchemeFileNumber, string Status, string? Note, string UserName, DateTime AtUtc);

/// <summary>The customer's own full-architecture spec's "Farmer 360
/// profile" -- everything about a farmer, aggregated read-only from a
/// dozen tables by FarmerProfileLedger (PushkarIrrigation.Data). Every
/// list is a lightweight summary, not the full nested entity -- the
/// per-item detail already lives on each entity's own screen/endpoint;
/// this exists to show what a farmer has, not to duplicate it.</summary>
public record FarmerProfileOut(
    FarmerOut Farmer,
    List<LandSummaryOut> Lands,
    List<ProjectSummaryOut> Projects,
    List<SchemeFileSummaryOut> SchemeFiles,
    List<QuotationSummaryOut> Quotations,
    List<OrderSummaryOut> Orders,
    List<DeliveryChallanSummaryOut> Deliveries,
    List<FarmerDocumentSummaryOut> Documents,
    List<InvoiceSummaryOut> Invoices,
    List<PaymentSummaryOut> Payments,
    List<SubsidyInstallmentSummaryOut> SubsidyInstallments,
    List<FarmerTimelineEntryOut> Timeline
);
