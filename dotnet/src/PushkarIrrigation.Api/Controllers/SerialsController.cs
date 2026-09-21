using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>The customer's own full-architecture spec's Purchase -&gt;
/// Batch/Serial -&gt; Delivery -&gt; Farmer -&gt; Invoice -&gt; Warranty
/// traceability chain (section 40) for serial-tracked equipment.
/// Recording serials at purchase time is inlined in
/// PurchasesController.Create (needs each PurchaseItem's own real Id);
/// everything else -- what's available to sell, assigning serials to an
/// invoice line, and the full trace lookup -- lives here. Logic itself
/// lives in SerialLedger (PushkarIrrigation.Data).</summary>
[ApiController]
[Route("api")]
public class SerialsController(AppDbContext db) : ControllerBase
{
    private static ProductSerialOut ToDto(ProductSerial s) => new(s.Id, s.ProductId, s.SerialNumber, s.EngineNumber, s.ChassisNumber, s.Status);

    [HttpGet("products/{productId:int}/serials")]
    public async Task<ActionResult<List<ProductSerialOut>>> AvailableSerials(int productId)
    {
        if (!await db.Products.AnyAsync(p => p.Id == productId)) return NotFound("Product not found");
        var serials = await SerialLedger.AvailableSerials(db, productId);
        return serials.Select(ToDto).ToList();
    }

    [HttpPost("invoice-items/{invoiceItemId:int}/serials")]
    public async Task<IActionResult> AssignSerials(int invoiceItemId, AssignSerialsIn payload)
    {
        try
        {
            await SerialLedger.AssignToInvoiceItem(db, invoiceItemId, payload.SerialNumbers);
        }
        catch (SerialLedger.SerialValidationError e)
        {
            return e.Message is "Invoice item not found" or "Invoice not found"
                ? NotFound(e.Message)
                : BadRequest(e.Message);
        }
        return Ok();
    }

    [HttpGet("serials/{serialNumber}/trace")]
    public async Task<ActionResult<SerialTraceOut>> Trace(string serialNumber)
    {
        SerialLedger.TraceRow row;
        try
        {
            row = await SerialLedger.Trace(db, serialNumber);
        }
        catch (SerialLedger.SerialValidationError e)
        {
            return NotFound(e.Message);
        }

        return new SerialTraceOut(
            row.SerialNumber, row.EngineNumber, row.ChassisNumber, row.Status,
            row.ProductId, row.ProductSizeSpec,
            row.PurchaseId, row.PurchaseBillNo, row.PurchaseBillDate,
            row.InvoiceId, row.InvoiceNumber, row.InvoiceDate,
            row.FarmerId, row.FarmerName, row.SoldOn, row.WarrantyExpiresOn
        );
    }
}
