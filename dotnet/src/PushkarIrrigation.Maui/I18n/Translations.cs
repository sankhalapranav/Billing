namespace PushkarIrrigation.Maui.I18n;

/// <summary>
/// A curated, verbatim port of a subset of frontend/src/i18n/en.json's
/// and mr.json's own keys -- real Marathi wording copied from the
/// reference app's own translation file, never re-translated or
/// guessed here. Covers exactly the concepts the sidebar
/// (NavMenu.razor) and top bar share with Python's own Sidebar.tsx.
///
/// This is a genuinely partial first slice of bilingual UI text, not
/// "full bilingual UI" -- see PORT_STATUS.md for exactly what's
/// covered. Several of this port's own nav items (Scheme Files, Land
/// Parcels, Manufacturing Companies, Purchases, Invoices, Farmers, the
/// "Operations"/"Schemes" section labels) have no Python nav
/// equivalent to port a translation from -- rather than invent Marathi
/// wording with no source of truth, those keys are simply absent here
/// and NavMenu.razor falls back to the English label for them, same as
/// every other page's still-untranslated body text.
/// </summary>
public static class Translations
{
    private static readonly Dictionary<string, (string En, string Mr)> Map = new()
    {
        ["app.title"] = ("Pushkar Irrigation", "पुष्कर इरिगेशन"),
        ["nav.dashboard"] = ("Dashboard", "मुख्य पृष्ठ"),
        ["nav.farmerFiling"] = ("Farmer Filing", "शेतकरी फाईलिंग"),
        ["nav.quotations"] = ("Quotations", "कोटेशन"),
        ["nav.reports"] = ("Reports", "अहवाल"),
        ["nav.administration"] = ("Administration", "प्रशासन"),
        ["nav.products"] = ("Products", "उत्पादने"),
        ["nav.suppliers"] = ("Suppliers", "पुरवठादार"),
        ["nav.settings"] = ("Settings", "सेटिंग्स"),
        // NavMenu.razor's "Purchase Register"/"Sales Register"/"Stock
        // Book" pages are this port's own naming for the pages Python
        // calls nav.purchase/nav.sales/nav.stockRegister -- the English
        // labels stay as this port already has them (changing an
        // established label isn't this wave's job), only the Marathi
        // comes from the matching real key.
        ["nav.purchase"] = ("Purchase Register", "खरेदी नोंदवही"),
        ["nav.sales"] = ("Sales Register", "विक्री नोंदवही"),
        ["nav.stockRegister"] = ("Stock Book", "साठा नोंदवही"),
    };

    // Falls back to the English label itself (not the raw key) when no
    // translation exists -- see this class's own doc comment on why
    // several nav keys are deliberately absent from Map.
    public static string T(string key, string en, string language) =>
        Map.TryGetValue(key, out var pair) ? (language == "mr" ? pair.Mr : pair.En) : en;
}
