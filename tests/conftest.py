import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def db(tmp_path_factory) -> sqlite3.Connection:
    """Полный прогон конвейера во временную базу (без отчётов)."""
    from pipeline.run import run
    path = tmp_path_factory.mktemp("db") / "test.db"
    con = run(path, with_reports=False, quiet=True)
    yield con
    con.close()


def rows(con, sql, params=()):
    cur = con.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]
