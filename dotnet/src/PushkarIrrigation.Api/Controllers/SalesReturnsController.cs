using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Customer (Sales) Returns -- genuinely new, no Python precedent (see
/// PORT_STATUS.md's own Returns wave and ReturnsLedger.cs's own doc
/// comment for the shared create/validate/stock-reversal logic this
/// controller is a thin wrapper around).
/// </summary>
[ApiController]
[Route("api/sales-returns")]
public class SalesReturnsController(AppDbContext db) : ControllerBase
{
    private static SalesReturnOut ToDto(SalesReturn r) => new(
        r.Id, r.InvoiceId, r.Date, r.Reason, r.TotalPaise,
        r.Items.Select(i => new SalesReturnItemOut(i.Id, i.InvoiceItemId, i.ProductId, i.Quantity, i.RatePaise, i.AmountPaise, i.BatchNo)).ToList()
    );

    [HttpGet]
    public async Task<List<SalesReturnOut>> List(int? invoiceId)
    {
        var query = db.SalesReturns.Include(r => r.Items).AsQueryable();
        if (invoiceId is not null) query = query.Where(r => r.InvoiceId == invoiceId);
        var returns = await query.OrderByDescending(r => r.Id).ToListAsync();
        return returns.Select(ToDto).ToList();
    }

    /// <summary>What's still returnable on one invoice, line by line --
    /// the picker an "Add return" screen runs on, so it can cap each
    /// quantity input at what's actually left rather than let the
    /// operator type an over-return that Create would then reject.</summary>
    [HttpGet("returnable")]
    public async Task<ActionResult<List<ReturnableInvoiceItemOut>>> Returnable(int invoiceId)
    {
        var invoice = await db.Invoices.Include(i => i.Items).FirstOrDefaultAsync(i => i.Id == invoiceId);
        if (invoice is null) return NotFound("Invoice not found");

        var result = new List<ReturnableInvoiceItemOut>();
        foreach (var item in invoice.Items)
        {
            var remaining = await ReturnsLedger.RemainingSalesReturnableQuantity(db, item.Id);
            result.Add(new ReturnableInvoiceItemOut(item.Id, item.ProductId, item.Description, item.Quantity, remaining, item.RatePaise));
        }
        return result;
    }

    [HttpPost]
    public async Task<ActionResult<SalesReturnOut>> Create(SalesReturnIn payload)
    {
        try
        {
            var salesReturn = await ReturnsLedger.CreateSalesReturn(
                db, payload.InvoiceId, payload.Date, payload.Reason,
                payload.Items.Select(i => new ReturnsLedger.SalesReturnLineIn(i.InvoiceItemId, i.Quantity)).ToList());
            return ToDto(salesReturn);
        }
        catch (ReturnsLedger.ReturnValidationError e)
        {
            return e.Message == "Invoice not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
    }
}
