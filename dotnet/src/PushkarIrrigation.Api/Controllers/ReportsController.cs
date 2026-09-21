using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/reports.py's JSON slice -- sales/purchase/
/// farmers/quotations/scheme/design-materials -- plus, now, the same
/// `?format=csv` Python's own sales/purchase/farmers/quotations
/// endpoints support (scheme/design-materials never had one in Python
/// either, so none is added here). The `print` HTML rendering still
/// isn't carried over, same "data view first, presentation later"
/// pattern as every other register/report in this port. Stock Report
/// now delegates to StockLedger.CurrentStock, the same current_stock
/// logic StockController.Current exposes directly -- see StockLedger.cs
/// for how it's computed. Design Materials Report turned out NOT to
/// need anything missing -- BoqItem/Design have been fully ported since
/// early in this project -- so it's included here too.
///
/// Date-range filtering is done in memory after materializing the
/// table, not via a translated SQL string comparison -- same
/// reasoning as `SalesLedger.cs`'s own comment on why (uncertainty
/// over whether EF Core's SQLite provider reliably translates string
/// `CompareTo`/`&lt;=`/`&gt;=`), and these tables are nowhere near a
/// size where that costs anything real for a single shop.
/// </summary>
[ApiController]
[Route("api/reports")]
public class ReportsController(AppDbContext db) : ControllerBase
{
    private static bool InRange(string value, string? from, string? to) =>
        (from is null || string.CompareOrdinal(value, from) >= 0) &&
        (to is null || string.CompareOrdinal(value, to) <= 0);

    private IActionResult RespondCsv<T>(List<T> rows, string filename, string? format) =>
        format == "csv"
            ? File(System.Text.Encoding.UTF8.GetBytes(CsvExport.Render(rows)), "text/csv", filename)
            : Ok(rows);

    [HttpGet("sales")]
    public async Task<IActionResult> Sales(string? dateFrom, string? dateTo, string? format)
    {
        var invoices = await db.Invoices.ToListAsync();
        var farmerNames = await db.Farmers.ToDictionaryAsync(f => f.Id, f => f.Name);
        var rows = invoices
            .Where(i => InRange(i.Date, dateFrom, dateTo))
            .OrderBy(i => i.Date)
            .Select(i => new SalesReportRow(i.InvoiceNumber, i.Date, farmerNames.GetValueOrDefault(i.FarmerId, ""), i.TotalPaise / 100m))
            .ToList();
        return RespondCsv(rows, "sales_report.csv", format);
    }

    [HttpGet("purchase")]
    public async Task<IActionResult> Purchase(string? dateFrom, string? dateTo, string? format)
    {
        var purchases = await db.Purchases.ToListAsync();
        var supplierNames = await db.Suppliers.ToDictionaryAsync(s => s.Id, s => s.Name);
        var rows = purchases
            .Where(p => InRange(p.BillDate, dateFrom, dateTo))
            .OrderBy(p => p.BillDate)
            .Select(p => new PurchaseReportRow(p.BillNo, p.BillDate, supplierNames.GetValueOrDefault(p.SupplierId, ""), p.TotalPaise / 100m))
            .ToList();
        return RespondCsv(rows, "purchase_report.csv", format);
    }

    [HttpGet("farmers")]
    public async Task<IActionResult> Farmers(int? villageId, string? format)
    {
        var query = db.Farmers.AsQueryable();
        if (villageId is not null) query = query.Where(f => f.VillageId == villageId);
        var farmers = await query.ToListAsync();

        var villageIds = farmers.Where(f => f.VillageId is not null).Select(f => f.VillageId!.Value).Distinct().ToList();
        var villageNames = await db.Villages.Where(v => villageIds.Contains(v.Id)).ToDictionaryAsync(v => v.Id, v => v.NameEn);

        var rows = farmers
            .Select(f => new FarmersReportRow(f.Name, f.Mobile, f.VillageId is null ? "" : villageNames.GetValueOrDefault(f.VillageId.Value, "")))
            .ToList();
        return RespondCsv(rows, "farmers_report.csv", format);
    }

    [HttpGet("quotations")]
    public async Task<IActionResult> Quotations(string? status, string? dateFrom, string? dateTo, string? format)
    {
        var query = db.Quotations.AsQueryable();
        if (!string.IsNullOrEmpty(status)) query = query.Where(q => q.Status == status);
        var quotations = await query.ToListAsync();

        var rows = quotations
            .Where(q => InRange(q.Date, dateFrom, dateTo))
            .OrderBy(q => q.Date)
            .Select(q => new QuotationsReportRow(q.QuotationNumber, q.Date, q.Status, q.GrandTotalPaise / 100m))
            .ToList();
        return RespondCsv(rows, "quotations_report.csv", format);
    }

    // Port of app/routers/reports.py::scheme_report -- literally just
    // re-exposes the existing Scheme Dashboard under /reports for
    // parity with Python's own route.
    [HttpGet("scheme")]
    public Task<ActionResult<SchemeDashboardOut>> Scheme(int schemeId) =>
        new SchemesController(db).Dashboard(schemeId);

    [HttpGet("design-materials")]
    public async Task<List<DesignMaterialsReportRow>> DesignMaterials(int designId) =>
        await db.BoqItems
            .Where(i => i.DesignId == designId)
            .Select(i => new DesignMaterialsReportRow(i.Name, i.Quantity, i.Unit, i.AmountPaise / 100m))
            .ToListAsync();

    [HttpGet("stock")]
    public async Task<IActionResult> Stock(string? format)
    {
        var rows = (await StockLedger.CurrentStock(db))
            .Select(r => new StockReportRow(r.Category, r.SizeSpec, r.Unit, r.Balance))
            .ToList();
        return RespondCsv(rows, "stock_report.csv", format);
    }

    // Both genuinely new, not a Python port: splitting current stock by
    // ProductCategory.Section (drip vs. equipment) and by IsBillable
    // only means something once Agricultural Equipment and non-billable
    // purchases exist in this port at all.
    [HttpGet("equipment-stock")]
    public async Task<IActionResult> EquipmentStock(string? format)
    {
        var rows = (await StockLedger.CurrentStock(db))
            .Where(r => r.Section == "equipment")
            .Select(r => new StockReportRow(r.Category, r.SizeSpec, r.Unit, r.Balance))
            .ToList();
        return RespondCsv(rows, "equipment_stock_report.csv", format);
    }

    [HttpGet("non-billable-stock")]
    public async Task<IActionResult> NonBillableStock(string? format)
    {
        var latestIds = await db.StockMovements
            .Where(m => m.MovementType == "in" && !m.IsBillable)
            .Select(m => m.ProductId)
            .Distinct()
            .ToListAsync();
        var products = await db.Products
            .Where(p => latestIds.Contains(p.Id))
            .Join(db.ProductCategories, p => p.CategoryId, c => c.Id, (p, c) => new { p.Id, Category = c.Name, p.SizeSpec, p.Unit })
            .ToListAsync();

        var rows = new List<StockReportRow>();
        foreach (var p in products)
        {
            var nonBillableIn = await db.StockMovements
                .Where(m => m.ProductId == p.Id && m.MovementType == "in" && !m.IsBillable)
                .SumAsync(m => m.Quantity);
            rows.Add(new StockReportRow(p.Category, p.SizeSpec, p.Unit, nonBillableIn));
        }
        return RespondCsv(rows, "non_billable_stock_report.csv", format);
    }
}
