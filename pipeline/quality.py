"""Запуск проверок качества данных из sql/04_quality_checks.sql."""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from . import config

HEADER = re.compile(r"^--\s*@check\s+(\w+)\s*\|\s*(\w+)\s*\|\s*(\w+)\s*\|\s*(.+)$")


@dataclass
class Check:
    check_id: str
    severity: str
    category: str
    description: str
    sql: str


def parse_checks(path: Path = config.QUALITY_SQL) -> list[Check]:
    checks, current, buf = [], None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = HEADER.match(line.strip())
        if m:
            if current:
                checks.append(Check(*current, "\n".join(buf).strip().rstrip(";")))
            current, buf = m.groups(), []
        elif current and not line.strip().startswith("--"):
            buf.append(line)
    if current:
        checks.append(Check(*current, "\n".join(buf).strip().rstrip(";")))
    ids = [c.check_id for c in checks]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Повторяющиеся id проверок: {ids}")
    return checks


def run_checks(con: sqlite3.Connection, checks: list[Check] | None = None) -> list[dict]:
    checks = checks or parse_checks()
    summary = []
    for chk in checks:
        try:
            rows = con.execute(chk.sql).fetchall()
        except sqlite3.Error as e:
            raise RuntimeError(f"Проверка {chk.check_id} не выполнилась: {e}") from e
        if not rows:
            status = "pass"
        elif chk.severity in ("critical", "major"):
            status = "fail"
        else:
            status = "warn"
        con.execute("INSERT INTO dq_check VALUES (?,?,?,?,?,?)",
                    (chk.check_id, chk.severity, chk.category, chk.description, len(rows), status))
        con.executemany("INSERT INTO dq_issue (check_id, company_id, source_ref, detail) VALUES (?,?,?,?)",
                        [(chk.check_id, *r) for r in rows])
        summary.append({"check_id": chk.check_id, "severity": chk.severity,
                        "violations": len(rows), "status": status})
    return summary
