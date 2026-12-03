-- Как изменился рейтинг после очистки данных и новой методики:
-- исходный файл против проверенных данных. Сортировка по модулю сдвига.
WITH new AS (
    SELECT company_id, company_name, rank AS new_rank, ROUND(composite, 1) AS new_score, decision AS new_decision,
           growth_score, profitability_score, valuation_score, health_score
    FROM v_scores
)
SELECT n.company_name,
       o.original_rank,
       n.new_rank,
       o.original_rank - n.new_rank                       AS places_gained,
       o.total_score                                      AS original_score,
       n.new_score,
       o.decision                                         AS original_decision,
       n.new_decision,
       CASE WHEN o.decision <> n.new_decision THEN 'изменилось' ELSE '' END AS decision_changed
FROM new n
JOIN fact_original_selection o USING (company_id)
ORDER BY ABS(COALESCE(o.original_rank - n.new_rank, 99)) DESC, n.new_rank;
