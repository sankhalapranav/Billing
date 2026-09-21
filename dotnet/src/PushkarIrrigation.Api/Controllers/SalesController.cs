using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of the `annexure_d` slice of app/routers/sales.py --
/// print/CSV export not carried over yet, same "register view first,
/// presentation later" pattern as PurchasesController.Annexure5A.</summary>
[ApiController]
[Route("api/sales")]
public class SalesController(AppDbContext db) : ControllerBase
{
    [HttpGet("annexure-d")]
    public ActionResult<SalesLedger.SalesRegisterResult> AnnexureD(int? companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        return SalesLedger.SalesRegister(db, fy, companyId);
    }

    [HttpGet("annexure-d/pdf")]
    public async Task<IActionResult> AnnexureDPdf(int? companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = SalesLedger.SalesRegister(db, fy, companyId);
        var settings = await db.Settings.FirstOrDefaultAsync();
        var pdf = RegisterDocuments.SalesRegister(reg, settings?.ShopName);
        return File(pdf, "application/pdf", $"annexure-d-{fy}.pdf");
    }
}

/// <summary>Port of the `stock_book` slice of app/routers/stock.py --
/// current-stock/low-stock (StockMovement-based) not carried over,
/// same reasoning as PurchaseComponentItem-only Purchase: this port
/// has no StockMovement table yet.</summary>
[ApiController]
[Route("api/stock")]
public class StockController(AppDbContext db) : ControllerBase
{
    [HttpGet("book")]
    public ActionResult<SalesLedger.StockBookResult> Book(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        return SalesLedger.StockBook(db, companyId, fy);
    }

    [HttpGet("book/pdf")]
    public IActionResult BookPdf(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = SalesLedger.StockBook(db, companyId, fy);
        var pdf = RegisterDocuments.StockBook(reg);
        return File(pdf, "application/pdf", $"stock-book-{fy}.pdf");
    }
}
