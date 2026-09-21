using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;
using Xunit;

namespace PushkarIrrigation.Tests.Billing;

/// <summary>
/// EquipmentSubsidyCalculator reads every rate from the Product row
/// itself, never a hardcoded percentage -- these cases exercise the
/// eligible/ineligible/capped paths directly against synthetic Product
/// rows, not seeded data, since the calculator's own contract is "trust
/// whatever the product says," not "know a real government rate."
/// </summary>
public class EquipmentSubsidyCalculatorTests
{
    [Fact]
    public void EligibleProductBelowCapUsesPercentage()
    {
        var product = new Product { SubsidyEligible = true, SubsidyPct = 40, MaxSubsidyAmountPaise = 4_000_000 };
        var result = EquipmentSubsidyCalculator.Calculate(product, saleAmountPaise: 2_800_000); // Rs. 28,000

        Assert.Equal(2_800_000, result.ProductCostPaise);
        Assert.Equal(1_120_000, result.EligibleSubsidyPaise); // 40% of 28,000 = 11,200
        Assert.Equal(1_120_000, result.ActualSubsidyPaise); // under the cap, so eligible == actual
        Assert.Equal(1_680_000, result.FarmerContributionPaise); // 28,000 - 11,200
    }

    [Fact]
    public void EligibleProductAboveCapIsClampedToMaxSubsidy()
    {
        var product = new Product { SubsidyEligible = true, SubsidyPct = 50, MaxSubsidyAmountPaise = 1_000_000 };
        var result = EquipmentSubsidyCalculator.Calculate(product, saleAmountPaise: 5_000_000); // 50% would be 25,00,000

        Assert.Equal(2_500_000, result.EligibleSubsidyPaise);
        Assert.Equal(1_000_000, result.ActualSubsidyPaise); // clamped to the cap
        Assert.Equal(4_000_000, result.FarmerContributionPaise);
    }

    [Fact]
    public void IneligibleProductChargesFullAmountToFarmer()
    {
        var product = new Product { SubsidyEligible = false };
        var result = EquipmentSubsidyCalculator.Calculate(product, saleAmountPaise: 950_000);

        Assert.Equal(0, result.ActualSubsidyPaise);
        Assert.Equal(950_000, result.FarmerContributionPaise);
    }

    [Fact]
    public void EligibleButUnconfiguredSubsidyPctChargesFullAmountToFarmer()
    {
        // Eligible flag set but no percentage entered yet -- never guess
        // a rate, same as QuotationEngine.SubsidyPctFor's own "don't
        // hardcode subsidy rules" principle.
        var product = new Product { SubsidyEligible = true, SubsidyPct = null };
        var result = EquipmentSubsidyCalculator.Calculate(product, saleAmountPaise: 500_000);

        Assert.Equal(0, result.ActualSubsidyPaise);
        Assert.Equal(500_000, result.FarmerContributionPaise);
    }

    [Fact]
    public void NoMaxSubsidySetMeansUncappedEligibleSubsidy()
    {
        var product = new Product { SubsidyEligible = true, SubsidyPct = 30, MaxSubsidyAmountPaise = null };
        var result = EquipmentSubsidyCalculator.Calculate(product, saleAmountPaise: 1_000_000);

        Assert.Equal(300_000, result.EligibleSubsidyPaise);
        Assert.Equal(300_000, result.ActualSubsidyPaise);
        Assert.Equal(300_000, result.MaxSubsidyPaise); // no configured cap -- reported as the eligible amount itself
    }
}
