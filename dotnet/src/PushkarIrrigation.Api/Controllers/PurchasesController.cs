using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of the `router` half of app/routers/purchases.py -- the slice that
/// doesn't depend on PurchaseItem/BoqItem/CSV import-export/print
/// rendering, all deferred (see PORT_STATUS.md). `total_paise` is always 0
/// here since it's computed from PurchaseItem's priced lines in the
/// Python original, which this port doesn't carry yet.
/// </summary>
[ApiController]
[Route("api/purchases")]
public class PurchasesController(AppDbContext db) : ControllerBase
{
    private static PurchaseOut ToDto(Purchase p) => new(
        p.Id, p.SupplierId, p.ManufacturingCompanyId, p.BillNo, p.BillDate, p.FinancialYear, p.TotalPaise,
        p.ComponentItems.Select(i => new PurchaseComponentItemOut(i.CategoryCode, i.Quantity)).ToList()
    );

    [HttpGet]
    public async Task<List<PurchaseOut>> List(string? financialYear, int? companyId)
    {
        var query = db.Purchases.Include(p => p.ComponentItems).AsQueryable();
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
        db.Purchases.Add(purchase);
        await db.SaveChangesAsync();
        return ToDto(purchase);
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
