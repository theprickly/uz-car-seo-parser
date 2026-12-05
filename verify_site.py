#!/usr/bin/env python3
"""Production SEO & Site Integrity Verifier (CI/CD deployment gate).

Checks every generated HTML file in dist/site/, sitemap.xml, JSON feeds, and ES module output.
Exits with code 0 only when 0 errors are found.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DIST_DIR = ROOT_DIR / "dist"
SITE_DIR = DIST_DIR / "site"
DATA_DIR = DIST_DIR / "data"

HREF_RE = re.compile(r'href=["\'](/[^"\'#?\s]+)["\']', re.I)
JSONLD_RE = re.compile(r'<script\s+type=["\']application/ld\+json["\']\s*>(.*?)</script>', re.I | re.S)
HREFLANG_RE = re.compile(r'<link\s+rel=["\']alternate["\']\s+hreflang=["\']([^"\']+)["\']\s+href=["\']https://kottabolla\.uz(/[^"\']*)["\']', re.I)
PHONE_RE = re.compile(r"\+998[\s\-]?\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}")


def _resolves(site_dir: Path, path: str, base_path: str = "") -> bool:
    bp = base_path.rstrip("/")
    if bp and path.startswith(bp + "/"):
        path = path[len(bp):]
    elif bp and path == bp:
        path = "/"
    if path == "/":
        return (site_dir / "index.html").is_file()
    rel = path.lstrip("/")
    p = site_dir / rel
    if p.is_file():
        return True
    if (p / "index.html").is_file():
        return True
    return False


def verify(dist_dir: Path = DIST_DIR) -> int:
    site_dir = dist_dir / "site"
    data_dir = dist_dir / "data"
    errors = []
    rep_path = data_dir / "pipeline-report.json"
    base_path = json.loads(rep_path.read_text(encoding="utf-8")).get("base_path", "") if rep_path.is_file() else ""

    if not site_dir.is_dir():
        print("ERROR: dist/site directory missing")
        return 1

    # 1. Required root assets
    for req in ("index.html", "kr/index.html", "ru/index.html", "404.html", "robots.txt", "sitemap.xml", "llms.txt", "assets/style.css"):
        if not (site_dir / req).is_file():
            errors.append(f"Missing required site file: {req}")

    for req_data in ("market-listings.json", "used-market-index.json", "kottabolla-used-market.mjs", "pipeline-report.json"):
        p = data_dir / req_data
        if not p.is_file():
            errors.append(f"Missing required data file: {req_data}")
        elif req_data.endswith(".json"):
            try:
                json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"Invalid JSON in {req_data}: {exc}")

    # 2. Validate sitemap.xml
    sm_path = site_dir / "sitemap.xml"
    sm_urls = []
    if sm_path.is_file():
        try:
            tree = ET.fromstring(sm_path.read_text(encoding="utf-8"))
            ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in tree.findall(".//s:loc", ns):
                u = (loc.text or "").replace("https://kottabolla.uz", "")
                sm_urls.append(u)
                if not _resolves(site_dir, u):
                    errors.append(f"Sitemap URL does not resolve: {u}")
        except Exception as exc:
            errors.append(f"Invalid sitemap.xml: {exc}")

    # 3. Crawl all HTML files
    html_files = sorted(site_dir.rglob("*.html"))
    checked_links = 0
    checked_jsonld = 0
    for hf in html_files:
        rel = hf.relative_to(site_dir).as_posix()
        txt = hf.read_text(encoding="utf-8")
        if PHONE_RE.search(txt):
            errors.append(f"Phone number leaked in {rel}")
        # Check internal links
        for href in HREF_RE.findall(txt):
            checked_links += 1
            if not _resolves(site_dir, href, base_path):
                errors.append(f"Broken internal link in {rel}: {href}")
        # Check hreflang alternates
        hls = dict(HREFLANG_RE.findall(txt))
        if rel != "404.html":
            for req_hl in ("uz", "uz-Cyrl", "ru", "x-default"):
                if req_hl not in hls:
                    errors.append(f"Missing hreflang={req_hl} in {rel}")
                elif not _resolves(site_dir, hls[req_hl]):
                    errors.append(f"Broken hreflang={req_hl} target in {rel}: {hls[req_hl]}")
        # Validate JSON-LD blocks
        for raw_ld in JSONLD_RE.findall(txt):
            checked_jsonld += 1
            try:
                json.loads(raw_ld)
            except Exception as exc:
                errors.append(f"Invalid JSON-LD in {rel}: {exc}")

    print(f"Site verification: {len(html_files)} HTML pages | {len(sm_urls)} sitemap URLs | {checked_links} internal links | {checked_jsonld} JSON-LD blocks | {len(errors)} errors")
    for e in errors[:20]:
        print(f"  ✗ {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(verify())
