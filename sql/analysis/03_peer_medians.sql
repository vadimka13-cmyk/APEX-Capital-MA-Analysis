-- Медианы ключевых метрик по типу бизнеса (в SQLite нет MEDIAN — считаем через оконные функции).
WITH m AS (
    SELECT c.business_type, v.company_name, v.revenue_growth, v.roe, v.pe, v.ebitda_margin, v.ev_ebitda
    FROM v_metrics v JOIN dim_company c USING (company_id)
    WHERE v.dataset = 'verified'
),
long AS (
    SELECT business_type, 'revenue_growth' AS metric, revenue_growth AS value FROM m WHERE revenue_growth IS NOT NULL
    UNION ALL SELECT business_type, 'roe', roe FROM m WHERE roe IS NOT NULL
    UNION ALL SELECT business_type, 'pe', pe FROM m WHERE pe IS NOT NULL
    UNION ALL SELECT business_type, 'ebitda_margin', ebitda_margin FROM m WHERE ebitda_margin IS NOT NULL
    UNION ALL SELECT business_type, 'ev_ebitda', ev_ebitda FROM m WHERE ev_ebitda IS NOT NULL
),
ranked AS (
    SELECT business_type, metric, value,
           ROW_NUMBER() OVER (PARTITION BY business_type, metric ORDER BY value) AS rn,
           COUNT(*)     OVER (PARTITION BY business_type, metric)                AS n
    FROM long
)
SELECT business_type, metric, n AS companies, ROUND(AVG(value), 3) AS median
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY business_type, metric
ORDER BY business_type, metric;
