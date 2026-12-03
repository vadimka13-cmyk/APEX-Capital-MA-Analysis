-- =====================================================================
-- APEX Capital — схема базы данных (SQLite)
-- Три слоя:
--   stg_*  — данные из исходных Excel «как есть» + адрес ячейки (lineage)
--   core   — нормализованные справочники и факты
--   v_*    — витрины: метрики, скоринг, сравнения (см. 02_* и 03_*)
-- =====================================================================
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- STAGING
-- Значения хранятся текстом: на этом слое ничего не исправляем.
CREATE TABLE stg_deal_universe (
    source_ref        TEXT NOT NULL,      -- 'файл!лист!строка'
    company_id_raw    TEXT,
    company_name_raw  TEXT,
    country           TEXT,
    subsector         TEXT,
    region            TEXT,
    ticker            TEXT,
    exchange          TEXT,
    listing_status    TEXT,
    screening_status  TEXT,
    priority          TEXT,
    debt_raw          TEXT,
    cash_raw          TEXT,
    business_model    TEXT,
    trading_multiples TEXT,
    notes             TEXT
);

CREATE TABLE stg_financial_data (
    source_ref        TEXT NOT NULL,
    company_id_raw    TEXT,
    company_name_raw  TEXT,
    currency_raw      TEXT,
    revenue_2024      TEXT,
    revenue_2025      TEXT,
    ebitda            TEXT,
    total_debt        TEXT,
    cash              TEXT,
    market_cap        TEXT,
    enterprise_value  TEXT,             -- кэшированное значение формулы (может быть '#VALUE!')
    data_availability TEXT,
    valuation_type    TEXT
);

CREATE TABLE stg_data_quality_sheet (     -- самооценка качества из исходного файла
    source_ref        TEXT NOT NULL,
    company_id_raw    TEXT,
    company_name_raw  TEXT,
    completeness      TEXT,
    reliability       TEXT,
    status            TEXT,
    missing_fields    TEXT,
    comment           TEXT
);

CREATE TABLE stg_financial_scoring (
    source_ref          TEXT NOT NULL,
    company_name_raw    TEXT,
    revenue_growth      TEXT,
    growth_score        TEXT,
    profitability_metric TEXT,
    profitability_score TEXT,
    valuation_metric    TEXT,
    valuation_score     TEXT,
    health_label        TEXT,
    health_score        TEXT,
    financial_score     TEXT
);

CREATE TABLE stg_qualitative_scores (     -- Strategic + Transactional Scoring в длинном формате
    source_ref       TEXT NOT NULL,
    company_name_raw TEXT,
    block            TEXT NOT NULL,       -- 'strategic' | 'transaction'
    criterion        TEXT NOT NULL,
    score_raw        TEXT
);

CREATE TABLE stg_target_selection (
    source_ref        TEXT NOT NULL,
    rank_raw          TEXT,
    company_name_raw  TEXT,
    financial_raw     TEXT,
    strategic_raw     TEXT,
    feasibility_raw   TEXT,
    total_score_raw   TEXT,
    key_strength      TEXT,
    key_concern       TEXT,
    decision_raw      TEXT
);

CREATE TABLE stg_model_historicals (      -- лист Historical Financials из финансовой модели
    source_ref      TEXT NOT NULL,
    company_raw     TEXT,
    metric          TEXT,
    period          TEXT,
    value_raw       TEXT,
    unit_label_raw  TEXT                 -- подпись единиц на листе ('In EUR bn')
);

-- ------------------------------------------------------------------- CORE
CREATE TABLE dim_company (
    company_id         TEXT PRIMARY KEY CHECK (company_id GLOB 'C[0-9][0-9][0-9]'),
    company_name       TEXT NOT NULL UNIQUE,
    raw_aliases        TEXT NOT NULL,
    country            TEXT NOT NULL,
    region             TEXT NOT NULL,
    subsector          TEXT NOT NULL,
    business_type      TEXT NOT NULL CHECK (business_type IN ('bank','broker','payments','platform')),
    valuation_basis    TEXT NOT NULL CHECK (valuation_basis IN ('equity','enterprise')),
    listing_status     TEXT NOT NULL CHECK (listing_status IN ('public','private')),
    ticker             TEXT,
    exchange           TEXT,
    reporting_currency TEXT NOT NULL,
    fiscal_year_end    TEXT NOT NULL,
    master_note        TEXT
);

CREATE TABLE dim_company_alias (          -- сопоставление любых написаний имени с ключом
    alias       TEXT PRIMARY KEY,
    company_id  TEXT NOT NULL REFERENCES dim_company(company_id)
);

CREATE TABLE dim_fx (
    currency      TEXT PRIMARY KEY,
    usd_per_unit  REAL NOT NULL CHECK (usd_per_unit > 0),
    rate_date     TEXT NOT NULL,
    source        TEXT NOT NULL,
    note          TEXT
);

-- Факты в длинном формате: одна строка = одно число с происхождением.
-- dataset = 'raw' (исходный файл после разбора) | 'verified' (сверено с отчётностью)
CREATE TABLE fact_financials (
    dataset     TEXT NOT NULL CHECK (dataset IN ('raw','verified')),
    company_id  TEXT NOT NULL REFERENCES dim_company(company_id),
    metric      TEXT NOT NULL,
    period      TEXT NOT NULL,            -- FY2024 | FY2025 | LTM | POINT
    value       REAL NOT NULL,
    currency    TEXT NOT NULL REFERENCES dim_fx(currency),
    unit        TEXT NOT NULL DEFAULT 'mn',
    source      TEXT,
    source_url  TEXT,
    as_of       TEXT,
    note        TEXT,
    PRIMARY KEY (dataset, company_id, metric, period)
);

CREATE TABLE fact_qualitative_score (
    company_id  TEXT NOT NULL REFERENCES dim_company(company_id),
    block       TEXT NOT NULL CHECK (block IN ('strategic','transaction')),
    criterion   TEXT NOT NULL,
    score       INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
    PRIMARY KEY (company_id, block, criterion)
);

CREATE TABLE fact_original_selection (    -- итог исходного файла: для сравнения «до/после»
    company_id     TEXT PRIMARY KEY REFERENCES dim_company(company_id),
    original_rank  INTEGER,
    financial      REAL,
    strategic      REAL,
    feasibility    REAL,
    total_score    REAL,
    decision       TEXT,
    key_strength   TEXT,
    key_concern    TEXT
);

-- Журнал преобразований: что и почему поменялось между staging и core.
CREATE TABLE etl_transform_log (
    step        TEXT NOT NULL,
    source_ref  TEXT,
    company_id  TEXT,
    field       TEXT,
    before      TEXT,
    after       TEXT,
    rule        TEXT NOT NULL
);

-- Результаты проверок качества (заполняет pipeline/quality.py).
CREATE TABLE dq_check (
    check_id     TEXT PRIMARY KEY,
    severity     TEXT NOT NULL CHECK (severity IN ('critical','major','minor','info')),
    category     TEXT NOT NULL,
    description  TEXT NOT NULL,
    violations   INTEGER NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('pass','fail','warn'))
);

CREATE TABLE dq_issue (
    check_id    TEXT NOT NULL REFERENCES dq_check(check_id),
    company_id  TEXT,
    source_ref  TEXT,
    detail      TEXT NOT NULL
);

CREATE TABLE pipeline_run (
    run_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,
    rows_staged   INTEGER,
    rows_core     INTEGER,
    dq_failed     INTEGER,
    status        TEXT
);
