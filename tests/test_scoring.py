import pytest

from tests.conftest import rows


@pytest.fixture(scope="module")
def scores(db):
    return rows(db, "SELECT * FROM v_scores")


def test_subscores_in_range(scores):
    for s in scores:
        for k in ("growth_score", "profitability_score", "valuation_score", "health_score"):
            assert s[k] is None or 1 <= s[k] <= 5, (s["company_name"], k)


def test_banks_have_no_enterprise_metrics(scores):
    """Для банков не применимы долговая нагрузка и EV — подпоказатель здоровья пустой."""
    for s in scores:
        if s["valuation_basis"] == "equity":
            assert s["health_score"] is None


def test_composite_formula(scores):
    for s in scores:
        if s["composite"] is None:
            assert s["subscores_used"] < 2
            continue
        expected = (s["financial_score"] * 0.40 + s["strategic_score"] * 0.35 + s["feasibility_score"] * 0.25) * 20
        assert s["composite"] == pytest.approx(expected)


def test_decision_rules(scores):
    for s in scores:
        if s["feasibility_score"] < 2.5:
            assert s["decision"] == "REJECT"
        elif s["composite"] is None:
            assert s["decision"] == "NO_DATA"
        elif s["composite"] >= 80 and s["feasibility_score"] >= 3:
            assert s["decision"] == "ACTION"
        elif s["composite"] < 65:
            assert s["decision"] == "REJECT"
        else:
            assert s["decision"] == "WATCH"


def test_rank_is_ordered_by_composite(scores):
    ranked = sorted([s for s in scores if s["rank"]], key=lambda s: s["rank"])
    comps = [s["composite"] for s in ranked]
    assert comps == sorted(comps, reverse=True)


def test_top3_matches_original_case(scores):
    """Главный вывод исходного кейса устойчив к очистке данных."""
    top3 = {s["company_name"] for s in scores if s["rank"] and s["rank"] <= 3}
    assert top3 == {"Wise", "Nubank", "Adyen"}


def test_no_currency_mixing_in_ratios(db):
    """P/E NatWest: капитализация в USD, прибыль в GBP — в витрине обе величины приведены к USD."""
    r = rows(db, "SELECT pe FROM v_metrics WHERE dataset='verified' AND company_id='C012'")[0]
    assert 5 < r["pe"] < 15
