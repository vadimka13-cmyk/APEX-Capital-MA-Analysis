# Результаты скрининга

_Сгенерирован конвейером (2026-12-03). Методика — [`methodology.md`](methodology.md)._

![Рейтинг](figures/ranking_verified.png)

## Рейтинг на проверенных данных

| # | Компания | Fin | Str | Feas | Итог | Решение | Было (#, балл, решение) |
|---:|---|---:|---:|---:|---:|---|---|
| 1 | Wise | 4.50 | 5.00 | 4.00 | 91.0 | **ACTION** | 2, 93.0, ACTION |
| 2 | Nubank | 4.33 | 5.00 | 4.20 | 90.7 | **ACTION** | 1, 94.0, ACTION |
| 3 | Adyen | 4.25 | 5.00 | 4.20 | 90.0 | **ACTION** | 3, 92.0, ACTION |
| 4 | T-Technologies | 5.00 | 4.25 | 3.00 | 84.8 | **ACTION** | 11, 82.8, WATCH |
| 5 | PayPal | 3.25 | 5.00 | 4.20 | 82.0 | **ACTION** | 5, 88.0, ACTION |
| 5 | MercadoLibre | 3.25 | 5.00 | 4.20 | 82.0 | **ACTION** | 7, 86.0, ACTION |
| 7 | Grab | 3.75 | 4.50 | 4.00 | 81.5 | **ACTION** | 8, 85.5, ACTION |
| 8 | Nexi | 3.25 | 5.00 | 4.00 | 81.0 | **ACTION** | 9, 85.0, ACTION |
| 9 | Ozon | 3.75 | 4.25 | 4.00 | 79.8 | **WATCH** | 12, 79.8, WATCH |
| 10 | Robinhood | 3.33 | 4.50 | 4.20 | 79.2 | **WATCH** | 13, 78.5, WATCH |
| 11 | SoFi | 3.00 | 5.00 | 4.00 | 79.0 | **WATCH** | 4, 91.0, ACTION |
| 12 | NatWest | 4.00 | 3.75 | 3.80 | 77.2 | **WATCH** | 15, 75.2, WATCH |
| 13 | Sberbank | 4.67 | 4.00 | 2.20 | 76.3 | **REJECT** | 19, 69.0, WATCH |
| 14 | Revolut | 3.00 | 5.00 | 2.60 | 72.0 | **WATCH** | 10, 84.0, WATCH |
| 15 | ING | 3.33 | 3.75 | 3.80 | 71.9 | **WATCH** | 18, 69.2, REJECT |
| 16 | Deutsche Bank | 3.00 | 4.00 | 3.80 | 71.0 | **WATCH** | 16, 73.0, WATCH |
| 17 | VTB | 4.33 | 3.25 | 2.20 | 68.4 | **REJECT** | 20, 61.8, REJECT |
| 18 | Coinbase | 2.75 | 4.00 | 3.40 | 67.0 | **WATCH** | 14, 77.0, WATCH |
| 19 | Klarna | 2.33 | 4.50 | 3.20 | 66.2 | **WATCH** | 6, 87.5, ACTION |
| — | Alfa-Bank | 5.00 | 3.75 | 2.40 | — | **REJECT** | 17, 70.2, REJECT |

## Метрики, на которых построен финансовый балл

Банки и брокеры (`equity`) — ROE и P/E; остальные (`enterprise`) — маржа EBITDA, EV/EBITDA и чистый долг/EBITDA. Рост — выручка FY2025 к FY2024 в отчётной валюте.

| Компания | Тип | Рост | Маржа EBITDA | ROE | P/E | EV/EBITDA | Чистый долг/EBITDA | Баллы G/P/V/H |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Wise | enterprise | 19.2% | 45.2% | — | — | 5.7x | -4.34x | 4/5/4/5 |
| Nubank | equity | 26.8% | — | 27.3% | 13.9x | — | — | 5/5/3/— |
| Adyen | enterprise | 18.4% | 50.0% | — | — | 10.9x | -9.30x | 4/5/3/5 |
| T-Technologies | equity | 42.6% | — | 25.9% | 5.0x | — | — | 5/5/5/— |
| PayPal | enterprise | 4.3% | 19.0% | — | — | 8.2x | 0.61x | 2/3/4/4 |
| MercadoLibre | enterprise | 39.1% | 10.2% | — | — | 19.7x | 2.23x | 5/3/2/3 |
| Grab | enterprise | 20.5% | 11.2% | — | — | 17.4x | -8.59x | 5/3/2/5 |
| Nexi | enterprise | 2.1% | 53.1% | — | — | 5.3x | 2.59x | 2/5/4/2 |
| Ozon | enterprise | 62.1% | 15.7% | — | — | 7.5x | 1.32x | 5/3/4/3 |
| Robinhood | equity | 51.6% | — | 19.6% | 35.4x | — | — | 5/4/1/— |
| SoFi | equity | 35.6% | — | 6.5% | 23.5x | — | — | 5/2/2/— |
| NatWest | equity | 13.2% | — | 13.7% | 7.9x | — | — | 4/4/4/— |
| Sberbank | equity | 11.0% | — | 20.4% | 3.6x | — | — | 4/5/5/— |
| Revolut | equity | 45.2% | — | — | 42.7x | — | — | 5/—/1/— |
| ING | equity | 1.9% | — | 16.9% | 9.3x | — | — | 2/4/4/— |
| Deutsche Bank | equity | 6.6% | — | 7.6% | 8.5x | — | — | 3/2/4/— |
| VTB | equity | 19.7% | — | 18.7% | 2.9x | — | — | 4/4/5/— |
| Coinbase | enterprise | 9.4% | 5.0% | — | — | 97.3x | -7.11x | 3/2/1/5 |
| Klarna | equity | 24.8% | — | -5.3% | — | — | — | 5/1/1/— |
| Alfa-Bank | equity | — | — | 21.5% | — | — | — | —/5/—/— |

## Изменившиеся решения

![Сдвиг рейтинга](figures/rank_shift.png)

- **T-Technologies**: WATCH (#11) → ACTION (#4)
- **SoFi**: ACTION (#4) → WATCH (#11)
- **Sberbank**: WATCH (#19) → REJECT (#13)
- **ING**: REJECT (#18) → WATCH (#15)
- **Klarna**: ACTION (#6) → WATCH (#19)

## Чувствительность к весам

Места компаний при разных весах блоков Financial / Strategic / Feasibility ([`04_weight_sensitivity.sql`](../sql/analysis/04_weight_sensitivity.sql)).

| Компания | 40/35/25 | 33/33/33 | 60/25/15 | 30/30/40 | Разброс мест |
|---|---:|---:|---:|---:|---:|
| Wise | 1 | 2 | 1 | 3 | 2 |
| Nubank | 2 | 1 | 3 | 1 | 2 |
| Adyen | 3 | 3 | 4 | 2 | 2 |
| T-Technologies | 4 | 6 | 2 | 11 | 9 |
| MercadoLibre | 5 | 4 | 9 | 4 | 5 |
| PayPal | 5 | 4 | 9 | 4 | 5 |
| Grab | 7 | 6 | 6 | 7 | 1 |
| Nexi | 8 | 6 | 11 | 6 | 5 |
| Ozon | 9 | 10 | 7 | 9 | 3 |
| Robinhood | 10 | 9 | 12 | 8 | 4 |
| SoFi | 11 | 10 | 14 | 9 | 5 |
| NatWest | 12 | 12 | 8 | 12 | 4 |
| Sberbank | 13 | 14 | 5 | 15 | 10 |
| Revolut | 14 | 16 | 16 | 16 | 2 |
| ING | 15 | 13 | 15 | 13 | 2 |
| Deutsche Bank | 16 | 15 | 17 | 14 | 3 |
| VTB | 17 | 19 | 13 | 19 | 6 |
| Coinbase | 18 | 17 | 18 | 17 | 1 |
| Klarna | 19 | 18 | 19 | 18 | 1 |
