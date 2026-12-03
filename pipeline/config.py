"""Пути и константы конвейера."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
REF_DIR = ROOT / "data" / "reference"
OUT_DIR = ROOT / "data" / "processed"
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

DEAL_UNIVERSE_XLSX = RAW_DIR / "01_Deal_Universe.xlsx"
MODEL_XLSX = RAW_DIR / "02_Financial_Model_Valuation.xlsx"

COMPANY_MASTER_CSV = REF_DIR / "company_master.csv"
VERIFIED_CSV = REF_DIR / "verified_financials.csv"
FX_CSV = REF_DIR / "fx_rates.csv"

DB_PATH = ROOT / "apex_capital.db"

# Порядок применения SQL-скриптов
SCHEMA_SQL = SQL_DIR / "01_schema.sql"
VIEW_SQL = [SQL_DIR / "02_metrics.sql", SQL_DIR / "03_scoring.sql"]
QUALITY_SQL = SQL_DIR / "04_quality_checks.sql"

# Исходные числа в файле — в миллиардах; в базе всё хранится в миллионах.
RAW_UNIT_MULTIPLIER = 1000.0
