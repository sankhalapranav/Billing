namespace PushkarIrrigation.Domain.Billing;

/// <summary>
/// Splits a purchase line's already-known GST percentage
/// (<see cref="Entities.PurchaseItem.GstPct"/>, stored but never
/// actually turned into a tax amount anywhere in this port until now)
/// into CGST+SGST (intra-state) or IGST (inter-state), based on
/// comparing the dealer's own home state
/// (<see cref="Entities.Settings.State"/>) against the supplier's
/// (<see cref="Entities.Supplier.State"/>) -- both of which already
/// existed as plain fields with nothing reading them for tax purposes.
/// Genuinely new, not a Python port: the Python backend never computed
/// a GST amount for a purchase at all, only stored the percentage.
///
/// Farmer-facing Quotation/Invoice GST (QuotationEngine) deliberately
/// stays CGST+SGST-only, not extended here: this app's entire
/// farmer/location master (District/Taluka/Village) is Maharashtra-only
/// by construction (see SeedData.SeedLocations's own doc comment), so
/// an inter-state farmer sale can't actually occur with the data this
/// app captures today -- building IGST support for a case the data
/// model can't represent would be speculative, not real. A Supplier,
/// by contrast, already has a real State field precisely because
/// buying stock from an out-of-state manufacturer is an entirely normal
/// case for this business.
/// </summary>
public static class GstSplitter
{
    public sealed record GstSplit(long CgstPaise, long SgstPaise, long IgstPaise)
    {
        public long TotalTaxPaise => CgstPaise + SgstPaise + IgstPaise;
    }

    /// <summary>Blank/whitespace-only state on either side is treated as
    /// "unknown" and defaults to intra-state (CGST+SGST) -- the same
    /// GST treatment every purchase already effectively had before this
    /// feature existed, so a supplier that's never had its State field
    /// filled in doesn't suddenly start looking inter-state.</summary>
    public static GstSplit Split(long preTaxAmountPaise, double gstPct, string? dealerState, string? supplierState)
    {
        var isInterState = IsInterState(dealerState, supplierState);
        var totalTax = QuotationEngine.RoundToPaise(preTaxAmountPaise * gstPct / 100.0);

        return isInterState
            ? new GstSplit(CgstPaise: 0, SgstPaise: 0, IgstPaise: totalTax)
            : new GstSplit(CgstPaise: totalTax / 2, SgstPaise: totalTax - totalTax / 2, IgstPaise: 0);
    }

    public static bool IsInterState(string? dealerState, string? supplierState)
    {
        var dealer = dealerState?.Trim();
        var supplier = supplierState?.Trim();
        if (string.IsNullOrEmpty(dealer) || string.IsNullOrEmpty(supplier)) return false;
        return !string.Equals(dealer, supplier, StringComparison.OrdinalIgnoreCase);
    }
}
