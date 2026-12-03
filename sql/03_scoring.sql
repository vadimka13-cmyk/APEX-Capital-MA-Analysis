-- =====================================================================
-- Скоринг целей (методология v2). Шкалы 1–5, веса исходного кейса:
--   Composite = (Financial·0.40 + Strategic·0.35 + Feasibility·0.25) · 20
-- Отличия от исходного файла (подробно — reports/methodology.md):
--   1. Банки и брокеры оцениваются через ROE и P/E, а не EBITDA и EV.
--   2. Оценка «дешевизны» — по EV/EBITDA (исходник ошибочно подставлял
--      EV/Revenue в шкалу для EV/EBITDA).
--   3. Неприменимые показатели исключаются из среднего, а не заменяются
--      нейтральной «3»; при < 2 подпоказателях итог не считается.
-- Решение: REJECT, если Feasibility < 2.5 или итог < 65; ACTION — итог ≥ 80
-- и Feasibility ≥ 3; иначе WATCH.
-- =====================================================================

DROP VIEW IF EXISTS v_financial_subscores;
CREATE VIEW v_financial_subscores AS
SELECT m.dataset, m.company_id, m.company_name, m.valuation_basis,
    m.revenue_growth, m.ebitda_margin, m.roe, m.pe, m.ev_ebitda, m.net_debt_ebitda, m.net_debt_usd,
    -- рост выручки
    CASE WHEN m.revenue_growth IS NULL THEN NULL
         WHEN m.revenue_growth <  0    THEN 1
         WHEN m.revenue_growth <  0.05 THEN 2
         WHEN m.revenue_growth <  0.10 THEN 3
         WHEN m.revenue_growth <  0.20 THEN 4
         ELSE 5 END                                                     AS growth_score,
    -- рентабельность: маржа EBITDA (enterprise) или ROE (equity)
    CASE WHEN m.valuation_basis = 'enterprise' THEN
            CASE WHEN m.ebitda_margin IS NULL THEN NULL
                 WHEN m.ebitda_margin <  0    THEN 1
                 WHEN m.ebitda_margin <  0.10 THEN 2
                 WHEN m.ebitda_margin <  0.20 THEN 3
                 WHEN m.ebitda_margin <  0.40 THEN 4
                 ELSE 5 END
         ELSE
            CASE WHEN m.roe IS NULL THEN NULL
                 WHEN m.roe <  0    THEN 1
                 WHEN m.roe <  0.08 THEN 2
                 WHEN m.roe <  0.12 THEN 3
                 WHEN m.roe <  0.20 THEN 4
                 ELSE 5 END
    END                                                                 AS profitability_score,
    -- оценка: EV/EBITDA или P/E; убыточность — минимальный балл
    CASE WHEN m.valuation_basis = 'enterprise' THEN
            CASE WHEN m.ebitda_margin IS NOT NULL AND m.ebitda_margin <= 0 THEN 1
                 WHEN m.ev_ebitda IS NULL THEN NULL
                 WHEN m.ev_ebitda > 20 THEN 1
                 WHEN m.ev_ebitda > 15 THEN 2
                 WHEN m.ev_ebitda > 10 THEN 3
                 WHEN m.ev_ebitda >  5 THEN 4
                 ELSE 5 END
         ELSE
            CASE WHEN m.market_cap_usd IS NULL THEN NULL
                 WHEN m.pe IS NULL THEN 1                -- есть капитализация, но убыток
                 WHEN m.pe > 25 THEN 1
                 WHEN m.pe > 15 THEN 2
                 WHEN m.pe > 10 THEN 3
                 WHEN m.pe >  5 THEN 4
                 ELSE 5 END
    END                                                                 AS valuation_score,
    -- финансовая устойчивость: чистый долг / EBITDA (для банков не применимо)
    CASE WHEN m.valuation_basis <> 'enterprise' THEN NULL
         WHEN m.net_debt_usd IS NULL THEN NULL
         WHEN m.net_debt_usd <= 0 THEN 5
         WHEN m.net_debt_ebitda IS NULL THEN 1            -- долг есть, EBITDA ≤ 0
         WHEN m.net_debt_ebitda < 1   THEN 4
         WHEN m.net_debt_ebitda < 2.5 THEN 3
         WHEN m.net_debt_ebitda < 4   THEN 2
         ELSE 1 END                                                     AS health_score
FROM v_metrics m
WHERE m.dataset = 'verified';   -- скоринг строится только по проверенным данным

DROP VIEW IF EXISTS v_qualitative;
CREATE VIEW v_qualitative AS
SELECT company_id,
    AVG(CASE WHEN block = 'strategic'   THEN score END) AS strategic_score,
    AVG(CASE WHEN block = 'transaction' THEN score END) AS feasibility_score
FROM fact_qualitative_score
GROUP BY company_id;

DROP VIEW IF EXISTS v_scores;
CREATE VIEW v_scores AS
WITH fin AS (
    SELECT s.*,
        (COALESCE(growth_score,0) + COALESCE(profitability_score,0)
         + COALESCE(valuation_score,0) + COALESCE(health_score,0)) * 1.0
        / NULLIF((growth_score IS NOT NULL) + (profitability_score IS NOT NULL)
                 + (valuation_score IS NOT NULL) + (health_score IS NOT NULL), 0) AS financial_score,
        (growth_score IS NOT NULL) + (profitability_score IS NOT NULL)
         + (valuation_score IS NOT NULL) + (health_score IS NOT NULL)            AS subscores_used
    FROM v_financial_subscores s
), comp AS (
    SELECT fin.*, q.strategic_score, q.feasibility_score,
        -- меньше двух финансовых подпоказателей — финансовый балл ненадёжен, итог не считаем
        CASE WHEN fin.subscores_used >= 2
             THEN (fin.financial_score * 0.40 + q.strategic_score * 0.35 + q.feasibility_score * 0.25) * 20
        END AS composite
    FROM fin JOIN v_qualitative q USING (company_id)
)
SELECT comp.*,
    CASE WHEN composite IS NOT NULL THEN RANK() OVER (ORDER BY composite IS NULL, composite DESC) END AS rank,
    CASE WHEN feasibility_score < 2.5                       THEN 'REJECT'   -- сделка практически невозможна
         WHEN composite IS NULL                             THEN 'NO_DATA'
         WHEN composite >= 80 AND feasibility_score >= 3.0 THEN 'ACTION'
         WHEN composite <  65                               THEN 'REJECT'
         ELSE 'WATCH' END                                       AS decision
FROM comp;
