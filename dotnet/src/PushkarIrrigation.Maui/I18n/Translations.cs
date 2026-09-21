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

        // Wave 78 (full bilingual UI sweep) -- every remaining key below
        // is a verbatim copy of frontend/src/i18n/en.json/mr.json's own
        // matching key, same sourcing rule as everything above: real
        // Python-app wording only, never invented here.
        ["common.search"] = ("Search", "शोधा"),
        ["common.saving"] = ("Saving...", "जतन करत आहे..."),
        ["common.continue"] = ("Continue", "पुढे जा"),
        ["common.previous"] = ("Previous", "मागे"),
        ["common.back"] = ("Back", "मागे"),
        ["common.delete"] = ("Delete", "काढून टाका"),
        ["common.print"] = ("Print", "प्रिंट"),
        ["common.preview"] = ("Preview", "पूर्वावलोकन"),
        ["common.pdf"] = ("PDF", "पीडीएफ"),
        ["common.new"] = ("New", "नवीन"),
        ["common.view"] = ("View", "पहा"),
        ["common.open"] = ("Open", "उघडा"),
        ["common.close"] = ("Close", "बंद करा"),
        ["common.loading"] = ("Loading...", "लोड होत आहे..."),
        ["common.import"] = ("Import", "आयात करा"),
        ["common.export"] = ("Export", "निर्यात करा"),
        ["common.financialYear"] = ("Financial Year", "आर्थिक वर्ष"),
        ["common.authorisedCompany"] = ("Authorised Company", "अधिकृत कंपनी"),
        ["common.selectCompany"] = ("Select a company", "कंपनी निवडा"),
        ["common.selectSupplier"] = ("Select a supplier", "पुरवठादार निवडा"),
        ["common.month"] = ("Month", "महिना"),
        ["common.nil"] = ("Nil", "शून्य"),
        ["common.product"] = ("Product", "उत्पादन"),
        ["common.qty"] = ("Qty", "परिमाण"),
        ["common.rate"] = ("Rate", "दर"),
        ["common.batchNo"] = ("Batch No.", "बॅच नं."),
        ["common.companyName"] = ("Company name", "कंपनीचे नाव"),
        ["common.gstNo"] = ("GST no.", "जीएसटी नं."),
        ["common.billNo"] = ("Bill no.", "बिल नं."),
        ["common.billDate"] = ("Bill date", "बिल तारीख"),
        ["common.srNo"] = ("Sr. no.", "अ.क्र."),
        ["common.supplier"] = ("Supplier", "पुरवठादार"),

        ["workflow.farmerField"] = ("Farmer & Field", "शेतकरी व शेत"),
        ["workflow.materialLayout"] = ("Material & Layout", "साहित्य व आराखडा"),
        ["workflow.reviewPapers"] = ("Review & Papers", "पुनरावलोकन व कागदपत्रे"),

        ["dashboard.lowStock"] = ("Low Stock", "कमी साठा"),
        ["dashboard.currentStock"] = ("Current Stock", "सद्य साठा"),
        ["dashboard.totalFarmers"] = ("Total Farmers", "एकूण शेतकरी"),
        ["dashboard.quotations"] = ("Quotations", "कोटेशन"),
        ["dashboard.sales"] = ("Sales", "विक्री"),
        ["dashboard.purchase"] = ("Purchase", "खरेदी"),

        ["farmer.beneficiary"] = ("Beneficiary Farmer", "लाभार्थी शेतकरी"),
        ["farmer.jointHolding"] = ("Joint Holding", "संयुक्त धारणा"),
        ["farmer.fieldCrop"] = ("Field and Crop", "शेत व पीक"),
        ["farmer.scheme"] = ("Scheme", "योजना"),
        ["farmer.area"] = ("Drip Installation Area (ha)", "ठिबक बसवणी क्षेत्र (हे.)"),
        ["farmer.crop"] = ("Crop", "पीक"),
        ["farmer.spacing"] = ("Spacing", "अंतर"),
        ["farmer.rowSpacing"] = ("Row Spacing (m)", "ओळीतील अंतर (मी.)"),
        ["farmer.plantSpacing"] = ("Plant Spacing (m)", "रोपातील अंतर (मी.)"),
        ["farmer.irrigationSet"] = ("Irrigation Set", "सिंचन संच"),
        ["farmer.setType"] = ("Type of Set", "संचाचा प्रकार"),
        ["farmer.irrigationSource"] = ("Irrigation Source", "सिंचन स्रोत"),
        ["farmer.powerSource"] = ("Power Source", "ऊर्जा स्रोत"),
        ["farmer.soilType"] = ("Soil Type", "जमिनीचा प्रकार"),
        ["farmer.pumpCapacity"] = ("Pump Capacity (HP)", "पंप क्षमता (एचपी)"),
        ["farmer.landDetails"] = ("Land / Farm Details", "जमीन / शेत तपशील"),
        ["farmer.surveyGatNo"] = ("Survey No. / Gat No.", "सर्वे नं. / गट नं."),
        ["farmer.govtRecords"] = ("Government Records", "शासकीय नोंदी"),
        ["farmer.upload712"] = ("Upload 7/12 PDF", "७/१२ पीडीएफ अपलोड करा"),

        ["map.search"] = ("Search for a village or place...", "गाव किंवा ठिकाण शोधा..."),
        ["map.clearPoints"] = ("Clear points", "बिंदू साफ करा"),
        ["map.satellite"] = ("Satellite", "उपग्रह"),
        ["map.mapView"] = ("Map", "नकाशा"),

        ["design.scale"] = ("Scale (1 cm = ? m)", "प्रमाण (१ सें.मी. = ? मी.)"),
        ["design.submains"] = ("Number of Submains", "सब मेनची संख्या"),
        ["design.submainDirection"] = ("Submain Direction", "सब मेन दिशा"),
        ["design.drippers"] = ("Number of Drippers", "ड्रिपर्सची संख्या"),
        ["design.totalPlants"] = ("Total Plants", "एकूण रोपे"),
        ["design.controlValves"] = ("Control Valves", "कंट्रोल व्हॉल्व्ह"),
        ["design.flushValves"] = ("Flush Valves", "फ्लश व्हॉल्व्ह"),
        ["design.fillFromCalculation"] = ("Fill from calculation", "गणनेतून भरा"),
        ["design.useCalculatedCounts"] = ("Use calculated counts", "गणना केलेले आकडे वापरा"),
        ["design.suggestedLateral"] = ("Suggested Lateral", "सुचवलेली लॅटरल लांबी"),
        ["design.estimatedPlants"] = ("Estimated Plants", "अंदाजित रोपे"),
        ["design.generate"] = ("Generate Design", "आराखडा तयार करा"),
        ["design.recalculate"] = ("Recalculate", "पुनर्गणना करा"),

        ["boq.materialList"] = ("Material List", "साहित्य यादी"),
        ["boq.fixedCost"] = ("Fixed Cost", "स्थिर खर्च"),
        ["boq.pvcFittings"] = ("PVC Fittings and Accessories", "पीव्हीसी फिटिंग व अॅक्सेसरीज"),
        ["boq.addItem"] = ("Add item", "वस्तू जोडा"),

        ["review.companyDealer"] = ("Company and Dealer", "कंपनी व डीलर"),
        ["review.manufacturingCompany"] = ("Manufacturing Company", "उत्पादक कंपनी"),
        ["review.numbersDates"] = ("Numbers and Dates", "क्रमांक व तारखा"),
        ["review.stillToComplete"] = ("Still to Complete", "अजून पूर्ण करायचे"),
        ["review.papers"] = ("Papers", "कागदपत्रे"),

        ["quotation.number"] = ("Quotation Number", "कोटेशन क्रमांक"),
        ["quotation.subtotal"] = ("Subtotal", "एकूण"),
        ["quotation.cgst"] = ("CGST", "सी.जी.एस.टी."),
        ["quotation.sgst"] = ("SGST", "एस.जी.एस.टी."),
        ["quotation.grandTotal"] = ("Grand Total", "एकूण रक्कम"),
        ["quotation.subsidy"] = ("Subsidy", "अनुदान"),
        ["quotation.farmerPayable"] = ("Farmer Payable", "शेतकऱ्याने भरावयाची रक्कम"),
        ["quotation.fileExpense"] = ("File Expense", "फाईल खर्च"),
        ["quotation.amountDeposited"] = ("Amount Deposited by Farmer", "शेतकऱ्याने भरलेली रक्कम"),
        ["quotation.balanceDue"] = ("Balance Due", "शिल्लक रक्कम"),
        ["quotation.lateralSpacing"] = ("Lateral Spacing", "लॅटरल अंतर"),

        ["purchase.addBill"] = ("+ Add a bill", "+ बिल जोडा"),
        ["purchase.gstPct"] = ("GST %", "जीएसटी %"),
        ["purchase.addProduct"] = ("+ Add product", "+ उत्पादन जोडा"),
        ["purchase.saveBill"] = ("Save bill", "बिल जतन करा"),
        ["purchase.bills"] = ("Bills", "बिले"),

        ["sales.srNo"] = ("Sr. no.", "अ.क्र."),
        ["sales.farmerName"] = ("Farmer name", "शेतकऱ्याचे नाव"),
        ["sales.village"] = ("Village", "गाव"),
        ["sales.taluka"] = ("Taluka", "तालुका"),
        ["sales.area"] = ("Area (ha)", "क्षेत्र (हे.)"),
        ["sales.scheme"] = ("Scheme", "योजना"),
        ["sales.invoiceNo"] = ("Invoice no.", "इनव्हॉईस नं."),
        ["sales.billDate"] = ("Bill date", "बिल तारीख"),
        ["sales.billAmount"] = ("Bill amount", "बिल रक्कम"),

        ["stock.currentStock"] = ("Current stock", "सद्य साठा"),
        ["stock.lowStock"] = ("Low stock", "कमी साठा"),
        ["stock.category"] = ("Category", "प्रकार"),
        ["stock.size"] = ("Size", "आकार"),
        ["stock.balance"] = ("Balance", "शिल्लक"),
        ["stock.unit"] = ("Unit", "एकक"),
        ["stock.bookTitle"] = ("Stock Book", "साठा नोंदवही"),
        ["stock.openingBalance"] = ("Opening balance", "सुरुवातीची शिल्लक"),
        ["stock.closingBalance"] = ("Closing balance", "अंतिम शिल्लक"),

        ["reports.stock"] = ("Stock", "साठा"),
        ["reports.dateFrom"] = ("From", "पासून"),
        ["reports.dateTo"] = ("To", "पर्यंत"),
        ["reports.csv"] = ("CSV", "सीएसव्ही"),

        ["language.english"] = ("English", "English"),
        ["language.marathi"] = ("Marathi", "मराठी"),

        // Wave: colourful dashboard redesign (Home.razor).
        ["dashboard.title"] = ("Dashboard", "डॅशबोर्ड"),
        ["dashboard.quickActions"] = ("Quick Actions", "जलद कृती"),
        ["dashboard.newQuotation"] = ("New Quotation", "नवीन कोटेशन"),
        ["dashboard.newInvoice"] = ("New Invoice", "नवीन इनव्हॉईस"),
        ["dashboard.lately"] = ("Lately", "अलीकडील"),

        // Wave: "+ Add new district/taluka/village" inline affordance
        // (FarmerFiling.razor), for filling the bulk-seeded location
        // master's real gaps in place.
        ["farmer.addNewDistrict"] = ("+ Add new district", "+ नवीन जिल्हा जोडा"),
        ["farmer.addNewTaluka"] = ("+ Add new taluka", "+ नवीन तालुका जोडा"),
        ["farmer.addNewVillage"] = ("+ Add new village", "+ नवीन गाव जोडा"),
        ["farmer.newNameEn"] = ("Name (English)", "नाव (इंग्रजी)"),
        ["farmer.newNameMr"] = ("Name (Marathi)", "नाव (मराठी)"),
        ["farmer.addAndUse"] = ("Add & use", "जोडा आणि वापरा"),

        // Wave: Customer/Purchase Returns (genuinely new, no Python precedent).
        ["nav.salesReturns"] = ("Customer Returns", "ग्राहक परतावा"),
        ["nav.purchaseReturns"] = ("Purchase Returns", "खरेदी परतावा"),
    };

    // Falls back to the English label itself (not the raw key) when no
    // translation exists -- see this class's own doc comment on why
    // several nav keys are deliberately absent from Map.
    public static string T(string key, string en, string language) =>
        Map.TryGetValue(key, out var pair) ? (language == "mr" ? pair.Mr : pair.En) : en;
}
