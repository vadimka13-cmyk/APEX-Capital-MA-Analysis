"""Точка входа: python -m pipeline.run

Шаги: extract → staging → transform/load core → витрины → проверки качества
→ выгрузка CSV → отчёты и графики.
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import config, extract, load, quality


def export_csv(con: sqlite3.Connection, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    queries = {
        "companies": "SELECT * FROM dim_company ORDER BY company_id",
        "financials_long": "SELECT * FROM fact_financials ORDER BY dataset, company_id, metric, period",
        "metrics": "SELECT * FROM v_metrics ORDER BY dataset, company_id",
        "scores": "SELECT * FROM v_scores ORDER BY dataset, rank",
        "dq_checks": "SELECT * FROM dq_check ORDER BY check_id",
        "dq_issues": "SELECT * FROM dq_issue ORDER BY check_id, company_id",
        "transform_log": "SELECT * FROM etl_transform_log",
    }
    paths = []
    for name, sql in queries.items():
        cur = con.execute(sql)
        path = out_dir / f"{name}.csv"
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow([d[0] for d in cur.description])
            for row in cur:
                w.writerow([round(v, 6) if isinstance(v, float) else v for v in row])
        paths.append(path)
    return paths


def run(db_path: Path = config.DB_PATH, with_reports: bool = True, quiet: bool = False) -> sqlite3.Connection:
    say = (lambda *a: None) if quiet else print
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")

    say("1/6 Извлечение из Excel…")
    staged = extract.extract_deal_universe()
    staged["stg_model_historicals"] = extract.extract_model_historicals()

    say("2/6 Загрузка staging…")
    con = load.create_database(db_path)
    rows_staged = sum(load.insert_rows(con, t, rows) for t, rows in staged.items())

    say("3/6 Справочники и core…")
    log = load.TransformLog()
    alias_index = load.load_reference(con)
    rows_core = load.load_raw_facts(con, staged, alias_index, log)
    rows_core += load.load_verified_facts(con)
    rows_core += load.load_qualitative(con, staged, alias_index, log)
    rows_core += load.load_original_selection(con, staged, alias_index)
    load.insert_rows(con, "etl_transform_log", log.rows)

    say("4/6 Витрины (метрики, скоринг)…")
    load.apply_views(con)

    say("5/6 Проверки качества…")
    summary = quality.run_checks(con)
    failed = sum(1 for s in summary if s["status"] == "fail")
    for s in summary:
        say(f"    {s['check_id']} {s['severity']:<8} {s['status']:<4} нарушений: {s['violations']}")

    say("6/6 Выгрузка и отчёты…")
    export_csv(con, config.OUT_DIR)
    if with_reports:
        from . import report
        report.build_all(con)

    con.execute("INSERT INTO pipeline_run (started_at, finished_at, rows_staged, rows_core, dq_failed, status) "
                "VALUES (?,?,?,?,?,?)",
                (started, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 rows_staged, rows_core, failed, "ok"))
    con.commit()
    say(f"Готово: staging {rows_staged} строк, core {rows_core} строк, "
        f"проверок с ошибками {failed} из {len(summary)}. База: {db_path.name}")
    return con


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="APEX Capital: конвейер данных скрининга M&A")
    p.add_argument("--no-reports", action="store_true", help="не строить отчёты и графики")
    p.add_argument("--db", type=Path, default=config.DB_PATH)
    args = p.parse_args(argv)
    run(args.db, with_reports=not args.no_reports)
    return 0


if __name__ == "__main__":
    sys.exit(main())
