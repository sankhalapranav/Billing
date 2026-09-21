using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of the `router` half of app/routers/purchases.py -- BOQ/CSV
/// import-export/print rendering are still deferred (see PORT_STATUS.md).
/// `total_paise` is computed from Items (PurchaseItem, the shop's own
/// priced stock-in lines) when present, 0 for a purchase carrying only
/// BIS component quantities -- same as the Python original.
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
