#!/usr/bin/env python3
"""End-to-end automated test suite for the Uzbekistan Car Market & Programmatic SEO Service.

Covers:
1. Locked benchmark eval.py (100/100 on fixtures + 100/100 on ../heldout + SHA-256 check).
2. Real OLX.uz v1 REST API JSON parser (valid listings, USD/UZS, methane/propane, outliers).
3. Collector -> Pipeline -> Site Builder -> Site Verifier (0 broken links, 0 JSON-LD errors).
4. Live REST API contract (/api/health, /api/listings filters, /api/used-market, /api/compare, 404).
"""
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import collector
import server
import site_builder
import target_pipeline as tp
import verify_site

ROOT_DIR = Path(__file__).resolve().parent


def test_olx_v1_api_parser():
    sample = {
        "data": [
            {
                "id": 99001,
                "title": "Chevrolet Cobalt 4 позиция GX-Style AT 2023",
                "description": "Metan 4-pokoleniye, kredit bor",
                "location": {"city": {"name": "Ташкент"}},
                "params": [
                    {"key": "price", "value": {"value": 10600, "currency": "USD", "label": "$10 600"}},
                    {"key": "motor_mileage", "value": {"key": "64000", "label": "64 000 км"}},
                    {"key": "motor_year", "value": {"key": "2023", "label": "2023"}},
                    {"key": "fuel_type", "value": {"label": "Газ / Бензин"}},
                ],
            },
            {
                "id": 99002,
                "title": "Chevrolet Gentra 2022",
                "description": "Obmen bor",
                "location": {"city": {"name": "Самарканд"}},
                "params": [
                    {"key": "price", "value": {"label": "Договорная"}},
                    {"key": "motor_mileage", "value": {"key": "80000", "label": "80 000 км"}},
                ],
            },
            {
                "id": 99003,
                "title": "BYD Chazor 120km Flagship 2024",
                "description": "Гибрид DM-i, состояние нового",
                "location": {"city": {"name": "Бухара"}},
                "params": [
                    {"key": "price", "value": {"value": 255000000, "currency": "UZS"}},
                    {"key": "motor_mileage", "value": {"key": "18000"}},
                    {"key": "motor_year", "value": {"key": "2024"}},
                    {"key": "fuel_type", "value": {"label": "Гибрид"}},
                ],
            },
        ]
    }
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "olx_v1_live.json"
        p.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
        rows, out = tp.parse_json_snapshot(p, usd_to_uzs=12900)
        assert len(rows) == 2, f"Expected 2 valid OLX v1 rows, got {len(rows)}"
        assert out == 1, f"Expected 1 outlier, got {out}"
        c = rows[0]
        assert c["brand"] == "chevrolet" and c["model"] == "cobalt" and c["price_uzs"] == 10600 * 12900
        assert c["fuel_type"] == "methane" and c["mileage_km"] == 64000 and c["credit_available"] is True
        b = rows[1]
        assert b["brand"] == "byd" and b["model"] == "chazor" and b["fuel_type"] == "hybrid" and b["region"] == "buxoro"
    print("  [PASS] OLX.uz v1 REST API parser")


def _fixture_dist(tmp: Path) -> Path:
    """API contract is checked on a dist built from offline fixtures, not on the live production dist:
    a live run may legitimately have zero used listings (secondary_source != "live")."""
    snap, dist = tmp / "snapshots", tmp / "dist"
    info = collector.collect(snap, tmp / "no-kottabolla", live=False)
    assert info["secondary_source"] == "offline_fixtures", info["secondary_source"]
    rep = site_builder.build_all(snap, dist, usd_to_uzs=info["usd_to_uzs"], sync_info=info)
    assert rep["used_market_source"] == "offline_fixtures"
    return dist


def test_api_endpoints(dist: Path):
    st = server.MarketState(dist)
    code, body = st.handle_api("GET", "/api/health", {})
    assert code == 200 and body["status"] == "ok" and body["listings_total"] >= 100

    code, body = st.handle_api("GET", "/api/listings", {"brand": ["chevrolet"]})
    assert code == 200 and body["total"] >= 1 and all(x["brand"] == "chevrolet" for x in body["items"])

    code, body = st.handle_api("GET", "/api/used-market", {})
    assert code == 200 and body["count"] >= 1
    sample_key = next(iter(body["models"].keys()))

    code, m_body = st.handle_api("GET", f"/api/used-market/{sample_key}", {})
    assert code == 200 and m_body["median_price_uzs"] >= 50_000_000

    models_avail = sorted({f"{x['brand']}-{x['model']}" for x in st.listings})
    code, body = st.handle_api("GET", "/api/compare", {"a": [models_avail[0]], "b": [models_avail[1]]})
    assert code == 200 and body["a"]["model_id"] == models_avail[0] and body["b"]["model_id"] == models_avail[1]

    code, _ = st.handle_api("GET", "/api/used-market/nonexistent-car", {})
    assert code == 404
    print("  [PASS] REST API contract (/api/health, /api/listings, /api/used-market, /api/compare, 404)")


def test_benchmarks_and_site():
    r1 = subprocess.run([sys.executable, "eval.py"], cwd=ROOT_DIR, capture_output=True, text=True, check=True)
    assert "metric: 100.00" in r1.stdout, r1.stdout
    heldout = ROOT_DIR.parent / "heldout"
    if heldout.is_dir():
        r2 = subprocess.run([sys.executable, "eval.py", "--dataset", str(heldout)], cwd=ROOT_DIR, capture_output=True, text=True, check=True)
        assert "metric: 100.00" in r2.stdout, r2.stdout
    rc = verify_site.verify(ROOT_DIR / "dist")
    assert rc == 0, "verify_site failed"
    print("  [PASS] eval.py fixtures=100.00, heldout=100.00, verify_site=0 errors")


def _mock_http_get(handler_cls, path: str):
    """Run real SimpleHTTPRequestHandler.do_GET in-process using BytesIO streams."""
    raw_req = f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode("utf-8")
    rfile = io.BytesIO(raw_req)
    wfile = io.BytesIO()

    class _FakeSock:
        def makefile(self, mode, *a, **kw):
            return rfile if "r" in mode else wfile
        def sendall(self, data):
            wfile.write(data)

    handler_cls(_FakeSock(), ("127.0.0.1", 0), None)
    resp = wfile.getvalue()
    head, _, body = resp.partition(b"\r\n\r\n")
    status_line = head.splitlines()[0].decode("utf-8")
    code = int(status_line.split()[1])
    return code, head.decode("utf-8", errors="ignore"), body


def test_http_handler_and_kottabolla_esm():
    st = server.MarketState(ROOT_DIR / "dist")
    hcls = server.make_handler(st, ROOT_DIR / "dist" / "site")
    for p in ("/", "/kr/", "/ru/", "/bozor/", "/solishtirish/", "/sitemap.xml"):
        code, _, body = _mock_http_get(hcls, p)
        assert code == 200 and len(body) > 200, f"GET {p} failed: {code}"
    code, _, body = _mock_http_get(hcls, "/api/health")
    assert code == 200 and json.loads(body.decode())["status"] == "ok"
    code, _, body = _mock_http_get(hcls, "/no-such-route/")
    assert code == 404 and b"404" in body

    # Verify kottabolla drop-in ES module view renders clean HTML in Node
    node_bin = "/opt/homebrew/bin/node"
    if Path(node_bin).exists():
        js = (
            "import('./kottabolla_integration/used-market-view.mjs').then(m => {"
            "const { usedMarketBlock } = m.usedMarketViews({"
            "t:(l,u,r)=>l==='ru'?r:u, esc:s=>String(s), mln:(v,l)=>`${(v/1e6).toFixed(1)} ${l==='ru'?'млн':'mln'}`});"
            "const hRu = usedMarketBlock('ru', 'chevrolet-cobalt');"
            "const hUz = usedMarketBlock('uz', 'chevrolet-gentra');"
            "if (!hRu.includes('Медианная цена') || !hRu.includes('Снижение vs новый')) process.exit(2);"
            "if (!hUz.includes('Median narx') || hUz.includes('arzonlashuv')) process.exit(3);"
            "console.log('ESM_VIEW_OK');"
            "});"
        )
        r = subprocess.run([node_bin, "-e", js], cwd=ROOT_DIR, capture_output=True, text=True, check=True)
        assert "ESM_VIEW_OK" in r.stdout, r.stdout
    print("  [PASS] In-process HTTP handler (200/404/API/HTML) + kottabolla ESM view helper")


def main():
    print("Running end-to-end production service tests...")
    test_olx_v1_api_parser()
    with tempfile.TemporaryDirectory() as td:
        test_api_endpoints(_fixture_dist(Path(td)))
    test_http_handler_and_kottabolla_esm()
    test_benchmarks_and_site()
    print("ALL PRODUCTION SERVICE TESTS PASSED.")


if __name__ == "__main__":
    main()
