-- =====================================================================
-- Витрина метрик. Считается одинаково для двух наборов данных:
-- 'raw' (исходный Excel после разбора) и 'verified' (сверено с отчётностью).
-- Все денежные величины в млн; для сравнения между компаниями — в USD
-- по курсам dim_fx (31.12.2025).
-- =====================================================================

DROP VIEW IF EXISTS v_fin_usd;
CREATE VIEW v_fin_usd AS
SELECT f.dataset, f.company_id, f.metric, f.period, f.value, f.currency,
       f.value * x.usd_per_unit AS value_usd, f.as_of, f.source, f.source_url
FROM fact_financials f
JOIN dim_fx x ON x.currency = f.currency;

-- Широкая таблица: одна строка на (набор данных, компания).
DROP VIEW IF EXISTS v_fin_wide;
CREATE VIEW v_fin_wide AS
SELECT d.dataset, c.company_id,
    MAX(CASE WHEN f.metric='revenue'          AND f.period='FY2024' THEN f.value END)     AS revenue_fy24,
    MAX(CASE WHEN f.metric='revenue'          AND f.period='FY2025' THEN f.value END)     AS revenue_fy25,
    MAX(CASE WHEN f.metric='revenue'          AND f.period='FY2025' THEN f.value_usd END) AS revenue_fy25_usd,
    MAX(CASE WHEN f.metric='revenue'          AND f.period='LTM'    THEN f.value_usd END) AS revenue_ltm_usd,
    MAX(CASE WHEN f.metric='ebitda'           AND f.period='FY2025' THEN f.value_usd END) AS ebitda_fy25_usd,
    MAX(CASE WHEN f.metric='ebitda'           AND f.period='LTM'    THEN f.value_usd END) AS ebitda_ltm_usd,
    MAX(CASE WHEN f.metric='net_income'       AND f.period='FY2025' THEN f.value_usd END) AS net_income_fy25_usd,
    MAX(CASE WHEN f.metric='net_income'       AND f.period='LTM'    THEN f.value_usd END) AS net_income_ltm_usd,
    MAX(CASE WHEN f.metric='market_cap'       AND f.period='POINT'  THEN f.value_usd END) AS market_cap_usd,
    MAX(CASE WHEN f.metric='enterprise_value' AND f.period='POINT'  THEN f.value_usd END) AS ev_reported_usd,
    MAX(CASE WHEN f.metric='total_debt'       AND f.period='POINT'  THEN f.value_usd END) AS debt_usd,
    MAX(CASE WHEN f.metric='cash'             AND f.period='POINT'  THEN f.value_usd END) AS cash_usd,
    MAX(CASE WHEN f.metric='net_debt'         AND f.period='POINT'  THEN f.value_usd END) AS net_debt_reported_usd,
    MAX(CASE WHEN f.metric='equity'           AND f.period='POINT'  THEN f.value_usd END) AS equity_usd,
    MAX(CASE WHEN f.metric='market_cap'       AND f.period='POINT'  THEN f.as_of END)     AS market_data_as_of
FROM dim_company c
CROSS JOIN (SELECT 'raw' AS dataset UNION ALL SELECT 'verified') d
LEFT JOIN v_fin_usd f ON f.company_id = c.company_id AND f.dataset = d.dataset
GROUP BY d.dataset, c.company_id;

-- Производные метрики. Правило периодов: где есть LTM (последние 12 мес.
-- на дату рыночных данных) — берём LTM в числителе и знаменателе,
-- иначе FY2025. Рост — всегда FY2025 к FY2024 в отчётной валюте.
DROP VIEW IF EXISTS v_metrics;
CREATE VIEW v_metrics AS
WITH base AS (
    SELECT w.*, c.company_name, c.valuation_basis, c.business_type, c.listing_status,
        COALESCE(w.net_debt_reported_usd, w.debt_usd - w.cash_usd)          AS net_debt_usd,
        CASE WHEN w.ebitda_ltm_usd IS NOT NULL AND w.revenue_ltm_usd IS NOT NULL
             THEN w.ebitda_ltm_usd ELSE w.ebitda_fy25_usd END                 AS ebitda_basis_usd,
        CASE WHEN w.ebitda_ltm_usd IS NOT NULL AND w.revenue_ltm_usd IS NOT NULL
             THEN w.revenue_ltm_usd ELSE w.revenue_fy25_usd END               AS revenue_basis_usd,
        COALESCE(w.net_income_ltm_usd, w.net_income_fy25_usd)               AS net_income_basis_usd
    FROM v_fin_wide w
    JOIN dim_company c USING (company_id)
)
SELECT dataset, company_id, company_name, valuation_basis, business_type, listing_status,
    revenue_fy25_usd,
    market_cap_usd,
    market_data_as_of,
    revenue_fy25 / NULLIF(revenue_fy24, 0) - 1                               AS revenue_growth,
    ebitda_basis_usd / NULLIF(revenue_basis_usd, 0)                          AS ebitda_margin,
    net_income_basis_usd / NULLIF(equity_usd, 0)                             AS roe,
    CASE WHEN net_income_basis_usd > 0
         THEN market_cap_usd / net_income_basis_usd END                      AS pe,
    COALESCE(ev_reported_usd, market_cap_usd + net_debt_usd)                 AS ev_usd,
    CASE WHEN ebitda_basis_usd > 0
         THEN COALESCE(ev_reported_usd, market_cap_usd + net_debt_usd) / ebitda_basis_usd END AS ev_ebitda,
    net_debt_usd,
    CASE WHEN ebitda_basis_usd > 0 THEN net_debt_usd / ebitda_basis_usd END AS net_debt_ebitda,
    ebitda_basis_usd,
    net_income_basis_usd,
    equity_usd
FROM base;
