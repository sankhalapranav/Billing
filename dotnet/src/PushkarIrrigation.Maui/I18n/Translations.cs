namespace PushkarIrrigation.Maui.I18n;

/// <summary>
/// A curated, verbatim port of a subset of frontend/src/i18n/en.json's
/// and mr.json's own keys -- real Marathi wording copied from the
/// reference app's own translation file, never re-translated or
/// guessed here. Grows page by page as each one is converted (so far:
/// the sidebar/top bar, Farmers.razor's own add-farmer form).
///
/// This is a genuinely partial first slice of bilingual UI text, not
/// "full bilingual UI" -- see PORT_STATUS.md for exactly what's
/// covered. Several of this port's own concepts (Scheme Files, Land
/// Parcels, Manufacturing Companies, Purchases, Invoices, the
/// "Operations"/"Schemes" nav-section labels, Farmers.razor's own list
/// table headers) have no Python equivalent to port a translation from
/// -- rather than invent Marathi wording with no source of truth, those
/// keys are simply absent here and pages fall back to the English
/// label for them, same as every other page's still-untranslated body
/// text.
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

        // Farmers.razor's "Add farmer" form -- Python's own Farmer &
        // Field step (workflow.farmerField) uses these exact field
        // labels, so this port's form now reads the same in both
        // languages. The list table's own column headers are a
        // separate surface, still English-only -- see Farmers.razor's
        // own comment on why (several of these real labels, e.g.
        // "Farmer Identity Number (11 digits)", are too long for a
        // table header without redesigning the table itself, which is
        // out of scope for a text-translation pass).
        ["farmer.name"] = ("Farmer's Name", "शेतकऱ्याचे नाव"),
        ["farmer.mobile"] = ("Mobile Number", "मोबाईल नंबर"),
        ["farmer.altMobile"] = ("Alternate Mobile", "पर्यायी मोबाईल"),
        ["farmer.aadhaar"] = ("Aadhaar Number", "आधार क्रमांक"),
        ["farmer.farmerId"] = ("Farmer Identity Number (11 digits)", "शेतकरी ओळख क्रमांक (११ अंकी)"),
        ["farmer.category"] = ("Category", "प्रवर्ग"),
        ["farmer.address"] = ("Address", "पत्ता"),
        ["farmer.village"] = ("Village", "गाव"),
        ["farmer.district"] = ("District", "जिल्हा"),
        ["farmer.taluka"] = ("Taluka", "तालुका"),
        ["farmer.cancel"] = ("Cancel", "रद्द करा"),
        ["common.edit"] = ("Edit", "संपादित करा"),
        ["common.save"] = ("Save", "जतन करा"),
        ["dashboard.newFarmer"] = ("New Farmer", "नवीन शेतकरी"),
        ["reports.farmers"] = ("Farmers", "शेतकरी"),
    };

    // Falls back to the English label itself (not the raw key) when no
    // translation exists -- see this class's own doc comment on why
    // several nav keys are deliberately absent from Map.
    public static string T(string key, string en, string language) =>
        Map.TryGetValue(key, out var pair) ? (language == "mr" ? pair.Mr : pair.En) : en;
}
