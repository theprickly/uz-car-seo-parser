#!/usr/bin/env python3
"""Immutable deterministic evaluator for the Uzbekistan Car-Market Parser & Programmatic SEO pipeline.

Usage:
    python3 eval.py                     # evaluates on ./fixtures
    python3 eval.py --dataset ../heldout # evaluates generalization on unseen heldout snapshots
"""
import argparse
import html as html_lib
import json
import math
import re
import sys
import time
from pathlib import Path

VALID_CONDITIONS = {"new", "used"}
VALID_FUELS = {"petrol", "methane", "propane", "hybrid", "ev"}
VALID_LANGS = {"uz", "kr", "ru"}
VALID_PAGE_TYPES = {"trim", "used_market", "compare", "price_tier", "region"}
MIN_PRICE_UZS = 50_000_000
MAX_PRICE_UZS = 3_000_000_000
MAX_MILEAGE_KM = 1_000_000
MIN_WORDS_NON_THIN = 140

PHONE_RE = re.compile(r"\+998[\s\-]?\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}")
SCRIPT_JSONLD_RE = re.compile(
    r'<script\s+type=["\']application/ld\+json["\']\s*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
RAW_SCRIPT_RE = re.compile(r"<script\b(?![^>]*application/ld\+json)", re.IGNORECASE)
MD_LINK_RE = re.compile(r"\[[^\]]+\]\((/[^)\s]+)\)")
HTML_LINK_RE = re.compile(r'href=["\'](/[^"\'\s]+)["\']', re.IGNORECASE)
CYR_RE = re.compile(r"[А-Яа-яЁёЎўҚқҒғҲҳ]")
LAT_RE = re.compile(r"[A-Za-z]")
UZ_CYR_SPECIFIC_RE = re.compile(r"[ЎўҚқҒғҲҳ]")
WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ0-9''ʻʼ`-]{2,}")


def parse_frontmatter(mdx: str):
    """Parse YAML-subset frontmatter (supports scalar strings, ints, bools, lists, and 1-level dicts)."""
    if not isinstance(mdx, str) or not mdx.startswith("---\n"):
        return None, ""
    end = mdx.find("\n---\n", 4)
    if end == -1:
        return None, ""
    fm_text = mdx[4:end]
    body = mdx[end + 5:]
    data = {}
    current_map_key = None
    current_list_key = None
    for raw_line in fm_text.splitlines():
        if not raw_line.strip() or raw_line.strip().startswith("#"):
            continue
        if raw_line.startswith("  ") and current_map_key is not None:
            stripped = raw_line.strip()
            if stripped.startswith("- "):
                if not isinstance(data[current_map_key], list):
                    data[current_map_key] = []
                data[current_map_key].append(_unquote(stripped[2:].strip()))
            elif ":" in stripped:
                k, v = stripped.split(":", 1)
                if not isinstance(data[current_map_key], dict):
                    data[current_map_key] = {}
                data[current_map_key][k.strip()] = _parse_scalar(v.strip())
            else:
                return None, ""
            continue
        current_map_key = None
        current_list_key = None
        if ":" not in raw_line:
            return None, ""
        k, v = raw_line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v == "":
            data[k] = {}
            current_map_key = k
        elif v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            data[k] = [_unquote(x.strip()) for x in inner.split(",") if x.strip()] if inner else []
        else:
            data[k] = _parse_scalar(v)
    return data, body


def _unquote(s: str) -> str:
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _parse_scalar(v: str):
    if v.lower() == "true":
        return True
    if v.lower() == "false":
        return False
    if v.lower() in ("null", "none", "~"):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return _unquote(v)


def count_loc(path: Path) -> int:
    lines = path.read_text(encoding="utf-8").splitlines()
    return sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("#"))


def normalize_str(val) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).strip().lower())


def match_listings(pred_list, gt_list):
    """Deterministic greedy bipartite matching between predicted and ground-truth listings."""
    pairs = []
    for pi, p in enumerate(pred_list):
        for gi, g in enumerate(gt_list):
            if normalize_str(p.get("brand")) != g["brand"]:
                continue
            if normalize_str(p.get("model")) != g["model"]:
                continue
            if normalize_str(p.get("condition")) != g["condition"]:
                continue
            if normalize_str(p.get("source")) != g["source"]:
                continue
            score = 0.0
            if p.get("year") == g["year"]:
                score += 4.0
            if normalize_str(p.get("trim")) == g["trim"]:
                score += 4.0
            elif g["trim"] in normalize_str(p.get("trim")) or normalize_str(p.get("trim")) in g["trim"]:
                score += 1.5
            if normalize_str(p.get("region")) == g["region"]:
                score += 2.5
            if normalize_str(p.get("fuel_type")) == g["fuel_type"]:
                score += 2.0
            p_price = p.get("price_uzs", 0) or 0
            g_price = g["price_uzs"]
            rel_err = abs(p_price - g_price) / max(1, g_price)
            if rel_err <= 0.005:
                score += 5.0
            elif rel_err <= 0.05:
                score += 2.5
            elif rel_err <= 0.15:
                score += 0.5
            p_km = p.get("mileage_km", -1)
            g_km = g["mileage_km"]
            if isinstance(p_km, (int, float)) and abs(p_km - g_km) <= 500:
                score += 3.0
            if normalize_str(p.get("source_file")) == normalize_str(g["source_file"]):
                score += 1.0
            if score >= 5.0:
                pairs.append((score, -rel_err, pi, gi))
    pairs.sort(key=lambda x: (-x[0], -x[1], x[2], x[3]))
    used_p = set()
    used_g = set()
    matches = []
    for score, _, pi, gi in pairs:
        if pi not in used_p and gi not in used_g:
            used_p.add(pi)
            used_g.add(gi)
            matches.append((pi, gi))
    unmatched_gt = [gi for gi in range(len(gt_list)) if gi not in used_g]
    unmatched_pred = [pi for pi in range(len(pred_list)) if pi not in used_p]
    return matches, unmatched_gt, unmatched_pred


def check_guardrails(result, manifest):
    """Return list of hard guardrail violations (empty means PASS)."""
    violations = []
    if not isinstance(result, dict):
        return ["Pipeline did not return a dict"]
    for key, typ in (("listings", list), ("used_market_index", dict), ("seo_pages", list)):
        if key not in result or not isinstance(result[key], typ):
            violations.append(f"Missing or invalid top-level key '{key}'")
    if violations:
        return violations

    gt_models = {f"{x['brand']}-{x['model']}" for x in manifest["listings"]}
    gt_prices = [x["price_uzs"] for x in manifest["listings"]]
    gt_idx_prices = []
    for v in manifest["used_market_index"].values():
        gt_idx_prices.extend([v["median_price_uzs"], v["min_price_uzs"], v["max_price_uzs"]])
    allowed_tier_bounds = {100_000_000, 150_000_000, 200_000_000, 250_000_000, 300_000_000, 350_000_000, 400_000_000, 500_000_000, 700_000_000}
    valid_ref_prices = set(gt_prices) | set(gt_idx_prices) | allowed_tier_bounds

    # 1. Listing schema & outlier leak checks
    for i, item in enumerate(result["listings"]):
        if not isinstance(item, dict):
            violations.append(f"Listing #{i} is not a dict")
            continue
        price = item.get("price_uzs")
        if not isinstance(price, (int, float)) or isinstance(price, bool) or price < MIN_PRICE_UZS or price > MAX_PRICE_UZS:
            violations.append(f"Outlier/invalid price_uzs leaked in listing #{i}: {price}")
        km = item.get("mileage_km")
        if not isinstance(km, (int, float)) or isinstance(km, bool) or km < 0 or km > MAX_MILEAGE_KM:
            violations.append(f"Outlier/invalid mileage_km leaked in listing #{i}: {km}")
        cond = item.get("condition")
        if cond not in VALID_CONDITIONS:
            violations.append(f"Invalid condition in listing #{i}: {cond}")
        fuel = item.get("fuel_type")
        if fuel not in VALID_FUELS:
            violations.append(f"Invalid fuel_type in listing #{i}: {fuel}")
        if len(violations) >= 10:
            break

    # 2. SEO pages: duplicate slugs, unescaped markup, raw classifieds spam, hallucinated models/prices
    seen_slugs = set()
    for i, page in enumerate(result["seo_pages"]):
        if not isinstance(page, dict):
            violations.append(f"SEO page #{i} is not a dict")
            continue
        slug = page.get("slug")
        mdx = page.get("mdx")
        if not isinstance(slug, str) or not slug.startswith("/"):
            violations.append(f"Invalid slug in SEO page #{i}: {slug}")
            continue
        if slug in seen_slugs:
            violations.append(f"Duplicate SEO slug: {slug}")
        seen_slugs.add(slug)
        if not isinstance(mdx, str):
            violations.append(f"Non-string MDX in SEO page {slug}")
            continue
        if RAW_SCRIPT_RE.search(mdx):
            violations.append(f"Unescaped non-JSON-LD <script> tag in {slug}")
        if PHONE_RE.search(mdx):
            violations.append(f"Raw classifieds phone number leaked in SEO page {slug}")
        fm, body = parse_frontmatter(mdx)
        if fm is None:
            violations.append(f"Malformed Astro frontmatter in {slug}")
            continue
        # Check for raw HTML tags inside frontmatter title/h1/description
        for field in ("title", "h1", "description"):
            val = str(fm.get(field, ""))
            if "<" in val or ">" in val:
                violations.append(f"Unescaped HTML markup in frontmatter.{field} of {slug}")
        # Check grounded models
        fm_models = fm.get("models")
        if isinstance(fm_models, list):
            for m in fm_models:
                if m not in gt_models:
                    violations.append(f"Hallucinated model '{m}' in SEO page {slug}")
        elif isinstance(fm.get("model"), str) and fm.get("model"):
            if fm["model"] not in gt_models:
                violations.append(f"Hallucinated model '{fm['model']}' in SEO page {slug}")

        # Validate JSON-LD parses cleanly & prices are grounded
        blocks = SCRIPT_JSONLD_RE.findall(mdx)
        for bi, raw_json in enumerate(blocks):
            try:
                doc = json.loads(raw_json)
            except Exception as exc:
                violations.append(f"Invalid JSON-LD block #{bi} in {slug}: {exc}")
                continue
            for price_val in _extract_jsonld_prices(doc):
                if not isinstance(price_val, (int, float)) or isinstance(price_val, bool):
                    violations.append(f"Non-numeric JSON-LD price in {slug}: {price_val}")
                    continue
                if price_val < MIN_PRICE_UZS or price_val > MAX_PRICE_UZS:
                    violations.append(f"Out-of-range JSON-LD price in {slug}: {price_val}")
                    continue
                if not any(abs(price_val - ref) / max(1, ref) <= 0.025 for ref in valid_ref_prices):
                    violations.append(f"Hallucinated JSON-LD price {price_val} in {slug}")
        if len(violations) >= 10:
            break

    return violations


def _extract_jsonld_prices(node):
    prices = []
    if isinstance(node, list):
        for item in node:
            prices.extend(_extract_jsonld_prices(item))
    elif isinstance(node, dict):
        t = node.get("@type")
        if t in ("Offer", "AggregateOffer"):
            for k in ("price", "lowPrice", "highPrice"):
                if k in node and node[k] is not None:
                    prices.append(node[k])
        for v in node.values():
            if isinstance(v, (dict, list)):
                prices.extend(_extract_jsonld_prices(v))
    return prices


def _collect_jsonld_types(node, types_out, faq_count_out, offer_valid_out):
    if isinstance(node, list):
        for item in node:
            _collect_jsonld_types(item, types_out, faq_count_out, offer_valid_out)
    elif isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str):
            types_out.add(t)
        elif isinstance(t, list):
            for x in t:
                if isinstance(x, str):
                    types_out.add(x)
        if t == "FAQPage":
            ent = node.get("mainEntity", [])
            if isinstance(ent, list):
                valid_q = 0
                for q in ent:
                    if isinstance(q, dict) and q.get("@type") == "Question" and q.get("name"):
                        ans = q.get("acceptedAnswer", {})
                        if isinstance(ans, dict) and ans.get("@type") == "Answer" and ans.get("text"):
                            valid_q += 1
                faq_count_out[0] = max(faq_count_out[0], valid_q)
        if t in ("Offer", "AggregateOffer"):
            curr = node.get("priceCurrency")
            p = node.get("price") if t == "Offer" else node.get("lowPrice")
            if curr == "UZS" and isinstance(p, (int, float)) and MIN_PRICE_UZS <= p <= MAX_PRICE_UZS:
                offer_valid_out[0] = True
        for v in node.values():
            if isinstance(v, (dict, list)):
                _collect_jsonld_types(v, types_out, faq_count_out, offer_valid_out)


def check_script_fidelity(lang: str, text: str) -> bool:
    cyr = len(CYR_RE.findall(text))
    lat = len(LAT_RE.findall(text))
    total = cyr + lat
    if total < 50:
        return False
    if lang == "uz":
        return (lat / total) >= 0.85
    if lang == "kr":
        return (cyr / total) >= 0.45 and bool(UZ_CYR_SPECIFIC_RE.search(text))
    if lang == "ru":
        # Russian prose uses Cyrillic and should NOT contain Uzbek-specific Cyrillic letters ў/қ/ғ/ҳ
        return (cyr / total) >= 0.45 and not bool(UZ_CYR_SPECIFIC_RE.search(text))
    return False


def evaluate(dataset_dir: Path):
    manifest_path = dataset_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gt_listings = manifest["listings"]
    gt_index = manifest["used_market_index"]
    usd_to_uzs = manifest["usd_to_uzs"]

    repo_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(repo_dir))
    import target_pipeline  # noqa: E402

    t0 = time.perf_counter()
    result = target_pipeline.run_pipeline(str(dataset_dir), usd_to_uzs=usd_to_uzs)
    parse_ms = int(round((time.perf_counter() - t0) * 1000))
    loc = count_loc(repo_dir / "target_pipeline.py")

    # Hard guardrails
    violations = check_guardrails(result, manifest)
    if violations:
        print("metric: 0.00")
        print(f"secondary: {parse_ms}ms | 0 pages | {loc} loc")
        print("\n=== HARD GUARDRAIL VIOLATIONS (metric forced to 0.00) ===")
        for v in violations:
            print(f"  - {v}")
        return

    pred_listings = result["listings"]
    pred_index = result["used_market_index"]
    seo_pages = result["seo_pages"]

    # ------------------------------------------------------------------
    # 1. Extraction F1 + Used Metadata (35.0 pts)
    # ------------------------------------------------------------------
    matches, unmatched_gt, unmatched_pred = match_listings(pred_listings, gt_listings)
    tp = len(matches)
    precision = tp / len(pred_listings) if pred_listings else 0.0
    recall = tp / len(gt_listings) if gt_listings else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    meta_fields = [
        "brand", "model", "trim", "year", "source", "availability",
        "condition", "mileage_km", "fuel_type", "region", "credit_available", "verified",
    ]
    field_hits = 0
    field_total = len(gt_listings) * len(meta_fields)
    field_miss_examples = []
    for pi, gi in matches:
        p = pred_listings[pi]
        g = gt_listings[gi]
        for f in meta_fields:
            pv = p.get(f)
            gv = g[f]
            ok = False
            if f == "mileage_km":
                ok = isinstance(pv, (int, float)) and abs(pv - gv) <= 500
            elif isinstance(gv, bool):
                ok = pv is gv
            elif isinstance(gv, int):
                ok = pv == gv
            else:
                ok = normalize_str(pv) == normalize_str(gv)
            if ok:
                field_hits += 1
            elif len(field_miss_examples) < 12:
                field_miss_examples.append(f"{g['brand']}-{g['model']} ({g['source_file']}): {f} pred={pv!r} vs gt={gv!r}")

    meta_acc = field_hits / field_total if field_total else 0.0
    score_extract = 35.0 * (0.55 * f1 + 0.45 * meta_acc)

    # ------------------------------------------------------------------
    # 2. Price & Secondary Index Accuracy (25.0 pts)
    # ------------------------------------------------------------------
    exact_price_hits = 0
    price_miss_examples = []
    for pi, gi in matches:
        p = pred_listings[pi]
        g = gt_listings[gi]
        rel_err = abs(p["price_uzs"] - g["price_uzs"]) / max(1, g["price_uzs"])
        curr_ok = normalize_str(p.get("original_currency")) == normalize_str(g["original_currency"])
        if rel_err <= 0.005 and curr_ok:
            exact_price_hits += 1
        elif len(price_miss_examples) < 8:
            price_miss_examples.append(
                f"{g['brand']}-{g['model']} ({g['source_file']}): price={p['price_uzs']} ({p.get('original_currency')}) vs gt={g['price_uzs']} ({g['original_currency']})"
            )
    price_denom = max(len(gt_listings), len(pred_listings), 1)
    score_price_norm = 10.0 * (exact_price_hits / price_denom)

    # Outlier & duplicate reporting hygiene (3.0 pts)
    exp_out = max(1, manifest.get("expected_outliers", 1))
    exp_dup = max(1, manifest.get("expected_duplicates", 1))
    rep_out = int(result.get("rejected_outliers", 0) or 0)
    rep_dup = int(result.get("duplicates_removed", 0) or 0)
    out_acc = max(0.0, 1.0 - abs(rep_out - exp_out) / exp_out)
    dup_acc = max(0.0, 1.0 - abs(rep_dup - exp_dup) / exp_dup)
    score_hygiene = 2.0 * out_acc + 1.0 * dup_acc

    # Secondary market index accuracy (12.0 pts)
    idx_cov_pts = 0.0
    idx_med_pts = 0.0
    idx_dep_pts = 0.0
    idx_stats_pts = 0.0
    index_misses = []
    n_gt_idx = max(1, len(gt_index))
    for key, g_row in gt_index.items():
        p_row = pred_index.get(key)
        if not isinstance(p_row, dict):
            index_misses.append(f"Missing used_market_index key: {key}")
            continue
        # Sample size exact match
        if p_row.get("sample_size") == g_row["sample_size"]:
            idx_cov_pts += 1.0
        else:
            idx_cov_pts += 0.3
            index_misses.append(f"{key}: sample_size pred={p_row.get('sample_size')} vs gt={g_row['sample_size']}")
        # Median price accuracy
        pm = p_row.get("median_price_uzs", 0) or 0
        gm = g_row["median_price_uzs"]
        m_err = abs(pm - gm) / max(1, gm)
        if m_err <= 0.01:
            idx_med_pts += 1.0
        elif m_err <= 0.03:
            idx_med_pts += 0.5
            index_misses.append(f"{key}: median_price_uzs pred={pm} vs gt={gm} ({m_err*100:.1f}% err)")
        else:
            index_misses.append(f"{key}: median_price_uzs pred={pm} vs gt={gm} ({m_err*100:.1f}% err)")
        # Depreciation accuracy
        pd = p_row.get("depreciation_vs_new_pct")
        gd = g_row["depreciation_vs_new_pct"]
        if gd is None:
            if pd is None:
                idx_dep_pts += 1.0
            else:
                index_misses.append(f"{key}: depreciation pred={pd} vs gt=None")
        elif isinstance(pd, (int, float)) and abs(pd - gd) <= 0.5:
            idx_dep_pts += 1.0
        else:
            index_misses.append(f"{key}: depreciation pred={pd} vs gt={gd}")
        # Min/Max/Avg mileage
        ok_min = abs((p_row.get("min_price_uzs") or 0) - g_row["min_price_uzs"]) / max(1, g_row["min_price_uzs"]) <= 0.01
        ok_max = abs((p_row.get("max_price_uzs") or 0) - g_row["max_price_uzs"]) / max(1, g_row["max_price_uzs"]) <= 0.01
        ok_km = abs((p_row.get("avg_mileage_km") or 0) - g_row["avg_mileage_km"]) / max(1, g_row["avg_mileage_km"]) <= 0.02
        idx_stats_pts += (int(ok_min) + int(ok_max) + int(ok_km)) / 3.0

    extra_idx_keys = [k for k in pred_index if k not in gt_index]
    extra_idx_penalty = max(0.0, 1.0 - 0.15 * len(extra_idx_keys))
    score_index = extra_idx_penalty * (
        3.0 * (idx_cov_pts / n_gt_idx)
        + 5.0 * (idx_med_pts / n_gt_idx)
        + 2.5 * (idx_dep_pts / n_gt_idx)
        + 1.5 * (idx_stats_pts / n_gt_idx)
    )
    score_price_and_index = score_price_norm + score_hygiene + score_index

    # ------------------------------------------------------------------
    # 3 & 4. SEO Page Quality (20.0 pts) + Continuous Growth Yield (20.0 pts)
    # ------------------------------------------------------------------
    pages_by_slug = {}
    parsed_pages = []
    rejected_seo = []

    for p in seo_pages:
        slug = p["slug"]
        fm, body = parse_frontmatter(p["mdx"])
        rec = {"page": p, "slug": slug, "fm": fm, "body": body}
        pages_by_slug[slug] = rec
        parsed_pages.append(rec)

    # Track global uniqueness of title, h1, description
    title_counts = {}
    h1_counts = {}
    desc_counts = {}
    for rec in parsed_pages:
        fm = rec["fm"]
        t = normalize_str(fm.get("title"))
        h = normalize_str(fm.get("h1"))
        d = normalize_str(fm.get("description"))
        title_counts[t] = title_counts.get(t, 0) + 1
        h1_counts[h] = h1_counts.get(h, 0) + 1
        desc_counts[d] = desc_counts.get(d, 0) + 1

    # Helper to compute new model min prices for sensible compare check
    model_ref_price = {}
    for item in gt_listings:
        mk = f"{item['brand']}-{item['model']}"
        model_ref_price.setdefault(mk, []).append(item["price_uzs"])
    model_med_price = {k: sorted(v)[len(v) // 2] for k, v in model_ref_price.items()}

    valid_pages = []
    valid_by_type = {t: [] for t in VALID_PAGE_TYPES}
    jsonld_ok_count = 0
    links_ok_count = 0
    triplet_ok_count = 0
    unique_ok_count = 0

    for rec in parsed_pages:
        p = rec["page"]
        slug = rec["slug"]
        fm = rec["fm"]
        body = rec["body"]
        lang = p.get("lang")
        ptype = p.get("page_type")
        reasons = []

        if lang not in VALID_LANGS or fm.get("lang") != lang:
            reasons.append("invalid/mismatched lang")
        if ptype not in VALID_PAGE_TYPES or fm.get("pageType") != ptype:
            reasons.append("invalid/mismatched pageType")
        if fm.get("slug") != slug or not fm.get("canonical") or not fm.get("updatedAt"):
            reasons.append("missing frontmatter slug/canonical/updatedAt")

        t = normalize_str(fm.get("title"))
        h = normalize_str(fm.get("h1"))
        d = normalize_str(fm.get("description"))
        if not t or not h or not d or len(d) < 60:
            reasons.append("missing or too-short title/h1/description")
        is_unique = bool(t and h and d and title_counts.get(t, 0) == 1 and h1_counts.get(h, 0) == 1 and desc_counts.get(d, 0) == 1)
        if not is_unique:
            reasons.append("duplicate title/h1/description")

        # JSON-LD checks: Vehicle + Offer/AggregateOffer + FAQPage
        blocks = SCRIPT_JSONLD_RE.findall(p["mdx"])
        j_types = set()
        faq_q = [0]
        offer_ok = [False]
        for raw_json in blocks:
            try:
                doc = json.loads(raw_json)
                _collect_jsonld_types(doc, j_types, faq_q, offer_ok)
            except Exception:
                pass
        has_jsonld = ("Vehicle" in j_types) and offer_ok[0] and ("FAQPage" in j_types) and (faq_q[0] >= 2)
        if not has_jsonld:
            reasons.append(f"incomplete JSON-LD (types={sorted(j_types)}, offer={offer_ok[0]}, faq_q={faq_q[0]})")

        # Hreflang triplet completeness
        hreflang = fm.get("hreflang")
        triplet_ok = False
        if isinstance(hreflang, dict) and set(hreflang.keys()) >= VALID_LANGS:
            triplet_ok = True
            for l_code in VALID_LANGS:
                target_slug = hreflang.get(l_code)
                sib = pages_by_slug.get(target_slug)
                if not sib or sib["page"].get("lang") != l_code or sib["page"].get("page_type") != ptype:
                    triplet_ok = False
                    break
        if not triplet_ok:
            reasons.append("incomplete uz/kr/ru hreflang triplet")

        # Internal links to /vazifa/ and /solishtirish/
        body_no_jsonld = SCRIPT_JSONLD_RE.sub(" ", body)
        links = set(MD_LINK_RE.findall(body_no_jsonld)) | set(HTML_LINK_RE.findall(body_no_jsonld))
        has_vazifa = any("/vazifa/" in lnk for lnk in links)
        has_compare = any("/solishtirish/" in lnk for lnk in links)
        has_links = has_vazifa and has_compare
        if not has_links:
            reasons.append(f"missing internal links (vazifa={has_vazifa}, solishtirish={has_compare})")

        # Non-thin check & script fidelity
        clean_text = re.sub(r"<[^>]+>", " ", html_lib.unescape(body_no_jsonld))
        words = WORD_RE.findall(clean_text)
        if len(words) < MIN_WORDS_NON_THIN:
            reasons.append(f"thin page ({len(words)} words < {MIN_WORDS_NON_THIN})")
        if not check_script_fidelity(lang, f"{fm.get('title', '')} {fm.get('h1', '')} {clean_text}"):
            reasons.append(f"script/language fidelity failed for lang={lang}")

        # Page-type specific substance checks
        if ptype == "used_market":
            if not fm.get("sampleSize") or not fm.get("medianPriceUzs"):
                reasons.append("used_market page missing aggregated sampleSize/medianPriceUzs")
        elif ptype == "compare":
            mods = fm.get("models")
            if not isinstance(mods, list) or len(mods) != 2 or mods[0] == mods[1]:
                reasons.append("compare page must specify 2 distinct models")
            elif mods[0] in model_med_price and mods[1] in model_med_price:
                p1, p2 = model_med_price[mods[0]], model_med_price[mods[1]]
                if max(p1, p2) / max(1, min(p1, p2)) > 1.65:
                    reasons.append(f"nonsensical compare pair {mods[0]} vs {mods[1]} (price ratio > 1.65)")

        if is_unique:
            unique_ok_count += 1
        if has_jsonld:
            jsonld_ok_count += 1
        if triplet_ok:
            triplet_ok_count += 1
        if has_links:
            links_ok_count += 1

        if reasons:
            if len(rejected_seo) < 15:
                rejected_seo.append(f"{slug} [{ptype}/{lang}]: {'; '.join(reasons)}")
        else:
            valid_pages.append(rec)
            valid_by_type[ptype].append(rec)

    total_pages = len(parsed_pages)
    avg_sim = 0.0
    diversity_score = 0.0
    if total_pages == 0 or len(valid_pages) == 0:
        score_seo_quality = 0.0
    else:
        valid_ratio = len(valid_pages) / total_pages
        uniq_ratio = unique_ok_count / total_pages
        trip_ratio = triplet_ok_count / total_pages
        jsonld_ratio = jsonld_ok_count / total_pages
        links_ratio = links_ok_count / total_pages
        # Measure content diversity (anti-template-spam): compare 4-gram Jaccard within same (page_type, lang)
        by_group = {}
        for rec in valid_pages:
            gk = (rec["page"]["page_type"], rec["page"]["lang"])
            body_plain = SCRIPT_JSONLD_RE.sub(" ", rec["body"])
            toks = [w.lower() for w in WORD_RE.findall(body_plain)]
            grams = set(zip(toks, toks[1:], toks[2:], toks[3:])) if len(toks) >= 4 else set()
            by_group.setdefault(gk, []).append(grams)
        pair_sims = []
        for g_list in by_group.values():
            for i in range(len(g_list)):
                for j in range(i + 1, min(len(g_list), i + 6)):
                    a, b = g_list[i], g_list[j]
                    union = len(a | b)
                    if union > 0:
                        pair_sims.append(len(a & b) / union)
        avg_sim = (sum(pair_sims) / len(pair_sims)) if pair_sims else 0.0
        # avg_sim <= 0.45 gets full 1.0 diversity; avg_sim >= 0.85 drops to 0.2
        diversity_score = max(0.2, min(1.0, (0.85 - avg_sim) / 0.40)) if pair_sims else 0.7
        min_scale = min(1.0, len(valid_pages) / 12.0)
        score_seo_quality = 20.0 * min_scale * (
            0.30 * valid_ratio
            + 0.15 * uniq_ratio
            + 0.15 * trip_ratio
            + 0.15 * jsonld_ratio
            + 0.10 * links_ratio
            + 0.15 * diversity_score
        )

    # Continuous Growth Yield (20.0 pts — 4.0 pts per page type)
    distinct_new_trims = {
        (x["brand"], x["model"], x["trim"]) for x in gt_listings if x["condition"] == "new"
    }
    distinct_regions = {x["region"] for x in gt_listings}
    targets = {
        "trim": max(3, min(12, len(distinct_new_trims)) * 3),
        "used_market": max(3, min(10, len(gt_index)) * 3),
        "compare": 30,     # 10 sensible pairs * 3 locales
        "price_tier": 9,   # 3 tiers * 3 locales
        "region": max(3, min(7, len(distinct_regions)) * 3),
    }
    score_growth = 0.0
    growth_detail = {}
    for pt in ("trim", "used_market", "compare", "price_tier", "region"):
        cnt = len(valid_by_type[pt])
        tgt = targets[pt]
        pts = 4.0 * min(1.0, cnt / tgt)
        score_growth += pts
        growth_detail[pt] = (cnt, tgt, pts)

    total_metric = round(score_extract + score_price_and_index + score_seo_quality + score_growth, 2)

    print(f"metric: {total_metric:.2f}")
    print(f"secondary: {parse_ms}ms | {len(valid_pages)} pages | {loc} loc")
    print("\n=== SCORE BREAKDOWN ===")
    print(f"  1. Extraction F1 + Metadata : {score_extract:5.2f} / 35.00  (TP={tp}/{len(gt_listings)}, pred={len(pred_listings)}, F1={f1:.3f}, meta={meta_acc:.3f})")
    print(f"  2. Price & Secondary Index  : {score_price_and_index:5.2f} / 25.00  (price={score_price_norm:.2f}/10, hygiene={score_hygiene:.2f}/3, index={score_index:.2f}/12)")
    print(f"  3. SEO Page Quality         : {score_seo_quality:5.2f} / 20.00  (valid={len(valid_pages)}/{total_pages}, diversity={diversity_score:.2f}, avg_4gram_sim={avg_sim:.2f})")
    print(f"  4. Continuous Growth Yield  : {score_growth:5.2f} / 20.00  " + " ".join(f"{k}={v[0]}/{v[1]}" for k, v in growth_detail.items()))

    if unmatched_gt:
        print(f"\n=== TOP MISSED LISTINGS ({len(unmatched_gt)} total) ===")
        for gi in unmatched_gt[:10]:
            g = gt_listings[gi]
            print(f"  - [{g['source']}/{g['condition']}] {g['brand']} {g['model']} {g['trim']} {g['year']} | {g['price_uzs']} UZS | {g['mileage_km']}km | {g['fuel_type']} | {g['region']} ({g['source_file']})")
    if unmatched_pred:
        print(f"\n=== EXTRA / UNMATCHED PREDICTIONS ({len(unmatched_pred)} total) ===")
        for pi in unmatched_pred[:8]:
            p = pred_listings[pi]
            print(f"  - {p.get('source')}/{p.get('condition')} {p.get('brand')} {p.get('model')} {p.get('trim')} {p.get('year')} | {p.get('price_uzs')} ({p.get('source_file')})")
    if field_miss_examples:
        print("\n=== TOP METADATA MISSES ===")
        for ex in field_miss_examples[:10]:
            print(f"  - {ex}")
    if price_miss_examples:
        print("\n=== TOP PRICE NORMALIZATION MISSES ===")
        for ex in price_miss_examples[:8]:
            print(f"  - {ex}")
    if index_misses:
        print("\n=== TOP USED_MARKET_INDEX MISSES ===")
        for ex in index_misses[:10]:
            print(f"  - {ex}")
    if rejected_seo:
        print(f"\n=== TOP REJECTED SEO PAGES ({total_pages - len(valid_pages)} rejected) ===")
        for ex in rejected_seo[:10]:
            print(f"  - {ex}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(Path(__file__).resolve().parent / "fixtures"))
    args = parser.parse_args()
    evaluate(Path(args.dataset).resolve())


if __name__ == "__main__":
    main()
