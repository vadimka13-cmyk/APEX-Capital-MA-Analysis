"""Извлечение: исходные Excel → строки staging-таблиц.

На этом шаге ничего не исправляется. Каждое значение превращается в текст
«как в ячейке» и получает адрес источника (файл!лист!строка), чтобы любую
цифру в базе можно было найти в исходной книге.
"""
from __future__ import annotations

from pathlib import Path

import openpyxl

from . import config


def _txt(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def _ref(path: Path, sheet: str, row: int) -> str:
    return f"{path.name}!{sheet}!R{row}"


def _rows(ws, first_row: int, ncols: int):
    """Строки данных начиная с first_row, пока в первом столбце есть значение."""
    for r in range(first_row, ws.max_row + 1):
        vals = [ws.cell(r, c).value for c in range(1, ncols + 1)]
        if vals[0] is None or str(vals[0]).strip() == "":
            continue
        yield r, [_txt(v) for v in vals]


def extract_deal_universe(path: Path = config.DEAL_UNIVERSE_XLSX) -> dict[str, list[dict]]:
    # data_only=True: берём значения, которые Excel сохранил для формул
    wb = openpyxl.load_workbook(path, data_only=True)
    out: dict[str, list[dict]] = {}

    ws = wb["Deal Universe"]
    cols = ["company_id_raw", "company_name_raw", "country", "subsector", "region", "ticker",
            "exchange", "listing_status", "screening_status", "priority", "debt_raw", "cash_raw",
            "business_model", "trading_multiples", "notes"]
    out["stg_deal_universe"] = [
        {"source_ref": _ref(path, ws.title, r), **dict(zip(cols, v))}
        for r, v in _rows(ws, 6, len(cols))
    ]

    ws = wb["Financial Data"]
    # A id, B name, C country, D subsector, E currency, F rev24, G rev25, H growth (ф-ла),
    # I EBITDA, J margin (ф-ла), K debt, L cash, M mcap, N EV (ф-ла), O net debt (ф-ла),
    # P EV/Rev, Q EV/EBITDA, R availability, S valuation type
    rows = []
    for r, v in _rows(ws, 4, 19):
        rows.append({
            "source_ref": _ref(path, ws.title, r), "company_id_raw": v[0], "company_name_raw": v[1],
            "currency_raw": v[4], "revenue_2024": v[5], "revenue_2025": v[6], "ebitda": v[8],
            "total_debt": v[10], "cash": v[11], "market_cap": v[12], "enterprise_value": v[13],
            "data_availability": v[17], "valuation_type": v[18],
        })
    out["stg_financial_data"] = rows

    ws = wb["Data Quality"]
    cols = ["company_id_raw", "company_name_raw", "completeness", "reliability", "status",
            "missing_fields", "comment"]
    out["stg_data_quality_sheet"] = [
        {"source_ref": _ref(path, ws.title, r), **dict(zip(cols, v))}
        for r, v in _rows(ws, 4, len(cols))
    ]

    ws = wb["Financial Scoring"]
    rows = []
    for r, v in _rows(ws, 4, 11):
        if v[0] in ("Company",):
            continue
        rows.append({
            "source_ref": _ref(path, ws.title, r), "company_name_raw": v[0],
            "revenue_growth": v[2], "growth_score": v[3], "profitability_metric": v[4],
            "profitability_score": v[5], "valuation_metric": v[6], "valuation_score": v[7],
            "health_label": v[8], "health_score": v[9], "financial_score": v[10],
        })
        if len(rows) == 20:
            break
    out["stg_financial_scoring"] = rows

    qual = []
    for sheet, block, crit in [
        ("Strategic Scoring", "strategic",
         ["product_fit", "geographic_fit", "cross_selling", "technology"]),
        ("Transactional Scoring", "transaction",
         ["target_size", "ownership_control", "regulatory_complexity", "data_availability",
          "acquisition_accessibility"]),
    ]:
        ws = wb[sheet]
        for r, v in _rows(ws, 4, 1 + len(crit)):
            for name, score in zip(crit, v[1:]):
                qual.append({"source_ref": _ref(path, sheet, r), "company_name_raw": v[0],
                             "block": block, "criterion": name, "score_raw": score})
    out["stg_qualitative_scores"] = qual

    ws = wb["Target Selection"]
    cols = ["rank_raw", "company_name_raw", "financial_raw", "strategic_raw", "feasibility_raw",
            "total_score_raw", "key_strength", "key_concern", "decision_raw"]
    out["stg_target_selection"] = [
        {"source_ref": _ref(path, ws.title, r), **dict(zip(cols, v))}
        for r, v in _rows(ws, 4, len(cols))
    ]
    return out


def extract_model_historicals(path: Path = config.MODEL_XLSX) -> list[dict]:
    """Лист Historical Financials: три блока «Company N - Имя», в каждом — таблица метрик."""
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Historical Financials"]
    unit_label = _txt(ws.cell(1, 1).value)
    rows, company, periods = [], None, []
    for r in range(1, ws.max_row + 1):
        a = _txt(ws.cell(r, 1).value)
        if not a:
            continue
        if a.startswith("Company "):
            company = a.split(" - ", 1)[-1].strip()
        elif a == "Metric":
            periods = [_txt(ws.cell(r, c).value) for c in (2, 3, 4)]
        elif company and periods:
            for c, p in zip((2, 3, 4), periods):
                rows.append({"source_ref": _ref(path, ws.title, r), "company_raw": company,
                             "metric": a, "period": p, "value_raw": _txt(ws.cell(r, c).value),
                             "unit_label_raw": unit_label})
    return rows
