"""Отчёты и графики, которые генерируются из базы при каждом запуске."""
from __future__ import annotations

import sqlite3
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import config  # noqa: E402

# Цвета решений — статусные (с подписью на графике, не только цветом).
DECISION_COLORS = {"ACTION": "#1f8a3b", "WATCH": "#e0a100", "REJECT": "#c4314b", "NO_DATA": "#9aa0a6"}
SEVERITY_COLORS = {"critical": "#08306b", "major": "#2171b5", "minor": "#6baed6", "info": "#c6dbef"}
INK, INK2, GRID = "#1f1f1f", "#5f6368", "#e6e6e6"
DECISION_RU = {"ACTION": "ACTION — в работу", "WATCH": "WATCH — наблюдать",
               "REJECT": "REJECT — отклонить", "NO_DATA": "NO_DATA — мало данных"}


def _style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": INK2,
        "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": GRID, "axes.axisbelow": True, "figure.dpi": 150, "savefig.bbox": "tight",
    })


def _q(con, sql, params=()):
    cur = con.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _fmt(v, kind="num", nd=1):
    if v is None:
        return "—"
    if kind == "pct":
        return f"{v * 100:.{nd}f}%"
    if kind == "x":
        return f"{v:.{nd}f}x"
    return f"{v:.{nd}f}"


# --------------------------------------------------------------- графики
def fig_ranking(con):
    rows = _q(con, "SELECT company_name, composite, decision FROM v_scores "
                   "WHERE composite IS NOT NULL ORDER BY composite")
    fig, ax = plt.subplots(figsize=(8.5, 6.2))
    names = [r["company_name"] for r in rows]
    vals = [r["composite"] for r in rows]
    ax.barh(names, vals, color=[DECISION_COLORS[r["decision"]] for r in rows], height=0.7,
            edgecolor="white", linewidth=1.5)
    for i, r in enumerate(rows):
        ax.text(r["composite"] + 0.6, i, f"{r['composite']:.1f}  {r['decision']}", va="center",
                fontsize=8.5, color=INK)
    ax.set_xlim(50, 100)
    for x, label in ((80, "порог ACTION 80"), (65, "порог REJECT 65")):
        ax.axvline(x, color=INK2, linestyle=":", linewidth=1)
        ax.text(x, len(rows) - 0.3, label, rotation=90, ha="right", va="top", fontsize=7.5, color=INK2)
    ax.set_xlabel("Итоговый балл (0–100), проверенные данные")
    ax.set_title("APEX Capital — рейтинг целей после сверки данных", loc="left", fontsize=11)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for d, c in DECISION_COLORS.items() if d != "NO_DATA"]
    ax.legend(handles, [DECISION_RU[d] for d in DECISION_COLORS if d != "NO_DATA"],
              loc="lower right", frameon=False, fontsize=8)
    ax.grid(axis="y", visible=False)
    fig.savefig(config.FIGURES_DIR / "ranking_verified.png")
    plt.close(fig)


def fig_rank_shift(con):
    # y_new — порядковая позиция (при равных баллах подписи не накладываются)
    rows = _q(con, """SELECT s.company_name, o.original_rank, s.rank AS new_rank, o.decision AS od, s.decision AS nd,
                             ROW_NUMBER() OVER (ORDER BY s.composite DESC, s.company_name) AS y_new
                      FROM v_scores s JOIN fact_original_selection o USING (company_id)
                      WHERE s.rank IS NOT NULL""")
    fig, ax = plt.subplots(figsize=(7.5, 7))
    for r in rows:
        changed = r["od"] != r["nd"]
        color = DECISION_COLORS[r["nd"]] if changed else "#b0b4b9"
        lw = 2.2 if changed else 1.2
        ax.plot([0, 1], [r["original_rank"], r["y_new"]], color=color, linewidth=lw,
                marker="o", markersize=5, zorder=3 if changed else 2)
        ax.text(-0.04, r["original_rank"], f"{r['company_name']}  {r['original_rank']}", ha="right",
                va="center", fontsize=8.5, color=INK if changed else INK2)
        ax.text(1.04, r["y_new"], f"{r['new_rank']}  {r['company_name']}"
                + (f"  ({r['od']} → {r['nd']})" if changed else ""),
                ha="left", va="center", fontsize=8.5, color=INK if changed else INK2,
                fontweight="bold" if changed else "normal")
    ax.set_ylim(21, 0)
    ax.set_xlim(-0.75, 1.9)
    ax.set_xticks([0, 1], ["Исходный файл", "После сверки"])
    ax.set_yticks([])
    ax.grid(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_visible(False)
    ax.set_title("Как сдвинулся рейтинг (цветом — изменилось решение)", loc="left", fontsize=11)
    fig.savefig(config.FIGURES_DIR / "rank_shift.png")
    plt.close(fig)


def fig_dq(con):
    rows = _q(con, "SELECT check_id, severity, violations, description FROM dq_check "
                   "WHERE violations > 0 ORDER BY check_id DESC")
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    labels = [f"{r['check_id']}  {r['description'][:52]}{'…' if len(r['description']) > 52 else ''}" for r in rows]
    ax.barh(labels, [r["violations"] for r in rows],
            color=[SEVERITY_COLORS[r["severity"]] for r in rows], height=0.7, edgecolor="white", linewidth=1.5)
    for i, r in enumerate(rows):
        ax.text(r["violations"] + 0.5, i, f"{r['violations']}  {r['severity']}", va="center", fontsize=8, color=INK)
    ax.set_xlabel("Число нарушений")
    ax.set_title("Проверки качества данных: найденные нарушения", loc="left", fontsize=11)
    ax.tick_params(axis="y", labelsize=8)
    ax.grid(axis="y", visible=False)
    fig.savefig(config.FIGURES_DIR / "data_quality_checks.png")
    plt.close(fig)


# ---------------------------------------------------------------- markdown
def dq_report(con) -> str:
    checks = _q(con, "SELECT * FROM dq_check ORDER BY check_id")
    run_date = date.today().isoformat()
    lines = [
        "# Отчёт о качестве данных",
        "",
        f"_Сгенерирован конвейером `python -m pipeline.run` ({run_date}). Не редактируйте вручную._",
        "",
        "Проверки описаны в [`sql/04_quality_checks.sql`](../sql/04_quality_checks.sql): каждая — SQL-запрос, "
        "который возвращает строки-нарушения. `fail` — критичные и существенные проблемы, `warn` — мелкие.",
        "",
        "| Проверка | Серьёзность | Категория | Что проверяется | Нарушений | Статус |",
        "|---|---|---|---|---:|---|",
    ]
    for c in checks:
        lines.append(f"| {c['check_id']} | {c['severity']} | {c['category']} | {c['description']} "
                     f"| {c['violations']} | {c['status']} |")
    lines += ["", "## Детали по проверкам", ""]
    for c in checks:
        if not c["violations"]:
            continue
        issues = _q(con, """SELECT i.company_id, d.company_name, i.source_ref, i.detail FROM dq_issue i
                            LEFT JOIN dim_company d USING (company_id) WHERE i.check_id = ?
                            ORDER BY i.company_id, i.source_ref""", (c["check_id"],))
        lines += [f"### {c['check_id']} — {c['description']}", ""]
        limit = 8
        for i in issues[:limit]:
            who = i["company_name"] or ""
            ref = f" `{i['source_ref']}`" if i["source_ref"] and not i["source_ref"].startswith("http") else ""
            lines.append(f"- {who + ': ' if who else ''}{i['detail']}{ref}")
        if len(issues) > limit:
            lines.append(f"- … и ещё {len(issues) - limit} (полный список: `data/processed/dq_issues.csv`)")
        lines.append("")
    log = _q(con, "SELECT rule, COUNT(*) AS n FROM etl_transform_log GROUP BY rule ORDER BY n DESC")
    lines += ["## Журнал преобразований (staging → core)", "", "| Правило | Строк |", "|---|---:|"]
    lines += [f"| {r['rule']} | {r['n']} |" for r in log]
    return "\n".join(lines) + "\n"


def screening_report(con) -> str:
    rows = _q(con, """SELECT s.*, o.original_rank, o.total_score AS original_score, o.decision AS original_decision
                      FROM v_scores s JOIN fact_original_selection o USING (company_id)
                      ORDER BY s.rank IS NULL, s.rank""")
    lines = [
        "# Результаты скрининга",
        "",
        f"_Сгенерирован конвейером ({date.today().isoformat()}). Методика — [`methodology.md`](methodology.md)._",
        "",
        "![Рейтинг](figures/ranking_verified.png)",
        "",
        "## Рейтинг на проверенных данных",
        "",
        "| # | Компания | Fin | Str | Feas | Итог | Решение | Было (#, балл, решение) |",
        "|---:|---|---:|---:|---:|---:|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['rank'] or '—'} | {r['company_name']} | {_fmt(r['financial_score'], nd=2)} | "
            f"{_fmt(r['strategic_score'], nd=2)} | {_fmt(r['feasibility_score'], nd=2)} | "
            f"{_fmt(r['composite'])} | **{r['decision']}** | {r['original_rank']}, "
            f"{_fmt(r['original_score'])}, {r['original_decision']} |")
    lines += [
        "",
        "## Метрики, на которых построен финансовый балл",
        "",
        "Банки и брокеры (`equity`) — ROE и P/E; остальные (`enterprise`) — маржа EBITDA, EV/EBITDA и "
        "чистый долг/EBITDA. Рост — выручка FY2025 к FY2024 в отчётной валюте.",
        "",
        "| Компания | Тип | Рост | Маржа EBITDA | ROE | P/E | EV/EBITDA | Чистый долг/EBITDA | Баллы G/P/V/H |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        sub = "/".join("—" if r[k] is None else str(r[k]) for k in
                       ("growth_score", "profitability_score", "valuation_score", "health_score"))
        lines.append(
            f"| {r['company_name']} | {r['valuation_basis']} | {_fmt(r['revenue_growth'], 'pct')} | "
            f"{_fmt(r['ebitda_margin'], 'pct') if r['valuation_basis'] == 'enterprise' else '—'} | "
            f"{_fmt(r['roe'], 'pct') if r['valuation_basis'] == 'equity' else '—'} | "
            f"{_fmt(r['pe'], 'x') if r['valuation_basis'] == 'equity' else '—'} | "
            f"{_fmt(r['ev_ebitda'], 'x')} | {_fmt(r['net_debt_ebitda'], 'x', 2)} | {sub} |")
    changed = [r for r in rows if r["decision"] != r["original_decision"]]
    lines += ["", "## Изменившиеся решения", "", "![Сдвиг рейтинга](figures/rank_shift.png)", ""]
    for r in changed:
        lines.append(f"- **{r['company_name']}**: {r['original_decision']} (#{r['original_rank']}) → "
                     f"{r['decision']} (#{r['rank'] or '—'})")
    sens = _q(con, (config.SQL_DIR / "analysis" / "04_weight_sensitivity.sql").read_text(encoding="utf-8"))
    lines += ["", "## Чувствительность к весам", "",
              "Места компаний при разных весах блоков Financial / Strategic / Feasibility "
              "([`04_weight_sensitivity.sql`](../sql/analysis/04_weight_sensitivity.sql)).", "",
              "| Компания | 40/35/25 | 33/33/33 | 60/25/15 | 30/30/40 | Разброс мест |",
              "|---|---:|---:|---:|---:|---:|"]
    for r in sens:
        lines.append(f"| {r['company_name']} | {r['base']} | {r['equal']} | {r['financial_heavy']} | "
                     f"{r['feasibility_heavy']} | {r['rank_range']} |")
    return "\n".join(lines) + "\n"


def build_all(con: sqlite3.Connection) -> None:
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    _style()
    fig_ranking(con)
    fig_rank_shift(con)
    fig_dq(con)
    (config.REPORTS_DIR / "data_quality_report.md").write_text(dq_report(con), encoding="utf-8")
    (config.REPORTS_DIR / "screening_results.md").write_text(screening_report(con), encoding="utf-8")
