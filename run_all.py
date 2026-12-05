#!/usr/bin/env python3
"""One-command end-to-end runner for the Uzbekistan Car Market & Programmatic SEO Service.

Usage:
  python3 run_all.py                       # local catalog sync -> parse -> build 712-page site & feeds -> verify
  python3 run_all.py --live                # live cbu.uz + OLX v1 API + Avtoelon sync -> build -> verify
  python3 run_all.py --serve --port 8080   # build, verify, and launch live HTTP site + REST API
"""
import argparse
import json
import sys
from pathlib import Path

import collector
import server
import site_builder
import verify_site

ROOT_DIR = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description="End-to-end UZ Car Market & Programmatic SEO runner")
    p.add_argument("--live", action="store_true", help="Fetch live cbu.uz rate + OLX.uz v1 API + Avtoelon.uz")
    p.add_argument("--snapshots-dir", default=str(ROOT_DIR / "snapshots"))
    p.add_argument("--dist-dir", default=str(ROOT_DIR / "dist"))
    p.add_argument("--kottabolla-dir", default=str(ROOT_DIR.parent / "kottabolla-ref"))
    p.add_argument("--serve", action="store_true", help="Start HTTP server & REST API after build + verify")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()

    snap_dir = Path(args.snapshots_dir)
    dist_dir = Path(args.dist_dir)

    print("==> [1/3] Collecting snapshots...")
    sync_info = collector.collect(snap_dir, Path(args.kottabolla_dir), live=args.live)
    print(f"    USD/UZS={sync_info['usd_to_uzs']} ({sync_info['rate_source']}) | official_trims={sync_info['official_catalog_trims']} | secondary_files={sync_info['secondary_snapshot_files']}")

    print("==> [2/3] Parsing, indexing & building trilingual site + MDX + JSON/MJS feeds...")
    report = site_builder.build_all(snap_dir, dist_dir, usd_to_uzs=sync_info["usd_to_uzs"])
    print(json.dumps(report, ensure_ascii=False, indent=2))

    print("==> [3/3] Running full SEO & broken-link integrity gate...")
    rc = verify_site.verify(dist_dir)
    if rc != 0:
        print("FAILED: site verification reported errors!")
        sys.exit(rc)
    print("OK: service built and verified with 0 errors.")

    if args.serve:
        server.serve(args.host, args.port)


if __name__ == "__main__":
    main()
