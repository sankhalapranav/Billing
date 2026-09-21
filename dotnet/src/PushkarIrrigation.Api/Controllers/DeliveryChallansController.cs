using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Pdf;
using QuestPDF.Fluent;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>The "Delivery Challan" step of the 15-stage farmer-case
/// workflow (see PORT_STATUS.md's Wave 89 section) -- generate/list/PDF
/// for a SchemeFile's delivery challans. Create/List logic lives in
/// DeliveryChallanLedger (PushkarIrrigation.Data), shared with
/// SchemeFiles.razor's own MAUI, direct-DB version.</summary>
[ApiController]
[Route("api")]
public class DeliveryChallansController(AppDbContext db) : ControllerBase
{
    private static DeliveryChallanOut ToDto(DeliveryChallan c) => new(
        c.Id, c.SchemeFileId, c.OrderId, c.ChallanNumber, c.Date, c.VehicleNo, c.Note, c.RecordedBy,
        c.Items.OrderBy(i => i.SortOrder).Select(i => new DeliveryChallanItemOut(i.Id, i.OrderItemId, i.ProductId, i.Name, i.BatchNo, i.CmlNo, i.SizeSpec, i.Quantity, i.Unit)).ToList()
    );

    [HttpGet("scheme-files/{schemeFileId:int}/delivery-challans")]
    public async Task<ActionResult<List<DeliveryChallanOut>>> List(int schemeFileId)
    {
        if (!await db.SchemeFiles.AnyAsync(f => f.Id == schemeFileId)) return NotFound("Scheme file not found");
        var challans = await DeliveryChallanLedger.ListForSchemeFile(db, schemeFileId);
        return challans.Select(ToDto).ToList();
    }

    [HttpPost("scheme-files/{schemeFileId:int}/delivery-challans")]
    public async Task<ActionResult<DeliveryChallanOut>> Create(int schemeFileId, DeliveryChallanIn payload, string? userName = "api")
    {
        try
        {
            var challan = await DeliveryChallanLedger.Create(db, schemeFileId, userName ?? "api", payload.VehicleNo, payload.Note);
            return ToDto(challan);
        }
        catch (DeliveryChallanLedger.DeliveryChallanValidationError e)
        {
            return NotFound(e.Message);
        }
    }

    [HttpGet("orders/{orderId:int}/delivery-challans")]
    public async Task<ActionResult<List<DeliveryChallanOut>>> ListForOrder(int orderId)
    {
        if (!await db.Orders.AnyAsync(o => o.Id == orderId)) return NotFound("Order not found");
        var challans = await DeliveryChallanLedger.ListForOrder(db, orderId);
        return challans.Select(ToDto).ToList();
    }

    [HttpPost("orders/{orderId:int}/delivery-challans")]
    public async Task<ActionResult<DeliveryChallanOut>> CreateFromOrder(int orderId, DeliveryChallanFromOrderIn payload, string? userName = "api")
    {
        try
        {
            var lines = payload.Lines.Select(l => new DeliveryChallanLedger.DeliveryLineIn(l.OrderItemId, l.Quantity, l.BatchNo)).ToList();
            var challan = await DeliveryChallanLedger.CreateFromOrder(db, orderId, lines, userName ?? "api", payload.VehicleNo, payload.Note);
            return ToDto(challan);
        }
        catch (DeliveryChallanLedger.DeliveryChallanValidationError e)
        {
            return e.Message == "Order not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
    }

    [HttpGet("delivery-challans/{id:int}/pdf")]
    public async Task<IActionResult> Pdf(int id)
    {
        var challan = await DeliveryChallanLedger.Get(db, id);
        if (challan is null) return NotFound("Delivery challan not found");

        var schemeFile = challan.SchemeFileId is int schemeFileId ? await db.SchemeFiles.FindAsync(schemeFileId) : null;
        var farmer = schemeFile is not null
            ? await db.Farmers.FindAsync(schemeFile.FarmerId)
            : challan.OrderId is int orderId && await db.Orders.FindAsync(orderId) is { } order
                ? await db.Farmers.FindAsync(order.FarmerId)
                : null;
        var settings = await db.Settings.FirstOrDefaultAsync();

        var pdfBytes = new DeliveryChallanDocument(challan, farmer, schemeFile, settings).GeneratePdf();
        return File(pdfBytes, "application/pdf", $"delivery-challan-{challan.ChallanNumber.Replace('/', '-')}.pdf");
    }
}
