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
/// Annexure 6's hand-drawn-style field schematic (well marker, north
/// arrow, submain tick marks, dashed main line) is now drawn for real
/// -- see BuildFieldSchematicSvg -- a direct port of papers.py's own SVG
/// f-string generator, rendered via QuestPDF's Svg() API (the
/// Canvas-based drawing API it replaces is deprecated as of 2024.3.0).
/// Only drawn when exactly 4 corners are placed, same as the Python
/// original implicitly assumes (it indexes corners[0..3]/
/// side_lengths[0..3] directly with no fewer-than-4 guard); fewer than 4
/// corners falls back to the plain geometry data table below, same as
/// before this schematic existed.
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

        if (parcel is not null && parcel.Corners.Count == 4)
        {
            // Real schematic -- see BuildFieldSchematicSvg's own doc
            // comment on why exactly 4 corners is the honest boundary.
            col.Item().PaddingTop(8).Height(240).Svg(BuildFieldSchematicSvg(parcel, design)).FitArea();

            if (design is { Elements.Count: > 0 })
            {
                col.Item().PaddingTop(2).Row(row =>
                {
                    foreach (var t in DesignElementTypes.PointTypes)
                    {
                        if (!design.Elements.Any(e => e.ElementType == t.Code)) continue;
                        row.AutoItem().PaddingRight(10).Text($"{PointShortLabel(t.Code)} = {t.LabelMr}").FontSize(7);
                    }
                });
            }
        }
        else if (parcel is not null && parcel.Corners.Count >= 3)
        {
            // Fewer than 4 corners placed -- same plain geometry data
            // table this Annexure has always shown, since the schematic
            // above assumes exactly 4 (same as the Python original).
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

    private const string SchematicInk = "#1c3f6e";

    /// <summary>Same short point-marker codes DesignCanvas.razor draws
    /// on screen -- kept in sync by hand since one is Razor/C# and the
    /// other this file; see Design.cs's own DesignElementTypes for the
    /// canonical list these codes come from.</summary>
    private static string PointShortLabel(string elementType) => elementType switch
    {
        "well" => "W",
        "borewell" => "B",
        "pond" => "P",
        "pump" => "PM",
        "bypass" => "BY",
        "venturi" => "V",
        "fert_tank" => "FT",
        "cock" => "C",
        "flush" => "F",
        "screen_filter" => "SF",
        "sand_filter" => "SA",
        "disc_filter" => "D",
        "end_connector" => "EC",
        "hydrant" => "H",
        _ => "?",
    };

    private static string F(double value) => value.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture);

    /// <summary>
    /// Direct port of papers.py's render_annexure_6 SVG f-string, same
    /// conventions and simplifications the original itself uses (none
    /// of these are new gaps this port introduces):
    /// - Field boundary is the corners' bounding-box rectangle, not the
    ///   true polygon -- same as Python, which draws `field.polygon`'s
    ///   own bounding box rather than the polygon itself.
    /// - The well is drawn at its own real placed position
    ///   (Design.WaterSourceLatitude/Longitude, set via the interactive
    ///   drip layout canvas) when one exists, else the bounding box's
    ///   bottom-left corner -- the same fixed approximation this method
    ///   always used, and what Python's own render_annexure_6 still
    ///   uses unconditionally (its Design model carries WaterSourceX/Y
    ///   columns that its own SVG generator has never read).
    /// - Submain lines are Design.SubmainCount evenly-spaced vertical
    ///   lines across the bounding box, each with 5 fixed tick marks --
    ///   not real polygon-clipped submain/lateral geometry (neither this
    ///   port's DesignEngine nor Python's own SVG generator has that;
    ///   Python's version only reads a *count* of DesignLine rows, never
    ///   their actual coordinates).
    /// - The north arrow points "up" on the page -- not tied to
    ///   Design.OrientationAngleDeg, same as Python.
    /// Geometry.ProjectCorners' own local metric plane (origin at the
    /// corners' centroid, y north-positive) is used as-is for all of
    /// this -- the origin differs from Python's UTM-based projection,
    /// but the drawing is entirely bounding-box-relative, so that
    /// difference has no visible effect.
    /// </summary>
    private static string BuildFieldSchematicSvg(LandParcel parcel, DesignEntity? design)
    {
        var ordered = parcel.Corners.OrderBy(c => c.Sequence).ToList();
        var corners = ordered.Select(c => new Geometry.Corner(c.Latitude, c.Longitude)).ToList();
        var points = Geometry.ProjectCorners(corners);
        var sides = Geometry.SideLengthsM(points);
        var (centroidLat, centroidLon) = Geometry.Centroid(corners);

        var minX = points.Min(p => p.X);
        var maxX = points.Max(p => p.X);
        var minY = points.Min(p => p.Y);
        var maxY = points.Max(p => p.Y);
        var w = maxX - minX;
        var h = maxY - minY;
        var pad = Math.Max(w, h) * 0.12 + Math.Max(w, h) * 0.02 + 1;

        var scale = Math.Max(w, h);
        var stroke = Math.Max(scale / 250, 0.02);
        var dotR = Math.Max(scale / 90, 0.05);
        var fontSize = Math.Max(scale / 32, 0.6);

        string Y(double y) => F(-y); // SVG y grows downward; our plane is y-up.
        string Text(double x, double yMath, string text, double size, string anchor = "middle") =>
            $"<text x=\"{F(x)}\" y=\"{Y(yMath)}\" font-family=\"{PdfFonts.MarathiFontFamily}\" font-size=\"{F(size)}\" fill=\"{SchematicInk}\" text-anchor=\"{anchor}\">{System.Net.WebUtility.HtmlEncode(text)}</text>";

        var sb = new System.Text.StringBuilder();
        sb.Append($"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"{F(minX - pad)} {F(-(maxY + pad))} {F(w + 2 * pad)} {F(h + 2 * pad)}\">");

        // Field boundary (bounding-box rectangle -- see this method's
        // own doc comment on why, same as the Python original).
        sb.Append($"<rect x=\"{F(minX)}\" y=\"{Y(maxY)}\" width=\"{F(w)}\" height=\"{F(h)}\" fill=\"none\" stroke=\"{SchematicInk}\" stroke-width=\"{F(stroke)}\" />");

        // Submain lines + 5 fixed tick marks each, evenly spaced across
        // the bounding box.
        var subCount = Math.Max(design?.SubmainCount ?? 1, 1);
        for (var i = 0; i < subCount; i++)
        {
            var x = minX + w * (i + 1) / (double)(subCount + 1);
            sb.Append($"<line x1=\"{F(x)}\" y1=\"{Y(minY)}\" x2=\"{F(x)}\" y2=\"{Y(maxY)}\" stroke=\"{SchematicInk}\" stroke-width=\"{F(stroke)}\" />");
            for (var k = 1; k <= 5; k++)
            {
                var ty = minY + h * k / 6.0;
                sb.Append($"<line x1=\"{F(x - w * 0.08)}\" y1=\"{Y(ty)}\" x2=\"{F(x + w * 0.08)}\" y2=\"{Y(ty)}\" stroke=\"{SchematicInk}\" stroke-width=\"{F(stroke * 0.7)}\" />");
            }
        }

        // Well at its own real placed position when the design has one
        // (DesignLayoutGeometry.WaterSourcePoint -- see Design.cs's own
        // doc comment on WaterSourceLatitude/Longitude), else the
        // bounding box's bottom-left corner, exactly as before this
        // feature existed, with a dashed main line running from it up
        // into the field.
        var wellPoint = DesignLayoutGeometry.WaterSourcePoint(
            new DesignLayoutGeometry.Bounds(minX, maxX, minY, maxY), corners, design);
        var wellX = wellPoint.X;
        var wellY = wellPoint.Y;
        sb.Append($"<line x1=\"{F(wellX)}\" y1=\"{Y(wellY)}\" x2=\"{F(wellX)}\" y2=\"{Y(minY + h * 0.18)}\" stroke=\"{SchematicInk}\" stroke-width=\"{F(stroke)}\" stroke-dasharray=\"{F(stroke * 3)},{F(stroke * 2)}\" />");
        sb.Append($"<circle cx=\"{F(wellX)}\" cy=\"{Y(wellY)}\" r=\"{F(dotR * 1.8)}\" fill=\"white\" stroke=\"{SchematicInk}\" stroke-width=\"{F(stroke)}\" />");
        sb.Append($"<circle cx=\"{F(wellX)}\" cy=\"{Y(wellY)}\" r=\"{F(dotR * 0.7)}\" fill=\"{SchematicInk}\" />");
        // Offset up-and-right of the well marker, not straight below it
        // -- the well sits at the same bounding-box corner as one of
        // the four corner GPS labels below, and a below/centred label
        // here would collide with it.
        sb.Append(Text(wellX + w * 0.03, wellY + h * 0.05, "विहीर", fontSize, anchor: "start"));

        // Each corner's own GPS reading, plus a dot marking it.
        for (var i = 0; i < points.Count; i++)
        {
            sb.Append($"<circle cx=\"{F(points[i].X)}\" cy=\"{Y(points[i].Y)}\" r=\"{F(dotR)}\" fill=\"{SchematicInk}\" />");
            var label = $"{ordered[i].Latitude.ToString("0.#####", System.Globalization.CultureInfo.InvariantCulture)}, {ordered[i].Longitude.ToString("0.#####", System.Globalization.CultureInfo.InvariantCulture)}";
            var away = new
            {
                X = points[i].X + Math.Sign(points[i].X - (minX + w / 2)) * w * 0.04,
                Y = points[i].Y + Math.Sign(points[i].Y - (minY + h / 2)) * h * 0.06,
            };
            sb.Append(Text(away.X, away.Y, label, fontSize * 0.55));
        }

        // Side-length labels, in click order (NW-NE top, NE-SE right,
        // SE-SW bottom, SW-NW left, matching this port's own
        // North-west/North-east/South-east/South-west corner order).
        if (sides.Count == 4)
        {
            sb.Append(Text((points[0].X + points[1].X) / 2, Math.Max(points[0].Y, points[1].Y) + h * 0.08, $"{sides[0]:0.#} मी.", fontSize * 0.75));
            sb.Append(Text((points[2].X + points[3].X) / 2, Math.Min(points[2].Y, points[3].Y) - h * 0.08, $"{sides[2]:0.#} मी.", fontSize * 0.75));
            sb.Append(Text(Math.Max(points[1].X, points[2].X) + w * 0.09, (points[1].Y + points[2].Y) / 2, $"{sides[1]:0.#} मी.", fontSize * 0.75));
            sb.Append(Text(Math.Min(points[3].X, points[0].X) - w * 0.09, (points[3].Y + points[0].Y) / 2, $"{sides[3]:0.#} मी.", fontSize * 0.75));
        }

        // Manually placed components and pipe runs (DesignCanvas.razor's
        // interactive toolbar -- see Design.cs's own doc comment on
        // DesignElement/DesignPipeRun) -- drawn together with the
        // auto-derived submain/valve markers above, not instead of
        // them. Projected into this same local plane via the corners'
        // own centroid, so a placed point lines up with the field
        // boundary exactly as it did on screen.
        if (design is not null)
        {
            foreach (var run in design.PipeRuns)
            {
                var a = Geometry.ProjectPoint(new Geometry.Corner(run.StartLatitude, run.StartLongitude), centroidLat, centroidLon);
                var b = Geometry.ProjectPoint(new Geometry.Corner(run.EndLatitude, run.EndLongitude), centroidLat, centroidLon);
                var runColor = run.PipeType switch { "mainline" => SchematicInk, "submain" => "#b45309", _ => "#2563eb" };
                var runWidth = run.PipeType switch { "mainline" => stroke * 1.6, "submain" => stroke * 1.3, _ => stroke };
                sb.Append($"<line x1=\"{F(a.X)}\" y1=\"{Y(a.Y)}\" x2=\"{F(b.X)}\" y2=\"{Y(b.Y)}\" stroke=\"{runColor}\" stroke-width=\"{F(runWidth)}\" />");
            }

            foreach (var el in design.Elements)
            {
                var p = Geometry.ProjectPoint(new Geometry.Corner(el.Latitude, el.Longitude), centroidLat, centroidLon);
                sb.Append($"<circle cx=\"{F(p.X)}\" cy=\"{Y(p.Y)}\" r=\"{F(dotR * 1.4)}\" fill=\"{SchematicInk}\" stroke=\"white\" stroke-width=\"{F(stroke * 0.5)}\" />");
                sb.Append($"<text x=\"{F(p.X)}\" y=\"{Y(p.Y)}\" font-family=\"{PdfFonts.MarathiFontFamily}\" font-size=\"{F(fontSize * 0.5)}\" font-weight=\"bold\" fill=\"white\" text-anchor=\"middle\" dominant-baseline=\"central\">{PointShortLabel(el.ElementType)}</text>");
            }
        }

        // North arrow -- fixed "up", top-right corner, not tied to any
        // orientation data (see this method's own doc comment).
        var arrowX = maxX + pad * 0.45;
        var arrowBottom = maxY + pad * 0.15;
        var arrowTop = maxY + pad * 0.75;
        sb.Append($"<line x1=\"{F(arrowX)}\" y1=\"{Y(arrowBottom)}\" x2=\"{F(arrowX)}\" y2=\"{Y(arrowTop)}\" stroke=\"{SchematicInk}\" stroke-width=\"{F(stroke)}\" />");
        sb.Append($"<path d=\"M {F(arrowX)} {Y(arrowTop)} L {F(arrowX - pad * 0.1)} {Y(arrowTop - pad * 0.18)} L {F(arrowX + pad * 0.1)} {Y(arrowTop - pad * 0.18)} Z\" fill=\"{SchematicInk}\" />");
        sb.Append(Text(arrowX, arrowBottom - pad * 0.18, "N", fontSize));

        sb.Append("</svg>");
        return sb.ToString();
    }
}
