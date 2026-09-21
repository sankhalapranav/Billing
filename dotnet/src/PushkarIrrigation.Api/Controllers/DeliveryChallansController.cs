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
        c.Id, c.SchemeFileId, c.ChallanNumber, c.Date, c.VehicleNo, c.Note, c.RecordedBy,
        c.Items.OrderBy(i => i.SortOrder).Select(i => new DeliveryChallanItemOut(i.Id, i.Name, i.BatchNo, i.CmlNo, i.SizeSpec, i.Quantity, i.Unit)).ToList()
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

    [HttpGet("delivery-challans/{id:int}/pdf")]
    public async Task<IActionResult> Pdf(int id)
    {
        var challan = await DeliveryChallanLedger.Get(db, id);
        if (challan is null) return NotFound("Delivery challan not found");

        var schemeFile = await db.SchemeFiles.FindAsync(challan.SchemeFileId);
        var farmer = schemeFile is null ? null : await db.Farmers.FindAsync(schemeFile.FarmerId);
        var settings = await db.Settings.FirstOrDefaultAsync();

        var pdfBytes = new DeliveryChallanDocument(challan, farmer, schemeFile, settings).GeneratePdf();
        return File(pdfBytes, "application/pdf", $"delivery-challan-{challan.ChallanNumber.Replace('/', '-')}.pdf");
    }
}
