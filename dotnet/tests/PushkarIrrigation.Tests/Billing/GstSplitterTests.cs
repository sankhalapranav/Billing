using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Billing;

/// <summary>
/// GstSplitter decides CGST+SGST vs IGST purely from comparing the
/// dealer's own state against a supplier's -- these cases exercise
/// every branch directly, not against seeded data, since the
/// calculator's own contract doesn't depend on any real geography.
/// </summary>
public class GstSplitterTests
{
    [Fact]
    public void SameStateSplitsEvenlyBetweenCgstAndSgst()
    {
        var split = GstSplitter.Split(preTaxAmountPaise: 100_000, gstPct: 18, dealerState: "Maharashtra", supplierState: "Maharashtra");

        Assert.Equal(9_000, split.CgstPaise);
        Assert.Equal(9_000, split.SgstPaise);
        Assert.Equal(0, split.IgstPaise);
        Assert.Equal(18_000, split.TotalTaxPaise);
    }

    [Fact]
    public void DifferentStateChargesIgstInstead()
    {
        var split = GstSplitter.Split(preTaxAmountPaise: 100_000, gstPct: 18, dealerState: "Maharashtra", supplierState: "Gujarat");

        Assert.Equal(0, split.CgstPaise);
        Assert.Equal(0, split.SgstPaise);
        Assert.Equal(18_000, split.IgstPaise);
    }

    [Fact]
    public void StateComparisonIsCaseInsensitiveAndTrimmed()
    {
        Assert.False(GstSplitter.IsInterState(" maharashtra ", "MAHARASHTRA"));
        Assert.True(GstSplitter.IsInterState("Maharashtra", "Gujarat"));
    }

    [Theory]
    [InlineData(null, "Gujarat")]
    [InlineData("Maharashtra", null)]
    [InlineData(null, null)]
    [InlineData("", "Gujarat")]
    public void UnknownStateOnEitherSideDefaultsToIntraState(string? dealer, string? supplier)
    {
        // Same GST treatment every purchase already had before dealer/
        // supplier State fields existed -- never silently starts
        // charging IGST just because a field was left blank.
        Assert.False(GstSplitter.IsInterState(dealer, supplier));
        var split = GstSplitter.Split(100_000, 18, dealer, supplier);
        Assert.Equal(0, split.IgstPaise);
        Assert.Equal(18_000, split.CgstPaise + split.SgstPaise);
    }

    [Fact]
    public void OddTotalTaxSplitsWithoutLosingAPaiseToRounding()
    {
        // 100,001 * 18% = 18,000.18 -> rounds to 18,000 paise total,
        // an even number this time; pick an input whose rounded total
        // tax is genuinely odd to prove the split still sums exactly.
        var split = GstSplitter.Split(preTaxAmountPaise: 3, gstPct: 100, dealerState: "MH", supplierState: "MH"); // total tax = 3 paise
        Assert.Equal(3, split.CgstPaise + split.SgstPaise);
        Assert.Equal(2, split.SgstPaise); // 3/2 = 1 (Cgst), remainder 2 (Sgst) -- no paise dropped either way
        Assert.Equal(1, split.CgstPaise);
    }
}
