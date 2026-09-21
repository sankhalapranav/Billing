using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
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

/// <summary>Port of app/routers/stock.py -- the `stock_book` slice (the
/// already-ported BIS-category register) plus current_stock/low_stock/
/// stock_ledger, now that StockMovement/PurchaseItem exist (see
/// StockLedger.cs).</summary>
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

    [HttpGet]
    public async Task<List<CurrentStockOut>> Current()
    {
        var rows = await StockLedger.CurrentStock(db);
        return rows.Select(r => new CurrentStockOut(r.ProductId, r.Category, r.SizeSpec, r.Unit, r.Balance)).ToList();
    }

    [HttpGet("low")]
    public async Task<List<CurrentStockOut>> Low()
    {
        var rows = await StockLedger.LowStock(db);
        return rows.Select(r => new CurrentStockOut(r.ProductId, r.Category, r.SizeSpec, r.Unit, r.Balance)).ToList();
    }

    [HttpGet("ledger")]
    public async Task<List<StockMovementOut>> Ledger(int productId, string? financialYear)
    {
        var rows = await StockLedger.StockLedgerFor(db, productId, financialYear);
        return rows.Select(r => new StockMovementOut(r.MovementType, r.ReferenceType, r.ReferenceId, r.Quantity, r.BalanceAfter, r.MovedAt)).ToList();
    }
}
