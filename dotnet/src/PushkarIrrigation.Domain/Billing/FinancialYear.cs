namespace PushkarIrrigation.Domain.Billing;

/// <summary>
/// India's financial year (April-March), fixed by law -- see the Python
/// backend's ledger.py::current_financial_year for the original.
///
/// Deliberate correction made during this port, not a straight copy:
/// the Python backend's quotation/invoice *numbering* uses a separate,
/// simpler helper (app/services/numbering.py::financial_year_label)
/// that takes `datetime.now().year` directly with no April cutoff --
/// correct for an April-December call, but wrong for January-March
/// (e.g. a quotation numbered in February 2027 gets stamped "2027-28"
/// instead of the correct "2026-27"). ledger.py's own
/// `current_financial_year()` already gets this right and is used
/// everywhere else (Scheme Settings defaults, register month tabs) --
/// this port uses that same correct logic for numbering too, instead of
/// carrying the numbering-specific bug forward. Flagged back to the
/// Python codebase as a real, live latent bug found while porting, not
/// silently left in either place.
/// </summary>
public static class FinancialYear
{
    public static string Current(DateOnly? today = null)
    {
        var date = today ?? DateOnly.FromDateTime(DateTime.Today);
        int startYear = date.Month >= 4 ? date.Year : date.Year - 1;
        return Label(startYear);
    }

    public static string Label(int startYear) => $"{startYear}-{(startYear + 1) % 100:D2}";

    public static int StartYear(string financialYear) => int.Parse(financialYear.Split('-')[0]);

    public static string Previous(string financialYear)
    {
        var startYear = StartYear(financialYear);
        return Label(startYear - 1);
    }

    /// <summary>The real calendar year a given FY-month falls in --
    /// e.g. FY "2026-27" month 1 (January) is calendar year 2027.</summary>
    public static int CalendarYear(string financialYear, int month)
    {
        var startYear = StartYear(financialYear);
        return month >= 4 ? startYear : startYear + 1;
    }

    public static (string Start, string End) DateBounds(string financialYear)
    {
        var startYear = StartYear(financialYear);
        return ($"{startYear:D4}-04-01", $"{startYear + 1:D4}-03-31");
    }
}
