using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Pdf;
using QuestPDF.Fluent;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/quotations.py -- list/create/get/update,
/// the totals recompute, convert-to-invoice, and (new) the Quotation
/// print PDF via QuestPDF -- see QuotationDocument's own doc comment
/// for why it's English-only rather than the reference's bilingual
/// Marathi layout.</summary>
[ApiController]
[Route("api/quotations")]
public class QuotationsController(AppDbContext db) : ControllerBase
{
    private static QuotationOut ToDto(Quotation q) => new(
        q.Id, q.SchemeFileId, q.SchemeId, q.FarmerId, q.QuotationNumber, q.Date,
        q.CropId, q.SpacingLabel, q.IrrigationSetType, q.AreaHa,
        q.CgstPct, q.SgstPct, q.SubsidyPct, q.FileExpensePaise, q.AmountDepositedPaise,
        q.SubtotalPaise, q.CgstPaise, q.SgstPaise, q.GrandTotalPaise, q.SubsidyPaise, q.FarmerPayablePaise,
        q.Status,
        q.Items.OrderBy(i => i.SortOrder).Select(i => new QuotationItemOut(
            i.Id, i.ProductId, i.Description, i.SizeSpec, i.Quantity, i.Unit, i.RatePaise, i.DiscountPct, i.AmountPaise, i.SortOrder
        )).ToList(),
        q.ApplicationId, q.BankName, q.BankBranch, q.BankAccountNo, q.BankIfscCode, q.ProjectId,
        q.VersionNumber, q.IsLocked, q.RootQuotationId, q.SupersededByQuotationId
    );

    private static void RecomputeTotals(Quotation q)
    {
        var lineItems = q.Items.Select(i => new QuotationEngine.LineItem(i.Quantity, i.RatePaise, i.DiscountPct)).ToList();
        var totals = QuotationEngine.ComputeTotals(lineItems, q.CgstPct, q.SgstPct, q.SubsidyPct, q.FileExpensePaise);
        q.SubtotalPaise = totals.SubtotalPaise;
        q.CgstPaise = totals.CgstPaise;
        q.SgstPaise = totals.SgstPaise;
        q.GrandTotalPaise = totals.GrandTotalPaise;
        q.SubsidyPaise = totals.SubsidyPaise;
        q.FarmerPayablePaise = totals.FarmerPayablePaise;
        foreach (var item in q.Items)
            item.AmountPaise = QuotationEngine.RoundToPaise(item.Quantity * item.RatePaise * (1.0 - item.DiscountPct / 100.0));
    }

    private async Task<string> NextQuotationNumberAsync(string prefix, string fyLabel)
    {
        var stub = $"{prefix}/{fyLabel}/";
        var count = await db.Quotations.CountAsync(q => q.QuotationNumber.StartsWith(stub));
        return $"{stub}{count + 1:D4}";
    }

    private async Task<string> NextInvoiceNumberAsync(string prefix, string fyLabel)
    {
        var stub = $"{prefix}/{fyLabel}/";
        var count = await db.Invoices.CountAsync(i => i.InvoiceNumber.StartsWith(stub));
        return $"{stub}{count + 1:D4}";
    }

    // Port of app/routers/quotations.py::materials_by_area -- the "Quick
    // Quotation" flow's own material list: the same Area(ha) reference
    // table BoqController.FromAreaLookup uses, returned as ready-to-save
    // quotation line items directly, since a quotation with no scheme
    // file behind it has nowhere to attach a BOQ. No route-ordering
    // trick needed here the way Python's own comment describes --
    // {id:int}'s route constraint already keeps a non-numeric path
    // segment like "materials-by-area" from ever matching it.
    [HttpGet("materials-by-area")]
    public async Task<ActionResult<List<QuotationItemIn>>> MaterialsByArea(double areaHa, string lateralSpacing)
    {
        PushkarIrrigation.Domain.Design.PipeLookup.Result lookup;
        try
        {
            lookup = PushkarIrrigation.Domain.Design.PipeLookup.Lookup(areaHa, lateralSpacing);
        }
        catch (ArgumentException e)
        {
            return BadRequest(e.Message);
        }

        var items = new List<QuotationItemIn>();
        var sortOrder = 0;

        foreach (var (sizeMm, lengthM) in lookup.PipeLengthsM)
        {
            if (lengthM <= 0) continue;
            var sizeSpec = $"{sizeMm} X 4 KG";
            var product = await CatalogMatcher.FindProductAsync(db, "Pipe", sizeSpec);
            items.Add(new QuotationItemIn(
                product?.Id, $"Main / Sub Main Line - {sizeSpec}", lengthM, "m",
                product?.DefaultRatePaise ?? 0, SizeSpec: sizeSpec, SortOrder: sortOrder));
            sortOrder++;
        }

        // Not auto-linked to a product -- same reasoning as
        // BoqController.FromAreaLookup: the table only names a lateral
        // *spacing*, which has no honest correspondence to a lateral
        // product's own dripper-class size in the catalog.
        items.Add(new QuotationItemIn(
            null, $"Lateral - Spacing {lookup.LateralSpacingLabel.Replace('x', ' ')} m", lookup.LateralLengthM, "m",
            0, SortOrder: sortOrder));
        sortOrder++;

        foreach (var valve in lookup.ControlValves)
        {
            var product = await CatalogMatcher.FindProductAsync(db, "Control Ball Valve", valve.SizeMm);
            items.Add(new QuotationItemIn(
                product?.Id, $"Control Ball Valve - {valve.SizeMm}", valve.Count, "No.",
                product?.DefaultRatePaise ?? 0, SizeSpec: valve.SizeMm, SortOrder: sortOrder));
            sortOrder++;
        }

        if (lookup.FlushValve is { } flush)
        {
            var product = await CatalogMatcher.FindProductAsync(db, "Flush Valve", flush.SizeMm);
            items.Add(new QuotationItemIn(
                product?.Id, $"Flush Valve - {flush.SizeMm}", flush.Count, "No.",
                product?.DefaultRatePaise ?? 0, SizeSpec: flush.SizeMm, SortOrder: sortOrder));
        }

        return items;
    }

    [HttpGet]
    public async Task<List<QuotationOut>> List(string? search, string? status, int? schemeFileId)
    {
        var query = db.Quotations.Include(q => q.Items).AsQueryable();
        if (!string.IsNullOrEmpty(status)) query = query.Where(q => q.Status == status);
        if (schemeFileId is not null) query = query.Where(q => q.SchemeFileId == schemeFileId);
        if (!string.IsNullOrEmpty(search))
        {
            query = query.Where(q =>
                q.QuotationNumber.Contains(search) ||
                db.Farmers.Any(f => f.Id == q.FarmerId && (f.Name.Contains(search) || (f.Mobile != null && f.Mobile.Contains(search)))));
        }
        var list = await query.OrderByDescending(q => q.Id).ToListAsync();
        return list.Select(ToDto).ToList();
    }

    [HttpGet("{id:int}")]
    public async Task<ActionResult<QuotationOut>> Get(int id)
    {
        var quotation = await db.Quotations.Include(q => q.Items).FirstOrDefaultAsync(q => q.Id == id);
        return quotation is null ? NotFound("Quotation not found") : ToDto(quotation);
    }

    [HttpPost]
    public async Task<ActionResult<QuotationOut>> Create(QuotationIn payload)
    {
        var farmer = await db.Farmers.FindAsync(payload.FarmerId);
        if (farmer is null) return NotFound("Farmer not found");

        var settings = await db.Settings.FirstOrDefaultAsync();
        var fy = FinancialYear.Current();
        var number = await NextQuotationNumberAsync(settings?.InvoicePrefix ?? "PSH", fy);

        var quotation = new Quotation
        {
            SchemeFileId = payload.SchemeFileId,
            SchemeId = payload.SchemeId,
            ProjectId = payload.ProjectId,
            FarmerId = payload.FarmerId,
            QuotationNumber = number,
            Date = payload.Date,
            CropId = payload.CropId,
            SpacingLabel = payload.SpacingLabel,
            IrrigationSetType = payload.IrrigationSetType,
            AreaHa = payload.AreaHa,
            CgstPct = payload.CgstPct,
            SgstPct = payload.SgstPct,
            SubsidyPct = payload.SubsidyPct,
            FileExpensePaise = payload.FileExpensePaise,
            AmountDepositedPaise = payload.AmountDepositedPaise,
            Status = "open",
            ExpiresAt = DateTime.UtcNow.AddDays(30).ToString("O"),
            ApplicationId = payload.ApplicationId,
            BankName = payload.BankName,
            BankBranch = payload.BankBranch,
            BankAccountNo = payload.BankAccountNo,
            BankIfscCode = payload.BankIfscCode,
        };

        // Sort order is trusted as sent (matching the Python router's own
        // behaviour: `item.setdefault("sort_order", i)` never actually
        // fires there either, since Pydantic's model_dump() always
        // includes sort_order with its own default of 0 when the client
        // omits it -- the real ordering guarantee comes from the React
        // frontend always sending an explicit, incrementing sort_order
        // per item, not from any server-side fallback).
        foreach (var item in payload.Items)
        {
            quotation.Items.Add(new QuotationItem
            {
                ProductId = item.ProductId,
                Description = item.Description,
                SizeSpec = item.SizeSpec,
                Quantity = item.Quantity,
                Unit = item.Unit,
                RatePaise = item.RatePaise,
                DiscountPct = item.DiscountPct,
                SortOrder = item.SortOrder,
            });
        }

        RecomputeTotals(quotation);
        db.Quotations.Add(quotation);
        await db.SaveChangesAsync();
        return ToDto(quotation);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<QuotationOut>> Update(int id, QuotationIn payload)
    {
        var quotation = await db.Quotations.Include(q => q.Items).FirstOrDefaultAsync(q => q.Id == id);
        if (quotation is null) return NotFound("Quotation not found");
        if (quotation.IsLocked)
            return Conflict("Quotation is locked (customer fixed) -- create a new version instead of editing it in place");

        quotation.SchemeFileId = payload.SchemeFileId;
        quotation.SchemeId = payload.SchemeId;
        quotation.ProjectId = payload.ProjectId;
        quotation.FarmerId = payload.FarmerId;
        quotation.Date = payload.Date;
        quotation.CropId = payload.CropId;
        quotation.SpacingLabel = payload.SpacingLabel;
        quotation.IrrigationSetType = payload.IrrigationSetType;
        quotation.AreaHa = payload.AreaHa;
        quotation.CgstPct = payload.CgstPct;
        quotation.SgstPct = payload.SgstPct;
        quotation.SubsidyPct = payload.SubsidyPct;
        quotation.FileExpensePaise = payload.FileExpensePaise;
        quotation.AmountDepositedPaise = payload.AmountDepositedPaise;
        quotation.ApplicationId = payload.ApplicationId;
        quotation.BankName = payload.BankName;
        quotation.BankBranch = payload.BankBranch;
        quotation.BankAccountNo = payload.BankAccountNo;
        quotation.BankIfscCode = payload.BankIfscCode;

        quotation.Items.Clear();
        // Sort order is trusted as sent (matching the Python router's own
        // behaviour: `item.setdefault("sort_order", i)` never actually
        // fires there either, since Pydantic's model_dump() always
        // includes sort_order with its own default of 0 when the client
        // omits it -- the real ordering guarantee comes from the React
        // frontend always sending an explicit, incrementing sort_order
        // per item, not from any server-side fallback).
        foreach (var item in payload.Items)
        {
            quotation.Items.Add(new QuotationItem
            {
                ProductId = item.ProductId,
                Description = item.Description,
                SizeSpec = item.SizeSpec,
                Quantity = item.Quantity,
                Unit = item.Unit,
                RatePaise = item.RatePaise,
                DiscountPct = item.DiscountPct,
                SortOrder = item.SortOrder,
            });
        }

        RecomputeTotals(quotation);
        await db.SaveChangesAsync();
        return ToDto(quotation);
    }

    /// <summary>The other side of Update's lock guard -- once a
    /// quotation is locked (customer fixed), this is how its rates get
    /// changed instead: a brand-new, again-editable version carrying the
    /// new numbers, with the old version's own numbers left untouched
    /// for history. FarmerId/SchemeFileId/SchemeId/ProjectId/bank
    /// details on the payload are ignored -- a version can't change a
    /// quotation's identity, only its priced content.</summary>
    [HttpPost("{id:int}/new-version")]
    public async Task<ActionResult<QuotationOut>> NewVersion(int id, QuotationIn payload, string? userName = "api")
    {
        var edits = new QuotationVersionLedger.VersionEdits(
            payload.AreaHa, payload.CgstPct, payload.SgstPct, payload.SubsidyPct, payload.FileExpensePaise, payload.AmountDepositedPaise,
            payload.Items.Select(i => new QuotationVersionLedger.ItemEdit(i.ProductId, i.Description, i.SizeSpec, i.Quantity, i.Unit, i.RatePaise, i.DiscountPct, i.SortOrder)).ToList()
        );

        Quotation nextVersion;
        try
        {
            nextVersion = await QuotationVersionLedger.CreateNextVersion(db, id, edits, userName ?? "api");
        }
        catch (QuotationVersionLedger.QuotationVersionError e)
        {
            return e.Message == "Quotation not found" ? NotFound(e.Message) : Conflict(e.Message);
        }

        return ToDto(nextVersion);
    }

    [HttpGet("{id:int}/versions")]
    public async Task<ActionResult<List<QuotationOut>>> Versions(int id)
    {
        List<Quotation> history;
        try
        {
            history = await QuotationVersionLedger.GetHistory(db, id);
        }
        catch (QuotationVersionLedger.QuotationVersionError e)
        {
            return NotFound(e.Message);
        }

        return history.Select(ToDto).ToList();
    }

    [HttpGet("{id:int}/quotation.pdf")]
    public async Task<IActionResult> QuotationPdf(int id)
    {
        var quotation = await db.Quotations.Include(q => q.Items).FirstOrDefaultAsync(q => q.Id == id);
        if (quotation is null) return NotFound("Quotation not found");

        var farmer = await db.Farmers.FindAsync(quotation.FarmerId);
        var crop = quotation.CropId is int cropId ? await db.Crops.FindAsync(cropId) : null;
        var settings = await db.Settings.FirstOrDefaultAsync();
        var quotationSettings = await db.QuotationSettings.FirstOrDefaultAsync();

        var pdfBytes = new QuotationDocument(quotation, farmer, crop, settings, quotationSettings).GeneratePdf();
        return File(pdfBytes, "application/pdf", $"quotation-{quotation.QuotationNumber.Replace('/', '-')}.pdf");
    }

    /// <summary>Port of app/routers/quotations.py::convert_to_invoice.
    /// post_invoice_stock_out (StockMovement) is deferred -- see
    /// PORT_STATUS.md.</summary>
    [HttpPost("{id:int}/convert-to-invoice")]
    public async Task<ActionResult<InvoiceOut>> ConvertToInvoice(int id, string userName = "api")
    {
        var quotation = await db.Quotations.Include(q => q.Items).FirstOrDefaultAsync(q => q.Id == id);
        if (quotation is null) return NotFound("Quotation not found");

        try
        {
            await TaxInvoiceGate.EnsurePresanctionRecorded(db, quotation);
        }
        catch (TaxInvoiceGate.TaxInvoiceValidationError e)
        {
            return BadRequest(e.Message);
        }

        var settings = await db.Settings.FirstOrDefaultAsync();
        var fy = FinancialYear.Current();
        var number = await NextInvoiceNumberAsync(settings?.InvoicePrefix ?? "PSH", fy);

        var invoice = new Invoice
        {
            QuotationId = quotation.Id,
            SchemeFileId = quotation.SchemeFileId,
            FarmerId = quotation.FarmerId,
            InvoiceNumber = number,
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            SubtotalPaise = quotation.SubtotalPaise,
            CgstPaise = quotation.CgstPaise,
            SgstPaise = quotation.SgstPaise,
            TotalPaise = quotation.GrandTotalPaise,
            PaidPaise = 0,
            BalancePaise = quotation.GrandTotalPaise,
            Status = "unpaid",
        };
        foreach (var item in quotation.Items)
        {
            invoice.Items.Add(new InvoiceItem
            {
                ProductId = item.ProductId,
                Description = item.Description,
                Quantity = item.Quantity,
                Unit = item.Unit,
                RatePaise = item.RatePaise,
                AmountPaise = item.AmountPaise,
            });
        }
        AuditLogger.RecordIfChanged(db, userName, "Quotation", quotation.Id, quotation.QuotationNumber, "Status", quotation.Status, "billed");
        quotation.Status = "billed";

        db.Invoices.Add(invoice);
        // Same ordering as PurchasesController.Create's own stock-in
        // post: the Invoice (and its Items, with real ids) must be
        // saved first so StockLedger.PostInvoiceStockOut's own
        // CurrentBalance lookups see this invoice's own row set, then a
        // second save persists the StockMovements it queues.
        await db.SaveChangesAsync();
        StockLedger.PostInvoiceStockOut(db, invoice);
        await db.SaveChangesAsync();

        if (invoice.SchemeFileId is int schemeFileId)
        {
            await TaxInvoiceGate.AdvanceToTaxInvoiceStage(db, schemeFileId, userName);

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
                await TaxInvoiceGate.AdvanceToAnnexuresStage(db, schemeFileId, userName);
            }
        }

        return new InvoiceOut(
            invoice.Id, invoice.QuotationId, invoice.OrderId, invoice.SchemeFileId, invoice.FarmerId, invoice.InvoiceNumber, invoice.Date,
            invoice.SubtotalPaise, invoice.CgstPaise, invoice.SgstPaise, invoice.TotalPaise, invoice.PaidPaise, invoice.BalancePaise, invoice.Status,
            invoice.Items.Select(it => new InvoiceItemOut(it.Id, it.ProductId, it.Description, it.Quantity, it.Unit, it.RatePaise, it.AmountPaise)).ToList()
        );
    }
}
