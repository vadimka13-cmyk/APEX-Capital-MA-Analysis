-- Сводка качества данных: нарушения по серьёзности и категориям,
-- и компании, по которым больше всего вопросов.
SELECT 'по серьёзности' AS view, severity AS key, COUNT(DISTINCT c.check_id) AS checks, SUM(c.violations) AS violations
FROM dq_check c WHERE c.status <> 'pass' GROUP BY severity
UNION ALL
SELECT 'по категории', category, COUNT(*), SUM(violations)
FROM dq_check WHERE status <> 'pass' GROUP BY category
ORDER BY view, violations DESC;

-- Топ компаний по числу проблем (без технической DQ01, которая касается всех)
SELECT d.company_name, COUNT(*) AS issues, GROUP_CONCAT(DISTINCT i.check_id) AS checks
FROM dq_issue i JOIN dim_company d USING (company_id)
WHERE i.check_id <> 'DQ01'
GROUP BY d.company_name
ORDER BY issues DESC
LIMIT 10;
