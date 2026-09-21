using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Pdf;
using QuestPDF.Fluent;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>The customer's own full-architecture spec's Order stage --
/// see Order.cs/OrderLedger.cs's own doc comments. Convert/List/Get
/// logic lives in OrderLedger (PushkarIrrigation.Data); the Annexure
/// 5/6/7 auto-generation on ConvertToInvoice is inlined here rather
/// than shared, same reasoning QuotationsController.ConvertToInvoice
/// already documents (where the PDFs get written to disk differs by
/// host).</summary>
[ApiController]
[Route("api")]
public class OrdersController(AppDbContext db) : ControllerBase
{
    private static OrderItemOut ToItemDto(OrderItem i) => new(
        i.Id, i.ProductId, i.Description, i.SizeSpec, i.Quantity, i.Unit, i.RatePaise, i.DiscountPct, i.AmountPaise,
        i.DeliveredQuantity, i.Quantity - i.DeliveredQuantity
    );

    private static OrderOut ToDto(Order o) => new(
        o.Id, o.QuotationId, o.FarmerId, o.ProjectId, o.SchemeFileId, o.OrderNumber, o.Date,
        o.SubtotalPaise, o.CgstPaise, o.SgstPaise, o.GrandTotalPaise, o.SubsidyPaise, o.FarmerPayablePaise,
        o.Status, o.Items.Select(ToItemDto).ToList()
    );

    [HttpGet("orders")]
    public async Task<List<OrderOut>> List(int? farmerId)
    {
        var query = db.Orders.Include(o => o.Items).AsQueryable();
        if (farmerId is not null) query = query.Where(o => o.FarmerId == farmerId);
        var orders = await query.OrderByDescending(o => o.Id).ToListAsync();
        return orders.Select(ToDto).ToList();
    }

    [HttpGet("orders/{id:int}")]
    public async Task<ActionResult<OrderOut>> Get(int id)
    {
        var order = await OrderLedger.Get(db, id);
        return order is null ? NotFound("Order not found") : ToDto(order);
    }

    [HttpPost("quotations/{quotationId:int}/convert-to-order")]
    public async Task<ActionResult<OrderOut>> ConvertToOrder(int quotationId, string? userName = "api")
    {
        try
        {
            var order = await OrderLedger.ConvertToOrder(db, quotationId, userName ?? "api");
            return ToDto(order);
        }
        catch (OrderLedger.OrderValidationError e)
        {
            return e.Message == "Quotation not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
    }

    [HttpPost("orders/{orderId:int}/convert-to-invoice")]
    public async Task<ActionResult<InvoiceOut>> ConvertToInvoice(int orderId, string? userName = "api")
    {
        Invoice invoice;
        try
        {
            invoice = await OrderLedger.ConvertToInvoice(db, orderId, userName ?? "api");
        }
        catch (OrderLedger.OrderValidationError e)
        {
            return e.Message == "Order not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }

        if (invoice.SchemeFileId is int schemeFileId)
        {
            var ctx = await PapersContextBuilder.BuildAsync(db, schemeFileId);
            if (ctx is not null)
            {
                var dir = UploadPaths.EnsureDirectory();
                foreach (var paperType in new[] { "annexure-5", "annexure-6", "annexure-7" })
                {
                    var bytes = AnnexureDocuments.Generate(ctx, [paperType]);
                    var dest = Path.Combine(dir, $"scheme_file_{schemeFileId}_{paperType.Replace('-', '_')}_{invoice.InvoiceNumber.Replace('/', '-')}.pdf");
                    await System.IO.File.WriteAllBytesAsync(dest, bytes);
                    db.FarmerDocuments.Add(new FarmerDocument
                    {
                        FarmerId = invoice.FarmerId,
                        SchemeFileId = schemeFileId,
                        DocType = paperType.Replace('-', '_'),
                        FilePath = dest,
                        Status = "uploaded",
                    });
                }
                await db.SaveChangesAsync();
                await TaxInvoiceGate.AdvanceToAnnexuresStage(db, schemeFileId, userName ?? "api");
            }
        }

        var full = await db.Invoices.Include(i => i.Items).FirstAsync(i => i.Id == invoice.Id);
        return new InvoiceOut(
            full.Id, full.QuotationId, full.OrderId, full.SchemeFileId, full.FarmerId, full.InvoiceNumber, full.Date,
            full.SubtotalPaise, full.CgstPaise, full.SgstPaise, full.TotalPaise, full.PaidPaise, full.BalancePaise, full.Status,
            full.Items.Select(it => new InvoiceItemOut(it.Id, it.ProductId, it.Description, it.Quantity, it.Unit, it.RatePaise, it.AmountPaise)).ToList()
        );
    }

    /// <summary>Wave Q's audit-trail hardening -- the real
    /// implementation of Order.Status's own documented "cancelled"
    /// value (anticipated since Wave K, never wired up). See
    /// OrderLedger.Cancel's own doc comment: never reverses stock
    /// already moved by a Delivery Challan (a Sales Return's job), and
    /// refused once the order's already been invoiced.</summary>
    [HttpPost("orders/{orderId:int}/cancel")]
    public async Task<ActionResult<OrderOut>> Cancel(int orderId, CancelReasonIn payload, string? userName = "api")
    {
        try
        {
            var order = await OrderLedger.Cancel(db, orderId, payload.Reason, userName ?? "api");
            return ToDto(await OrderLedger.Get(db, order.Id) ?? order);
        }
        catch (OrderLedger.OrderValidationError e)
        {
            return e.Message == "Order not found" ? NotFound(e.Message) : Conflict(e.Message);
        }
    }

    [HttpGet("products/{productId:int}/availability")]
    public async Task<ActionResult<AvailabilityOut>> Availability(int productId)
    {
        if (!await db.Products.AnyAsync(p => p.Id == productId)) return NotFound("Product not found");
        var row = await StockLedger.Availability(db, productId);
        return new AvailabilityOut(row.Physical, row.Reserved, row.Available);
    }
}
