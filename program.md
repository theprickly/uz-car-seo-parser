# Autoresearch Loop Contract — Uzbekistan New + Secondary Car Market Parser & Programmatic SEO Generator (`kottabolla.uz`)

## Goal
Maximize the composite score (`0.00–100.00`) in `eval.py` by iteratively improving ONLY `target_pipeline.py` through a fixed-budget git ratchet loop (cap: 50 rounds).

The pipeline must:
1. Parse offline HTML and JSON snapshots from Uzbekistan official dealers (`chevrolet.uz`, `bydauto.uz`, `kia.uz`, `cheryauto.uz`, `gwm.com.uz`, `hyundai.uz`, `changan.uz`, `geelyauto.uz`, `leapmotor.uz`, `toyota-centralasia.com`) and secondary-market classifieds (`OLX.uz`, `Uzum Avto`, `Avtoelon.uz`).
2. Normalize brands, models, trims, years, conditions (`new`/`used`), fuel types (`petrol`, `methane`, `propane`, `hybrid`, `ev`), Uzbekistan regions (7+ canonical regions), `credit_available`, `verified`, and `availability` across Uzbek Latin, Uzbek Cyrillic, and Russian inputs.
3. Convert USD / UZS / million-UZS prices accurately (canonical rate `12900 UZS/USD`), reject outliers (`< 50M` or `> 3B` UZS, "Обмен"/"Договорная"/"Kelishiladi", impossible mileage `> 1,000,000 km` or `< 0`), and deduplicate cross-posted listings.
4. Aggregate a secondary-market index (`used_market_index`) with `median_price_uzs`, `min_price_uzs`, `max_price_uzs`, `sample_size`, `avg_mileage_km`, and `depreciation_vs_new_pct`.
5. Generate valid trilingual (`uz` / `kr` / `ru`) Astro MDX pages with complete `hreflang` pairs, valid `Vehicle` + `Offer`/`AggregateOffer` + `FAQPage` JSON-LD, internal links to `/vazifa/` and `/solishtirish/`, and non-thin (≥140 words) data-backed content across 5 page types (`trim`, `used_market`, `compare`, `price_tier`, `region`).

## Scope & Anti-Cheat Rules
- **Editable**: ONLY `target_pipeline.py`.
- **Immutable**: `eval.py` (chmod 444 + `.eval.sha256`), `fixtures/`, `../heldout/`, `program.md`.
- **No live network calls** during evaluation; stdlib Python only.
- **No hardcoding**: no URL/filename/price lookup tables or fixture-specific branches; logic must generalize to `../heldout/`.
- Verify `shasum -a 256 -c .eval.sha256` before every keep.
- If `git diff --name-only HEAD~1` touches anything outside `target_pipeline.py`, immediately `git reset --hard HEAD~1`.

## Ratchet Protocol
1. Inspect `git log -1`, `results.tsv`, and top failing cases from `run.log`.
2. Form 1 falsifiable hypothesis and edit ONLY `target_pipeline.py`.
3. `git commit -am "exp: <short hypothesis>"`
4. Run `python3 eval.py > run.log 2>&1` (strict 60s timeout).
5. Extract `grep "^metric:\|^secondary:" run.log`.
6. Empty grep -> crash path (`tail -n 50 run.log`, fix typo once or discard & log `0.00`).
7. Keep if strictly better (`> +0.15` noise floor) OR equal metric with fewer lines of code (cleanup win).
8. Otherwise `git reset --hard HEAD~1` and log `discard` to `results.tsv`.
9. Stop on 50 iterations, 8 straight discards, unlocked `eval.py`, or user interrupt.
10. On stop, evaluate winning `HEAD` on `../heldout/` via `python3 eval.py --dataset ../heldout`.

## Metric Breakdown (`eval.py`)
- **35%** Extraction F1 + Used Metadata (`brand`, `model`, `trim`, `year`, `source`, `availability`, `condition`, `mileage_km`, `fuel_type`, `region`, `credit_available`, `verified`, deduplication)
- **25%** Price & Secondary Index Accuracy (UZS/USD normalization ±0.5%, outlier rejection, `used_market_index` median/sample_size/depreciation accuracy)
- **20%** SEO Page Quality (Astro MDX frontmatter, unique title/H1/meta, valid `Vehicle`+`Offer`+`FAQPage` JSON-LD, complete `uz`/`kr`/`ru` hreflang & script fidelity, `/vazifa/` + `/solishtirish/` links)
- **20%** Continuous Growth Yield (novel non-thin ≥140-word trilingual pages across all 5 page types: `trim`, `used_market`, `compare`, `price_tier`, `region`)
- **Hard Guardrails (0.00 if violated)**: valid output schema, zero leaked price/mileage outliers, zero duplicate slugs, zero hallucinated models/prices, zero unescaped markup, zero raw classifieds SEO spam.
