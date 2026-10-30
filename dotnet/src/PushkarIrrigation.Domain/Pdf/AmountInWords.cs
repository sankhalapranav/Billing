namespace PushkarIrrigation.Domain.Pdf;

/// <summary>
/// Direct port of the Python backend's own
/// app/services/print_templates.py::amount_in_words (and its
/// words_en/words_mr/_two_digit_en helpers) -- Indian numbering
/// (crore/lakh/thousand/hundred), not the Western billion/million a
/// generic "number to words" library would produce. Ported rather than
/// reached for Humanizer's own ToWords() (already a transitive
/// dependency via QuestPDF) because that produces Western-grouped
/// English and has no Marathi at all; this is the same wording this
/// exact product's Python print views already settled on.
/// </summary>
public static class AmountInWords
{
    private static readonly string[] OnesEn =
    [
        "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen",
    ];

    private static readonly string[] TensEn =
    [
        "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
    ];

    private static readonly string[] OnesMr =
    [
        "", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ", "दहा",
        "अकरा", "बारा", "तेरा", "चौदा", "पंधरा", "सोळा", "सतरा", "अठरा", "एकोणीस",
        "वीस", "एकवीस", "बावीस", "तेवीस", "चोवीस", "पंचवीस", "सव्वीस", "सत्तावीस", "अठ्ठावीस", "एकोणतीस",
        "तीस", "एकतीस", "बत्तीस", "तेहतीस", "चौतीस", "पस्तीस", "छत्तीस", "सदतीस", "अडतीस", "एकोणचाळीस",
        "चाळीस", "एक्केचाळीस", "बेचाळीस", "त्रेचाळीस", "चव्वेचाळीस", "पंचेचाळीस", "सेहेचाळीस", "सत्तेचाळीस", "अठ्ठेचाळीस", "एकोणपन्नास",
        "पन्नास", "एक्कावन्न", "बावन्न", "त्रेपन्न", "चोपन्न", "पंचावन्न", "छप्पन्न", "सत्तावन्न", "अठ्ठावन्न", "एकोणसाठ",
        "साठ", "एकसष्ट", "बासष्ट", "त्रेसष्ट", "चौसष्ट", "पासष्ट", "सहासष्ट", "सदुसष्ट", "अडुसष्ट", "एकोणसत्तर",
        "सत्तर", "एक्काहत्तर", "बाहत्तर", "त्र्याहत्तर", "चौर्‍याहत्तर", "पंच्याहत्तर", "शहात्तर", "सत्याहत्तर", "अठ्ठ्याहत्तर", "एकोणऐंशी",
        "ऐंशी", "एक्क्याऐंशी", "ब्याऐंशी", "त्र्याऐंशी", "चौऱ्याऐंशी", "पंच्याऐंशी", "श्याऐंशी", "सत्त्याऐंशी", "अठ्ठ्याऐंशी", "एकोणनव्वद",
        "नव्वद", "एक्क्याण्णव", "ब्याण्णव", "त्र्याण्णव", "चौऱ्याण्णव", "पंच्याण्णव", "शहाण्णव", "सत्त्याण्णव", "अठ्ठ्याण्णव", "नव्याण्णव",
    ];

    private static string TwoDigitEn(int n)
    {
        if (n < 20) return OnesEn[n];
        var (tens, ones) = Math.DivRem(n, 10);
        return $"{TensEn[tens]} {OnesEn[ones]}".Trim();
    }

    private static string WordsEn(int n)
    {
        if (n == 0) return "Zero";
        var parts = new List<string>();
        var crore = n / 1_00_00_000; n %= 1_00_00_000;
        var lakh = n / 1_00_000; n %= 1_00_000;
        var thousand = n / 1_000; n %= 1_000;
        var hundred = n / 100; n %= 100;
        if (crore > 0) parts.Add($"{TwoDigitEn(crore)} Crore");
        if (lakh > 0) parts.Add($"{TwoDigitEn(lakh)} Lakh");
        if (thousand > 0) parts.Add($"{TwoDigitEn(thousand)} Thousand");
        if (hundred > 0) parts.Add($"{OnesEn[hundred]} Hundred");
        if (n > 0) parts.Add(TwoDigitEn(n));
        return string.Join(" ", parts);
    }

    private static string WordsMr(int n)
    {
        if (n == 0) return "शून्य";
        var parts = new List<string>();
        var crore = n / 1_00_00_000; n %= 1_00_00_000;
        var lakh = n / 1_00_000; n %= 1_00_000;
        var thousand = n / 1_000; n %= 1_000;
        var hundred = n / 100; n %= 100;
        if (crore > 0) parts.Add($"{OnesMr[crore]} कोटी");
        if (lakh > 0) parts.Add($"{OnesMr[lakh]} लाख");
        if (thousand > 0) parts.Add($"{OnesMr[thousand]} हजार");
        if (hundred > 0) parts.Add($"{OnesMr[hundred]}शे");
        if (n > 0) parts.Add(OnesMr[n]);
        return string.Join(" ", parts);
    }

    /// <summary>English by default -- every QuestPDF document in this
    /// port prints in English (see QuotationDocument.cs's own doc
    /// comment on bilingual Marathi print still being a follow-up);
    /// the Marathi wording is ported alongside anyway since the
    /// source it's ported from already proved it correct, for whenever
    /// that follow-up happens.</summary>
    public static string ForPaise(long paise, string lang = "en")
    {
        var (rupeesPart, paisePart) = Math.DivRem(paise, 100);
        if (lang == "mr")
        {
            var textMr = $"रुपये {WordsMr((int)rupeesPart)}";
            if (paisePart > 0) textMr += $" आणि {WordsMr((int)paisePart)} पैसे";
            return textMr + " फक्त";
        }

        var text = $"Rupees {WordsEn((int)rupeesPart)}";
        if (paisePart > 0) text += $" and {WordsEn((int)paisePart)} Paise";
        return text + " Only";
    }
}
