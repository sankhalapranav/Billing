using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's work-pending dashboard:
/// how many open cases sit at each of the 15 CaseStages (so a shop
/// owner can see where the backlog actually is, not just a farmer
/// count), plus a financial summary (invoiced/paid/outstanding,
/// subsidy pending/received). Pending-by-stage deliberately excludes
/// CaseStages.CaseClosed -- a closed case isn't "pending" anything, so
/// counting it would make the board look busier than the shop actually
/// is. Every other stage is included even at zero, so the board's
/// shape is stable regardless of which stages currently have work in
/// them.
/// </summary>
public static class DashboardLedger
{
    public sealed record StageCount(string Stage, string Label, int Count);

    public sealed record FinancialSummary(
        long TotalInvoicedPaise, long TotalPaidPaise, long TotalOutstandingPaise,
        long SubsidyPendingPaise, long SubsidyReceivedPaise
    );

    public sealed record Board(List<StageCount> StageCounts, FinancialSummary Financials);

    public static async Task<Board> GetBoard(AppDbContext db)
    {
        var statusCounts = await db.SchemeFiles
            .Where(f => f.Status != CaseStages.CaseClosed)
            .GroupBy(f => f.Status)
            .Select(g => new { Status = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Status, x => x.Count);

        var stageCounts = CaseStages.Ordered
            .Where(stage => stage != CaseStages.CaseClosed)
            .Select(stage => new StageCount(stage, CaseStages.LabelsEn[stage], statusCounts.GetValueOrDefault(stage, 0)))
            .ToList();

        var invoices = await db.Invoices.ToListAsync();
        var totalInvoiced = invoices.Sum(i => i.TotalPaise);
        var totalPaid = invoices.Sum(i => i.PaidPaise);
        var totalOutstanding = invoices.Sum(i => i.BalancePaise);

        var installments = await db.SubsidyInstallments.ToListAsync();
        var subsidyReceived = installments.Where(s => s.Status == "received").Sum(s => s.AmountPaise ?? 0);
        var subsidyPending = installments.Where(s => s.Status == "pending").Sum(s => s.AmountPaise ?? 0);

        return new Board(stageCounts, new FinancialSummary(totalInvoiced, totalPaid, totalOutstanding, subsidyPending, subsidyReceived));
    }
}
