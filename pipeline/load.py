"""Загрузка: staging → core в SQLite."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from . import config
from .transform import (build_alias_index, normalize_company_id, parse_currency_label,
                        parse_number, resolve_company, to_int_score)


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def create_database(db_path: Path) -> sqlite3.Connection:
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript(config.SCHEMA_SQL.read_text(encoding="utf-8"))
    return con


def insert_rows(con: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    if not rows:
        return 0
    cols = list(rows[0])
    con.executemany(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        [tuple(r[c] for c in cols) for r in rows],
    )
    return len(rows)


class TransformLog:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, step, rule, source_ref=None, company_id=None, field=None, before=None, after=None):
        self.rows.append(dict(step=step, source_ref=source_ref, company_id=company_id, field=field,
                              before=None if before is None else str(before),
                              after=None if after is None else str(after), rule=rule))


def load_reference(con: sqlite3.Connection) -> dict[str, str]:
    master = read_csv(config.COMPANY_MASTER_CSV)
    insert_rows(con, "dim_company", [{k: (v or None) for k, v in r.items()} for r in master])
    alias_index = build_alias_index(master)
    insert_rows(con, "dim_company_alias",
                [{"alias": a, "company_id": cid} for a, cid in sorted(alias_index.items())])
    fx = read_csv(config.FX_CSV)
    insert_rows(con, "dim_fx", [{**r, "usd_per_unit": float(r["usd_per_unit"])} for r in fx])
    return alias_index


def load_raw_facts(con, staged: dict, alias_index: dict, log: TransformLog) -> int:
    """Financial Data (исходный файл) → fact_financials с dataset='raw'."""
    known_ccy = {r[0] for r in con.execute("SELECT currency FROM dim_fx")}
    facts = []
    for r in staged["stg_financial_data"]:
        ref = r["source_ref"]
        cid = normalize_company_id(r["company_id_raw"])
        if cid != r["company_id_raw"]:
            log.add("raw_facts", "normalize_company_id: кириллица → латиница", ref, cid,
                    "company_id", r["company_id_raw"], cid)
        by_name = resolve_company(r["company_name_raw"], alias_index)
        if by_name != cid:
            log.add("raw_facts", "id и имя указывают на разные компании — строка отброшена",
                    ref, cid, "company_name", r["company_name_raw"], by_name)
            continue
        ccy, unit = parse_currency_label(r["currency_raw"])
        if ccy not in known_ccy:
            log.add("raw_facts", "валюта отсутствует в справочнике курсов — строка в карантине",
                    ref, cid, "currency", r["currency_raw"], None)
            continue
        if unit != "bn":
            log.add("raw_facts", "неожиданная единица измерения", ref, cid, "currency", r["currency_raw"], unit)
        for field, metric, period in [
            ("revenue_2024", "revenue", "FY2024"), ("revenue_2025", "revenue", "FY2025"),
            ("ebitda", "ebitda", "FY2025"), ("total_debt", "total_debt", "POINT"),
            ("cash", "cash", "POINT"), ("market_cap", "market_cap", "POINT"),
        ]:
            value, rules = parse_number(r[field])
            for rule in rules:
                if rule != "missing":
                    log.add("raw_facts", f"parse_number: {rule}", ref, cid, field, r[field], value)
            if value is None:
                continue
            facts.append(dict(dataset="raw", company_id=cid, metric=metric, period=period,
                              value=value * config.RAW_UNIT_MULTIPLIER, currency=ccy, unit="mn",
                              source="01_Deal_Universe.xlsx", source_url=ref,
                              as_of="2025 (исходный файл)", note=None))
    return insert_rows(con, "fact_financials", facts)


def load_verified_facts(con) -> int:
    rows = read_csv(config.VERIFIED_CSV)
    return insert_rows(con, "fact_financials", [
        {**{k: (v or None) for k, v in r.items()}, "dataset": "verified", "value": float(r["value"])}
        for r in rows
    ])


def load_qualitative(con, staged, alias_index, log: TransformLog) -> int:
    out = []
    for r in staged["stg_qualitative_scores"]:
        cid = resolve_company(r["company_name_raw"], alias_index)
        score = to_int_score(r["score_raw"])
        if cid is None or score is None:
            log.add("qualitative", "не удалось сопоставить компанию или балл вне 1–5",
                    r["source_ref"], cid, r["criterion"], r["score_raw"], None)
            continue
        out.append(dict(company_id=cid, block=r["block"], criterion=r["criterion"], score=score))
    return insert_rows(con, "fact_qualitative_score", out)


def load_original_selection(con, staged, alias_index) -> int:
    out = []
    for r in staged["stg_target_selection"]:
        cid = resolve_company(r["company_name_raw"], alias_index)
        if cid is None:
            continue
        num = lambda x: parse_number(x)[0]
        out.append(dict(company_id=cid, original_rank=int(num(r["rank_raw"])),
                        financial=num(r["financial_raw"]), strategic=num(r["strategic_raw"]),
                        feasibility=num(r["feasibility_raw"]), total_score=num(r["total_score_raw"]),
                        decision=r["decision_raw"], key_strength=r["key_strength"],
                        key_concern=r["key_concern"]))
    return insert_rows(con, "fact_original_selection", out)


def apply_views(con) -> None:
    for path in config.VIEW_SQL:
        con.executescript(path.read_text(encoding="utf-8"))
