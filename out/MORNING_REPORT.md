# Отчёт авторынка Узбекистана — kottabolla.uz

- **Обновлено (UTC)**: `2026-12-18T17:00:44.004253+00:00`
- **Курсы ЦБ РУз (UZS)**: `USD`: 12168.34 · `EUR`: 13022.56 · `CNY`: 1814.55 · `RUB`: 145.93 (cbu.uz)
- **Данные SKOKA (топливо/ЭЗС/ОСАГО)**: `skoka.uz (live CC BY 4.0) (charging-tariffs, electricity-tariffs, observations, service-costs)`
- **Всего очищенных объявлений**: **206** (`206` новых дилерских + `0` вторичка)
- **По источникам**: `official_dealer`: 206
- **Источник вторички**: `none` — не рыночные данные, kottabolla.uz их не публикует
- **Отсеяно выбросов**: `0` · **Удалено дублей**: `0`
- **Сгенерировано страниц**: **666** HTML (`642` Astro MDX на 3 языках + хаб `/research/`)

## Глубокое исследование авторынка Узбекистана 2026 (`research/`)
- Полный аналитический отчёт: `research/UZ_CAR_MARKET_RESEARCH_2026.md`
- Машиночитаемые JSON-датасеты для `kottabolla.uz`: `market_benchmarks_2026.json` (21 модель вторички + доли OEM), `missing_brands_candidates.json` (17 недостающих брендов Волны 1–3), `tco_and_finance_2026.json` (БРВ 440k, 9 банков, тарифы ПКМ №243/ОСАГО/ГБО), `seo_roadmap_2026.json` (аудит конкурентов и Топ-15 роста).

## Индекс вторичного рынка (`used_market_index`)

| Модель | Медиана (сум) | Медиана ($) | Диапазон (млн) | Средний пробег | Снижение vs новый | Выборка | Топливо |
|---|---:|---:|---:|---:|---:|---:|---|

## Статус живого сбора (`--live`)
- OLX.uz API: `0` файлов (`0` сырых объявлений)
- Avtoelon.uz: `0` файлов
- Предупреждения / ограничения: olx_all_p1: HTTP Error 403: Forbidden; avtoelon_chevrolet: blocked/captcha detected, skipped cleanly; avtoelon_byd: blocked/captcha detected, skipped cleanly; avtoelon_kia: blocked/captcha detected, skipped cleanly; avtoelon_hyundai: blocked/captcha detected, skipped cleanly
