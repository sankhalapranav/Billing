using Microsoft.AspNetCore.Mvc;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>The customer's own full-architecture spec's work-pending
/// dashboard board -- pending-by-stage counts across the 15-stage case
/// workflow, plus a financial summary. Logic lives in DashboardLedger
/// (PushkarIrrigation.Data), shared with Home.razor's own MAUI,
/// direct-DB version.</summary>
[ApiController]
[Route("api/dashboard")]
public class DashboardController(AppDbContext db) : ControllerBase
{
    [HttpGet("board")]
    public async Task<DashboardBoardOut> Board()
    {
        var board = await DashboardLedger.GetBoard(db);
        return new DashboardBoardOut(
            board.StageCounts.Select(s => new StageCountOut(s.Stage, s.Label, s.Count)).ToList(),
            new FinancialSummaryOut(
                board.Financials.TotalInvoicedPaise, board.Financials.TotalPaidPaise, board.Financials.TotalOutstandingPaise,
                board.Financials.SubsidyPendingPaise, board.Financials.SubsidyReceivedPaise
            )
        );
    }
}
