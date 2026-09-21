using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Pdf;
using QuestPDF.Fluent;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/invoices.py -- list/get, plus the PDF
/// rendering of the simple Tax Invoice print view via QuestPDF (see
/// TaxInvoiceDocument's own doc comment for what's ported vs.
/// deferred). Invoices are only ever created by converting a Quotation
/// (QuotationsController.ConvertToInvoice), same as the Python original
/// -- there's no direct POST here either.</summary>
[ApiController]
[Route("api/invoices")]
public class InvoicesController(AppDbContext db) : ControllerBase
{
    private static InvoiceOut ToDto(Invoice i) => new(
        i.Id, i.QuotationId, i.OrderId, i.SchemeFileId, i.FarmerId, i.InvoiceNumber, i.Date,
        i.SubtotalPaise, i.CgstPaise, i.SgstPaise, i.TotalPaise, i.PaidPaise, i.BalancePaise, i.Status,
        i.Items.Select(it => new InvoiceItemOut(it.Id, it.ProductId, it.Description, it.Quantity, it.Unit, it.RatePaise, it.AmountPaise)).ToList()
    );

    [HttpGet]
    public async Task<List<InvoiceOut>> List(string? search)
    {
        var query = db.Invoices.Include(i => i.Items).AsQueryable();
        if (!string.IsNullOrWhiteSpace(search))
        {
            query = query.Where(i =>
                i.InvoiceNumber.Contains(search) ||
                db.Farmers.Any(f => f.Id == i.FarmerId && f.Name.Contains(search)));
        }
        var invoices = await query.OrderByDescending(i => i.Id).ToListAsync();
        return invoices.Select(ToDto).ToList();
    }

    [HttpGet("{id:int}")]
    public async Task<ActionResult<InvoiceOut>> Get(int id)
    {
        var invoice = await db.Invoices.Include(i => i.Items).FirstOrDefaultAsync(i => i.Id == id);
        return invoice is null ? NotFound("Invoice not found") : ToDto(invoice);
    }

    [HttpGet("{id:int}/tax-invoice.pdf")]
    public async Task<IActionResult> TaxInvoicePdf(int id)
    {
        var invoice = await db.Invoices.Include(i => i.Items).FirstOrDefaultAsync(i => i.Id == id);
        if (invoice is null) return NotFound("Invoice not found");

        var farmer = await db.Farmers.FindAsync(invoice.FarmerId);
        var settings = await db.Settings.FirstOrDefaultAsync();

        var pdfBytes = new TaxInvoiceDocument(invoice, farmer, settings).GeneratePdf();
        return File(pdfBytes, "application/pdf", $"tax-invoice-{invoice.InvoiceNumber.Replace('/', '-')}.pdf");
    }

    [HttpGet("{id:int}/payments")]
    public async Task<ActionResult<List<PaymentOut>>> Payments(int id)
    {
        if (!await db.Invoices.AnyAsync(i => i.Id == id)) return NotFound("Invoice not found");
        var payments = await PaymentLedger.ListForInvoice(db, id);
        return payments.Select(p => new PaymentOut(p.Id, p.InvoiceId, p.Date, p.AmountPaise, p.Method, p.Note, p.RecordedBy)).ToList();
    }

    [HttpPost("{id:int}/payments")]
    public async Task<ActionResult<InvoiceOut>> RecordPayment(int id, PaymentIn payload, string? userName = "api")
    {
        try
        {
            await PaymentLedger.Record(db, id, payload.AmountPaise, payload.Method, userName ?? "api", payload.Date, payload.Note);
        }
        catch (PaymentLedger.PaymentValidationError e)
        {
            return e.Message == "Invoice not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }

        var invoice = await db.Invoices.Include(i => i.Items).FirstAsync(i => i.Id == id);
        return ToDto(invoice);
    }
}
