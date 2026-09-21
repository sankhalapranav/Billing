namespace PushkarIrrigation.Api.Dtos;

public record StageCountOut(string Stage, string Label, int Count);

public record FinancialSummaryOut(
    long TotalInvoicedPaise, long TotalPaidPaise, long TotalOutstandingPaise,
    long SubsidyPendingPaise, long SubsidyReceivedPaise
);

/// <summary>The customer's own full-architecture spec's work-pending
/// dashboard board (pending-by-stage counts + financial summary) -- see
/// DashboardLedger's own doc comment.</summary>
public record DashboardBoardOut(List<StageCountOut> StageCounts, FinancialSummaryOut Financials);
