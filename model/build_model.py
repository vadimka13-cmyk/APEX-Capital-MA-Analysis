"""Сборка оценочной модели APEX_Valuation_Model.xlsx.

Запуск: python -m model.build_model  (после python -m pipeline.run)

Рыночные данные и мультипликаторы аналогов берутся из apex_capital.db,
поэтому модель всегда согласована с проверенным набором данных. Все
расчёты в книге — формулы Excel; Python только раскладывает входные
данные и формулы по ячейкам.

Цвета: синий — вводимые данные и допущения, чёрный — формулы,
зелёный — ссылки на другие листы, жёлтая заливка — ключевые допущения.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "apex_capital.db"
OUT = ROOT / "model" / "APEX_Valuation_Model.xlsx"

FONT = "Arial"
BLUE, BLACK, GREEN, GREY = "0000FF", "000000", "008000", "666666"
F_IN = Font(name=FONT, color=BLUE, size=10)
F_CALC = Font(name=FONT, color=BLACK, size=10)
F_LINK = Font(name=FONT, color=GREEN, size=10)
F_BOLD = Font(name=FONT, bold=True, size=10)
F_H1 = Font(name=FONT, bold=True, size=14)
F_H2 = Font(name=FONT, bold=True, size=11, color="FFFFFF")
F_NOTE = Font(name=FONT, italic=True, size=9, color=GREY)
FILL_KEY = PatternFill("solid", fgColor="FFFF00")
FILL_H2 = PatternFill("solid", fgColor="1F3864")
FILL_OUT = PatternFill("solid", fgColor="E2EFDA")
THIN = Side(style="thin", color="BFBFBF")
TOP = Border(top=Side(style="thin", color="000000"))

NUM = '#,##0;(#,##0);"-"'
NUM1 = '#,##0.0;(#,##0.0);"-"'
PCT = '0.0%;(0.0%);"-"'
MULT = '0.0"x";(0.0"x");"-"'
PRICE = '#,##0.00;(#,##0.00);"-"'
YEARS = ["2025A", "2026E", "2027E", "2028E", "2029E", "2030E"]
COLS = ["B", "C", "D", "E", "F", "G"]          # B — база 2025, C..G — прогноз


def q(con, sql, params=()):
    cur = con.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def put(ws, ref, value, font=F_CALC, fmt=None, note=None, key=False, bold=False):
    c = ws[ref]
    c.value = value
    c.font = Font(name=FONT, color=font.color, size=font.size, bold=bold or font.bold, italic=font.italic)
    if fmt:
        c.number_format = fmt
    if note:
        c.comment = Comment(note, "APEX model")
    if key:
        c.fill = FILL_KEY
    return c


def label(ws, ref, text, bold=False, indent=0):
    c = ws[ref]
    c.value = text
    c.font = F_BOLD if bold else F_CALC
    c.alignment = Alignment(indent=indent)


def section(ws, row, text, last_col="H"):
    for col in range(1, ws[last_col + "1"].column + 1):
        ws.cell(row, col).fill = FILL_H2
    c = ws.cell(row, 1, text)
    c.font = F_H2


def widths(ws, first=46, other=13, n=8):
    ws.column_dimensions["A"].width = first
    for i in range(2, n + 1):
        ws.column_dimensions[get_column_letter(i)].width = other


# ================================================================ ДОПУЩЕНИЯ
def sheet_macro(wb, fx_eur):
    ws = wb.create_sheet("Допущения")
    widths(ws, 52, 14, 3)
    ws["A1"].value, ws["A1"].font = "Общие допущения", F_H1
    put(ws, "A2", "Синие ячейки — допущения аналитика; меняйте их, остальная модель пересчитается.", F_NOTE)
    rows = [
        ("Безрисковая ставка, USD", 0.042, "rf_usd",
         "Допущение: ориентир — доходность 10-летних казначейских облигаций США в 2025–2026 гг. (около 4–4,5%)."),
        ("Безрисковая ставка, EUR", 0.028, "rf_eur",
         "Допущение: ориентир — доходность 10-летних облигаций Германии в 2025–2026 гг. (около 2,5–3%)."),
        ("Премия за риск акций (ERP), зрелый рынок", 0.050, "erp",
         "Допущение: типичный диапазон для зрелых рынков 4,5–5,5%."),
        ("Страновая премия: Бразилия", 0.030, "crp_br",
         "Допущение: дополнительная премия за риск бразильского рынка."),
        ("Страновая премия: Латинская Америка (смешанная, MercadoLibre)", 0.025, "crp_latam",
         "Допущение: средневзвешенно по Бразилии, Мексике и Аргентине."),
    ]
    refs = {}
    for i, (name, val, key, note) in enumerate(rows, start=4):
        label(ws, f"A{i}", name)
        put(ws, f"B{i}", val, F_IN, PCT, note, key=True)
        refs[key] = f"'Допущения'!$B${i}"
    label(ws, "A10", "Курс: USD за 1 EUR (31.12.2025)")
    put(ws, "B10", round(fx_eur, 6), F_IN, "0.0000", "Кросс-курс по официальным курсам Банка России на 31.12.2025 (data/reference/fx_rates.csv).")
    refs["fx_eur"] = "'Допущения'!$B$10"
    put(ws, "A11", "Курсы и рыночные данные берутся из data/reference и apex_capital.db (см. лист «Обзор»).", F_NOTE)
    return refs


# ===================================================================== DCF
def sheet_dcf(wb, title, p, macro):
    """Двухстадийная DCF по FCFF. p — словарь входных данных компании."""
    ws = wb.create_sheet(title)
    widths(ws)
    ccy = p["ccy"]
    ws["A1"].value, ws["A1"].font = f"{p['name']} — DCF (FCFF), {ccy} млн", F_H1
    put(ws, "A2", p["subtitle"], F_NOTE)

    section(ws, 4, "Операционные допущения")
    label(ws, "A5", "Год")
    for col, y in zip(COLS, YEARS):
        put(ws, f"{col}5", y, F_BOLD)
        ws[f"{col}5"].alignment = Alignment(horizontal="right")
    label(ws, "A6", f"Выручка 2025A, {ccy} млн")
    put(ws, "B6", p["rev0"], F_IN, NUM, p["rev0_src"])
    inputs = [("Рост выручки", "growth", PCT), ("Маржа EBITDA", "margin", PCT),
              ("Амортизация, % выручки", "da", PCT), ("Капзатраты, % выручки", "capex", PCT),
              ("Изменение оборотного капитала, % прироста выручки", "nwc", PCT)]
    for r, (name, key, fmt) in enumerate(inputs, start=7):
        label(ws, f"A{r}", name)
        for col, v in zip(COLS[1:], p[key]):
            put(ws, f"{col}{r}", v, F_IN, fmt, key=(key in ("growth", "margin")))
        ws[f"C{r}"].comment = Comment(p["notes"][key], "APEX model")
    label(ws, "A12", "Ставка налога на прибыль")
    put(ws, "B12", p["tax"], F_IN, PCT, p["notes"]["tax"])

    section(ws, 14, "Ставка дисконтирования (WACC)")
    label(ws, "A15", "Безрисковая ставка");          put(ws, "B15", f"={macro['rf_' + p['rf']]}", F_LINK, PCT)
    label(ws, "A16", "Бета");                       put(ws, "B16", p["beta"], F_IN, '0.00', p["notes"]["beta"], key=True)
    label(ws, "A17", "Премия за риск акций");        put(ws, "B17", f"={macro['erp']}", F_LINK, PCT)
    label(ws, "A18", "Страновая премия")
    put(ws, "B18", f"={macro[p['crp']]}" if p["crp"] else 0, F_LINK if p["crp"] else F_IN, PCT)
    label(ws, "A19", "Стоимость собственного капитала", bold=True)
    put(ws, "B19", "=B15+B16*B17+B18", F_CALC, PCT, bold=True)
    label(ws, "A20", "Стоимость долга до налогов");  put(ws, "B20", p["kd"], F_IN, PCT, p["notes"]["kd"])
    label(ws, "A21", "Стоимость долга после налогов"); put(ws, "B21", "=B20*(1-B12)", F_CALC, PCT)
    label(ws, "A22", f"Рыночная капитализация, {ccy} млн"); put(ws, "B22", p["mcap"], F_IN, NUM, p["mkt_src"])
    label(ws, "A23", f"Долг для весов WACC, {ccy} млн");    put(ws, "B23", p["debt_w"], F_IN, NUM, p["notes"]["debt_w"])
    label(ws, "A24", "Доля собственного капитала");   put(ws, "B24", "=B22/(B22+B23)", F_CALC, PCT)
    label(ws, "A25", "WACC", bold=True)
    put(ws, "B25", "=B24*B19+(1-B24)*B21", F_CALC, PCT, bold=True)
    ws["B25"].fill = FILL_OUT
    label(ws, "A26", "Темп роста в постпрогнозном периоде (g)")
    put(ws, "B26", p["g"], F_IN, PCT, p["notes"]["g"], key=True)
    label(ws, "A27", "Мультипликатор выхода EV/EBITDA (перекрёстная проверка)")
    put(ws, "B27", p["exit"], F_IN, MULT, p["notes"]["exit"])

    section(ws, 29, "Прогноз свободного денежного потока")
    label(ws, "A30", "Год")
    for col, y in zip(COLS, YEARS):
        put(ws, f"{col}30", y, F_BOLD)
        ws[f"{col}30"].alignment = Alignment(horizontal="right")
    label(ws, "A31", "Выручка");             put(ws, "B31", "=B6", F_CALC, NUM)
    label(ws, "A32", "EBITDA")
    label(ws, "A33", "Амортизация")
    label(ws, "A34", "EBIT")
    label(ws, "A35", "Налог на EBIT")
    label(ws, "A36", "NOPAT")
    label(ws, "A37", "+ Амортизация")
    label(ws, "A38", "− Капзатраты")
    label(ws, "A39", "− Изменение оборотного капитала")
    label(ws, "A40", "Свободный денежный поток (FCFF)", bold=True)
    label(ws, "A41", "Период дисконтирования, лет")
    label(ws, "A42", "Коэффициент дисконтирования")
    label(ws, "A43", "Дисконтированный FCFF")
    for i, col in enumerate(COLS[1:], start=1):
        prev = COLS[i - 1]
        put(ws, f"{col}31", f"={prev}31*(1+{col}7)", F_CALC, NUM)
        put(ws, f"{col}32", f"={col}31*{col}8", F_CALC, NUM)
        put(ws, f"{col}33", f"={col}31*{col}9", F_CALC, NUM)
        put(ws, f"{col}34", f"={col}32-{col}33", F_CALC, NUM)
        put(ws, f"{col}35", f"=MAX({col}34,0)*$B$12", F_CALC, NUM)
        put(ws, f"{col}36", f"={col}34-{col}35", F_CALC, NUM)
        put(ws, f"{col}37", f"={col}33", F_CALC, NUM)
        put(ws, f"{col}38", f"=-{col}31*{col}10", F_CALC, NUM)
        put(ws, f"{col}39", f"=-({col}31-{prev}31)*{col}11", F_CALC, NUM)
        put(ws, f"{col}40", f"={col}36+{col}37+{col}38+{col}39", F_CALC, NUM, bold=True)
        ws[f"{col}40"].border = TOP
        put(ws, f"{col}41", i, F_CALC, '0')
        put(ws, f"{col}42", f"=1/(1+$B$25)^{col}41", F_CALC, '0.000')
        put(ws, f"{col}43", f"={col}40*{col}42", F_CALC, NUM)

    section(ws, 45, "Оценка")
    rows = [
        (46, "Сумма дисконтированных FCFF 2026–2030", "=SUM(C43:G43)", NUM),
        (47, "Терминальная стоимость (Гордон) на конец 2030", "=G40*(1+B26)/(B25-B26)", NUM),
        (48, "Дисконтированная терминальная стоимость", "=B47*G42", NUM),
        (49, "Стоимость бизнеса (EV)", "=B46+B48", NUM),
        (50, "Доля терминальной стоимости в EV", "=B48/B49", PCT),
    ]
    for r, name, f, fmt in rows:
        label(ws, f"A{r}", name, bold=(r == 49))
        put(ws, f"B{r}", f, F_CALC, fmt, bold=(r == 49))
    label(ws, "A51", p["bridge_label"])
    put(ws, "B51", p["bridge_formula"], F_CALC, NUM, p["notes"]["bridge"])
    for ref, name, val, note in p["bridge_inputs"]:
        label(ws, f"D{ref}", name)
        put(ws, f"G{ref}", val, F_IN, NUM, note)
    label(ws, "A52", "Стоимость собственного капитала", bold=True)
    put(ws, "B52", "=B49+B51", F_CALC, NUM, bold=True)
    label(ws, "A53", "Акций в обращении, млн");       put(ws, "B53", p["shares"], F_IN, NUM1, p["mkt_src"])
    label(ws, "A54", f"Расчётная цена акции, {ccy}", bold=True)
    put(ws, "B54", "=B52/B53", F_CALC, PRICE, bold=True)
    ws["B54"].fill = FILL_OUT
    label(ws, "A55", f"Текущая цена акции, {ccy}");    put(ws, "B55", "=B22/B53", F_CALC, PRICE, p["mkt_src"])
    label(ws, "A56", "Потенциал роста / (снижения)", bold=True)
    put(ws, "B56", "=B54/B55-1", F_CALC, PCT, bold=True)

    section(ws, 58, "Перекрёстные проверки терминальной стоимости")
    label(ws, "A59", "EV/EBITDA 2030, заложенный в формулу Гордона");  put(ws, "B59", "=B47/G32", F_CALC, MULT)
    label(ws, "A60", "Терминальная стоимость по мультипликатору выхода"); put(ws, "B60", "=G32*B27", F_CALC, NUM)
    label(ws, "A61", "Темп роста g, заложенный в мультипликатор выхода")
    put(ws, "B61", "=(B60*B25-G40)/(B60+G40)", F_CALC, PCT)
    label(ws, "A62", "Цена акции по мультипликатору выхода, " + ccy)
    put(ws, "B62", "=(B46+B60*G42+B51)/B53", F_CALC, PRICE)

    # Таблица чувствительности: цена акции при разных WACC и g (каждая ячейка — полная формула)
    section(ws, 64, "Чувствительность: цена акции при разных WACC (строки) и g (столбцы)")
    g_vals = [p["g"] - 0.01, p["g"] - 0.005, p["g"], p["g"] + 0.005, p["g"] + 0.01]
    label(ws, "A65", "WACC \\ g", bold=True)
    for j, gv in enumerate(g_vals):
        put(ws, f"{COLS[j + 1]}65", f"=$B$26{'+' if gv >= p['g'] else '-'}{abs(round(gv - p['g'], 4))}",
            F_CALC, PCT, bold=True)
    for i, dw in enumerate([-0.02, -0.01, 0, 0.01, 0.02]):
        r = 66 + i
        put(ws, f"A{r}", f"=$B$25{'+' if dw >= 0 else '-'}{abs(dw)}", F_CALC, PCT, bold=True)
        ws[f"A{r}"].alignment = Alignment(horizontal="right")
        for j in range(5):
            gc = f"{COLS[j + 1]}$65"
            w = f"$A{r}"
            f = (f"=(SUMPRODUCT($C$40:$G$40,1/(1+{w})^$C$41:$G$41)"
                 f"+$G$40*(1+{gc})/({w}-{gc})/(1+{w})^$G$41+$B$51)/$B$53")
            c = put(ws, f"{COLS[j + 1]}{r}", f, F_CALC, PRICE)
            if i == 2 and j == 2:
                c.fill = FILL_OUT
    put(ws, "A72", "Центральная ячейка совпадает с базовой оценкой (B54).", F_NOTE)
    ws.freeze_panes = "B6"
    return ws


# ========================================================= NUBANK (капитал)
def sheet_nubank(wb, p, macro):
    ws = wb.create_sheet("Nubank (капитал)")
    widths(ws)
    ws["A1"].value, ws["A1"].font = "Nubank — модель избыточной доходности на капитал, USD млн", F_H1
    put(ws, "A2", "Для банка долг — сырьё бизнеса, а не способ финансирования, поэтому FCFF и EV не применимы. "
                  "Стоимость = капитал + приведённая избыточная доходность (ROE − стоимость капитала) × капитал.", F_NOTE)

    section(ws, 4, "Допущения")
    label(ws, "A5", "Год")
    for col, y in zip(COLS, ["База", "1", "2", "3", "4", "5"]):
        put(ws, f"{col}5", y, F_BOLD)
        ws[f"{col}5"].alignment = Alignment(horizontal="right")
    label(ws, "A6", "Собственный капитал на дату оценки")
    put(ws, "B6", p["bv0"], F_IN, NUM, p["bv_src"])
    label(ws, "A7", "ROE (прибыль / капитал на начало года)")
    for col, v in zip(COLS[1:], p["roe"]):
        put(ws, f"{col}7", v, F_IN, PCT, key=True)
    ws["C7"].comment = Comment(p["roe_note"], "APEX model")
    label(ws, "A8", "Доля прибыли на дивиденды")
    for col, v in zip(COLS[1:], p["payout"]):
        put(ws, f"{col}8", v, F_IN, PCT)
    ws["C8"].comment = Comment("Допущение: Nu Holdings не выплачивает дивиденды и реинвестирует прибыль в рост.",
                               "APEX model")
    label(ws, "A10", "Безрисковая ставка");         put(ws, "B10", f"={macro['rf_usd']}", F_LINK, PCT)
    label(ws, "A11", "Бета");                      put(ws, "B11", p["beta"], F_IN, "0.00", p["beta_note"], key=True)
    label(ws, "A12", "Премия за риск акций");       put(ws, "B12", f"={macro['erp']}", F_LINK, PCT)
    label(ws, "A13", "Страновая премия (Бразилия)"); put(ws, "B13", f"={macro['crp_br']}", F_LINK, PCT)
    label(ws, "A14", "Стоимость собственного капитала (CoE)", bold=True)
    put(ws, "B14", "=B10+B11*B12+B13", F_CALC, PCT, bold=True)
    ws["B14"].fill = FILL_OUT
    label(ws, "A15", "ROE в постпрогнозном периоде")
    put(ws, "B15", p["roe_t"], F_IN, PCT, p["roe_t_note"], key=True)
    label(ws, "A16", "Темп роста капитала в постпрогнозном периоде (g)")
    put(ws, "B16", p["g"], F_IN, PCT, "Допущение: долгосрочный рост номинальной экономики региона.", key=True)

    section(ws, 18, "Прогноз")
    label(ws, "A19", "Год")
    for col, y in zip(COLS, ["База", "1", "2", "3", "4", "5"]):
        put(ws, f"{col}19", y, F_BOLD)
        ws[f"{col}19"].alignment = Alignment(horizontal="right")
    for r, name in [(20, "Капитал на начало года"), (21, "Чистая прибыль"), (22, "Дивиденды"),
                    (23, "Капитал на конец года"), (24, "Избыточная доходность (ROE − CoE) × капитал"),
                    (25, "Коэффициент дисконтирования"), (26, "Приведённая избыточная доходность")]:
        label(ws, f"A{r}", name, bold=(r == 24))
    put(ws, "B23", "=B6", F_CALC, NUM)
    for i, col in enumerate(COLS[1:], start=1):
        prev = COLS[i - 1]
        put(ws, f"{col}20", f"={prev}23", F_CALC, NUM)
        put(ws, f"{col}21", f"={col}20*{col}7", F_CALC, NUM)
        put(ws, f"{col}22", f"=-{col}21*{col}8", F_CALC, NUM)
        put(ws, f"{col}23", f"={col}20+{col}21+{col}22", F_CALC, NUM)
        put(ws, f"{col}24", f"=({col}7-$B$14)*{col}20", F_CALC, NUM, bold=True)
        put(ws, f"{col}25", f"=1/(1+$B$14)^{i}", F_CALC, "0.000")
        put(ws, f"{col}26", f"={col}24*{col}25", F_CALC, NUM)

    section(ws, 28, "Оценка")
    rows = [
        (29, "Капитал на дату оценки", "=B6", NUM),
        (30, "Сумма приведённой избыточной доходности (годы 1–5)", "=SUM(C26:G26)", NUM),
        (31, "Терминальная стоимость избыточной доходности на конец года 5",
         "=(B15-B14)*G23/(B14-B16)", NUM),
        (32, "Приведённая терминальная стоимость", "=B31*G25", NUM),
        (33, "Стоимость собственного капитала", "=B29+B30+B32", NUM),
        (34, "Акций в обращении, млн", p["shares"], NUM1),
        (35, "Расчётная цена акции, USD", "=B33/B34", PRICE),
        (36, "Текущая цена акции, USD", f"={p['mcap']}/B34", PRICE),
        (37, "Потенциал роста / (снижения)", "=B35/B36-1", PCT),
        (38, "Расчётный P/B", "=B33/B6", MULT),
        (39, "Рыночный P/B", "=B36*B34/B6", MULT),
    ]
    for r, name, f, fmt in rows:
        label(ws, f"A{r}", name, bold=r in (33, 35, 37))
        font = F_IN if r == 34 else F_CALC
        put(ws, f"B{r}", f, font, fmt, p["mkt_src"] if r in (34, 36) else None, bold=r in (33, 35, 37))
    ws["B35"].fill = FILL_OUT
    label(ws, "A41", "ROE в постпрогнозе, при котором расчётная цена = рыночной")
    put(ws, "B41", "=B14+(B36*B34-B29-B30)/G25*(B14-B16)/G23", F_CALC, PCT,
        "Обратная задача: какую долгосрочную доходность капитала закладывает текущая цена.")

    section(ws, 43, "Чувствительность: цена акции при разных CoE (строки) и ROE в постпрогнозе (столбцы)")
    label(ws, "A44", "CoE \\ ROE пост.", bold=True)
    deltas = [-0.04, -0.02, 0, 0.02, 0.04]
    for j, d in enumerate(deltas):
        put(ws, f"{COLS[j + 1]}44", f"=$B$15{'+' if d >= 0 else '-'}{abs(d)}", F_CALC, PCT, bold=True)
    for i, dk in enumerate([-0.02, -0.01, 0, 0.01, 0.02]):
        r = 45 + i
        put(ws, f"A{r}", f"=$B$14{'+' if dk >= 0 else '-'}{abs(dk)}", F_CALC, PCT, bold=True)
        ws[f"A{r}"].alignment = Alignment(horizontal="right")
        for j in range(5):
            k, rt = f"$A{r}", f"{COLS[j + 1]}$44"
            f = (f"=($B$6+SUMPRODUCT(($C$7:$G$7-{k})*$C$20:$G$20,1/(1+{k})^{{1,2,3,4,5}})"
                 f"+({rt}-{k})*$G$23/({k}-$B$16)/(1+{k})^5)/$B$34")
            c = put(ws, f"{COLS[j + 1]}{r}", f, F_CALC, PRICE)
            if i == 2 and j == 2:
                c.fill = FILL_OUT
    put(ws, "A51", "Центральная ячейка совпадает с базовой оценкой (B35).", F_NOTE)
    ws.freeze_panes = "B6"
    return ws


# ============================================================ МУЛЬТИПЛИКАТОРЫ
def sheet_comps(wb, con):
    ws = wb.create_sheet("Мультипликаторы")
    widths(ws, 26, 14, 8)
    ws["A1"].value, ws["A1"].font = "Сравнительный анализ (USD млн, данные apex_capital.db)", F_H1
    put(ws, "A2", "Синие — данные из проверенного набора (data/processed/metrics.csv); мультипликаторы и медианы — формулы.", F_NOTE)

    ent = q(con, """SELECT company_name, ev_usd, ebitda_basis_usd, revenue_fy25_usd, revenue_growth
                    FROM v_metrics WHERE dataset='verified' AND valuation_basis='enterprise'
                    ORDER BY company_name""")
    section(ws, 4, "Платежи и платформы (EV-подход)")
    for col, h in zip("ABCDEFG", ["Компания", "EV", "EBITDA (LTM)", "Выручка FY2025", "Рост выручки",
                                  "EV/EBITDA", "Маржа EBITDA*"]):
        put(ws, f"{col}5", h, F_BOLD)
    pos = {}
    for i, r in enumerate(ent, start=6):
        pos[r["company_name"]] = i
        put(ws, f"A{i}", r["company_name"])
        put(ws, f"B{i}", round(r["ev_usd"], 1), F_IN, NUM)
        put(ws, f"C{i}", round(r["ebitda_basis_usd"], 1), F_IN, NUM)
        put(ws, f"D{i}", round(r["revenue_fy25_usd"], 1), F_IN, NUM)
        put(ws, f"E{i}", round(r["revenue_growth"], 4), F_IN, PCT)
        put(ws, f"F{i}", f'=IF(C{i}>0,B{i}/C{i},"н/п")', F_CALC, MULT)
        put(ws, f"G{i}", f"=C{i}/D{i}", F_CALC, PCT)
    last = 5 + len(ent)
    put(ws, f"A{last + 1}", "* маржа от выручки FY2025 — ориентировочно (EBITDA за LTM).", F_NOTE)

    def median_excl(col, exclude):
        cells = [f"{col}{row}" for name, row in pos.items() if name != exclude]
        return f"=MEDIAN({','.join(cells)})"

    r0 = last + 3
    label(ws, f"A{r0}", "Медиана EV/EBITDA без Adyen", bold=True)
    put(ws, f"F{r0}", median_excl("F", "Adyen"), F_CALC, MULT)
    label(ws, f"A{r0 + 1}", "Медиана EV/EBITDA без MercadoLibre", bold=True)
    put(ws, f"F{r0 + 1}", median_excl("F", "MercadoLibre"), F_CALC, MULT)

    banks = q(con, """SELECT company_name, market_cap_usd, net_income_basis_usd, equity_usd
                      FROM v_metrics WHERE dataset='verified' AND valuation_basis='equity'
                      AND market_cap_usd IS NOT NULL AND equity_usd IS NOT NULL ORDER BY company_name""")
    b0 = r0 + 4
    section(ws, b0, "Банки и брокеры (подход через капитал)")
    for col, h in zip("ABCDEFG", ["Компания", "Капитализация", "Чистая прибыль", "Капитал", "P/E", "P/B", "ROE"]):
        put(ws, f"{col}{b0 + 1}", h, F_BOLD)
    bpos = {}
    for i, r in enumerate(banks, start=b0 + 2):
        bpos[r["company_name"]] = i
        put(ws, f"A{i}", r["company_name"])
        put(ws, f"B{i}", round(r["market_cap_usd"], 1), F_IN, NUM)
        put(ws, f"C{i}", round(r["net_income_basis_usd"], 1), F_IN, NUM)
        put(ws, f"D{i}", round(r["equity_usd"], 1), F_IN, NUM)
        put(ws, f"E{i}", f'=IF(C{i}>0,B{i}/C{i},"н/п")', F_CALC, MULT)
        put(ws, f"F{i}", f"=B{i}/D{i}", F_CALC, MULT)
        put(ws, f"G{i}", f"=C{i}/D{i}", F_CALC, PCT)
    bl = b0 + 1 + len(banks)
    russian = {"Sberbank", "T-Technologies", "VTB"}
    peers = [f"{{c}}{row}" for name, row in bpos.items() if name != "Nubank" and name not in russian]
    label(ws, f"A{bl + 2}", "Медиана без Nubank и российских банков", bold=True)
    put(ws, f"E{bl + 2}", "=MEDIAN(" + ",".join(x.format(c="E") for x in peers) + ")", F_CALC, MULT,
        "Российские банки исключены: их мультипликаторы отражают санкционный и страновой дисконт.")
    put(ws, f"F{bl + 2}", "=MEDIAN(" + ",".join(x.format(c="F") for x in peers) + ")", F_CALC, MULT)
    put(ws, f"G{bl + 2}", "=MEDIAN(" + ",".join(x.format(c="G") for x in peers) + ")", F_CALC, PCT)
    return ws, {"ent_pos": pos, "med_adyen": f"'Мультипликаторы'!$F${r0}",
                "med_meli": f"'Мультипликаторы'!$F${r0 + 1}", "bank_pos": bpos,
                "bank_pe": f"'Мультипликаторы'!$E${bl + 2}", "bank_pb": f"'Мультипликаторы'!$F${bl + 2}"}


# ================================================================== СВОДКА
def sheet_summary(wb, comps, fx_ref):
    ws = wb.create_sheet("Сводка", 1)
    widths(ws, 40, 15, 7)
    ws["A1"].value, ws["A1"].font = "Сводка оценок (цена за акцию в валюте котировки)", F_H1
    put(ws, "A2", "Зелёные — ссылки на листы моделей; диапазон по мультипликаторам — медиана аналогов из листа «Мультипликаторы».", F_NOTE)
    for col, h in zip("ABCDEF", ["Компания / метод", "Цена акции", "Текущая цена", "Потенциал", "Валюта", "Комментарий"]):
        put(ws, f"{col}4", h, F_BOLD)

    a, m, n = "'DCF Adyen'", "'DCF MercadoLibre'", "'Nubank (капитал)'"
    ep = comps["ent_pos"]
    rows = [
        ("Adyen", None, None, None, "EUR", ""),
        ("  DCF, формула Гордона", f"={a}!B54", f"={a}!B55", "EUR", "базовый сценарий"),
        ("  DCF, мультипликатор выхода", f"={a}!B62", f"={a}!B55", "EUR", "перекрёстная проверка"),
        ("  Медиана EV/EBITDA аналогов",
         f"=({comps['med_adyen']}*'Мультипликаторы'!C{ep['Adyen']}/{fx_ref}+{a}!B51)/{a}!B53", f"={a}!B55", "EUR",
         "EBITDA LTM пересчитана из USD в EUR по курсу на 31.12.2025"),
        ("MercadoLibre", None, None, None, "USD", ""),
        ("  DCF, формула Гордона", f"={m}!B54", f"={m}!B55", "USD", "базовый сценарий"),
        ("  DCF, мультипликатор выхода", f"={m}!B62", f"={m}!B55", "USD", "перекрёстная проверка"),
        ("  Медиана EV/EBITDA аналогов",
         f"=({comps['med_meli']}*'Мультипликаторы'!C{ep['MercadoLibre']}+{m}!B51)/{m}!B53", f"={m}!B55", "USD", ""),
        ("Nubank", None, None, None, "USD", ""),
        ("  Избыточная доходность на капитал", f"={n}!B35", f"={n}!B36", "USD", "базовый сценарий"),
        ("  Медиана P/E банков-аналогов",
         f"={comps['bank_pe']}*'Мультипликаторы'!C{comps['bank_pos']['Nubank']}/{n}!B34", f"={n}!B36", "USD",
         "чистая прибыль LTM"),
        ("  Медиана P/B банков-аналогов", f"={comps['bank_pb']}*{n}!B6/{n}!B34", f"={n}!B36", "USD",
         "P/B не учитывает, что ROE Nubank вдвое выше медианы"),
    ]
    r = 5
    for row in rows:
        if row[1] is None:
            label(ws, f"A{r}", row[0], bold=True)
        else:
            name, price, cur, ccy, note = row
            label(ws, f"A{r}", name)
            put(ws, f"B{r}", price, F_LINK, PRICE)
            put(ws, f"C{r}", cur, F_LINK, PRICE)
            put(ws, f"D{r}", f"=B{r}/C{r}-1", F_CALC, PCT)
            put(ws, f"E{r}", ccy)
            put(ws, f"F{r}", note, F_NOTE)
        r += 1
    put(ws, f"A{r + 1}", "Учебная модель: допущения аналитика, не инвестиционная рекомендация.", F_NOTE)
    return ws


# =================================================================== ОБЗОР
def sheet_overview(wb, market_notes):
    ws = wb.active
    ws.title = "Обзор"
    ws.column_dimensions["A"].width = 120
    lines = [
        ("APEX Capital — оценочная модель целей (Adyen, MercadoLibre, Nubank)", F_H1),
        ("", F_CALC),
        ("Что внутри", F_BOLD),
        ("• Сводка — итоговые оценки и потенциал к текущей цене.", F_CALC),
        ("• Допущения — общие макро-допущения (безрисковые ставки, премии за риск).", F_CALC),
        ("• DCF Adyen, DCF MercadoLibre — двухстадийная DCF по FCFF, переход к цене акции, проверки и чувствительность.", F_CALC),
        ("• Nubank (капитал) — модель избыточной доходности: для банка FCFF и EV не применимы.", F_CALC),
        ("• Мультипликаторы — аналоги из проверенного набора данных, медианы считаются формулами.", F_CALC),
        ("", F_CALC),
        ("Цвета", F_BOLD),
        ("Синий — вводимые данные и допущения · чёрный — формулы · зелёный — ссылки на другие листы · жёлтая заливка — ключевые допущения.", F_CALC),
        ("Источник каждой синей цифры — в примечании к ячейке.", F_CALC),
        ("", F_CALC),
        ("Рыночные данные", F_BOLD),
        *[(x, F_CALC) for x in market_notes],
        ("", F_CALC),
        ("Ограничения", F_BOLD),
        ("• Изменение оборотного капитала принято нулевым: у Adyen оно отрицательное (средства мерчантов), "
         "у MercadoLibre рост кредитного портфеля финансируется привлечёнными средствами — это упрощение.", F_CALC),
        ("• Безрисковые ставки, премии за риск и беты — допущения аналитика (см. примечания), а не рыночные котировки.", F_CALC),
        ("• Модель учебная и не является инвестиционной рекомендацией.", F_CALC),
        ("", F_CALC),
        ("Сборка: python -m model.build_model (после python -m pipeline.run).", F_NOTE),
    ]
    for i, (t, f) in enumerate(lines, start=1):
        ws.cell(i, 1, t).font = f
        ws.cell(i, 1).alignment = Alignment(wrap_text=True, vertical="top")


# ==================================================================== MAIN
def build(db_path: Path = DB, out: Path = OUT) -> Path:
    con = sqlite3.connect(db_path)
    fact = lambda cid, metric, period="POINT": con.execute(
        "SELECT value, as_of, source_url FROM fact_financials WHERE dataset='verified' "
        "AND company_id=? AND metric=? AND period=?", (cid, metric, period)).fetchone()
    fx_eur = con.execute("SELECT usd_per_unit FROM dim_fx WHERE currency='EUR'").fetchone()[0]

    ad_mcap, ad_date, ad_url = fact("C016", "market_cap")
    ad_eq = fact("C016", "equity")[0]
    ad_debt = fact("C016", "total_debt")[0]
    ad_shares = fact("C016", "shares_out")[0]
    ml_mcap, ml_date, ml_url = fact("C018", "market_cap")
    ml_debt, ml_cash = fact("C018", "total_debt")[0], fact("C018", "cash")[0]
    ml_shares = fact("C018", "shares_out")[0]
    nu_mcap, nu_date, nu_url = fact("C019", "market_cap")
    nu_bv = fact("C019", "equity")[0]
    nu_shares = fact("C019", "shares_out")[0]

    wb = Workbook()
    sheet_overview(wb, [
        f"Adyen: капитализация {ad_mcap:,.0f} млн EUR на {ad_date} ({ad_url}).",
        f"MercadoLibre: капитализация {ml_mcap:,.0f} млн USD на {ml_date} ({ml_url}).",
        f"Nubank: капитализация {nu_mcap:,.0f} млн USD на {nu_date} ({nu_url}).",
        "Отчётность 2025 года — data/reference/verified_financials.csv (источник и дата по каждой цифре).",
    ])
    macro = sheet_macro(wb, fx_eur)

    adyen = dict(
        name="Adyen", ccy="EUR", rf="eur", crp=None, rev0=2364.2,
        subtitle="Чистая выручка 2025 — отчёт за 2П2025 (12.02.2026). Прогноз 2026 опирается на ориентир "
                 "менеджмента: рост 20–22% и маржа EBITDA на уровне 2025 г.; маржа выше 55% к 2028 г.",
        rev0_src="Adyen, результаты 2П2025: net revenue €2 364,2 млн. "
                 "https://www.adyen.com/press-and-media/adyen-publishes-h2-2025-financial-results-3pgu2",
        growth=[0.20, 0.20, 0.19, 0.17, 0.15], margin=[0.53, 0.54, 0.555, 0.56, 0.56],
        da=[0.055] * 5, capex=[0.05] * 5, nwc=[0.0] * 5, tax=0.258, beta=1.30, kd=0.04,
        mcap=ad_mcap, debt_w=ad_debt, g=0.03, exit=12.0, shares=ad_shares,
        mkt_src=f"stockanalysis.com, {ad_date}: {ad_url}",
        bridge_label="Собственные денежные средства (оценка, см. справа)",
        bridge_formula="=G51-G52",
        bridge_inputs=[(51, "Собственный капитал (балансовый)", fact("C016", "equity")[0],
                        f"stockanalysis.com, {ad_date}"),
                       (52, "Основные средства и НМА", 476.5,
                        "Баланс на 31.12.2025: основные средства 469,0 + НМА 7,5 млн EUR (stockanalysis.com).")],
        notes=dict(
            growth="Допущение: 2026 — ориентир менеджмента 20–22% (в постоянной валюте), далее постепенное замедление.",
            margin="Допущение: 2025 — 52,7%; менеджмент ожидает маржу на уровне 2025 г. в 2026 г. и выше 55% к 2028 г.",
            da="Допущение: в 2025 г. амортизация ≈ 5,7% чистой выручки.",
            capex="Ориентир менеджмента: капзатраты около 5% чистой выручки.",
            nwc="Допущение: 0. Оборотный капитал Adyen отрицателен (средства мерчантов), его рост дал бы приток — консервативно не учитываем.",
            tax="Ставка налога на прибыль в Нидерландах (25,8%).",
            beta="Допущение: бета высокорастущей платёжной компании.",
            kd="Допущение: долг Adyen — в основном аренда; на WACC почти не влияет.",
            debt_w=f"Долг из stockanalysis.com на {ad_date}.",
            g="Допущение: долгосрочный номинальный рост.",
            exit="Допущение: зрелая платёжная компания с маржой EBITDA около 55%; близко к 11,3x, заложенным в формулу Гордона.",
            bridge="Денежные средства Adyen (≈€12 млрд) в основном принадлежат мерчантам. Собственные средства "
                   "оценены консервативно: капитал минус внеоборотные активы.",
        ),
    )
    meli = dict(
        name="MercadoLibre", ccy="USD", rf="usd", crp="crp_latam", rev0=28893,
        subtitle="Выручка 2025 — $28,9 млрд (+39%). Маржа EBITDA за LTM около 10% после инвестиций в бесплатную "
                 "доставку и кредитование; в модели — постепенное восстановление.",
        rev0_src="stockanalysis.com: выручка FY2025 28 893 млн USD; пресс-релиз MercadoLibre 24.02.2026 (+39% г/г).",
        growth=[0.30, 0.27, 0.24, 0.21, 0.18], margin=[0.12, 0.14, 0.16, 0.175, 0.19],
        da=[0.028] * 5, capex=[0.045, 0.045, 0.043, 0.04, 0.04], nwc=[0.0] * 5, tax=0.27, beta=1.40, kd=0.07,
        mcap=ml_mcap, debt_w=ml_debt, g=0.04, exit=10.0, shares=ml_shares,
        mkt_src=f"stockanalysis.com, {ml_date}: {ml_url}",
        bridge_label="Минус чистый долг (долг − денежные средства, см. справа)",
        bridge_formula="=G52-G51",
        bridge_inputs=[(51, "Долг", ml_debt, f"stockanalysis.com, {ml_date}"),
                       (52, "Денежные средства", ml_cash, f"stockanalysis.com, {ml_date}")],
        notes=dict(
            growth="Допущение: из исходной модели кейса (30% → 18%), сопоставимо с ростом 2025 г. (+39%).",
            margin="Допущение: LTM-маржа ≈ 10%; восстановление до 19% к 2030 г. по мере окупаемости инвестиций.",
            da="Допущение: амортизация ≈ 2,8% выручки (LTM EBITDA − LTM операционная прибыль).",
            capex="Допущение из исходной модели кейса.",
            nwc="Допущение: 0. Рост кредитного портфеля Mercado Pago финансируется привлечёнными средствами — упрощение.",
            tax="Допущение: эффективная ставка с учётом юрисдикций (Бразилия, Мексика, Аргентина).",
            beta="Допущение: бета e-commerce/финтех-платформы.",
            kd="Допущение: средняя стоимость заимствований в USD.",
            debt_w=f"Долг из stockanalysis.com на {ml_date}.",
            g="Допущение: долгосрочный номинальный рост в USD для развивающихся рынков.",
            exit="Допущение: зрелая платформа к 2030 г.; выше 7x, заложенных в формулу Гордона при WACC ≈ 12%.",
            bridge="Чистый долг включает финансирование кредитного портфеля Mercado Pago.",
        ),
    )
    sheet_dcf(wb, "DCF Adyen", adyen, macro)
    sheet_dcf(wb, "DCF MercadoLibre", meli, macro)
    sheet_nubank(wb, dict(
        bv0=nu_bv, bv_src=f"stockanalysis.com, {nu_date}: капитал (последний квартал).",
        roe=[0.28, 0.27, 0.26, 0.24, 0.22], payout=[0.0] * 5,
        roe_note="Допущение: ROE за LTM ≈ 27% (прибыль 3 920 / капитал 14 340 млн USD); ROE в 4К2025 — 33% (отчёт Nu). "
                 "Постепенное снижение по мере роста капитала.",
        beta=1.30, beta_note="Допущение: бета цифрового банка развивающегося рынка.",
        roe_t=0.20, roe_t_note="Допущение: зрелый цифровой банк с низкими издержками сохраняет ROE выше стоимости капитала.",
        g=0.05, shares=nu_shares, mcap=nu_mcap, mkt_src=f"stockanalysis.com, {nu_date}: {nu_url}",
    ), macro)
    comps_ws, comps = sheet_comps(wb, con)
    sheet_summary(wb, comps, macro['fx_eur'])
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = False
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


if __name__ == "__main__":
    print(build())
