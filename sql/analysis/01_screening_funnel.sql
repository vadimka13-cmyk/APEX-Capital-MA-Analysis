-- Воронка скрининга: сколько компаний на каждом решении, в разрезе типа бизнеса и региона.
SELECT s.decision,
       COUNT(*)                                             AS companies,
       GROUP_CONCAT(s.company_name, ', ')                   AS names,
       ROUND(AVG(s.composite), 1)                           AS avg_composite,
       SUM(c.business_type = 'bank')                        AS banks,
       SUM(c.business_type IN ('payments', 'platform'))     AS payments_and_platforms,
       SUM(c.region IN ('Western Europe', 'Southern Europe')) AS europe
FROM v_scores s
JOIN dim_company c USING (company_id)
GROUP BY s.decision
ORDER BY CASE s.decision WHEN 'ACTION' THEN 1 WHEN 'WATCH' THEN 2 WHEN 'REJECT' THEN 3 ELSE 4 END;
