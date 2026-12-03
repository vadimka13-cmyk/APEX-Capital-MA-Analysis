import pytest

from pipeline.transform import (build_alias_index, normalize_company_id, parse_currency_label,
                                parse_number, resolve_company, to_int_score)


def test_cyrillic_id_is_normalized():
    raw = "С001"                      # кириллическая «С»
    assert raw != "C001"
    assert normalize_company_id(raw) == "C001"


@pytest.mark.parametrize("raw", ["C1", "X001", "", None, "C0011"])
def test_bad_ids_rejected(raw):
    assert normalize_company_id(raw) is None


@pytest.mark.parametrize("raw, value, rules", [
    ("≈1,200", 1200.0, ["approximate", "thousands_separator"]),
    ("≈35", 35.0, ["approximate"]),
    ("4163", 4163.0, []),
    ("-0.5", -0.5, []),
    ("n/a*", None, ["missing"]),
    ("N/A", None, ["missing"]),
    ("#VALUE!", None, ["excel_error"]),
    (None, None, ["missing"]),
])
def test_parse_number(raw, value, rules):
    assert parse_number(raw) == (value, rules)


def test_parse_number_flags_garbage():
    value, rules = parse_number("около ста")
    assert value is None and "unparseable" in rules


def test_currency_label():
    assert parse_currency_label("RUB bn") == ("RUB", "bn")
    assert parse_currency_label("usd BN") == ("USD", "bn")
    assert parse_currency_label(None) == (None, None)


def test_alias_resolution_is_case_insensitive():
    idx = build_alias_index([{"company_id": "C009", "company_name": "Coinbase", "raw_aliases": "CoinBase"}])
    assert resolve_company("COINBASE", idx) == "C009"
    assert resolve_company(" coinbase ", idx) == "C009"
    assert resolve_company("Kraken", idx) is None


@pytest.mark.parametrize("raw, expected", [("5", 5), ("1", 1), ("0", None), ("6", None), ("4.5", None)])
def test_scores_must_be_integers_1_to_5(raw, expected):
    assert to_int_score(raw) == expected
