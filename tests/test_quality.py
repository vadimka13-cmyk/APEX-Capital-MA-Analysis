from pipeline.quality import parse_checks
from tests.conftest import rows


def test_checks_are_well_formed():
    checks = parse_checks()
    assert len(checks) >= 15
    assert len({c.check_id for c in checks}) == len(checks)
    assert all(c.severity in {"critical", "major", "minor", "info"} for c in checks)
    assert all(c.sql.lstrip().upper().startswith(("SELECT", "WITH")) for c in checks)


def by_id(db):
    return {r["check_id"]: r for r in rows(db, "SELECT * FROM dq_check")}


def test_known_defects_are_detected(db):
    """Ошибки, найденные при разборе исходного файла, должны ловиться автоматически."""
    c = by_id(db)
    assert c["DQ01"]["violations"] == 60          # 20 id × 3 листа с кириллической «С»
    assert c["DQ03"]["violations"] == 6           # #VALUE! у шести банков
    assert c["DQ09"]["status"] == "fail"          # EV/Revenue вместо EV/EBITDA
    wise = rows(db, "SELECT * FROM dq_issue WHERE check_id='DQ04'")
    assert [r["company_id"] for r in wise] == ["C010"]   # EBITDA Wise в млн при выручке в млрд


def test_quarantine_for_unknown_currency(db):
    q = rows(db, "SELECT * FROM etl_transform_log WHERE rule LIKE '%карантин%'")
    assert [r["company_id"] for r in q] == ["C014"]      # Klarna подписана как SEK
    assert not rows(db, "SELECT 1 FROM fact_financials WHERE dataset='raw' AND company_id='C014'")


def test_every_verified_value_has_lineage(db):
    missing = rows(db, """SELECT company_id, metric FROM fact_financials
                          WHERE dataset='verified' AND (source_url IS NULL OR as_of IS NULL OR source IS NULL)""")
    assert missing == []


def test_all_companies_in_master_and_ids_are_ascii(db):
    ids = [r["company_id"] for r in rows(db, "SELECT company_id FROM dim_company")]
    assert len(ids) == 20 and all(i.isascii() for i in ids)
