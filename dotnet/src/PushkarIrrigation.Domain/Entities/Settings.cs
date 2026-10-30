namespace PushkarIrrigation.Domain.Entities;

/// <summary>
/// Singleton row -- port of Python's Settings (app/models/core.py).
/// ShopName defaults to "" (not a real business name) deliberately: this
/// app ships to other dealers, each running it for their own shop, and a
/// seeded real name would print on someone else's papers until they
/// notice and change it. See the Python seed.py's own comment on
/// `_seed_settings` for the full reasoning -- carried over here, not
/// re-decided.
/// </summary>
public class Settings : EntityBase
{
    public string ShopName { get; set; } = "";
    public string? Mobile { get; set; }
    public string? Address { get; set; }
    public string? Gstin { get; set; }
    public string? LogoPath { get; set; }

    // The dealer's own home state -- genuinely new, not a Python port,
    // and left blank by default same as every other identity field on
    // this singleton row (see this class's own doc comment): used only
    // to tell a Supplier's own State apart as intra- vs inter-state for
    // GstSplitter (PushkarIrrigation.Domain.Billing). Blank means
    // "unknown", which GstSplitter treats as intra-state, same GST
    // treatment every purchase already had before this field existed.
    public string? State { get; set; }
    public double DefaultCgstPct { get; set; } = 6.0;
    public double DefaultSgstPct { get; set; } = 6.0;

    // Deliberately never exposed as an editable setting: India's
    // financial year is fixed by law to April-March, and every register
    // in this app (Purchase/Sales/Stock Book month tabs, financial-year
    // labels) hard-depends on that. Kept only because EF's schema
    // parity with the existing SQLite column matters for a future
    // migration path, exactly like the Python model's own comment.
    public int FyStartMonth { get; set; } = 4;

    public string InvoicePrefix { get; set; } = "PSH";
    public string UiLanguage { get; set; } = "mr";

    // Mirrors UiLanguage's own shape exactly (a plain persisted display
    // preference on this singleton row, not a per-user setting -- see
    // CurrentUserService's own doc comment on why accounts here are
    // about attribution, not access control). Default false (light)
    // keeps every existing install's look unchanged until someone
    // opts in via TopBar.razor's new toggle.
    public bool UiDarkMode { get; set; } = false;

    // The shop's own bank account -- where a farmer/customer actually
    // remits payment, printed on the Tax Invoice's new bank-details
    // footer (TaxInvoiceDocument.cs). Deliberately separate from
    // Quotation.BankName/BankAccountNo/BankIfscCode (the FARMER's own
    // bank, captured for subsidy direct-deposit purposes, Party & Bank
    // Details on the Quotation form) -- printing the farmer's bank
    // details as the dealer's own "pay here" account would be wrong.
    public string? BankName { get; set; }
    public string? BankAccountNo { get; set; }
    public string? BankIfscCode { get; set; }
}
