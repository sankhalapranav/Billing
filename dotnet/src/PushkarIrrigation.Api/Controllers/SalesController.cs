using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of the `annexure_d` slice of app/routers/sales.py,
/// including CSV and Excel export -- see RegisterCsv's own doc comment
/// for why Sales has no import counterpart (an invoice only comes from
/// the real quotation -&gt; convert-to-invoice flow).</summary>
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

    [HttpGet("annexure-d/csv")]
    public IActionResult AnnexureDCsv(int? companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = SalesLedger.SalesRegister(db, fy, companyId);
        var csvText = RegisterCsv.RenderSalesRegisterCsv(reg);
        return File(System.Text.Encoding.UTF8.GetBytes(csvText), "text/csv", $"sales_register_{fy}.csv");
    }

    [HttpGet("annexure-d/xlsx")]
    public async Task<IActionResult> AnnexureDXlsx(int? companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = SalesLedger.SalesRegister(db, fy, companyId);
        var settings = await db.Settings.FirstOrDefaultAsync();
        var bytes = RegisterExcel.SalesRegisterWorkbook(reg, settings?.ShopName);
        return File(bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", $"sales_register_{fy}.xlsx");
    }
}

/// <summary>Port of app/routers/stock.py -- the `stock_book` slice (the
/// already-ported BIS-category register, now with CSV and Excel export) plus
/// current_stock/low_stock/stock_ledger, now that StockMovement/
/// PurchaseItem exist (see StockLedger.cs).</summary>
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

    [HttpGet("book/csv")]
    public IActionResult BookCsv(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = SalesLedger.StockBook(db, companyId, fy);
        var csvText = RegisterCsv.RenderStockBookCsv(reg);
        return File(System.Text.Encoding.UTF8.GetBytes(csvText), "text/csv", $"stock_book_{fy}.csv");
    }

    [HttpGet("book/xlsx")]
    public IActionResult BookXlsx(int companyId, string? financialYear)
    {
        var fy = financialYear ?? FinancialYear.Current();
        var reg = SalesLedger.StockBook(db, companyId, fy);
        var bytes = RegisterExcel.StockBookWorkbook(reg);
        return File(bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", $"stock_book_{fy}.xlsx");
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
