"""Unit tests for the Indian-numbering-system amount-in-words helper used
on the Tax Invoice. The Marathi numeral wording is written from general/
standard knowledge, not checked against an external authoritative source
-- see TEST_REPORT.md. These tests lock in the crore/lakh/thousand/hundred
grouping and the paise handling, which are checkable independent of that
wording question.
"""
from app.services.print_templates import amount_in_words, words_en, words_mr


def test_words_en_uses_indian_grouping_not_western():
    # 12,345,678 rupees is "1 crore 23 lakh 45 thousand 678" in Indian
    # grouping, not "twelve million" -- this is the whole point of the
    # feature, so pin it down explicitly.
    assert words_en(1_23_45_678) == "One Crore Twenty Three Lakh Forty Five Thousand Six Hundred Seventy Eight"


def test_words_mr_uses_indian_grouping():
    assert words_mr(1_23_45_678) == "एक कोटी तेवीस लाख पंचेचाळीस हजार सहाशे अठ्ठ्याहत्तर"


def test_words_zero():
    assert words_en(0) == "Zero"
    assert words_mr(0) == "शून्य"


def test_amount_in_words_includes_paise_when_nonzero():
    text_en = amount_in_words(2131816, "en")
    assert text_en == "Rupees Twenty One Thousand Three Hundred Eighteen and Sixteen Paise Only"
    text_mr = amount_in_words(2131816, "mr")
    assert text_mr == "रुपये एकवीस हजार तीनशे अठरा आणि सोळा पैसे फक्त"


def test_amount_in_words_omits_paise_clause_when_exact_rupees():
    assert amount_in_words(150000, "en") == "Rupees One Thousand Five Hundred Only"
    assert "आणि" not in amount_in_words(150000, "mr")


def test_amount_in_words_zero_rupees():
    assert amount_in_words(0, "en") == "Rupees Zero Only"
    assert amount_in_words(0, "mr") == "रुपये शून्य फक्त"
