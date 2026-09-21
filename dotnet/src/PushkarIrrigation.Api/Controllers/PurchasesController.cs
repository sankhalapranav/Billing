using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of the `router` half of app/routers/purchases.py, including
/// Annexure 5A CSV export/import (BOQ is still deferred -- see
/// PORT_STATUS.md). `total_paise` is computed from Items (PurchaseItem,
/// the shop's own priced stock-in lines) when present, 0 for a purchase
/// carrying only BIS component quantities -- same as the Python original.
/// </summary>
[ApiController]
[Route("api/purchases")]
public class PurchasesController(AppDbContext db) : ControllerBase
{
    private static PurchaseOut ToDto(Purchase p) => new(
        p.Id, p.SupplierId, p.ManufacturingCompanyId, p.BillNo, p.BillDate, p.FinancialYear, p.TotalPaise,
        p.ComponentItems.Select(i => new PurchaseComponentItemOut(i.CategoryCode, i.Quantity)).ToList(),
        p.Items.Select(i => new PurchaseItemOut(i.Id, i.ProductId, i.Quantity, i.RatePaise, i.GstPct, i.AmountPaise, i.BatchNo, i.IsBillable, i.PaymentMode, i.CgstPaise, i.SgstPaise, i.IgstPaise)).ToList()
    );

    [HttpGet]
    public async Task<List<PurchaseOut>> List(string? financialYear, int? companyId)
    {
        var query = db.Purchases.Include(p => p.ComponentItems).Include(p => p.Items).AsQueryable();
        if (financialYear is not null) query = query.Where(p => p.FinancialYear == financialYear);
        if (companyId is not null) query = query.Where(p => p.ManufacturingCompanyId == companyId);
        var purchases = await query.OrderByDescending(p => p.Id).ToListAsync();
        return purchases.Select(ToDto).ToList();
    }

    [HttpPost]
    public async Task<ActionResult<PurchaseOut>> Create(PurchaseIn payload)
    {
        var supplier = await db.Suppliers.FindAsync(payload.SupplierId);
        if (supplier is null) return NotFound("Supplier not found");
        var dealerState = (await db.Settings.FirstOrDefaultAsync())?.State;

        // Validated before anything is saved -- see
        // SerialLedger.ValidateSerialsForPurchase's own doc comment for
        // why (a bad serial list must never leave a partially-created
        // Purchase behind).
        foreach (var item in payload.Items ?? [])
        {
            if (item.Serials is not { Count: > 0 } serials) continue;
            var product = await db.Products.FindAsync(item.ProductId);
            if (product is null) return NotFound("Product not found");
            try
            {
                await SerialLedger.ValidateSerialsForPurchase(db, product, item.Quantity,
                    serials.Select(s => new SerialLedger.SerialIn(s.SerialNumber, s.EngineNumber, s.ChassisNumber)).ToList());
            }
            catch (SerialLedger.SerialValidationError e)
            {
                return BadRequest(e.Message);
            }
        }

        var purchase = new Purchase
        {
            SupplierId = payload.SupplierId,
            ManufacturingCompanyId = payload.ManufacturingCompanyId,
            BillNo = payload.BillNo,
            BillDate = payload.BillDate,
            FinancialYear = payload.FinancialYear,
            TotalPaise = 0,
        };
        foreach (var (code, qty) in payload.ComponentQuantities)
        {
            if (BisCategories.Codes.Contains(code) && qty != 0)
                purchase.ComponentItems.Add(new PurchaseComponentItem { CategoryCode = code, Quantity = qty });
        }
        long totalPaise = 0;
        foreach (var item in payload.Items ?? [])
        {
            var amountPaise = (long)Math.Round(item.Quantity * item.RatePaise);
            totalPaise += amountPaise;
            var gst = GstSplitter.Split(amountPaise, item.GstPct, dealerState, supplier.State);
            purchase.Items.Add(new PurchaseItem
            {
                ProductId = item.ProductId,
                Quantity = item.Quantity,
                RatePaise = item.RatePaise,
                GstPct = item.GstPct,
                AmountPaise = amountPaise,
                BatchNo = item.BatchNo,
                IsBillable = item.IsBillable,
                PaymentMode = item.PaymentMode,
                CgstPaise = gst.CgstPaise,
                SgstPaise = gst.SgstPaise,
                IgstPaise = gst.IgstPaise,
            });
        }
        purchase.TotalPaise = totalPaise;
        db.Purchases.Add(purchase);
        // Same ordering Python's own create endpoint uses: the Purchase
        // (and its Items, with real ids) must be saved before posting
        // stock movements, since each StockMovement references the
        // purchase's own id and StockLedger.CurrentBalance needs prior
        // movements already committed to compute the next running total.
        await db.SaveChangesAsync();
        StockLedger.PostPurchaseStockIn(db, purchase);
        await db.SaveChangesAsync();

        // Serial/engine/chassis capture (spec section 40) -- needs each
        // PurchaseItem's own real Id, hence done after the save above.
        // Zips payload.Items 1:1 against purchase.Items since both were
        // built by the same in-order loop. Already validated above, so
        // this only fails on a genuine concurrent-save race.
        var payloadItems = payload.Items ?? [];
        for (var i = 0; i < payloadItems.Count; i++)
        {
            if (payloadItems[i].Serials is { Count: > 0 } serials)
            {
                await SerialLedger.RecordSerialsForPurchase(db, purchase.Items[i],
                    serials.Select(s => new SerialLedger.SerialIn(s.SerialNumber, s.EngineNumber, s.ChassisNumber)).ToList());
            }
        }

        return ToDto(purchase);
    }

    /// <summary>Port of purchases.py's batches endpoint -- see
    /// StockLedger.Batches's own doc comment for what it computes and
    /// its documented FIFO caveat.</summary>
    [HttpGet("batches")]
    public async Task<List<PurchaseBatchOut>> Batches(int? productId)
    {
        var rows = await StockLedger.Batches(db, productId);
        return rows.Select(r => new PurchaseBatchOut(r.BatchNo, r.ProductId, r.TotalQuantity, r.AllocatedQuantity, r.RemainingQuantity)).ToList();
    }

    [HttpGet("annexure-5a")]
    public ActionResult<PurchaseLedger.PurchaseRegisterResult> Annexure5A(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        return PurchaseLedger.PurchaseRegister(db, companyId, fy);
    }

    [HttpGet("annexure-5a/pdf")]
    public async Task<IActionResult> Annexure5APdf(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = PurchaseLedger.PurchaseRegister(db, companyId, fy);
        var settings = await db.Settings.FirstOrDefaultAsync();
        var pdf = RegisterDocuments.PurchaseRegister(reg, settings?.ShopName, settings?.Address, settings?.Gstin);
        return File(pdf, "application/pdf", $"annexure-5a-{fy}.pdf");
    }

    [HttpGet("annexure-5a/csv")]
    public async Task<IActionResult> Annexure5ACsv(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = PurchaseLedger.PurchaseRegister(db, companyId, fy);
        var purchaseIds = reg.Months.SelectMany(m => m.Bills.Select(b => b.Id)).ToList();
        var supplierNames = purchaseIds.Count == 0
            ? new Dictionary<int, string>()
            : await db.Purchases.Where(p => purchaseIds.Contains(p.Id))
                .Join(db.Suppliers, p => p.SupplierId, s => s.Id, (p, s) => new { p.Id, s.Name })
                .ToDictionaryAsync(x => x.Id, x => x.Name);
        var csvText = RegisterCsv.RenderPurchaseRegisterCsv(reg, supplierNames);
        return File(System.Text.Encoding.UTF8.GetBytes(csvText), "text/csv", $"purchase_register_{fy}.csv");
    }

    /// <summary>Government-form-styled Excel workbook (one worksheet per
    /// month, matching the printed Parishisht 5(अ)) -- see
    /// RegisterExcel.cs's own doc comment for why this exists alongside
    /// the flat CSV export above.</summary>
    [HttpGet("annexure-5a/xlsx")]
    public async Task<IActionResult> Annexure5AXlsx(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = PurchaseLedger.PurchaseRegister(db, companyId, fy);
        var settings = await db.Settings.FirstOrDefaultAsync();
        var bytes = RegisterExcel.PurchaseRegisterWorkbook(reg, settings?.ShopName, settings?.Address, settings?.Gstin);
        return File(bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", $"purchase_register_{fy}.xlsx");
    }

    /// <summary>Bulk-entry for historical Annexure 5(A) bills, at the
    /// category-quantity level the register itself tracks -- see
    /// RegisterCsv's own doc comment for why this stays separate from
    /// the priced "Add Bill" form. Every imported row shares the one
    /// supplierId given for the whole batch, since the register itself
    /// doesn't track supplier per bill and there's no honest way to
    /// guess one from the CSV. A bill_no already on file for this
    /// company + financial year is skipped, not duplicated, so
    /// re-uploading the same file (or one with a few new rows appended)
    /// is always safe.</summary>
    [HttpPost("annexure-5a/import")]
    public async Task<ActionResult<PurchaseImportResultOut>> Annexure5AImport(int companyId, int supplierId, IFormFile file, string? financialYear)
    {
        var supplier = await db.Suppliers.FindAsync(supplierId);
        if (supplier is null) return NotFound("Supplier not found");
        var fy = financialYear ?? FinancialYear.Current();

        string content;
        using (var reader = new StreamReader(file.OpenReadStream(), System.Text.Encoding.UTF8))
            content = await reader.ReadToEndAsync();
        content = content.TrimStart('﻿');

        RegisterCsv.ImportResult result;
        try
        {
            result = await RegisterCsv.ImportPurchasesAsync(db, companyId, supplierId, fy, content);
        }
        catch (RegisterCsv.PurchaseCsvError e)
        {
            return BadRequest(e.Message);
        }
        return new PurchaseImportResultOut(result.Created, result.SkippedDuplicates, result.TotalRows);
    }

    [HttpGet("opening-balance")]
    public ActionResult<OpeningBalancesOut> GetOpeningBalance(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var (quantities, isExplicit) = PurchaseLedger.GetOpeningBalances(db, companyId, fy);
        return new OpeningBalancesOut(companyId, fy, quantities, isExplicit);
    }

    [HttpPut("opening-balance")]
    public ActionResult<OpeningBalancesOut> PutOpeningBalance(OpeningBalancesIn payload)
    {
        PurchaseLedger.SetOpeningBalances(db, payload.CompanyId, payload.FinancialYear, payload.Quantities);
        return new OpeningBalancesOut(payload.CompanyId, payload.FinancialYear, payload.Quantities, true);
    }

    [HttpGet("gstr-filing")]
    public ActionResult<GstrFilingOut> GetGstrFiling(int companyId, string financialYear, int month)
    {
        var row = PurchaseLedger.GetGstrFiling(db, companyId, financialYear, month);
        return new GstrFilingOut(companyId, financialYear, month, row?.Gstr3bFiledOn, row?.Gstr1FiledOn);
    }

    [HttpPut("gstr-filing")]
    public ActionResult<GstrFilingOut> PutGstrFiling(GstrFilingIn payload)
    {
        var row = PurchaseLedger.SetGstrFiling(
            db, payload.CompanyId, payload.FinancialYear, payload.Month, payload.Gstr3bFiledOn, payload.Gstr1FiledOn);
        return new GstrFilingOut(row.ManufacturingCompanyId, row.FinancialYear, row.Month, row.Gstr3bFiledOn, row.Gstr1FiledOn);
    }
}
