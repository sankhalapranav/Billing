using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Purchase Register (Annexure 5A) arithmetic -- direct port of the Python
/// backend's app/services/ledger.py, restricted to the slice that's
/// self-contained given what's ported so far (Supplier, Purchase,
/// PurchaseComponentItem, ComponentOpeningBalance, GstrFiling,
/// ManufacturingCompany).
///
/// Deliberately NOT ported here (scoping decision, not an oversight):
/// `sales_register` and `stock_book` need Invoice, SchemeFile, Farmer's
/// land-parcel links, LandParcel, Village and Taluka -- none of which
/// exist in this port yet. See PORT_STATUS.md.
///
/// Because there is no Invoice table in this port yet, every month's
/// sales quantity is definitionally zero -- so `GetOpeningBalances`'s
/// carried-forward-closing formula (Python: opening + receipts - sales)
/// only ever subtracts a zero here. That's not an approximation of the
/// Python behaviour for this slice, it's the same formula with the one
/// term that doesn't exist yet correctly at its identity value. This
/// class must be revisited (add the real sales subtraction) the day
/// Invoice/sales_register is ported -- flagged here and in
/// PORT_STATUS.md, not silently left half-right.
/// </summary>
public static class PurchaseLedger
{
    private const int MaxFyLookback = 25;

    public static readonly int[] FyMonths = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3];

    public static readonly IReadOnlyDictionary<int, string> MonthNamesEn = new Dictionary<int, string>
    {
        [4] = "April", [5] = "May", [6] = "June", [7] = "July", [8] = "August", [9] = "September",
        [10] = "October", [11] = "November", [12] = "December", [1] = "January", [2] = "February", [3] = "March",
    };

    private static int? MonthOf(string dateStr)
    {
        var parts = dateStr.Split('-');
        return parts.Length > 1 && int.TryParse(parts[1], out var m) ? m : null;
    }

    public static void SetOpeningBalances(AppDbContext db, int companyId, string financialYear, IReadOnlyDictionary<string, double> quantities)
    {
        foreach (var (code, qty) in quantities)
        {
            var row = db.ComponentOpeningBalances.FirstOrDefault(b =>
                b.ManufacturingCompanyId == companyId && b.FinancialYear == financialYear && b.CategoryCode == code);
            if (row is not null)
                row.Quantity = qty;
            else
                db.ComponentOpeningBalances.Add(new ComponentOpeningBalance
                {
                    ManufacturingCompanyId = companyId,
                    FinancialYear = financialYear,
                    CategoryCode = code,
                    Quantity = qty,
                });
        }
        db.SaveChanges();
    }

    private static Dictionary<string, double>? ExplicitOpeningBalances(AppDbContext db, int companyId, string financialYear)
    {
        var rows = db.ComponentOpeningBalances
            .Where(b => b.ManufacturingCompanyId == companyId && b.FinancialYear == financialYear)
            .ToList();
        if (rows.Count == 0) return null;
        var balances = BisCategories.ZeroByCategory();
        foreach (var row in rows)
            balances[row.CategoryCode] = row.Quantity;
        return balances;
    }

    private static bool CompanyHasActivity(AppDbContext db, int companyId, string financialYear)
    {
        // Invoice isn't ported yet, so this checks Purchase activity only --
        // the Python original also checks Invoice joined through SchemeFile.
        return db.Purchases.Any(p => p.FinancialYear == financialYear && p.ManufacturingCompanyId == companyId);
    }

    /// <summary>Returns (balances, isExplicit). isExplicit is false when
    /// carried from a previous year's computed closing (or defaulted to 0
    /// with no history) rather than typed.</summary>
    public static (Dictionary<string, double> Balances, bool IsExplicit) GetOpeningBalances(
        AppDbContext db, int companyId, string financialYear, int depth = 0)
    {
        var explicitBalances = ExplicitOpeningBalances(db, companyId, financialYear);
        if (explicitBalances is not null)
            return (explicitBalances, true);
        if (depth >= MaxFyLookback)
            return (BisCategories.ZeroByCategory(), false);

        var prevFy = FinancialYear.Previous(financialYear);
        if (!CompanyHasActivity(db, companyId, prevFy) && ExplicitOpeningBalances(db, companyId, prevFy) is null)
            return (BisCategories.ZeroByCategory(), false);

        var prevRegister = PurchaseRegister(db, companyId, prevFy, depth + 1);
        var closing = new Dictionary<string, double>(prevRegister.OpeningBalances);
        foreach (var code in BisCategories.Codes)
        {
            var receipts = prevRegister.Months.Sum(m => m.Receipts.GetValueOrDefault(code, 0.0));
            // No Invoice table yet -- sales is always 0 in this slice; see class doc comment.
            const double sales = 0.0;
            closing[code] = prevRegister.OpeningBalances[code] + receipts - sales;
        }
        return (closing, false);
    }

    private static string CarryForwardText(int month, string? prevName, IReadOnlyDictionary<string, double> opening)
    {
        if (month == 4)
            return "April's opening balance is the one figure of the year that is entered — every later month is carried from the month before it.";
        var nonzero = BisCategories.All.Where(c => opening.GetValueOrDefault(c.Code, 0.0) != 0).ToList();
        var summary = nonzero.Count == 0
            ? "nothing"
            : string.Join(", ", nonzero.Select(c => $"{c.Label} {opening[c.Code]:g}{c.Unit}"));
        return $"{prevName} closing → {MonthNamesEn[month]} opening: {summary}";
    }

    public static GstrFiling? GetGstrFiling(AppDbContext db, int companyId, string financialYear, int month) =>
        db.GstrFilings.FirstOrDefault(g =>
            g.ManufacturingCompanyId == companyId && g.FinancialYear == financialYear && g.Month == month);

    public static GstrFiling SetGstrFiling(
        AppDbContext db, int companyId, string financialYear, int month, string? gstr3bFiledOn, string? gstr1FiledOn)
    {
        var row = GetGstrFiling(db, companyId, financialYear, month);
        if (row is not null)
        {
            row.Gstr3bFiledOn = gstr3bFiledOn;
            row.Gstr1FiledOn = gstr1FiledOn;
        }
        else
        {
            row = new GstrFiling
            {
                ManufacturingCompanyId = companyId,
                FinancialYear = financialYear,
                Month = month,
                Gstr3bFiledOn = gstr3bFiledOn,
                Gstr1FiledOn = gstr1FiledOn,
            };
            db.GstrFilings.Add(row);
        }
        db.SaveChanges();
        return row;
    }

    public sealed record PurchaseBillOut(int Id, string BillNo, string BillDate, IReadOnlyDictionary<string, double> Quantities);

    public sealed record MonthEntry(
        int Month,
        string NameEn,
        int CalendarYear,
        bool IsNil,
        string CarryForwardText,
        string? Gstr3bFiledOn,
        string? Gstr1FiledOn,
        IReadOnlyDictionary<string, double> Opening,
        IReadOnlyDictionary<string, double> Receipts,
        IReadOnlyDictionary<string, double> Closing,
        IReadOnlyList<PurchaseBillOut> Bills
    );

    public sealed record PurchaseRegisterResult(
        string FinancialYear,
        int CompanyId,
        string? CompanyName,
        string? CompanyGstin,
        IReadOnlyDictionary<string, double> OpeningBalances,
        bool OpeningIsExplicit,
        IReadOnlyList<MonthEntry> Months,
        IReadOnlyDictionary<string, double> ClosingBalances
    );

    public static PurchaseRegisterResult PurchaseRegister(AppDbContext db, int companyId, string financialYear, int depth = 0)
    {
        var company = db.ManufacturingCompanies.Find(companyId);
        var (opening, openingIsExplicit) = GetOpeningBalances(db, companyId, financialYear, depth);

        var purchases = db.Purchases
            .Include(p => p.ComponentItems)
            .Where(p => p.FinancialYear == financialYear && p.ManufacturingCompanyId == companyId)
            .OrderBy(p => p.BillDate).ThenBy(p => p.Id)
            .ToList();

        var byMonth = FyMonths.ToDictionary(m => m, _ => new List<Purchase>());
        foreach (var p in purchases)
        {
            var m = MonthOf(p.BillDate);
            if (m is not null && byMonth.ContainsKey(m.Value))
                byMonth[m.Value].Add(p);
        }

        var running = new Dictionary<string, double>(opening);
        var months = new List<MonthEntry>();
        string? prevName = null;

        foreach (var m in FyMonths)
        {
            var billsThisMonth = byMonth[m];
            var monthOpening = new Dictionary<string, double>(running);
            var receipts = BisCategories.ZeroByCategory();
            var billsOut = new List<PurchaseBillOut>();

            foreach (var purchase in billsThisMonth)
            {
                var quantities = BisCategories.ZeroByCategory();
                foreach (var item in purchase.ComponentItems)
                {
                    if (quantities.ContainsKey(item.CategoryCode))
                    {
                        quantities[item.CategoryCode] += item.Quantity;
                        receipts[item.CategoryCode] += item.Quantity;
                    }
                }
                billsOut.Add(new PurchaseBillOut(purchase.Id, purchase.BillNo, purchase.BillDate, quantities));
            }

            foreach (var code in running.Keys.ToList())
                running[code] += receipts.GetValueOrDefault(code, 0.0);

            var filing = GetGstrFiling(db, companyId, financialYear, m);
            var monthName = MonthNamesEn[m];
            months.Add(new MonthEntry(
                Month: m,
                NameEn: monthName,
                CalendarYear: FinancialYear.CalendarYear(financialYear, m),
                IsNil: billsThisMonth.Count == 0,
                CarryForwardText: CarryForwardText(m, prevName, monthOpening),
                Gstr3bFiledOn: filing?.Gstr3bFiledOn,
                Gstr1FiledOn: filing?.Gstr1FiledOn,
                Opening: monthOpening,
                Receipts: receipts,
                Closing: new Dictionary<string, double>(running),
                Bills: billsOut
            ));
            prevName = monthName;
        }

        return new PurchaseRegisterResult(
            FinancialYear: financialYear,
            CompanyId: companyId,
            CompanyName: company?.Name,
            CompanyGstin: company?.Gstin,
            OpeningBalances: opening,
            OpeningIsExplicit: openingIsExplicit,
            Months: months,
            ClosingBalances: running
        );
    }
}
