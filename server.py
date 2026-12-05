#!/usr/bin/env python3
"""Live HTTP Server & JSON REST API for the Uzbekistan Car Market & Programmatic SEO Service.

Endpoints:
  GET  /api/health                  -> service health, counts, USD rate, build timestamp
  GET  /api/listings                -> filterable listings (?brand=&model=&condition=&fuel=&region=&min_price=&max_price=&credit=&verified=&q=&limit=)
  GET  /api/used-market             -> full secondary-market median/depreciation index
  GET  /api/used-market/<brand>-<m> -> single model secondary-market stats
  GET  /api/compare?a=...&b=...     -> instant comparison payload for 2 models
  POST /api/sync                    -> triggers collector + site_builder rebuild and reloads in-memory state
  GET  /*                           -> serves trilingual static HTML5 site from dist/site/
"""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import collector
import site_builder

ROOT_DIR = Path(__file__).resolve().parent
DIST_DIR = ROOT_DIR / "dist"
SITE_DIR = DIST_DIR / "site"
DATA_DIR = DIST_DIR / "data"


class MarketState:
    def __init__(self, dist_dir: Path = DIST_DIR):
        self.dist_dir = dist_dir
        self.listings = []
        self.used_index = {}
        self.report = {}
        self.reload()

    def reload(self):
        d = self.dist_dir / "data"
        self.listings = json.loads((d / "market-listings.json").read_text(encoding="utf-8")) if (d / "market-listings.json").exists() else []
        self.used_index = json.loads((d / "used-market-index.json").read_text(encoding="utf-8")) if (d / "used-market-index.json").exists() else {}
        self.report = json.loads((d / "pipeline-report.json").read_text(encoding="utf-8")) if (d / "pipeline-report.json").exists() else {}

    def handle_api(self, method: str, path: str, query: dict):
        if method == "POST" and path == "/api/sync":
            live = query.get("live", ["false"])[0].lower() in ("1", "true", "yes")
            info = collector.collect(ROOT_DIR / "snapshots", live=live)
            rep = site_builder.build_all(ROOT_DIR / "snapshots", self.dist_dir, usd_to_uzs=info["usd_to_uzs"])
            self.reload()
            return 200, {"status": "synced", "collector": info, "build": rep}

        if path == "/api/health":
            return 200, {"status": "ok", **self.report}

        if path == "/api/used-market":
            return 200, {"count": len(self.used_index), "models": self.used_index}

        if path.startswith("/api/used-market/"):
            key = path[len("/api/used-market/"):].strip("/")
            if key in self.used_index:
                return 200, self.used_index[key]
            return 404, {"error": f"Model '{key}' not found in used_market_index"}

        if path == "/api/listings":
            items = self.listings
            for field in ("brand", "model", "condition", "fuel", "region", "source"):
                val = (query.get(field) or [""])[0].strip().lower()
                if val:
                    k = "fuel_type" if field == "fuel" else field
                    items = [x for x in items if str(x.get(k, "")).lower() == val]
            q = (query.get("q") or [""])[0].strip().lower()
            if q:
                items = [x for x in items if q in f"{x['brand']} {x['model']} {x['trim']}".lower()]
            if (query.get("min_price") or [""])[0].isdigit():
                mp = int(query["min_price"][0])
                items = [x for x in items if x["price_uzs"] >= mp]
            if (query.get("max_price") or [""])[0].isdigit():
                xp = int(query["max_price"][0])
                items = [x for x in items if x["price_uzs"] <= xp]
            if (query.get("credit") or [""])[0].lower() in ("1", "true", "yes"):
                items = [x for x in items if x["credit_available"]]
            if (query.get("verified") or [""])[0].lower() in ("1", "true", "yes"):
                items = [x for x in items if x["verified"]]
            limit = min(500, int((query.get("limit") or ["100"])[0])) if (query.get("limit") or ["100"])[0].isdigit() else 100
            return 200, {"total": len(items), "returned": min(len(items), limit), "items": items[:limit]}

        if path == "/api/compare":
            a = (query.get("a") or [""])[0].strip().lower()
            b = (query.get("b") or [""])[0].strip().lower()
            if not a or not b or a == b:
                return 400, {"error": "Provide two distinct model IDs via ?a=chevrolet-cobalt&b=chevrolet-onix"}
            res_a = self._model_summary(a)
            res_b = self._model_summary(b)
            if not res_a or not res_b:
                return 404, {"error": "One or both models not found", "a_found": bool(res_a), "b_found": bool(res_b)}
            diff = res_a["min_price_uzs"] - res_b["min_price_uzs"]
            return 200, {"a": res_a, "b": res_b, "price_diff_uzs": diff}

        return 404, {"error": f"Unknown API endpoint: {path}"}

    def _model_summary(self, model_id: str):
        rows = [x for x in self.listings if f"{x['brand']}-{x['model']}" == model_id]
        if not rows:
            return None
        new_p = sorted(x["price_uzs"] for x in rows if x["condition"] == "new")
        used_p = sorted(x["price_uzs"] for x in rows if x["condition"] == "used")
        return {
            "model_id": model_id,
            "new_trims_count": len(new_p),
            "min_price_uzs": new_p[0] if new_p else used_p[0],
            "max_price_uzs": new_p[-1] if new_p else used_p[-1],
            "fuels": sorted({x["fuel_type"] for x in rows}),
            "used_market": self.used_index.get(model_id),
        }


def make_handler(state: MarketState, site_dir: Path):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(site_dir), **kwargs)

        def log_message(self, fmt, *args):
            pass

        def _send_json(self, code: int, payload: dict):
            body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                code, payload = state.handle_api("GET", parsed.path, parse_qs(parsed.query))
                self._send_json(code, payload)
                return
            super().do_GET()

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                code, payload = state.handle_api("POST", parsed.path, parse_qs(parsed.query))
                self._send_json(code, payload)
                return
            self._send_json(405, {"error": "Method not allowed"})

        def send_error(self, code, message=None, explain=None):
            if code == 404 and (site_dir / "404.html").is_file():
                body = (site_dir / "404.html").read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().send_error(code, message, explain)

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8080):
    state = MarketState(DIST_DIR)
    httpd = ThreadingHTTPServer((host, port), make_handler(state, SITE_DIR))
    print(f"kottabolla UZ Car Market Service listening on http://{host}:{port}")
    print(f"  Site : http://{host}:{port}/  (/kr/, /ru/, /bozor/, /solishtirish/)")
    print(f"  API  : http://{host}:{port}/api/health  |  /api/listings  |  /api/used-market  |  /api/compare")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()
    serve(args.host, args.port)
