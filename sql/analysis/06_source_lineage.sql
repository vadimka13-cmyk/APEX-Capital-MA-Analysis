-- Происхождение проверенных данных: доля цифр из отчётности компаний,
-- агрегаторов и других источников, а также самые старые рыночные данные.
SELECT source,
       COUNT(*)                                              AS values_count,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)    AS share_pct,
       COUNT(DISTINCT company_id)                            AS companies,
       MIN(as_of)                                            AS oldest_as_of,
       MAX(as_of)                                            AS newest_as_of
FROM fact_financials
WHERE dataset = 'verified'
GROUP BY source
ORDER BY values_count DESC;
