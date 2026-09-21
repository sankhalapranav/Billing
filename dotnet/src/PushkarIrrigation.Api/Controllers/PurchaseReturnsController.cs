using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Purchase Returns -- mirrors SalesReturnsController structurally; see
/// its own doc comment and ReturnsLedger.cs for the shared logic.
/// </summary>
[ApiController]
[Route("api/purchase-returns")]
public class PurchaseReturnsController(AppDbContext db) : ControllerBase
{
    private static PurchaseReturnOut ToDto(PurchaseReturn r) => new(
        r.Id, r.PurchaseId, r.Date, r.Reason, r.TotalPaise,
        r.Items.Select(i => new PurchaseReturnItemOut(i.Id, i.PurchaseItemId, i.ProductId, i.Quantity, i.RatePaise, i.AmountPaise, i.BatchNo)).ToList()
    );

    [HttpGet]
    public async Task<List<PurchaseReturnOut>> List(int? purchaseId)
    {
        var query = db.PurchaseReturns.Include(r => r.Items).AsQueryable();
        if (purchaseId is not null) query = query.Where(r => r.PurchaseId == purchaseId);
        var returns = await query.OrderByDescending(r => r.Id).ToListAsync();
        return returns.Select(ToDto).ToList();
    }

    [HttpGet("returnable")]
    public async Task<ActionResult<List<ReturnablePurchaseItemOut>>> Returnable(int purchaseId)
    {
        var purchase = await db.Purchases.Include(p => p.Items).FirstOrDefaultAsync(p => p.Id == purchaseId);
        if (purchase is null) return NotFound("Purchase not found");

        var result = new List<ReturnablePurchaseItemOut>();
        foreach (var item in purchase.Items)
        {
            var remaining = await ReturnsLedger.RemainingPurchaseReturnableQuantity(db, item.Id);
            result.Add(new ReturnablePurchaseItemOut(item.Id, item.ProductId, item.Quantity, remaining, item.RatePaise));
        }
        return result;
    }

    [HttpPost]
    public async Task<ActionResult<PurchaseReturnOut>> Create(PurchaseReturnIn payload)
    {
        try
        {
            var purchaseReturn = await ReturnsLedger.CreatePurchaseReturn(
                db, payload.PurchaseId, payload.Date, payload.Reason,
                payload.Items.Select(i => new ReturnsLedger.PurchaseReturnLineIn(i.PurchaseItemId, i.Quantity)).ToList());
            return ToDto(purchaseReturn);
        }
        catch (ReturnsLedger.ReturnValidationError e)
        {
            return e.Message == "Purchase not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
    }
}
