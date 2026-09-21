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
}
