# Отчёт авторынка Узбекистана — kottabolla.uz

- **Обновлено (UTC)**: `2026-12-05T01:44:48.164820+00:00`
- **Курсы ЦБ РУз (UZS)**: `USD`: 12084.47 · `EUR`: 13059.69 · `CNY`: 1811.6 · `RUB`: 145.55 (cbu.uz)
- **Данные SKOKA (топливо/ЭЗС/ОСАГО)**: `skoka.uz (live CC BY 4.0) (charging-tariffs, electricity-tariffs, observations, service-costs)`
- **Всего очищенных объявлений**: **241** (`206` новых дилерских + `35` вторичка)
- **По источникам**: `avtoelon`: 9, `official_dealer`: 206, `olx`: 16, `uzum_avto`: 10
- **Отсеяно выбросов**: `9` · **Удалено дублей**: `1`
- **Сгенерировано страниц**: **714** HTML (`690` Astro MDX на 3 языках + хаб `/research/`)

## Глубокое исследование авторынка Узбекистана 2026 (`research/`)
- Полный аналитический отчёт: `research/UZ_CAR_MARKET_RESEARCH_2026.md`
- Машиночитаемые JSON-датасеты для `kottabolla.uz`: `market_benchmarks_2026.json` (21 модель вторички + доли OEM), `missing_brands_candidates.json` (17 недостающих брендов Волны 1–3), `tco_and_finance_2026.json` (БРВ 440k, 9 банков, тарифы ПКМ №243/ОСАГО/ГБО), `seo_roadmap_2026.json` (аудит конкурентов и Топ-15 роста).

## Индекс вторичного рынка (`used_market_index`)

| Модель | Медиана (сум) | Медиана ($) | Диапазон (млн) | Средний пробег | Снижение vs новый | Выборка | Топливо |
|---|---:|---:|---:|---:|---:|---:|---|
| Chevrolet Cobalt | 135 450 000 | $11 209 | 116.0–148.0 | 67 214 км | −15.7% | 7 | methane:4, propane:2, petrol:1 |
| Chevrolet Gentra | 154 675 200 | $12 800 | 131.7–172.0 | 81 200 км | — | 5 | methane:4, propane:1 |
| BYD Chazor | 224 762 400 | $18 600 | 219.9–258.0 | 29 667 км | −21.3% | 3 | hybrid:3 |
| BYD Song Plus DM-i | 332 310 000 | $27 500 | 299.7–335.0 | 27 333 км | −14.2% | 3 | hybrid:3 |
| Chery Tiggo 7 Pro | 235 638 000 | $19 500 | 215.1–236.0 | 36 667 км | −33.6% | 3 | petrol:3 |
| Chevrolet Onix | 175 218 000 | $14 500 | 152.0–176.0 | 31 667 км | −16.9% | 3 | petrol:3 |
| Chevrolet Tracker | 204 000 000 | $16 882 | 195.8–211.5 | 40 667 км | −21.0% | 3 | petrol:3 |
| Haval Jolion | 222 000 000 | $18 371 | 219.9–229.0 | 31 333 км | −29.5% | 3 | petrol:3 |
| Kia Sonet | 206 000 000 | $17 047 | 185.0–212.0 | 22 667 км | −15.5% | 3 | petrol:3 |
| Hyundai Elantra | 243 631 600 | $20 162 | 239.3–248.0 | 40 000 км | −30.2% | 2 | petrol:2 |

## Статус живого сбора (`--live`)
- OLX.uz API: `0` файлов (`0` сырых объявлений)
- Avtoelon.uz: `0` файлов
- Предупреждения / ограничения: olx_all_p1: HTTP Error 403: Forbidden; avtoelon_legkovye_p1: HTTP Error 404: Page not found; avtoelon_legkovye_p2: HTTP Error 404: Page not found; avtoelon_legkovye_p3: HTTP Error 404: Page not found; avtoelon_chevrolet: HTTP Error 404: Page not found
