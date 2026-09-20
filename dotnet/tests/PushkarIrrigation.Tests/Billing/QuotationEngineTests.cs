using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Billing;

/// <summary>
/// Direct port of backend/tests/test_quotation_file_expense.py's engine-level
/// cases, with expected numbers cross-checked by actually running the Python
/// implementation on the same inputs (not just reasoned about) -- so this
/// locks in that the C# port agrees with the original, not just that it
/// looks plausible on its own.
/// </summary>
public class QuotationEngineTests
{
    [Fact]
    public void FileExpenseIsAddedAfterSubsidyNotTaxed()
    {
        var items = new[] { new QuotationEngine.LineItem(10, 10000) }; // 1,00,000 paise subtotal
        var totals = QuotationEngine.ComputeTotals(items, cgstPct: 2.5, sgstPct: 2.5, subsidyPct: 80, fileExpensePaise: 50000);

        // Cross-checked against `python3 -c "...compute_totals(...)"` on the
        // original: QuotationTotals(subtotal_paise=100000, cgst_paise=2500,
        // sgst_paise=2500, grand_total_paise=105000, subsidy_paise=84000,
        // farmer_payable_paise=71000).
        Assert.Equal(100_000, totals.SubtotalPaise);
        Assert.Equal(2_500, totals.CgstPaise);
        Assert.Equal(2_500, totals.SgstPaise);
        Assert.Equal(105_000, totals.GrandTotalPaise);
        Assert.Equal(84_000, totals.SubsidyPaise);
        Assert.Equal(71_000, totals.FarmerPayablePaise);
    }

    [Fact]
    public void FileExpenseDefaultsToZeroAndIsBackwardCompatible()
    {
        var items = new[] { new QuotationEngine.LineItem(1, 100_000) };
        var totals = QuotationEngine.ComputeTotals(items, cgstPct: 0, sgstPct: 0, subsidyPct: 0);

        Assert.Equal(totals.GrandTotalPaise, totals.FarmerPayablePaise);
        Assert.Equal(100_000, totals.FarmerPayablePaise);
    }

    [Theory]
    [InlineData(2.5)]
    [InlineData(6.0)]
    [InlineData(12.0)]
    public void GstIsAddedOnTopOfSubtotalSymmetricallyForCgstAndSgst(double pct)
    {
        var items = new[] { new QuotationEngine.LineItem(1, 200_000) };
        var totals = QuotationEngine.ComputeTotals(items, cgstPct: pct, sgstPct: pct, subsidyPct: 0);

        Assert.Equal(totals.CgstPaise, totals.SgstPaise);
        Assert.Equal(totals.SubtotalPaise + totals.CgstPaise + totals.SgstPaise, totals.GrandTotalPaise);
    }

    [Fact]
    public void DefaultsToZeroDiscountAndIsBackwardCompatible()
    {
        // No DiscountPct passed -- must match the pre-discount two-arg
        // LineItem exactly, so every existing call site (none of which
        // pass discount) keeps computing the same AmountPaise as before.
        var withoutDiscount = new QuotationEngine.LineItem(10, 10000);
        var explicitZero = new QuotationEngine.LineItem(10, 10000, DiscountPct: 0);
        Assert.Equal(withoutDiscount.AmountPaise, explicitZero.AmountPaise);
        Assert.Equal(100_000, withoutDiscount.AmountPaise);
    }

    [Fact]
    public void DiscountReducesTheLineAmountBeforeItBecomesSubtotal()
    {
        // 10 units @ 10,000 paise, 20% discount -> 80,000 paise line amount.
        var item = new QuotationEngine.LineItem(10, 10000, DiscountPct: 20);
        Assert.Equal(80_000, item.AmountPaise);

        var totals = QuotationEngine.ComputeTotals([item], cgstPct: 0, sgstPct: 0, subsidyPct: 0);
        Assert.Equal(80_000, totals.SubtotalPaise);
    }
}
