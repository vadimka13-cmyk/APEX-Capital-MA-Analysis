-- =====================================================================
-- Проверки качества данных.
-- Формат: строка-заголовок
--   -- @check <ID> | <severity> | <category> | <описание>
-- и один SELECT, который возвращает НАРУШЕНИЯ с колонками
--   company_id, source_ref, detail
-- Пустой результат = проверка пройдена. Запускает pipeline/quality.py;
-- любой запрос можно выполнить вручную в DB Browser for SQLite.
-- severity: critical — искажает итог; major — требует решения аналитика;
--           minor — косметика; info — к сведению.
-- =====================================================================

-- @check DQ01 | critical | identity | Идентификатор компании содержит не-ASCII символы (кириллица вместо латиницы)
SELECT NULL AS company_id, source_ref,
       'company_id_raw = ''' || company_id_raw || ''': первый символ U+' || printf('%04X', unicode(company_id_raw)) AS detail
FROM (SELECT source_ref, company_id_raw FROM stg_deal_universe
      UNION ALL SELECT source_ref, company_id_raw FROM stg_financial_data
      UNION ALL SELECT source_ref, company_id_raw FROM stg_data_quality_sheet)
WHERE company_id_raw GLOB '*[^ -~]*';

-- @check DQ02 | major | identity | Одна компания названа по-разному на разных листах
SELECT a.company_id, s.source_ref,
       'на листе: ''' || s.name || ''', в справочнике: ''' || c.company_name || '''' AS detail
FROM (SELECT source_ref, company_name_raw AS name FROM stg_deal_universe
      UNION ALL SELECT source_ref, company_name_raw FROM stg_financial_data
      UNION ALL SELECT source_ref, company_name_raw FROM stg_data_quality_sheet
      UNION ALL SELECT source_ref, company_name_raw FROM stg_financial_scoring
      UNION ALL SELECT source_ref, company_name_raw FROM stg_target_selection) s
JOIN dim_company_alias a ON a.alias = lower(s.name)
JOIN dim_company c ON c.company_id = a.company_id
WHERE s.name <> c.company_name;

-- @check DQ03 | critical | formula | Ошибки формул Excel (#VALUE! и т. п.) в кэшированных значениях
SELECT NULL, source_ref, company_name_raw || ': enterprise_value = ' || enterprise_value
FROM stg_financial_data
WHERE enterprise_value LIKE '#%';

-- @check DQ04 | critical | units | EBITDA больше выручки: перепутаны единицы (млн/млрд) или валюта
SELECT r.company_id, e.source_url,
       printf('EBITDA %.0f млн против выручки %.0f млн (маржа %.0f%%)', e.value, r.value, 100.0 * e.value / r.value)
FROM fact_financials e
JOIN fact_financials r ON r.dataset = e.dataset AND r.company_id = e.company_id
                      AND r.metric = 'revenue' AND r.period = e.period
WHERE e.dataset = 'raw' AND e.metric = 'ebitda' AND e.value > r.value;

-- @check DQ05 | major | methodology | Для банков указаны EBITDA, долг или EV-оценка (показатели не применимы к банкам)
SELECT c.company_id, s.source_ref,
       'тип: ' || c.business_type || '; valuation_type = ' || COALESCE(s.valuation_type, '—')
       || '; EBITDA = ' || COALESCE(s.ebitda, '—')
FROM stg_financial_data s
JOIN dim_company_alias a ON a.alias = lower(s.company_name_raw)
JOIN dim_company c ON c.company_id = a.company_id
WHERE c.valuation_basis = 'equity'
  AND (s.ebitda IS NOT NULL OR s.valuation_type LIKE '%EV%');

-- @check DQ06 | major | consistency | Статус листинга противоречит между листами
SELECT a.company_id, q.source_ref,
       'Deal Universe: ' || u.listing_status || '; Data Quality: «' || q.comment || '»'
FROM stg_data_quality_sheet q
JOIN dim_company_alias a ON a.alias = lower(q.company_name_raw)
JOIN stg_deal_universe u ON lower(u.company_name_raw) IN
     (SELECT alias FROM dim_company_alias WHERE company_id = a.company_id)
WHERE q.comment LIKE '%Private company%' AND u.listing_status = 'Public';

-- @check DQ07 | major | consistency | Оценка доступности данных противоречит между листами
SELECT a.company_id, f.source_ref,
       'Financial Data: ' || f.data_availability || '; Data Quality: полнота ' || q.completeness
       || ', надёжность ' || q.reliability
FROM stg_financial_data f
JOIN dim_company_alias a ON a.alias = lower(f.company_name_raw)
JOIN stg_data_quality_sheet q ON lower(q.company_name_raw) IN
     (SELECT alias FROM dim_company_alias WHERE company_id = a.company_id)
WHERE (f.data_availability = 'Low' AND CAST(q.completeness AS REAL) >= 0.9)
   OR (f.data_availability = 'High' AND CAST(q.completeness AS REAL) < 0.8);

-- @check DQ08 | minor | precision | Приблизительные значения (≈) в числовых полях
SELECT NULL, source_ref, company_name_raw || ': debt = ' || COALESCE(debt_raw, '—') || ', cash = ' || COALESCE(cash_raw, '—')
FROM stg_deal_universe
WHERE debt_raw LIKE '≈%' OR cash_raw LIKE '≈%';

-- @check DQ09 | critical | methodology | Оценка по шкале EV/EBITDA, а в ячейке EV/Revenue
SELECT a.company_id, sc.source_ref,
       printf('valuation_metric = %.2f; EV/Revenue = %.2f; балл %s по шкале EV/EBITDA',
              CAST(sc.valuation_metric AS REAL),
              (CAST(f.market_cap AS REAL) + CAST(f.total_debt AS REAL) - CAST(f.cash AS REAL)) / CAST(f.revenue_2025 AS REAL),
              sc.valuation_score)
FROM stg_financial_scoring sc
JOIN dim_company_alias a ON a.alias = lower(sc.company_name_raw)
JOIN stg_financial_data f ON lower(f.company_name_raw) IN
     (SELECT alias FROM dim_company_alias WHERE company_id = a.company_id)
WHERE f.total_debt GLOB '[0-9]*' AND sc.valuation_metric GLOB '[0-9]*'
  AND abs(CAST(sc.valuation_metric AS REAL)
          - (CAST(f.market_cap AS REAL) + CAST(f.total_debt AS REAL) - CAST(f.cash AS REAL)) / CAST(f.revenue_2025 AS REAL)) < 0.05;

-- @check DQ10 | major | lineage | Итоговая таблица не связана с листами скоринга: значения вбиты вручную и расходятся
SELECT o.company_id, t.source_ref,
       printf('Target Selection: Financial %.2f; Financial Scoring: %.2f', o.financial, CAST(sc.financial_score AS REAL))
FROM fact_original_selection o
JOIN stg_target_selection t ON lower(t.company_name_raw) IN (SELECT alias FROM dim_company_alias WHERE company_id = o.company_id)
JOIN stg_financial_scoring sc ON lower(sc.company_name_raw) IN (SELECT alias FROM dim_company_alias WHERE company_id = o.company_id)
WHERE abs(o.financial - CAST(sc.financial_score AS REAL)) > 0.001
UNION ALL
SELECT o.company_id, NULL,
       printf('Target Selection: Strategic %.2f / Feasibility %.2f; листы скоринга: %.2f / %.2f',
              o.strategic, o.feasibility, q.strategic_score, q.feasibility_score)
FROM fact_original_selection o JOIN v_qualitative q USING (company_id)
WHERE abs(o.strategic - q.strategic_score) > 0.001 OR abs(o.feasibility - q.feasibility_score) > 0.001;

-- @check DQ11 | major | units | Исторические данные модели: подпись единиц не совпадает с валютой отчётности
SELECT c.company_id, MIN(h.source_ref),
       'лист подписан «' || h.unit_label_raw || '», компания отчитывается в ' || c.reporting_currency
FROM stg_model_historicals h
JOIN dim_company_alias a ON a.alias = lower(h.company_raw)
JOIN dim_company c ON c.company_id = a.company_id
WHERE h.unit_label_raw NOT LIKE '%' || c.reporting_currency || '%'
GROUP BY c.company_id;

-- @check DQ12 | major | consistency | Выручка 2025 в модели и в Financial Data расходится более чем на 5%
SELECT a.company_id, h.source_ref,
       printf('модель: %s; Financial Data: %s (%+.0f%%)', h.value_raw, f.revenue_2025,
              100.0 * (CAST(h.value_raw AS REAL) / CAST(f.revenue_2025 AS REAL) - 1))
FROM stg_model_historicals h
JOIN dim_company_alias a ON a.alias = lower(h.company_raw)
JOIN stg_financial_data f ON lower(f.company_name_raw) IN (SELECT alias FROM dim_company_alias WHERE company_id = a.company_id)
WHERE h.metric = 'Revenue' AND h.period = '2025A'
  AND abs(CAST(h.value_raw AS REAL) / CAST(f.revenue_2025 AS REAL) - 1) > 0.05;

-- @check DQ13 | minor | sign | Расходная статья с положительным знаком
SELECT a.company_id, source_ref, company_raw || ' ' || period || ': ' || metric || ' = ' || value_raw
FROM stg_model_historicals h
JOIN dim_company_alias a ON a.alias = lower(h.company_raw)
WHERE metric IN ('COGS', 'Operating Expenses', 'Taxes') AND CAST(value_raw AS REAL) > 0;

-- @check DQ14 | major | accuracy | Показатель отчётности в файле расходится с проверенным более чем на 25% (ошибка или другое определение)
SELECT r.company_id, r.source_url,
       printf('%s %s: файл %.0f млн USD, отчётность %.0f млн USD (%+.0f%%)', r.metric, r.period,
              r.value_usd, v.value_usd, 100.0 * (r.value_usd / v.value_usd - 1))
FROM v_fin_usd r
JOIN v_fin_usd v ON v.company_id = r.company_id AND v.metric = r.metric AND v.period = r.period
WHERE r.dataset = 'raw' AND v.dataset = 'verified'
  AND r.metric IN ('revenue', 'ebitda') AND v.value_usd <> 0
  AND abs(r.value_usd / v.value_usd - 1) > 0.25;

-- @check DQ15 | major | reference | Строки в карантине: валюта отсутствует в справочнике или id не совпадает с именем
SELECT company_id, source_ref, rule || ' (' || field || ' = ' || COALESCE(before, '—') || ')'
FROM etl_transform_log
WHERE rule LIKE '%карантин%' OR rule LIKE '%отброшена%';

-- @check DQ16 | major | completeness | В проверенном наборе не хватает показателей для полного скоринга
SELECT company_id, NULL,
       'использовано подпоказателей: ' || subscores_used || ' из ' ||
       CASE valuation_basis WHEN 'enterprise' THEN 4 ELSE 3 END
FROM v_scores
WHERE dataset = 'verified'
  AND subscores_used < CASE valuation_basis WHEN 'enterprise' THEN 4 ELSE 3 END;

-- @check DQ17 | minor | master_data | Атрибуты в исходнике расходятся со справочником компаний
SELECT c.company_id, u.source_ref,
       trim(CASE WHEN u.region <> c.region THEN 'регион: ' || u.region || ' → ' || c.region || '; ' ELSE '' END
         || CASE WHEN COALESCE(u.exchange, '-') <> COALESCE(c.exchange, '-') AND c.listing_status = 'public'
                 THEN 'биржа: ' || COALESCE(u.exchange, '—') || ' → ' || c.exchange || '; ' ELSE '' END
         || CASE WHEN COALESCE(u.ticker, '-') <> COALESCE(c.ticker, '-') AND c.listing_status = 'public'
                 THEN 'тикер: ' || COALESCE(u.ticker, '—') || ' → ' || c.ticker ELSE '' END)
FROM stg_deal_universe u
JOIN dim_company_alias a ON a.alias = lower(u.company_name_raw)
JOIN dim_company c ON c.company_id = a.company_id
WHERE u.region <> c.region
   OR (c.listing_status = 'public' AND (COALESCE(u.exchange, '-') <> COALESCE(c.exchange, '-')
                                        OR COALESCE(u.ticker, '-') <> COALESCE(c.ticker, '-')));

-- @check DQ18 | info | freshness | Рыночные данные старше 60 дней на дату самого свежего снимка
SELECT company_id, NULL,
       'market_cap на ' || as_of || ' (' || source || ')'
FROM fact_financials
WHERE dataset = 'verified' AND metric = 'market_cap' AND period = 'POINT'
  AND julianday((SELECT MAX(as_of) FROM fact_financials WHERE dataset = 'verified' AND metric = 'market_cap'))
      - julianday(as_of) > 60;
