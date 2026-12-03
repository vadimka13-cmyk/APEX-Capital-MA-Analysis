from openpyxl import load_workbook


def test_model_uses_formulas_not_hardcodes(db, tmp_path):
    from model.build_model import build
    db_file = db.execute("PRAGMA database_list").fetchone()[2]
    out = build(db_path=__import__("pathlib").Path(db_file), out=tmp_path / "m.xlsx")
    wb = load_workbook(out)
    for name in ("DCF Adyen", "DCF MercadoLibre"):
        ws = wb[name]
        for row in ws["C31:G43"]:
            for c in row:
                if c.row != 41:                       # строка 41 — номер периода (1..5)
                    assert isinstance(c.value, str) and c.value.startswith("="), (name, c.coordinate)
        assert ws["B54"].value.startswith("=")
    ws = wb["Nubank (капитал)"]
    assert all(c.value.startswith("=") for c in ws["C20:G26"][0])
    assert {"Обзор", "Сводка", "Допущения", "Мультипликаторы"} <= set(wb.sheetnames)
