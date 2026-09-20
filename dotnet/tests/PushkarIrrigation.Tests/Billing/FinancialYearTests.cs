using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Billing;

public class FinancialYearTests
{
    [Theory]
    [InlineData(2026, "2026-27")]
    [InlineData(2099, "2099-00")] // cross-checked: python financial_year_label(2099) == "2099-00"
    public void LabelMatchesPythonFormatting(int startYear, string expected)
    {
        Assert.Equal(expected, FinancialYear.Label(startYear));
    }

    [Theory]
    [InlineData(2026, 4, "2026-27")]  // April -> new FY starts
    [InlineData(2026, 12, "2026-27")]
    [InlineData(2027, 1, "2026-27")]  // January -> still last year's FY
    [InlineData(2027, 3, "2026-27")]
    [InlineData(2027, 4, "2027-28")]
    public void CurrentAppliesTheAprilCutoff(int year, int month, string expected)
    {
        var today = new DateOnly(year, month, 15);
        Assert.Equal(expected, FinancialYear.Current(today));
    }
}
