using PushkarIrrigation.Domain.Design;
using PushkarIrrigation.Domain.Entities;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
// This file's own namespace (PushkarIrrigation.Domain.Pdf) is nested
// under PushkarIrrigation.Domain, which makes the sibling
// PushkarIrrigation.Domain.Design *namespace* always resolve ahead of
// the `using PushkarIrrigation.Domain.Entities` Design *class* for a
// bare "Design" reference here specifically -- same class of shadowing
// as the Razor page-name-vs-entity-name collisions fixed elsewhere in
// this port (Settings.razor's SettingsEntity alias, SchemeSettings.razor's
// SchemeSettingsEntity alias), just at the namespace level instead of
// the Razor-component-class level.
using DesignEntity = PushkarIrrigation.Domain.Entities.Design;

namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// Everything an Annexure needs, pre-loaded by the caller (a controller
/// or a MAUI page, both of which have DB access this Domain-layer class
/// deliberately doesn't) -- same "document classes take already-loaded
/// entities" convention as TaxInvoiceDocument/QuotationDocument.
/// </summary>
public sealed record PaperContext(
    SchemeFile SchemeFile,
    Farmer? Farmer,
    LandParcel? Parcel,
    Crop? Crop,
    ManufacturingCompany? Company,
    DesignEntity? Design,
    string? SchemeNameMr,
    string? VillageName,
    string? TalukaName,
    string? DistrictName,
    string ControlValveQty,
    string FlushValveQty
);

/// <summary>
/// Direct port of app/services/papers.py's Annexure 5/6/7 -- every fixed
/// sentence transcribed character-for-character from that module's own
/// verbatim reference text (a real filed POCRA document), only the
/// bracketed placeholders computed here. These are government forms
/// submitted as-is, so wording accuracy matters more than anywhere else
/// in this port -- see papers.py's own docstring.
///
/// Rendered with GNU FreeFont's FreeSans (PdfFonts.RegisterMarathiFont),
/// not the default Latin font -- these are Marathi-only regardless of
/// UI language, matching Python's own "fixed government legal text,
/// stays Marathi" rule (unlike the bilingual Tax Invoice).
///
/// One deliberate scope cut from the Python original: Annexure 6's
/// hand-drawn-style SVG field schematic (well marker, north arrow,
/// submain tick marks, dashed main line) is not reproduced -- that's
/// the same "auto-generated schematic diagram" gap already flagged
/// elsewhere in PORT_STATUS.md, not new to this file. This renders the
/// same underlying geometry (corner coordinates, side lengths, area) as
/// a plain data table instead, so the certificate text and legend --
/// the parts a department clerk actually reads -- are complete and
/// correct even though the technical drawing itself isn't.
/// </summary>
public static class AnnexureDocuments
{
    private static readonly IReadOnlyDictionary<string, string> IrrigationSourceMr = new Dictionary<string, string>
    {
        ["Well"] = "विहीर",
        ["Borewell"] = "बोअरवेल",
        ["Farm pond"] = "शेततळे",
        ["Canal"] = "कालवा",
        ["Tank"] = "टाकी",
    };

    public static byte[] Generate(PaperContext ctx, IReadOnlyList<string> paperTypes)
    {
        var document = QuestPDF.Fluent.Document.Create(container =>
        {
            foreach (var paperType in paperTypes)
            {
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(35);
                    page.DefaultTextStyle(x => x.FontFamily(PdfFonts.MarathiFontFamily).FontSize(11).LineHeight(1.4f));
                    page.Content().Column(col =>
                    {
                        switch (paperType)
                        {
                            case "annexure-5": ComposeAnnexure5(col, ctx); break;
                            case "annexure-6": ComposeAnnexure6(col, ctx); break;
                            case "annexure-7": ComposeAnnexure7(col, ctx); break;
                            default: throw new ArgumentException($"Unknown paper type: {paperType}");
                        }
                    });
                });
            }
        });

        return document.GeneratePdf();
    }

    // A bold value when present, or a blank underline placeholder when
    // not -- direct port of papers.py::_blank, which never guesses a
    // value the file doesn't actually have on record.
    private static void Blank(TextDescriptor t, string? value)
    {
        if (!string.IsNullOrWhiteSpace(value)) t.Span(value).Bold();
        else t.Span("________________");
    }

    private static string G(double? value) => value is null ? "" : value.Value.ToString("0.####");

    private static void ComposeAnnexure5(ColumnDescriptor col, PaperContext ctx)
    {
        var (sf, farmer, parcel, crop) = (ctx.SchemeFile, ctx.Farmer, ctx.Parcel, ctx.Crop);
        var gatNo = parcel?.SurveyGatNo ?? "-";
        var areaStr = G(sf.IrrigationAreaHa);

        col.Item().AlignCenter().Text("परिशिष्ट ५").FontSize(16).Bold();
        col.Item().AlignCenter().Text("काम पूर्णत्वाचा दाखला").FontSize(13);
        col.Item().PaddingTop(8).AlignCenter().Text("वितरक/कंपनीचे तांत्रिक प्रतिनिधी व शेतकरी यांनी संयुक्तपणे द्यावयाचा सूक्ष्म सिंचन संचाचा पूर्णत्वाचा दाखला.").Bold().FontSize(11);

        col.Item().PaddingTop(10).Text(t =>
        {
            t.Justify();
            t.Span("आम्ही मार्गदर्शक सुचनेतील मापदंडानुसार व संमतीनुसार खालील सही करणार लिहून देतो की, ");
            Blank(t, ctx.SchemeNameMr);
            t.Span(" सन ");
            Blank(t, sf.FinancialYear);
            t.Span(" अंतर्गत लाभार्थी श्री/श्रीमती ");
            Blank(t, farmer?.Name);
            t.Span(" मौजे ");
            Blank(t, ctx.VillageName);
            t.Span(" ता. ");
            Blank(t, ctx.TalukaName);
            t.Span(" जि. ");
            Blank(t, ctx.DistrictName);
            t.Span(" यांचे शेतावर सर्वे नं./ गट नं. ");
            Blank(t, gatNo);
            t.Span($" मध्ये एकूण क्षेत्र {areaStr} (हे.) वर पिकाचे नाव ");
            Blank(t, crop?.NameMr);
            t.Span(" आज दिनांक ");
            Blank(t, sf.CompletionDate);
            t.Span(" ठिबक/तुषार सिंचन संच उभारणी पुर्वसंमती, योजनेच्या मार्गदर्शक सुचना व आराखड्यानुसार कार्यान्वित करुन दिला आहे.");
        });

        col.Item().PaddingTop(12).Row(row =>
        {
            row.RelativeItem().Text(t => { t.Span("दिनांक : "); Blank(t, null); });
            row.RelativeItem().Text(t => { t.Span("ठिकाण : "); Blank(t, ctx.VillageName); });
        });

        col.Item().PaddingTop(30).Row(row =>
        {
            row.RelativeItem().AlignCenter().Column(c =>
            {
                c.Item().BorderTop(1).PaddingTop(4).Text("(कंपनी तांत्रिक प्रतिनिधी/अभियंता नाव)").FontSize(9);
            });
            row.RelativeItem().AlignCenter().Column(c =>
            {
                c.Item().BorderTop(1).PaddingTop(4).Text("(वितरकाचे नाव)").FontSize(9);
            });
        });

        col.Item().PaddingTop(24).Text(t =>
        {
            t.Justify();
            t.Span("मी श्री/श्रीमती ");
            Blank(t, farmer?.Name);
            t.Span(" मौजे ");
            Blank(t, ctx.VillageName);
            t.Span(" ठिबक सिंचन/तुषार सिंचन संच माझ्या शेतावरील वितरक यांनी उभारणी केली असुन मी स्वत: कार्यान्वित करुन खात्री केली आहे. तरी माझा प्रस्ताव अनुदानासाठी तात्काळ सादर करण्यात यावा.");
        });

        col.Item().PaddingTop(30).AlignCenter().Width(280).BorderTop(1).PaddingTop(4).Column(c =>
        {
            c.Item().AlignCenter().Text("(शेतकऱ्याचे नाव)").FontSize(9);
            c.Item().AlignCenter().Text(farmer?.Name ?? "").Bold();
        });
    }

    private static void ComposeAnnexure7(ColumnDescriptor col, PaperContext ctx)
    {
        var (sf, farmer, parcel, crop) = (ctx.SchemeFile, ctx.Farmer, ctx.Parcel, ctx.Crop);
        var gatNo = parcel?.SurveyGatNo ?? "-";
        var areaStr = G(sf.IrrigationAreaHa);
        var pumpStr = sf.PumpCapacityHp is double hp ? hp.ToString("0.####") : null;
        var irrigationSourceMr = sf.IrrigationSource is string src && IrrigationSourceMr.TryGetValue(src, out var mr) ? mr : sf.IrrigationSource;
        var powerMr = (sf.PowerSource ?? "").StartsWith("electric", StringComparison.OrdinalIgnoreCase) ? "विद्युत मोटार" : sf.PowerSource;

        col.Item().AlignCenter().Text("परिशिष्ट -७").FontSize(16).Bold();
        col.Item().AlignCenter().Text("(शेतकऱ्याने द्यावयाचे हमीपत्र)").FontSize(13);

        col.Item().PaddingTop(10).Text(t =>
        {
            t.Justify();
            t.Span("मी ");
            Blank(t, farmer?.Name);
            t.Span(" रा. ");
            Blank(t, ctx.VillageName);
            t.Span(" ता. ");
            Blank(t, ctx.TalukaName);
            t.Span(" जि. ");
            Blank(t, ctx.DistrictName);
            t.Span(" दि. ");
            Blank(t, sf.ApplicationDate);
            t.Span(" रोजी स.न. ");
            Blank(t, gatNo);
            t.Span($" मधील {areaStr} हेक्टर क्षेत्रावर ");
            Blank(t, crop?.NameMr);
            t.Span(" पिकासाठी ठिबक/तुषार सिंचन संचाच्या अनुदानासाठी अर्ज केला आहे. योजनेचा लाभ घेणेकरीता माझी निवड झाली असुन मी खालील प्रमाणे हमीपत्र देत आहे.");
        });

        col.Item().PaddingTop(8).Text("मी सत्य प्रतिज्ञेवर प्रमाणित करतो की,").Bold();

        col.Item().PaddingTop(6).Text(t =>
        {
            t.Justify();
            t.Span("१) माझा शेतकरी ओळख क्रमांक ");
            Blank(t, farmer?.FarmerIdentityNumber);
            t.Span(" असुन शेतकरी ओळखक्रमांकाकरीता जोडलेली सर्व कागदपत्रे बरोबर आहेत, याची सर्व जबाबदारी माझी राहील. मी पुर्वसंमती मिळाले नंतर ठिबक/तुषार सिंचन संच उभारणी करुन खालील कागदपत्रे ऑनलाईन पद्धतीने सादर करेन. अ) कंपनी प्रतिनिधीने तयार केलेला सूक्ष्म सिंचन आराखडा व प्रमाणपत्र ब) बिलाची प्रत (देयक) क) कार्य पुर्णत्वाचा दाखला.");
        });

        col.Item().PaddingTop(6).Text(t =>
        {
            t.Justify();
            t.Span("२) सदर ठिबक/तुषार सिंचनासाठी आवश्यक असलेली सिंचनाची सुविधा — ");
            Blank(t, irrigationSourceMr);
            t.Span(" — माझ्याकडे उपलब्ध आहे.");
        });

        col.Item().PaddingTop(6).Text(t =>
        {
            t.Justify();
            t.Span("३) ठिबक/तुषार सिंचनाच्या आवश्यक असलेली उर्जा साधने पुढीलप्रमाणे ");
            Blank(t, pumpStr);
            t.Span(" एचपी पंप (");
            Blank(t, powerMr);
            t.Span(") माझ्याकडे उपलब्ध असुन अधिकृत विद्युत जोडणीची सुविधा उपलब्ध आहे.");
        });

        string[] fixedClauses =
        [
            "४) ज्या क्षेत्रासाठी ठिबक/तुषार सिंचनाच्या साठी अर्ज केला आहे त्या क्षेत्रावर यापुर्वी ७ वर्षांमध्ये मी शासनाच्या कोणत्याही योजनेतुन ठिबक/तुषार संचाचा अनुदानाचा लाभ घेतला नाही.",
            "५) ज्या क्षेत्रासाठी ठिबक/तुषार सिंचन संचाच्या अनुदानाची मागणी केली आहे त्यासह एकूण ५ हे. क्षेत्रापेक्षा जास्त क्षेत्रासाठी तसेच माझ्या एकूण जमीन धारणेपैकी (७-अ नुसार) जास्त क्षेत्रासाठी ठिबक/तुषार सिंचन अनुदानाचा लाभ घेत नाही.",
            "६) संयुक्त ७-१२ मध्ये इतर खातेदारांचा काही वाद निर्माण झाल्यास त्याची सर्वस्वी जबाबदारी माझी राहील.",
            "७) मी कृषी आयुक्तालय पुणे येथे माझ्या जिल्ह्याकरीता नोंदनोणीकृत असलेल्या सूक्ष्म सिंचन उत्पादक कंपनीच्या अधिकृत वितरकाचे कोटेशन मला वितरक/उत्पादक प्रतिनिधी यांनी समजावून सांगितले असुन त्यामध्ये नमुद सर्व साहित्याचे दर मला मान्य आहेत व सदर साहित्य योग्य दर्जाचे असल्याची मी खात्री करून ते स्विकारेल.",
            "८) उत्पादक/वितरक यांचेकडुन संच उभारणी झाले नंतर त्यांचेकडुन मिळणाऱ्या मराठी भाषेतील संच देखभाल मार्गदर्शक पुस्तिका (Operational & Maintenance Manual) मला उपलब्ध करुन देण्यात आलेनंतर व मार्गदर्शक पुस्तिकेमध्ये नमुद केलेल्या सुचनांचे पालन मी करेल.",
            "९) अनुदान ठिबक/तुषार सिंचनाच्या साठी प्राप्त झाले नंतर पुढील ७ वर्षापर्यंत सदर संच सुस्थितीत ठेवण्याची व वापरात ठेवण्याची माझी जबाबदारी असुन मी त्यांची कोणालाही भागीदार/विक्री करणार नाही.",
            "१०) ठिबक/तुषार सिंचन संचाच्या कंपनीच्या इंजिनियरने करुन द्यावयाच्या आराखड्यासाठी आवश्यक कागदपत्रे/माहिती, उदा. माती, पाणी परिक्षण अहवाल, विद्युत मोटार/डिझेल इंजिन क्षमता, सिंचन सुविधेपासुन ठिबक/तुषार सिंचन संचाचे अंतर, हेड, घ्यावयाचे पिक, पाणी उपलब्धता इ. सर्व तांत्रीक बाबींची माहिती त्यांना उपलब्ध करुन द्यायची जबाबदारी माझी असुन त्यांनी तयार केलेल्या आराखड्यामध्ये मी कोणताही बदल करणार नाही.",
            "११) उत्पादक कंपनी किंवा त्यांचे प्रतीनिधीसोबत विहित नमुन्यातील साध्या कागदावरील करारनामा मी करुन घेतला असुन तो माझ्याकडे ठेवला आहे.",
            "१२) अंमलबजावणी यंत्रणेच्या अधिकारी/अधिकाऱ्यांना सदरचा संच तपासणी करण्यामध्ये माझी मुभा आहे. मी संच तपासणीसाठी कोणत्याही प्रकारचा अडथळा अथवा हरकत करणार नाही. तपासणीसाठी अडथळा निर्माण केल्यास मी अनुदान मिळण्यास अपात्र राहीन व चुकीचा प्रस्ताव करुन अनुदान काढले असल्याचे आढळल्यास मिळालेले अनुदान वसुल करण्याची व पुढील कायदेशीर प्रक्रीयेस मी पात्र राहील याची मला जाणीव आहे.",
            "१३) प्रधानमंत्री राष्ट्रीय कृषी विकास योजना व इतर पुरक योजनेत सूक्ष्म सिंचन घटकाचा लाभ मिळणेसाठी सादर केलेली कागदपत्रे खरी आहेत. वरील सर्व माहिती सत्यप्रतिज्ञेवर प्रमाणून करून देत आहे. सदर माहिती खोटी आढळुन आल्यास, भारतीय दंड संहिता अन्वये आणि किंवा संबंधीत कायद्यानुसार माझ्यावर खटला भरला जाईल व त्यानुसार मी शिक्षेस पात्र राहील याची मला पुर्ण जाणीव आहे. तरी माझ्या अर्जाच्या अनुदानासाठी विचार करावा ही विनंती.",
        ];
        foreach (var clause in fixedClauses)
            col.Item().PaddingTop(6).Text(clause).Justify();

        col.Item().PaddingTop(16).Row(row =>
        {
            row.RelativeItem().Text(t => { t.Span("दिनांक : "); Blank(t, null); });
            row.RelativeItem().AlignRight().Text(t => { t.Span("सही : "); Blank(t, null); });
        });
        col.Item().Row(row =>
        {
            row.RelativeItem().Text(t => { t.Span("स्थळ : "); Blank(t, ctx.VillageName); });
            row.RelativeItem().AlignRight().Text(t => { t.Span("शेतकऱ्याचे नाव : "); t.Span(farmer?.Name ?? "").Bold(); });
        });

        col.Item().PaddingTop(10).Text("साक्षीदार :").Bold();
        for (var i = 1; i <= 2; i++)
        {
            var name = i == 1 ? sf.Witness1Name : sf.Witness2Name;
            var village = i == 1 ? sf.Witness1Village : sf.Witness2Village;
            col.Item().PaddingTop(4).Row(row =>
            {
                row.RelativeItem(2).Text(t => { t.Span("नाव "); Blank(t, name); });
                row.RelativeItem(2).Text(t => { t.Span("रा. "); Blank(t, village); });
                row.RelativeItem(1).Text(t => { t.Span("सही "); Blank(t, null); });
            });
        }
    }

    private static void ComposeAnnexure6(ColumnDescriptor col, PaperContext ctx)
    {
        var (sf, farmer, parcel, company, design) = (ctx.SchemeFile, ctx.Farmer, ctx.Parcel, ctx.Company, ctx.Design);
        var gatNo = parcel?.SurveyGatNo ?? "-";
        var areaStr = G(sf.IrrigationAreaHa);

        col.Item().AlignCenter().Text("परिशिष्ट - ६").FontSize(16).Bold();
        col.Item().AlignCenter().Text("संकल्प आराखडा व प्रमाणपत्र").FontSize(13);

        col.Item().PaddingTop(10).Text(t =>
        {
            t.Justify();
            t.Span("लाभार्थीचे नाव श्री/सौ. ");
            Blank(t, farmer?.Name);
            t.Span(" गाव ");
            Blank(t, ctx.VillageName);
            t.Span(" तालुका ");
            Blank(t, ctx.TalukaName);
            t.Span(" जि. ");
            Blank(t, ctx.DistrictName);
            t.Span(" यांचे शेतातील गट नं. ");
            Blank(t, gatNo);
            t.Span($" क्षेत्र {areaStr} हे. मध्ये सूक्ष्म सिंचन संच घटक बसविणे करिता मी ");
            Blank(t, company?.TechnicalRepresentativeName, wide: true);
            t.Span(" या कंपनीचा तांत्रिक प्रतिनिधी म्हणून आपले समक्ष तसेच संबंधीत कृषी पर्यवेक्षक यांचे समक्ष सर्वेक्षण केले असून खालील प्रमाणे आराखडा तयार करण्यात आला असून आपणास सिंचन संच बसविणे करिता उपलब्ध करून देण्यात येत आहे.");
        });

        var scaleCmToM = design?.ScaleCmToM ?? 10.0;
        col.Item().PaddingTop(6).Text($"प्रमाण {scaleCmToM:0.####} सें.मी. = १० मी.").FontSize(10);

        // Field geometry as a data table -- the SVG schematic itself
        // isn't reproduced, see this file's own doc comment.
        if (parcel is not null && parcel.Corners.Count >= 3)
        {
            var corners = parcel.Corners.OrderBy(c => c.Sequence)
                .Select(c => new Geometry.Corner(c.Latitude, c.Longitude)).ToList();
            var points = Geometry.ProjectCorners(corners);
            var sides = Geometry.SideLengthsM(points);
            var fieldAreaHa = Geometry.AreaHa(points);

            col.Item().PaddingTop(6).Text($"क्षेत्रफळ (सर्वेक्षणानुसार) : {fieldAreaHa:0.####} हे. | बाजूंची लांबी: {string.Join(" मी., ", sides.Select(s => s.ToString("0.###")))} मी.").FontSize(10);
        }

        col.Item().PaddingTop(10).Row(row =>
        {
            row.RelativeItem(4).Column(c =>
            {
                c.Item().Text("सूची").Bold();
                c.Item().Table(table =>
                {
                    table.ColumnsDefinition(cd => { cd.RelativeColumn(2); cd.RelativeColumn(1); });
                    void Row(string label, string value)
                    {
                        table.Cell().Border(0.5f).Padding(4).Text(label);
                        table.Cell().Border(0.5f).Padding(4).Text(value);
                    }
                    Row("विहीर", "○");
                    Row("फिल्टर", "□");
                    Row("मेन लाईन", "-------");
                    Row("सबमेन", "______");
                    Row("लॅटरल", "←→");
                    Row("ड्रिपर संख्या", design?.EstimatedDrippers is int dr ? dr.ToString() : "-");
                    Row("कंट्रोल व्हॉल्व", ctx.ControlValveQty);
                    Row("फ्लश व्हॉल्व", ctx.FlushValveQty);
                    Row("दोन ओळीतील अंतर", G(sf.RowSpacingM) is "" ? "-" : G(sf.RowSpacingM));
                    Row("दोन झाडांतील अंतर", G(sf.PlantSpacingM) is "" ? "-" : G(sf.PlantSpacingM));
                    Row("एकूण झाड संख्या", design?.EstimatedPlants is int pl ? pl.ToString() : "-");
                });
            });
            row.ConstantItem(20);
            row.RelativeItem(6).Column(c =>
            {
                c.Item().AlignCenter().Text("प्रमाणपत्र").Bold();
                c.Item().PaddingTop(4).Text("वरीलप्रमाणे आराखडा शेतक-यांने दिलेला पाणी परिक्षण अहवाल तसेच पाणी उपलब्धता, डिझेल/ विद्युत मोटारीची क्षमता, मातीचा प्रकार, घ्यावयाचे पीक, जमिनीचा चढउतार, पाण्याच्या सुविधेपासुन ठिबक/तुषार सिंचन संचाचे अंतर इ. माहितीच्या आधारे व प्रत्यक्ष पाहणी करून तयार केलेले आहे. ठिबक सिंचन संच व्यवस्थित चालण्याच्या दृष्टीने वरील आराखडा तांत्रिक व आर्थिकदृष्ट्या योग्य आहे.").FontSize(10).Justify();
                c.Item().PaddingTop(20).Text(t => { t.Span("सही : "); Blank(t, null); });
                c.Item().PaddingTop(10).Text(t => { t.Span("प्रतिनिधीचे नाव : "); Blank(t, company?.TechnicalRepresentativeName, wide: true); });
                c.Item().PaddingTop(10).Text(t => { t.Span("कंपनीचे नाव / शिक्का : "); Blank(t, company?.Name, wide: true); });
            });
        });
    }

    private static void Blank(TextDescriptor t, string? value, bool wide)
    {
        if (!string.IsNullOrWhiteSpace(value)) t.Span(value).Bold();
        else t.Span(wide ? "________________________________" : "________________");
    }
}
