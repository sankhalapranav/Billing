using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Domain.Billing;

/// <summary>
/// Agricultural Equipment subsidy math -- genuinely new, not a Python
/// port (the Python backend's subsidy engine, ported as
/// QuotationEngine.SubsidyPctFor above, only ever applies to a drip
/// SchemeFile/LandParcel, not a standalone equipment sale). Deliberately
/// reads every rate from the Product row itself (SubsidyPct/
/// MaxSubsidyAmountPaise, set by whoever enters the product from the
/// dealer's own Scheme Master records) rather than hardcoding any
/// government percentage in code, per the same "do not hardcode subsidy
/// rules" principle QuotationEngine.SubsidyPctFor already follows for
/// drip schemes.
/// </summary>
public static class EquipmentSubsidyCalculator
{
    public sealed record SubsidyResult(
        long ProductCostPaise,
        long EligibleSubsidyPaise,
        long MaxSubsidyPaise,
        long ActualSubsidyPaise,
        long FarmerContributionPaise
    );

    /// <summary>product must have SubsidyEligible == true and a non-null
    /// SubsidyPct for a real (non-zero) result -- an ineligible or
    /// unconfigured product returns the full cost as the farmer's own
    /// contribution, never a guessed subsidy.</summary>
    public static SubsidyResult Calculate(Product product, long saleAmountPaise)
    {
        if (!product.SubsidyEligible || product.SubsidyPct is not (> 0))
        {
            return new SubsidyResult(
                ProductCostPaise: saleAmountPaise,
                EligibleSubsidyPaise: 0,
                MaxSubsidyPaise: 0,
                ActualSubsidyPaise: 0,
                FarmerContributionPaise: saleAmountPaise
            );
        }

        var eligible = QuotationEngine.RoundToPaise(saleAmountPaise * product.SubsidyPct.Value / 100.0);
        var max = product.MaxSubsidyAmountPaise ?? long.MaxValue;
        var actual = Math.Min(eligible, max);

        return new SubsidyResult(
            ProductCostPaise: saleAmountPaise,
            EligibleSubsidyPaise: eligible,
            MaxSubsidyPaise: product.MaxSubsidyAmountPaise ?? eligible,
            ActualSubsidyPaise: actual,
            FarmerContributionPaise: saleAmountPaise - actual
        );
    }
}
