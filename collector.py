#!/usr/bin/env python3
"""Multi-source Uzbekistan Car Market Snapshot Collector for kottabolla.uz.

Collects and caches:
1. Official verified dealer MSRP trims from kottabolla's SQLite catalog (kb-catalog.sqlite).
2. Official Central Bank of Uzbekistan USD -> UZS rate (cbu.uz) in --live mode.
3. Public OLX.uz v1 REST API & Avtoelon.uz snapshots in --live mode (politely respecting
   HTTP errors/anti-bot rules; never bypassing CAPTCHAs; preserving cached snapshots on failure).
4. Falls back cleanly to local cached/seed secondary snapshots when offline.
"""
import argparse
import hashlib
import json
import shutil
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DEFAULT_SNAPSHOTS_DIR = ROOT_DIR / "snapshots"
DEFAULT_KOTTABOLLA_DIR = ROOT_DIR.parent / "kottabolla-ref"
DEFAULT_USD_TO_UZS = 12900
USER_AGENT = "kottabolla-market-sync/1.0 (+https://kottabolla.uz)"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def _http_get(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json,text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        return resp.read()


def fetch_cbu_usd_rate(snapshots_dir: Path, live: bool = False) -> dict:
    """Fetch official USD/EUR/CNY/RUB -> UZS rates from cbu.uz (or load cached / default)."""
    rate_path = snapshots_dir / "exchange_rate.json"
    if live:
        try:
            raw = _http_get("https://cbu.uz/ru/arkhiv-kursov-valyut/json/", timeout=12)
            arr = json.loads(raw.decode("utf-8"))
            by_ccy = {item.get("Ccy"): item for item in arr if isinstance(item, dict) and item.get("Ccy")}
            usd_item = by_ccy.get("USD")
            if usd_item and "Rate" in usd_item:
                rate_val = int(round(float(usd_item["Rate"])))
                if 8000 <= rate_val <= 25000:
                    rates = {}
                    for ccy in ("USD", "EUR", "CNY", "RUB"):
                        if ccy in by_ccy and "Rate" in by_ccy[ccy]:
                            rates[ccy] = round(float(by_ccy[ccy]["Rate"]), 2)
                    payload = {
                        "usd_to_uzs": rate_val,
                        "rates": rates,
                        "source": "cbu.uz",
                        "date": usd_item.get("Date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    }
                    rate_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                    return payload
        except Exception as exc:
            print(f"[collector] cbu.uz live fetch skipped ({exc}); using cached/default rate")

    if rate_path.exists():
        try:
            return json.loads(rate_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    payload = {"usd_to_uzs": DEFAULT_USD_TO_UZS, "rates": {"USD": DEFAULT_USD_TO_UZS}, "source": "cached_default", "date": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
    rate_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def fetch_skoka_auto_data(snapshots_dir: Path, kottabolla_dir: Path, live: bool = False) -> dict:
    """Fetch open CC BY 4.0 Uzbekistan fuel/OSAGO/EV charging data from skoka.uz (or local kottabolla copy)."""
    skoka_out = snapshots_dir / "skoka_auto.json"
    base = "https://skoka.uz/data/auto/v1/"
    files = ("observations", "electricity-tariffs", "charging-tariffs", "service-costs")
    bundle = {}
    source_tag = "none"
    if live:
        ok = {}
        for name in files:
            try:
                raw = _http_get(f"{base}{name}.json", timeout=15)
                ok[name] = json.loads(raw.decode("utf-8"))
            except Exception:
                pass
        if ok:
            bundle = ok
            source_tag = "skoka.uz (live CC BY 4.0)"
    if not bundle:
        local_skoka = kottabolla_dir / "data" / "skoka"
        if local_skoka.is_dir():
            for name in files:
                p = local_skoka / f"{name}.json"
                if p.is_file():
                    bundle[name] = json.loads(p.read_text(encoding="utf-8"))
            if bundle:
                source_tag = "kottabolla/data/skoka (cached CC BY 4.0)"
    if bundle:
        payload = {"source": source_tag, "retrieved_at": datetime.now(timezone.utc).isoformat(), "data": bundle}
        skoka_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"source": source_tag, "datasets": sorted(bundle.keys())}
    return {"source": "unavailable", "datasets": []}


def export_kottabolla_catalog(kottabolla_dir: Path, snapshots_dir: Path) -> int:
    """Export latest verified official MSRP trims from kottabolla's kb-catalog.sqlite (or bundled seed)."""
    db_path = kottabolla_dir / "catalog" / "kb-catalog.sqlite"
    if not db_path.exists():
        seed_path = ROOT_DIR / "data_seed" / "00_kottabolla_official_catalog.json"
        if seed_path.exists():
            shutil.copy2(seed_path, snapshots_dir / "00_kottabolla_official_catalog.json")
            data = json.loads(seed_path.read_text(encoding="utf-8"))
            return len(data.get("models", []))
        print(f"[collector] SQLite catalog not found at {db_path}")
        return 0

    con = sqlite3.connect(str(db_path))
    query = """
    SELECT
        b.slug AS brand_slug,
        b.name AS brand_name,
        m.slug AS model_slug,
        m.name AS model_name,
        t.id AS trim_id,
        t.slug AS trim_slug,
        COALESCE(t.name_local, t.name_ru, t.name_uz, t.slug) AS trim_name,
        v.model_year,
        v.powertrain,
        v.sales_status,
        p.amount,
        p.currency,
        COALESCE(p.valid_from, p.checked_at, '') AS price_date
    FROM prices p
    JOIN trims t ON p.trim_id = t.id
    JOIN variants v ON t.variant_id = v.id
    JOIN generations g ON v.generation_id = g.id
    JOIN models m ON g.model_id = m.id
    JOIN brands b ON m.brand_id = b.id
    WHERE p.amount IS NOT NULL
      AND p.price_type = 'msrp'
      AND COALESCE(v.sales_status, 'on_sale') NOT IN ('discontinued', 'archived')
    ORDER BY t.id, price_date DESC, p.id DESC
    """
    rows = con.execute(query).fetchall()
    con.close()

    # Keep latest verified MSRP per trim_id
    latest_by_trim = {}
    for row in rows:
        trim_id = row[4]
        if trim_id not in latest_by_trim:
            latest_by_trim[trim_id] = row

    models_out = []
    for row in sorted(latest_by_trim.values(), key=lambda r: (r[0], r[2], r[10])):
        b_slug, b_name, m_slug, m_name, _, t_slug, t_name, m_year, pt, sales, amount, curr, p_date = row
        # Strip brand prefix from model_slug if present (e.g. chevrolet-cobalt -> cobalt)
        clean_model = m_slug[len(b_slug) + 1:] if m_slug.startswith(f"{b_slug}-") else m_slug
        clean_trim = t_name.strip() if t_name else t_slug
        models_out.append({
            "brand": b_name,
            "model": m_name or clean_model,
            "trim": clean_trim,
            "year": int(m_year) if m_year else 2026,
            "fuel": pt or "ICE",
            "price": int(round(amount)),
            "currency": curr or "UZS",
            "in_stock": (sales or "on_sale") != "preorder",
            "credit": True,
            "price_date": p_date,
        })

    payload = {
        "source": "kottabolla_official_catalog",
        "dealer": True,
        "city": "Toshkent",
        "currency": "UZS",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "models": models_out,
    }
    out_path = snapshots_dir / "00_kottabolla_official_catalog.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(models_out)


def fetch_live_secondary(snapshots_dir: Path, olx_pages: int = 4) -> dict:
    """Politely fetch live public OLX.uz v1 API offers (general + key UZ models) and Avtoelon.uz listings."""
    stats = {"olx_files": 0, "olx_offers": 0, "avtoelon_files": 0, "errors": []}
    # Clear old seed files only after we successfully collect live offers
    collected_live = []

    queries = [
        ("all_p1", "https://www.olx.uz/api/v1/offers/?category_id=108&limit=50&offset=0"),
        ("all_p2", "https://www.olx.uz/api/v1/offers/?category_id=108&limit=50&offset=50"),
        ("all_p3", "https://www.olx.uz/api/v1/offers/?category_id=108&limit=50&offset=100"),
        ("all_p4", "https://www.olx.uz/api/v1/offers/?category_id=108&limit=50&offset=150"),
    ]
    for model_q in ("cobalt", "gentra", "onix", "tracker", "byd chazor", "byd song", "kia sonet", "chery tiggo", "haval jolion", "hyundai elantra"):
        slug_q = model_q.replace(" ", "_")
        q_enc = urllib.parse.quote(model_q)
        queries.append((f"q_{slug_q}", f"https://www.olx.uz/api/v1/offers/?category_id=108&query={q_enc}&limit=40"))

    for tag, url in queries:
        try:
            raw = _http_get(url, timeout=15)
            parsed = json.loads(raw.decode("utf-8"))
            if isinstance(parsed.get("data"), list) and parsed["data"]:
                collected_live.append((f"10_olx_live_{tag}.json", raw))
                stats["olx_files"] += 1
                stats["olx_offers"] += len(parsed["data"])
            time.sleep(0.35)
        except Exception as exc:
            stats["errors"].append(f"olx_{tag}: {exc}")
            if "403" in str(exc) or "429" in str(exc):
                break

    # Brand listing pages as linked from the avtoelon.uz home page (/avto/<brand>/; ?page=N allowed by robots.txt).
    # As of 2026-12-05 avtoelon.uz answers automated clients with 404 on listing pages (home page 200):
    # that is an access decision by the site, so we log it and never try to work around it.
    for slug, url in (
        ("chevrolet", "https://avtoelon.uz/avto/chevrolet/"),
        ("byd", "https://avtoelon.uz/avto/byd/"),
        ("kia", "https://avtoelon.uz/avto/kia/"),
        ("hyundai", "https://avtoelon.uz/avto/hyundai/"),
        ("chery", "https://avtoelon.uz/avto/chery/"),
        ("haval", "https://avtoelon.uz/avto/haval/"),
    ):
        try:
            raw_html = _http_get(url, timeout=15)
            text = raw_html.decode("utf-8", errors="ignore")
            if "captcha" not in text.lower() and len(text) > 2000:
                collected_live.append((f"20_avtoelon_live_{slug}.html", raw_html))
                stats["avtoelon_files"] += 1
            else:
                stats["errors"].append(f"avtoelon_{slug}: blocked/captcha detected, skipped cleanly")
            time.sleep(0.4)
        except Exception as exc:
            stats["errors"].append(f"avtoelon_{slug}: {exc}")
            if any(code in str(exc) for code in ("403", "404", "429")):
                break

    # Atomic replace of secondary snapshots only when live data was genuinely fetched
    if collected_live:
        for old in list(snapshots_dir.iterdir()):
            if old.is_file() and old.name.startswith(("05_", "06_", "07_", "08_", "09_", "10_", "12_", "20_")):
                old.unlink()
        for fname, raw in collected_live:
            (snapshots_dir / fname).write_bytes(raw)
    return stats


def seed_offline_secondary_if_missing(snapshots_dir: Path) -> int:
    """If no secondary snapshots exist yet, seed from verified local fixtures for offline operation."""
    existing = [p for p in snapshots_dir.iterdir() if p.name.startswith(("05_", "06_", "07_", "08_", "09_", "10_", "12_", "20_"))]
    if existing:
        return len(existing)
    fixtures_dir = ROOT_DIR / "fixtures"
    copied = 0
    for name in (
        "05_olx_chevrolet_used_1.html", "06_olx_chevrolet_used_2.html",
        "07_uzum_avto_used_1.json", "08_uzum_avto_used_2.json",
        "09_avtoelon_used_1.html", "10_avtoelon_used_2.html",
        "12_olx_byd_kia_used.html",
    ):
        src = fixtures_dir / name
        if src.exists():
            shutil.copy2(src, snapshots_dir / name)
            copied += 1
    return copied


SECONDARY_PREFIXES = ("05_", "06_", "07_", "08_", "09_", "10_", "12_", "20_")


def _clear_secondary(snapshots_dir: Path) -> int:
    removed = 0
    for p in list(snapshots_dir.iterdir()):
        if p.is_file() and p.name.startswith(SECONDARY_PREFIXES):
            p.unlink()
            removed += 1
    return removed


def collect(snapshots_dir: Path = DEFAULT_SNAPSHOTS_DIR, kottabolla_dir: Path = DEFAULT_KOTTABOLLA_DIR, live: bool = False) -> dict:
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    rate_info = fetch_cbu_usd_rate(snapshots_dir, live=live)
    skoka_info = fetch_skoka_auto_data(snapshots_dir, kottabolla_dir, live=live)
    catalog_count = export_kottabolla_catalog(kottabolla_dir, snapshots_dir)

    # secondary_source tells consumers (kottabolla.uz market:sync) what the used-market index is built from.
    # Only "live" may be published as market data. In --live mode fixtures are never seeded: if nothing
    # live was fetched, secondary snapshots are cleared and the used-market index stays empty.
    live_stats = {"olx_files": 0, "avtoelon_files": 0, "errors": []}
    if live:
        live_stats = fetch_live_secondary(snapshots_dir)
        sec_files = live_stats["olx_files"] + live_stats["avtoelon_files"]
        if sec_files:
            secondary_source = "live"
        else:
            _clear_secondary(snapshots_dir)
            secondary_source = "none"
    else:
        sec_files = seed_offline_secondary_if_missing(snapshots_dir)
        has_live = any("_live_" in p.name for p in snapshots_dir.iterdir() if p.name.startswith(SECONDARY_PREFIXES))
        secondary_source = "cached_live" if has_live else ("offline_fixtures" if sec_files else "none")

    hashes = {}
    for p in sorted(snapshots_dir.iterdir()):
        if p.is_file() and p.name not in ("sync_manifest.json", "exchange_rate.json"):
            hashes[p.name] = _sha256(p.read_bytes())

    manifest = {
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "mode": "live" if live else "local_catalog",
        "usd_to_uzs": rate_info["usd_to_uzs"],
        "rates": rate_info.get("rates", {}),
        "rate_source": rate_info["source"],
        "skoka": skoka_info,
        "official_catalog_trims": catalog_count,
        "secondary_snapshot_files": sec_files,
        "secondary_source": secondary_source,
        "live_fetch": live_stats,
        "files": hashes,
    }
    (snapshots_dir / "sync_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Collect UZ car market snapshots")
    parser.add_argument("--snapshots-dir", default=str(DEFAULT_SNAPSHOTS_DIR))
    parser.add_argument("--kottabolla-dir", default=str(DEFAULT_KOTTABOLLA_DIR))
    parser.add_argument("--live", action="store_true", help="Attempt live HTTP fetches (cbu.uz, OLX v1 API, Avtoelon)")
    args = parser.parse_args()
    info = collect(Path(args.snapshots_dir), Path(args.kottabolla_dir), live=args.live)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
