using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Sales Register (Annexure D) and Stock Book -- direct port of the
/// Python backend's app/services/ledger.py `sales_register`/
/// `stock_book`/`_sales_row`/`_merge_sprinkler`. Self-contained now
/// that Invoice, SchemeFile, LandParcel, and the location master are
/// all ported -- the gap PORT_STATUS.md's "Purchase Register ported,
/// Sales Register/Stock Book deferred" section flagged is closed here,
/// on the condition that a Quotation actually carries a SchemeFileId
/// before conversion (see Quotations.razor's own comment on why that
/// wiring was the concrete last blocking piece, not SchemeFile itself).
///
/// One real limitation carried over faithfully, not smoothed over:
/// `sales_register` with no `companyId` returns totals across every
/// Invoice in the financial year regardless of SchemeFile -- exactly
/// like Python, which only restricts to a company via an inner join
/// through SchemeFile when `companyId` is given. An Invoice with no
/// SchemeFileId (most of them, until Quotations routinely set one)
/// simply can't appear in a company-scoped register or stock book,
/// same as it can't in the Python original either.
/// </summary>
public static class SalesLedger
{
    private static int? MonthOf(string dateStr)
    {
        var parts = dateStr.Split('-');
        return parts.Length > 1 && int.TryParse(parts[1], out var m) ? m : null;
    }

    public sealed record SalesRow(
        string InvoiceNumber,
        string SchemeNameEn,
        string SchemeNameMr,
        string FarmerName,
        string VillageEn,
        string VillageMr,
        string TalukaEn,
        string TalukaMr,
        double? AreaHa,
        double? IrrigationAreaHa,
        string BillDate,
        long BillAmountPaise,
        IReadOnlyDictionary<string, double> Quantities
    );

    private static SalesRow BuildSalesRow(AppDbContext db, Invoice invoice)
    {
        var farmer = db.Farmers.Find(invoice.FarmerId);

        string schemeNameEn = "Non-subsidized / cash sale";
        string schemeNameMr = "बिनसबसिडी / रोख विक्री";
        double? irrigationAreaHa = null;
        LandParcel? parcel = null;
        Village? village = null;
        Taluka? taluka = null;

        if (invoice.SchemeFileId is not null)
        {
            var sf = db.SchemeFiles.Find(invoice.SchemeFileId.Value);
            if (sf is not null)
            {
                irrigationAreaHa = sf.IrrigationAreaHa;
                var scheme = db.Schemes.Find(sf.SchemeId);
                if (scheme is not null)
                {
                    schemeNameEn = scheme.NameEn;
                    schemeNameMr = scheme.NameMr;
                }
                if (sf.LandParcelId is not null)
                {
                    parcel = db.LandParcels.Find(sf.LandParcelId.Value);
                    if (parcel is not null)
                    {
                        if (parcel.VillageId is not null) village = db.Villages.Find(parcel.VillageId.Value);
                        if (parcel.TalukaId is not null) taluka = db.Talukas.Find(parcel.TalukaId.Value);
                    }
                }
            }
        }

        var quantities = BisCategories.ZeroByCategory();
        var items = db.InvoiceItems.Where(i => i.InvoiceId == invoice.Id && i.ProductId != null).ToList();
        foreach (var item in items)
        {
            var product = item.ProductId is not null ? db.Products.Find(item.ProductId.Value) : null;
            var category = product is not null ? db.ProductCategories.Find(product.CategoryId) : null;
            var code = category?.ComponentCategory;
            if (code is not null && quantities.ContainsKey(code))
                quantities[code] += item.Quantity;
        }

        return new SalesRow(
            invoice.InvoiceNumber, schemeNameEn, schemeNameMr, farmer?.Name ?? "",
            village?.NameEn ?? "", village?.NameMr ?? "", taluka?.NameEn ?? "", taluka?.NameMr ?? "",
            parcel?.Area712Ha, irrigationAreaHa, invoice.Date, invoice.TotalPaise, quantities
        );
    }

    public sealed record SalesMonthEntry(
        int Month,
        string NameEn,
        int CalendarYear,
        bool IsNil,
        IReadOnlyDictionary<string, double> BroughtForwardQty,
        long BroughtForwardAmountPaise,
        IReadOnlyDictionary<string, double> SalesQty,
        long SalesAmountPaise,
        IReadOnlyDictionary<string, double> TotalSalesQty,
        long TotalSalesAmountPaise,
        IReadOnlyList<SalesRow> Rows
    );

    public sealed record SalesRegisterResult(
        string FinancialYear,
        int? CompanyId,
        IReadOnlyList<SalesMonthEntry> Months,
        IReadOnlyDictionary<string, double> GrandTotalQty,
        long GrandTotalAmountPaise
    );

    public static SalesRegisterResult SalesRegister(AppDbContext db, string financialYear, int? companyId = null)
    {
        var (start, end) = FinancialYear.DateBounds(financialYear);

        // Company-scoping is an equality join, translates fine to SQL.
        // The FY date-range filter is applied after materializing
        // instead of via a translated string range comparison (whether
        // EF Core's SQLite provider translates string.CompareTo/</<=
        // reliably isn't worth depending on here) -- Invoice volume for
        // a single shop is nowhere near location-master scale, so
        // filtering client-side on the zero-padded "yyyy-MM-dd" Date
        // string (which sorts identically as text or as a real date)
        // costs nothing that matters.
        IQueryable<Invoice> query = db.Invoices;
        if (companyId is not null)
        {
            query =
                from i in query
                join sf in db.SchemeFiles on i.SchemeFileId equals sf.Id
                where sf.ManufacturingCompanyId == companyId
                select i;
        }
        var invoices = query.ToList()
            .Where(i => string.CompareOrdinal(i.Date, start) >= 0 && string.CompareOrdinal(i.Date, end) <= 0)
            .OrderBy(i => i.Date).ThenBy(i => i.Id)
            .ToList();

        var byMonth = PurchaseLedger.FyMonths.ToDictionary(m => m, _ => new List<Invoice>());
        foreach (var inv in invoices)
        {
            var m = MonthOf(inv.Date);
            if (m is not null && byMonth.ContainsKey(m.Value))
                byMonth[m.Value].Add(inv);
        }

        var runningQty = BisCategories.ZeroByCategory();
        long runningAmount = 0;
        var months = new List<SalesMonthEntry>();

        foreach (var m in PurchaseLedger.FyMonths)
        {
            var invs = byMonth[m];
            var broughtForwardQty = new Dictionary<string, double>(runningQty);
            var broughtForwardAmount = runningAmount;

            var rows = invs.Select(inv => BuildSalesRow(db, inv)).ToList();
            var monthQty = BisCategories.ZeroByCategory();
            long monthAmount = 0;
            foreach (var r in rows)
            {
                foreach (var (code, qty) in r.Quantities)
                    monthQty[code] += qty;
                monthAmount += r.BillAmountPaise;
            }
            foreach (var code in runningQty.Keys.ToList())
                runningQty[code] += monthQty.GetValueOrDefault(code, 0.0);
            runningAmount += monthAmount;

            months.Add(new SalesMonthEntry(
                Month: m,
                NameEn: PurchaseLedger.MonthNamesEn[m],
                CalendarYear: FinancialYear.CalendarYear(financialYear, m),
                IsNil: invs.Count == 0,
                BroughtForwardQty: broughtForwardQty,
                BroughtForwardAmountPaise: broughtForwardAmount,
                SalesQty: monthQty,
                SalesAmountPaise: monthAmount,
                TotalSalesQty: new Dictionary<string, double>(runningQty),
                TotalSalesAmountPaise: runningAmount,
                Rows: rows
            ));
        }

        return new SalesRegisterResult(financialYear, companyId, months, runningQty, runningAmount);
    }

    private static Dictionary<string, double> MergeSprinkler(IReadOnlyDictionary<string, double> values)
    {
        var merged = BisCategories.StockBookCategories
            .Where(c => c.Code != "sprinkler_set")
            .ToDictionary(c => c.Code, c => values.GetValueOrDefault(c.Code, 0.0));
        merged["sprinkler_set"] = BisCategories.SprinklerCodes.Sum(code => values.GetValueOrDefault(code, 0.0));
        return merged;
    }

    public sealed record StockBookPurchaseBill(int Id, string? CompanyName, string? CompanyGstin, string BillNo, string BillDate, IReadOnlyDictionary<string, double> Quantities);

    public sealed record StockBookSalesBill(string FarmerName, string VillageEn, string TalukaEn, double? AreaHa, string InvoiceNumber, string BillDate, long BillAmountPaise, IReadOnlyDictionary<string, double> Quantities);

    public sealed record StockBookResult(
        string FinancialYear,
        int CompanyId,
        string? CompanyName,
        IReadOnlyDictionary<string, double> OpeningBalances,
        IReadOnlyList<StockBookPurchaseBill> PurchaseBills,
        IReadOnlyList<StockBookSalesBill> SalesBills,
        IReadOnlyDictionary<string, double> ClosingBalances
    );

    public static StockBookResult StockBook(AppDbContext db, int companyId, string financialYear, int depth = 0)
    {
        var company = db.ManufacturingCompanies.Find(companyId);
        var purchaseReg = PurchaseLedger.PurchaseRegister(db, companyId, financialYear, depth);
        var salesReg = SalesRegister(db, financialYear, companyId);

        var opening9 = purchaseReg.OpeningBalances;
        var totalPurchased = BisCategories.ZeroByCategory();
        foreach (var m in purchaseReg.Months)
            foreach (var (code, qty) in m.Receipts)
                totalPurchased[code] += qty;

        var totalSold = BisCategories.ZeroByCategory();
        foreach (var m in salesReg.Months)
            foreach (var (code, qty) in m.SalesQty)
                totalSold[code] += qty;

        // Balance = opening stock + everything purchased so far this
        // year - everything sold so far this year (never typed
        // directly), same formula as Python.
        var closing9 = BisCategories.Codes.ToDictionary(
            code => code,
            code => opening9.GetValueOrDefault(code, 0.0) + totalPurchased.GetValueOrDefault(code, 0.0) - totalSold.GetValueOrDefault(code, 0.0));

        var opening = MergeSprinkler(opening9);
        var closing = MergeSprinkler(closing9);

        var purchaseBills = purchaseReg.Months
            .SelectMany(m => m.Bills)
            .Select(bill => new StockBookPurchaseBill(bill.Id, purchaseReg.CompanyName, purchaseReg.CompanyGstin, bill.BillNo, bill.BillDate, MergeSprinkler(bill.Quantities)))
            .ToList();

        var salesBills = salesReg.Months
            .SelectMany(m => m.Rows)
            .Select(row => new StockBookSalesBill(row.FarmerName, row.VillageEn, row.TalukaEn, row.AreaHa, row.InvoiceNumber, row.BillDate, row.BillAmountPaise, MergeSprinkler(row.Quantities)))
            .ToList();

        return new StockBookResult(financialYear, companyId, company?.Name, opening, purchaseBills, salesBills, closing);
    }
}
