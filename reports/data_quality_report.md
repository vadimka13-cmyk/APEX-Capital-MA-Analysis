# Отчёт о качестве данных

_Сгенерирован конвейером `python -m pipeline.run` (2026-12-03). Не редактируйте вручную._

Проверки описаны в [`sql/04_quality_checks.sql`](../sql/04_quality_checks.sql): каждая — SQL-запрос, который возвращает строки-нарушения. `fail` — критичные и существенные проблемы, `warn` — мелкие.

| Проверка | Серьёзность | Категория | Что проверяется | Нарушений | Статус |
|---|---|---|---|---:|---|
| DQ01 | critical | identity | Идентификатор компании содержит не-ASCII символы (кириллица вместо латиницы) | 60 | fail |
| DQ02 | major | identity | Одна компания названа по-разному на разных листах | 7 | fail |
| DQ03 | critical | formula | Ошибки формул Excel (#VALUE! и т. п.) в кэшированных значениях | 6 | fail |
| DQ04 | critical | units | EBITDA больше выручки: перепутаны единицы (млн/млрд) или валюта | 1 | fail |
| DQ05 | major | methodology | Для банков указаны EBITDA, долг или EV-оценка (показатели не применимы к банкам) | 12 | fail |
| DQ06 | major | consistency | Статус листинга противоречит между листами | 1 | fail |
| DQ07 | major | consistency | Оценка доступности данных противоречит между листами | 1 | fail |
| DQ08 | minor | precision | Приблизительные значения (≈) в числовых полях | 19 | warn |
| DQ09 | critical | methodology | Оценка по шкале EV/EBITDA, а в ячейке EV/Revenue | 14 | fail |
| DQ10 | major | lineage | Итоговая таблица не связана с листами скоринга: значения вбиты вручную и расходятся | 0 | pass |
| DQ11 | major | units | Исторические данные модели: подпись единиц не совпадает с валютой отчётности | 2 | fail |
| DQ12 | major | consistency | Выручка 2025 в модели и в Financial Data расходится более чем на 5% | 2 | fail |
| DQ13 | minor | sign | Расходная статья с положительным знаком | 1 | warn |
| DQ14 | major | accuracy | Показатель отчётности в файле расходится с проверенным более чем на 25% (ошибка или другое определение) | 6 | fail |
| DQ15 | major | reference | Строки в карантине: валюта отсутствует в справочнике или id не совпадает с именем | 1 | fail |
| DQ16 | major | completeness | В проверенном наборе не хватает показателей для полного скоринга | 2 | fail |
| DQ17 | minor | master_data | Атрибуты в исходнике расходятся со справочником компаний | 3 | warn |
| DQ18 | info | freshness | Рыночные данные старше 60 дней на дату самого свежего снимка | 5 | warn |

## Детали по проверкам

### DQ01 — Идентификатор компании содержит не-ASCII символы (кириллица вместо латиницы)

- company_id_raw = 'С007': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R10`
- company_id_raw = 'С008': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R11`
- company_id_raw = 'С009': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R12`
- company_id_raw = 'С010': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R13`
- company_id_raw = 'С011': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R14`
- company_id_raw = 'С012': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R15`
- company_id_raw = 'С013': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R16`
- company_id_raw = 'С014': первый символ U+0421 `01_Deal_Universe.xlsx!Data Quality!R17`
- … и ещё 52 (полный список: `data/processed/dq_issues.csv`)

### DQ02 — Одна компания названа по-разному на разных листах

- T-Technologies: на листе: 'T-Bank', в справочнике: 'T-Technologies' `01_Deal_Universe.xlsx!Data Quality!R5`
- Coinbase: на листе: 'CoinBase', в справочнике: 'Coinbase' `01_Deal_Universe.xlsx!Financial Data!R12`
- Coinbase: на листе: 'CoinBase', в справочнике: 'Coinbase' `01_Deal_Universe.xlsx!Financial Scoring!R12`
- MercadoLibre: на листе: 'Mercado Pago', в справочнике: 'MercadoLibre' `01_Deal_Universe.xlsx!Data Quality!R21`
- MercadoLibre: на листе: 'MercadoLibre (Mercado Pago)', в справочнике: 'MercadoLibre' `01_Deal_Universe.xlsx!Deal Universe!R23`
- MercadoLibre: на листе: 'MercadoLibre (Mercado Pago)', в справочнике: 'MercadoLibre' `01_Deal_Universe.xlsx!Financial Data!R21`
- MercadoLibre: на листе: 'MercadoLibre (Mercado Pago)', в справочнике: 'MercadoLibre' `01_Deal_Universe.xlsx!Financial Scoring!R21`

### DQ03 — Ошибки формул Excel (#VALUE! и т. п.) в кэшированных значениях

- NatWest: enterprise_value = #VALUE! `01_Deal_Universe.xlsx!Financial Data!R15`
- ING: enterprise_value = #VALUE! `01_Deal_Universe.xlsx!Financial Data!R18`
- Deutsche Bank: enterprise_value = #VALUE! `01_Deal_Universe.xlsx!Financial Data!R20`
- Sberbank: enterprise_value = #VALUE! `01_Deal_Universe.xlsx!Financial Data!R4`
- VTB: enterprise_value = #VALUE! `01_Deal_Universe.xlsx!Financial Data!R6`
- Alfa-Bank: enterprise_value = #VALUE! `01_Deal_Universe.xlsx!Financial Data!R7`

### DQ04 — EBITDA больше выручки: перепутаны единицы (млн/млрд) или валюта

- Wise: EBITDA 420000 млн против выручки 1200 млн (маржа 35000%) `01_Deal_Universe.xlsx!Financial Data!R13`

### DQ05 — Для банков указаны EBITDA, долг или EV-оценка (показатели не применимы к банкам)

- Sberbank: тип: bank; valuation_type = P/B, P/E; EBITDA = 4089 `01_Deal_Universe.xlsx!Financial Data!R4`
- T-Technologies: тип: bank; valuation_type = P/B, P/E; EBITDA = 1030 `01_Deal_Universe.xlsx!Financial Data!R5`
- VTB: тип: bank; valuation_type = P/B, P/E; EBITDA = 575 `01_Deal_Universe.xlsx!Financial Data!R6`
- Alfa-Bank: тип: bank; valuation_type = P/B, P/E; EBITDA = 646 `01_Deal_Universe.xlsx!Financial Data!R7`
- SoFi: тип: bank; valuation_type = EV-based; EBITDA = 1.054 `01_Deal_Universe.xlsx!Financial Data!R10`
- Robinhood: тип: broker; valuation_type = P/E / EV-based; EBITDA = 2.52 `01_Deal_Universe.xlsx!Financial Data!R11`
- Revolut: тип: bank; valuation_type = P/E, P/B; EBITDA = 1.924 `01_Deal_Universe.xlsx!Financial Data!R14`
- NatWest: тип: bank; valuation_type = P/B, P/E; EBITDA = 8.86 `01_Deal_Universe.xlsx!Financial Data!R15`
- … и ещё 4 (полный список: `data/processed/dq_issues.csv`)

### DQ06 — Статус листинга противоречит между листами

- Klarna: Deal Universe: Public; Data Quality: «Private company with less standardized data» `01_Deal_Universe.xlsx!Data Quality!R17`

### DQ07 — Оценка доступности данных противоречит между листами

- Nubank: Financial Data: Low; Data Quality: полнота 1, надёжность High `01_Deal_Universe.xlsx!Financial Data!R22`

### DQ08 — Приблизительные значения (≈) в числовых полях

- Ozon: debt = ≈4.5, cash = ≈2.5 `01_Deal_Universe.xlsx!Deal Universe!R10`
- PayPal: debt = ≈10, cash = ≈10.4 `01_Deal_Universe.xlsx!Deal Universe!R11`
- SoFi: debt = ≈4, cash = ≈3 `01_Deal_Universe.xlsx!Deal Universe!R12`
- Robinhood: debt = ≈0, cash = ≈4.3 `01_Deal_Universe.xlsx!Deal Universe!R13`
- Coinbase: debt = ≈7, cash = ≈11 `01_Deal_Universe.xlsx!Deal Universe!R14`
- Wise: debt = ≈0.5, cash = ≈13 `01_Deal_Universe.xlsx!Deal Universe!R15`
- Revolut: debt = n/a, cash = ≈50 `01_Deal_Universe.xlsx!Deal Universe!R16`
- NatWest: debt = ≈60, cash = ≈75 `01_Deal_Universe.xlsx!Deal Universe!R17`
- … и ещё 11 (полный список: `data/processed/dq_issues.csv`)

### DQ09 — Оценка по шкале EV/EBITDA, а в ячейке EV/Revenue

- T-Technologies: valuation_metric = 0.52; EV/Revenue = 0.52; балл 5 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R5`
- Ozon: valuation_metric = 0.98; EV/Revenue = 0.98; балл 5 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R8`
- PayPal: valuation_metric = 1.60; EV/Revenue = 1.60; балл 5 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R9`
- SoFi: valuation_metric = 6.65; EV/Revenue = 6.65; балл 4 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R10`
- Robinhood: valuation_metric = 21.44; EV/Revenue = 21.44; балл 1 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R11`
- Coinbase: valuation_metric = 9.47; EV/Revenue = 9.47; балл 4 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R12`
- Wise: valuation_metric = 0.98; EV/Revenue = 0.98; балл 5 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R13`
- Revolut: valuation_metric = 12.89; EV/Revenue = 12.89; балл 3 по шкале EV/EBITDA `01_Deal_Universe.xlsx!Financial Scoring!R14`
- … и ещё 6 (полный список: `data/processed/dq_issues.csv`)

### DQ11 — Исторические данные модели: подпись единиц не совпадает с валютой отчётности

- MercadoLibre: лист подписан «In EUR bn», компания отчитывается в USD `02_Financial_Model_Valuation.xlsx!Historical Financials!R39`
- Nubank: лист подписан «In EUR bn», компания отчитывается в USD `02_Financial_Model_Valuation.xlsx!Historical Financials!R10`

### DQ12 — Выручка 2025 в модели и в Financial Data расходится более чем на 5%

- MercadoLibre: модель: 25.569; Financial Data: 28.9 (-12%) `02_Financial_Model_Valuation.xlsx!Historical Financials!R39`
- Nubank: модель: 13.96; Financial Data: 16.3 (-14%) `02_Financial_Model_Valuation.xlsx!Historical Financials!R5`

### DQ13 — Расходная статья с положительным знаком

- Adyen: Adyen 2024A: Operating Expenses = 0.87 `02_Financial_Model_Valuation.xlsx!Historical Financials!R27`

### DQ14 — Показатель отчётности в файле расходится с проверенным более чем на 25% (ошибка или другое определение)

- T-Technologies: revenue FY2024: файл 12298 млн USD, отчётность 6941 млн USD (+77%) `01_Deal_Universe.xlsx!Financial Data!R5`
- T-Technologies: revenue FY2025: файл 18331 млн USD, отчётность 9896 млн USD (+85%) `01_Deal_Universe.xlsx!Financial Data!R5`
- Wise: revenue FY2024: файл 1418 млн USD, отчётность 2099 млн USD (-32%) `01_Deal_Universe.xlsx!Financial Data!R13`
- Wise: revenue FY2025: файл 1621 млн USD, отчётность 2503 млн USD (-35%) `01_Deal_Universe.xlsx!Financial Data!R13`
- Nubank: revenue FY2024: файл 11240 млн USD, отчётность 5513 млн USD (+104%) `01_Deal_Universe.xlsx!Financial Data!R22`
- Nubank: revenue FY2025: файл 16300 млн USD, отчётность 6991 млн USD (+133%) `01_Deal_Universe.xlsx!Financial Data!R22`

### DQ15 — Строки в карантине: валюта отсутствует в справочнике или id не совпадает с именем

- Klarna: валюта отсутствует в справочнике курсов — строка в карантине (currency = SEK bn) `01_Deal_Universe.xlsx!Financial Data!R17`

### DQ16 — В проверенном наборе не хватает показателей для полного скоринга

- Alfa-Bank: использовано подпоказателей: 1 из 3
- Revolut: использовано подпоказателей: 2 из 3

### DQ17 — Атрибуты в исходнике расходятся со справочником компаний

- Ozon: биржа: Moscow Exchange* → Moscow Exchange; `01_Deal_Universe.xlsx!Deal Universe!R10`
- Wise: биржа: London Stock Exchange → Nasdaq; тикер: WISE → WSE `01_Deal_Universe.xlsx!Deal Universe!R15`
- Grab: регион: Southern Asia → Southeast Asia; `01_Deal_Universe.xlsx!Deal Universe!R25`

### DQ18 — Рыночные данные старше 60 дней на дату самого свежего снимка

- Sberbank: market_cap на 2026-09-21 (investfunds.ru)
- T-Technologies: market_cap на 2025-12-31 (investfuture.ru)
- VTB: market_cap на 2025-12-31 (investfuture.ru)
- Ozon: market_cap на 2025-12-31 (investfuture.ru)
- Revolut: market_cap на 2025-12-31 (AJ Bell / PA)

## Журнал преобразований (staging → core)

| Правило | Строк |
|---|---:|
| normalize_company_id: кириллица → латиница | 20 |
| валюта отсутствует в справочнике курсов — строка в карантине | 1 |
