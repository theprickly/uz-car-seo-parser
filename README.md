# kottabolla.uz — Парсер авторынка Узбекистана (новые + вторичка) и Programmatic SEO-сервис

Готовый автономный сервис для сбора, нормализации, расчёта индекса вторичного рынка и генерации трёхъязычного (`O'z` / `Ўз` / `Ru`) SEO-сайта + REST API + Astro MDX + экспорта данных для `kottabolla.uz`. Работает на **чистом stdlib Python 3** (0 внешних зависимостей).

## Быстрый старт (1 команда)

```bash
# Собрать базу (206 официальных комплектаций 13 марок из kottabolla + вторичка),
# сгенерировать 712 HTML-страниц + 690 Astro MDX + JSON/MJS, проверить 0 ошибок
# и запустить локальный сайт + REST API на http://127.0.0.1:8080
python3 run_all.py --serve --port 8080
```

Для живого обновления из интернета (курс ЦБ РУз `cbu.uz` + публичный OLX.uz v1 API + Avtoelon.uz):

```bash
python3 run_all.py --live --serve --port 8080
```

## Что генерируется

После `python3 run_all.py` в папке `dist/` готовы 3 артефакта:

1. **`dist/site/`** — готовый статический трёхъязычный сайт в фирменной тёмной палитре `kottabolla.uz` (`712` HTML-страниц, `9 530` проверенных внутренних ссылок, `690` блоков `Vehicle` + `Offer`/`AggregateOffer` + `FAQPage` JSON-LD, полные `hreflang`-тройки, `sitemap.xml`, `robots.txt`, `llms.txt`, `404.html`):
   - Главные с живым фильтром и таблицей индекса вторички: `/`, `/kr/`, `/ru/`
   - Комплектации новых авто: `/avto/<brand>-<model>-<trim>/`
   - Индекс вторичного рынка (медиана, пробег, % падения цены vs новый, метан/пропан): `/bozor/<brand>-<model>/`
   - Сравнения прямых конкурентов: `/solishtirish/<modelA>-vs-<modelB>/`
   - Подборки по бюджету: `/avto/200-mln-gacha/`, `/avto/300-mln-gacha/`, `/avto/400-mln-gacha/`
   - 7 регионов Узбекистана: `/hudud/toshkent/`, `samarqand`, `buxoro`, `fargona-vodiysi`, `qarshi`, `nukus`, `termiz`
   - Хабы по задачам: `/vazifa/oila/`, `taksi`, `shahar`, `trassa`
2. **`dist/mdx/`** — готовая коллекция `.mdx`-файлов для Astro (`uz/`, `kr/`, `ru/`).
3. **`dist/data/`** — машиночитаемые витрины:
   - `market-listings.json` — все очищенные объявления (новые + б/у)
   - `used-market-index.json` — агрегированный индекс вторичного рынка
   - `kottabolla-used-market.mjs` — готовый ES-модуль для прямого импорта в `kottabolla.uz/data/`
   - `pipeline-report.json` — метрики сборки

## REST API (`server.py`)

После запуска `python3 server.py --port 8080`:

- `GET /api/health` — статус, количество объявлений, курс USD, дата сборки
- `GET /api/listings?brand=chevrolet&condition=used&fuel=methane&region=toshkent&max_price=160000000` — фильтрация каталога
- `GET /api/used-market` — весь индекс вторичного рынка
- `GET /api/used-market/chevrolet-cobalt` — медиана и статистика по одной модели
- `GET /api/compare?a=chevrolet-cobalt&b=chevrolet-onix` — мгновенное сравнение двух моделей
- `POST /api/sync` (или `?live=true`) — пересборка и горячая перезагрузка данных

## Тесты и контроль качества

```bash
python3 test_service.py    # 100/100 eval.py (fixtures + heldout), OLX v1 API, REST API, verify_site (0 ошибок)
python3 verify_site.py     # полная проверка всех HTML, ссылок, hreflang, sitemap, JSON-LD
```

## Деплой на Cloudflare Workers и автообновление

- **Ручной деплой статики**: `python3 run_all.py --live && npx wrangler deploy` (конфиг уже в `wrangler.jsonc`).
- **Ежедневный автосинк**: готовый GitHub Action в `.github/workflows/uz-car-market-sync.yml` (каждый день в 07:00 по Ташкенту; для автодеплоя задать секреты `CLOUDFLARE_API_TOKEN` и `CLOUDFLARE_ACCOUNT_ID`).
- **Локальный cron**: `./sync.sh --live`.

## Структура веток Git

- `autoresearch/uz-car-seo-parser` (`be4623e`): чистый результат autoresearch-цикла (`100.00/100.00` на `fixtures/` и `100.00/100.00` на `../heldout/`).
- `feat/production-service`: полный рабочий сервис (коллектор, генератор сайта, REST API, тесты, CI/CD, Cloudflare конфиг).
