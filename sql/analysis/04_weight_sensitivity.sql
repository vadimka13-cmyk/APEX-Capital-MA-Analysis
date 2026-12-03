-- Чувствительность рейтинга к весам блоков. Если компания держится в топ-5
-- при всех схемах, вывод не зависит от субъективного выбора весов.
WITH schemes(scheme, w_fin, w_str, w_fea) AS (
    VALUES ('base 40/35/25', 0.40, 0.35, 0.25),
           ('equal 33/33/33', 1.0/3, 1.0/3, 1.0/3),
           ('financial 60/25/15', 0.60, 0.25, 0.15),
           ('feasibility 30/30/40', 0.30, 0.30, 0.40)
),
scored AS (
    SELECT sc.scheme, s.company_name,
           (s.financial_score * sc.w_fin + s.strategic_score * sc.w_str + s.feasibility_score * sc.w_fea) * 20 AS score
    FROM v_scores s CROSS JOIN schemes sc
    WHERE s.composite IS NOT NULL
),
ranked AS (
    SELECT scheme, company_name, score,
           RANK() OVER (PARTITION BY scheme ORDER BY score DESC) AS rnk
    FROM scored
)
SELECT company_name,
       MAX(CASE WHEN scheme = 'base 40/35/25'        THEN rnk END) AS base,
       MAX(CASE WHEN scheme = 'equal 33/33/33'       THEN rnk END) AS equal,
       MAX(CASE WHEN scheme = 'financial 60/25/15'   THEN rnk END) AS financial_heavy,
       MAX(CASE WHEN scheme = 'feasibility 30/30/40' THEN rnk END) AS feasibility_heavy,
       MAX(rnk) - MIN(rnk)                                         AS rank_range,
       CASE WHEN MAX(rnk) <= 5 THEN 'устойчиво в топ-5' ELSE '' END AS robust_top5
FROM ranked
GROUP BY company_name
ORDER BY base;
