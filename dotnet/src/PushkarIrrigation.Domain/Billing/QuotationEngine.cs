namespace PushkarIrrigation.Domain.Billing;

/// <summary>
/// Quotation / invoice totals.
///
/// Formula validated against the reference recording's own printed example
/// (see the Python backend's REFERENCE_ANALYSIS.md "Validated formulas" --
/// this is a direct, checked port of app/services/quotation_engine.py, not
/// a redesign):
///
///     line_amount    = qty * rate
///     subtotal       = sum(line_amount)
///     cgst           = subtotal * cgst_pct / 100
///     sgst           = subtotal * sgst_pct / 100
///     grand_total    = subtotal + cgst + sgst
///     subsidy        = grand_total * subsidy_pct / 100   (on the TAX-INCLUSIVE total)
///     farmer_payable = grand_total - subsidy + file_expense
///
/// file_expense is a one-time paperwork/filing charge some shops pass on to
/// the farmer -- it sits outside subtotal/cgst/sgst (never taxed) and is
/// added straight onto what the farmer owes, same placement the reference
/// recording's own quotation screen gives it (a line item of its own,
/// alongside Subsidy and Amount Farmer Needs to Pay, not part of the taxed
/// material total).
///
/// All money handled in integer paise; percentages are plain doubles (e.g. 2.5).
/// Rounding uses <see cref="MidpointRounding.ToEven"/> (banker's rounding),
/// matching Python 3's own `round()` behaviour on floats exactly, so the
/// two implementations agree on every input, not just most of them.
/// </summary>
public static class QuotationEngine
{
    public static long RoundToPaise(double value) => (long)Math.Round(value, MidpointRounding.ToEven);

    /// <summary>
    /// DiscountPct is genuinely new vs. the Python original (see
    /// Quotation.cs's own doc comment) -- defaults to 0 so every
    /// existing call site (none of which pass it) computes exactly the
    /// same AmountPaise as before.
    /// </summary>
    public sealed record LineItem(double Quantity, long RatePaise, double DiscountPct = 0.0)
    {
        public long AmountPaise => RoundToPaise(Quantity * RatePaise * (1.0 - DiscountPct / 100.0));
    }

    public sealed record QuotationTotals(
        long SubtotalPaise,
        long CgstPaise,
        long SgstPaise,
        long GrandTotalPaise,
        long SubsidyPaise,
        long FarmerPayablePaise
    );

    public static QuotationTotals ComputeTotals(
        IReadOnlyList<LineItem> items,
        double cgstPct,
        double sgstPct,
        double subsidyPct,
        long fileExpensePaise = 0
    )
    {
        long subtotal = items.Sum(i => i.AmountPaise);
        long cgst = RoundToPaise(subtotal * cgstPct / 100);
        long sgst = RoundToPaise(subtotal * sgstPct / 100);
        long grandTotal = subtotal + cgst + sgst;
        long subsidy = RoundToPaise(grandTotal * subsidyPct / 100);
        long farmerPayable = grandTotal - subsidy + fileExpensePaise;

        return new QuotationTotals(
            SubtotalPaise: subtotal,
            CgstPaise: cgst,
            SgstPaise: sgst,
            GrandTotalPaise: grandTotal,
            SubsidyPaise: subsidy,
            FarmerPayablePaise: farmerPayable
        );
    }

    /// <summary>rate: a SchemeSubsidyRate row (or any object exposing the 3 pct fields).</summary>
    public static double SubsidyPctFor(double? areaHa, string? category, ISubsidyRate rate)
    {
        if (!string.IsNullOrEmpty(category))
        {
            var upper = category.ToUpperInvariant();
            if (upper is "SC" or "ST" or "SC/ST")
                return rate.ScStPct;
        }
        if (areaHa is not null && areaHa <= rate.SmallFarmerThresholdHa)
            return rate.SmallFarmerPct;
        return rate.OtherPct;
    }
}

public interface ISubsidyRate
{
    double ScStPct { get; }
    double SmallFarmerPct { get; }
    double OtherPct { get; }
    double SmallFarmerThresholdHa { get; }
}
