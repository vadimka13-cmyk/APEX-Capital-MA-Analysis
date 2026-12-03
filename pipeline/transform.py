"""Преобразование: правила очистки, которые превращают staging в core.

Каждое правило — маленькая чистая функция, покрытая тестами. Всё, что
поменялось, пишется в etl_transform_log с указанием правила.
"""
from __future__ import annotations

import re
import unicodedata

# Кириллические буквы, внешне неотличимые от латинских. В исходном файле
# все идентификаторы набраны с кириллической «С»: 'С001' вместо 'C001'.
CYRILLIC_LOOKALIKES = str.maketrans({
    "А": "A", "В": "B", "С": "C", "Е": "E", "Н": "H", "К": "K", "М": "M",
    "О": "O", "Р": "P", "Т": "T", "Х": "X", "а": "a", "е": "e", "о": "o",
    "р": "p", "с": "c", "х": "x",
})

MISSING_TOKENS = {"", "N/A", "NA", "N/A*", "n/a", "n/a*", "-", "—", "#VALUE!", "#DIV/0!", "#REF!"}


def normalize_company_id(raw: str | None) -> str | None:
    """'С001' (кириллица) → 'C001'. Возвращает None, если формат не распознан."""
    if raw is None:
        return None
    s = unicodedata.normalize("NFKC", raw).strip().translate(CYRILLIC_LOOKALIKES).upper()
    return s if re.fullmatch(r"C\d{3}", s) else None


def parse_number(raw: str | None) -> tuple[float | None, list[str]]:
    """Разбирает число из ячейки. Возвращает (значение, список применённых правил).

    '≈1,200' → (1200.0, ['approximate', 'thousands_separator'])
    'N/A'    → (None, ['missing'])
    """
    if raw is None:
        return None, ["missing"]
    s = str(raw).strip()
    if s in MISSING_TOKENS or s.upper() in MISSING_TOKENS:
        return None, ["missing" if not s.startswith("#") else "excel_error"]
    rules = []
    if s.startswith(("≈", "~")):
        s = s[1:].strip()
        rules.append("approximate")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
        rules.append("thousands_separator")
    s = s.rstrip("*").strip()
    try:
        return float(s), rules
    except ValueError:
        return None, rules + ["unparseable"]


def parse_currency_label(raw: str | None) -> tuple[str | None, str | None]:
    """'RUB bn' → ('RUB', 'bn')."""
    if not raw:
        return None, None
    parts = raw.replace(",", " ").split()
    ccy = parts[0].upper() if parts else None
    unit = parts[1].lower() if len(parts) > 1 else None
    return ccy, unit


def build_alias_index(master_rows: list[dict]) -> dict[str, str]:
    """Все написания имени (без регистра) → company_id."""
    idx = {}
    for r in master_rows:
        for alias in [r["company_name"], *r["raw_aliases"].split("|")]:
            idx[alias.strip().casefold()] = r["company_id"]
    return idx


def resolve_company(name: str | None, alias_index: dict[str, str]) -> str | None:
    if not name:
        return None
    return alias_index.get(name.strip().casefold())


def to_int_score(raw: str | None) -> int | None:
    v, _ = parse_number(raw)
    if v is None or not float(v).is_integer() or not 1 <= v <= 5:
        return None
    return int(v)
