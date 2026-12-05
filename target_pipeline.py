"""Uzbekistan New + Secondary Car Market Parser & Programmatic SEO Generator (kottabolla.uz)."""
import html as html_lib
from html.parser import HTMLParser
import json
import re
import statistics
from pathlib import Path

SITE_BASE = "https://kottabolla.uz"
UPDATED_AT = "2026-12-05"
MIN_PRICE_UZS = 50_000_000
MAX_PRICE_UZS = 3_000_000_000
MAX_MILEAGE_KM = 1_000_000

BRAND_ALIASES = {
    "chevrolet": "chevrolet", "шевроле": "chevrolet", "шевролет": "chevrolet", "chev": "chevrolet",
    "byd": "byd", "бид": "byd", "бйд": "byd",
    "kia": "kia", "киа": "kia", "кия": "kia",
    "chery": "chery", "чери": "chery",
    "haval": "haval", "хавал": "haval", "хавэйл": "haval",
    "hyundai": "hyundai", "хундай": "hyundai", "хёндай": "hyundai", "хендай": "hyundai",
    "changan": "changan", "чанган": "changan",
    "geely": "geely", "джили": "geely",
    "leapmotor": "leapmotor", "липмотор": "leapmotor",
    "toyota": "toyota", "тойота": "toyota",
    "volkswagen": "volkswagen", "фольксваген": "volkswagen",
    "jetta": "jetta", "джетта": "jetta",
    "mg": "mg", "li": "li", "li auto": "li",
}

MODEL_ALIASES = [
    ("song plus dm-i", "song-plus"), ("song plus", "song-plus"), ("сонг плюс", "song-plus"),
    ("song pro", "song-pro"), ("сонг про", "song-pro"),
    ("tiggo 7 pro", "tiggo-7-pro"), ("тигго 7 про", "tiggo-7-pro"),
    ("tiggo 8 pro", "tiggo-8-pro"), ("тигго 8 про", "tiggo-8-pro"),
    ("equinox phev", "equinox-phev"), ("эквинокс", "equinox-phev"),
    ("cs55 plus", "cs55-plus"), ("cs55", "cs55-plus"),
    ("yuan up", "yuan-up"), ("seal 6", "seal-6"), ("sealion 7", "sealion-7"),
    ("land cruiser", "land-cruiser"),
    ("cobalt", "cobalt"), ("кобальт", "cobalt"), ("кобалт", "cobalt"),
    ("onix", "onix"), ("оникс", "onix"),
    ("tracker", "tracker"), ("трекер", "tracker"),
    ("gentra", "gentra"), ("жентра", "gentra"), ("джентра", "gentra"), ("lacetti", "gentra"), ("лачетти", "gentra"),
    ("damas", "damas"), ("дамас", "damas"),
    ("captiva", "captiva"), ("каптива", "captiva"),
    ("malibu", "malibu"), ("малибу", "malibu"),
    ("chazor", "chazor"), ("чазор", "chazor"),
    ("seagull", "seagull"), ("сигал", "seagull"),
    ("e2", "e2"),
    ("sonet", "sonet"), ("сонет", "sonet"),
    ("k5", "k5"), ("к5", "k5"),
    ("sportage", "sportage"), ("спортейдж", "sportage"),
    ("jolion", "jolion"), ("джолион", "jolion"), ("жолион", "jolion"),
    ("elantra", "elantra"), ("элантра", "elantra"),
    ("tucson", "tucson"), ("тусон", "tucson"), ("туссан", "tucson"),
    ("accent", "accent"), ("акцент", "accent"),
    ("coolray", "coolray"), ("кулрей", "coolray"),
    ("c10", "c10"),
    ("camry", "camry"), ("камри", "camry"),
]

# Implied brand when Cyrillic/short ads omit brand (e.g. "Лачетти Жентра")
MODEL_DEFAULT_BRAND = {
    "cobalt": "chevrolet", "onix": "chevrolet", "tracker": "chevrolet",
    "gentra": "chevrolet", "damas": "chevrolet", "captiva": "chevrolet",
    "malibu": "chevrolet", "equinox-phev": "chevrolet",
    "chazor": "byd", "song-plus": "byd", "song-pro": "byd", "yuan-up": "byd",
    "seagull": "byd", "seal-6": "byd", "e2": "byd",
    "sonet": "kia", "k5": "kia", "sportage": "kia",
    "tiggo-7-pro": "chery", "jolion": "haval",
    "elantra": "hyundai", "tucson": "hyundai", "accent": "hyundai",
    "cs55-plus": "changan", "coolray": "geely", "c10": "leapmotor", "camry": "toyota",
}

REGION_RULES = [
    ("toshkent", ["toshkent", "ташкент", "тошкент", "chirchiq", "чирчик", "angren", "ангрен", "olmaliq", "алмалык"]),
    ("samarqand", ["samarqand", "самарканд", "самарқанд", "urgut", "ургут", "kattaqo"]),
    ("buxoro", ["buxoro", "бухара", "бухоро", "g'ijduvon", "гиждуван"]),
    ("fargona-vodiysi", [
        "farg'ona", "fargona", "фергана", "фарғона", "andijon", "андижан", "андижон",
        "namangan", "наманган", "qo'qon", "коканд", "қўқон", "marg'ilon", "маргилан", "asaka", "асака",
    ]),
    ("qarshi", ["qarshi", "карши", "қарши", "qashqadaryo", "кашкадар", "shahrisabz", "шахрисабз"]),
    ("nukus", ["nukus", "нукус", "qoraqalpog", "каракалпак"]),
    ("termiz", ["termiz", "термез", "термиз", "surxondaryo", "сурхандар", "denov", "денау"]),
]

CYR_TO_LAT_TRIM = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu",
    "я": "ya", "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}

OUTLIER_PRICE_WORDS = ("обмен", "договорн", "kelishil", "келишил", "торг без цены", "almash")


def slugify(text: str) -> str:
    s = str(text or "").lower().strip()
    out = []
    for ch in s:
        out.append(CYR_TO_LAT_TRIM.get(ch, ch))
    s = "".join(out)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def normalize_trim(raw: str) -> str:
    s = str(raw or "").strip()
    s = re.sub(r"\bпозиц\w*\b", "pozitsiya", s, flags=re.I)
    s = re.sub(r"\b20\d{2}\b", "", s)
    s = re.sub(r"[,\—–|•]+", " ", s)
    slug = slugify(s)
    return slug or "base"


def detect_region(text: str, default: str = "toshkent") -> str:
    low = str(text or "").lower()
    for reg, keys in REGION_RULES:
        if any(k in low for k in keys):
            return reg
    return default


def detect_fuel(text: str) -> str:
    low = str(text or "").lower()
    if any(k in low for k in ("метан", "metan", "methane", "cng", "агнкс")):
        return "methane"
    if any(k in low for k in ("пропан", "propan", "propane", "lpg")):
        return "propane"
    if any(k in low for k in ("гибрид", "hybrid", "phev", "dm-i", "dmi")):
        return "hybrid"
    if any(k in low for k in ("электро", "elektr", "electric")) or re.search(r"\bev\b", low):
        return "ev"
    return "petrol"


def detect_credit(text: str) -> bool:
    low = str(text or "").lower()
    if any(k in low for k in ("кредит нет", "без кредита", "kredit yo'q")):
        return False
    return any(k in low for k in ("кредит", "рассроч", "kredit", "bo'lib to'lash", "выкуп", "installment"))


def detect_verified(text: str) -> bool:
    low = str(text or "").lower()
    return any(k in low for k in ("проверен", "tasdiqlangan", "verified", "flag-verified"))


def parse_mileage(raw):
    """Return (mileage_km, is_outlier)."""
    if raw is None:
        return 0, False
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        km = int(round(raw))
        if 0 <= km <= MAX_MILEAGE_KM:
            return km, False
        return None, True
    s = str(raw).lower()
    m_k = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:тыс\.?|минг|ming)\s*(?:км|km)", s)
    if m_k:
        km = int(round(float(m_k.group(1).replace(",", ".")) * 1000))
        return (km, False) if 0 <= km <= MAX_MILEAGE_KM else (None, True)
    m_plain = re.search(r"(\d[\d\s]*\d|\d+)\s*(?:км|km)\b", s)
    if m_plain:
        km = int(re.sub(r"\s+", "", m_plain.group(1)))
        return (km, False) if 0 <= km <= MAX_MILEAGE_KM else (None, True)
    return 0, False


class _Node:
    __slots__ = ("tag", "attrs", "children", "text_parts")

    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = attrs
        self.children = []
        self.text_parts = []

    def text(self) -> str:
        parts = list(self.text_parts)
        for ch in self.children:
            t = ch.text()
            if t:
                parts.append(t)
        return re.sub(r"\s+", " ", " ".join(parts)).strip()

    def iter_descendants(self):
        for ch in self.children:
            yield ch
            yield from ch.iter_descendants()


class _DOMBuilder(HTMLParser):
    VOID = {"meta", "link", "br", "hr", "img", "input"}

    def __init__(self):
        super().__init__()
        self.root = _Node("root", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        node = _Node(t, {k.lower(): (v or "") for k, v in attrs})
        self.stack[-1].children.append(node)
        if t not in self.VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        t = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == t:
                del self.stack[i:]
                break

    def handle_data(self, data):
        txt = data.strip()
        if txt:
            self.stack[-1].text_parts.append(txt)


def _is_ad_container(node: _Node) -> bool:
    if node.tag not in ("div", "article", "section", "li"):
        return False
    attrs = node.attrs
    if any(k in attrs for k in ("data-ad-id", "data-id", "data-uid", "data-key")):
        return True
    testid = attrs.get("data-testid", "").lower()
    if any(k in testid for k in ("ad-item", "ad-card", "listing-item")):
        return True
    cls = attrs.get("class", "").lower()
    if re.search(r"(?:^|\s)(?:[a-z0-9]+-)?(?:card|elem|offer-row|listing-item)(?:\s|$)", cls):
        return True
    return False


def _detect_platform(text: str) -> str:
    low = text.lower()
    if "olx.uz" in low or "olx-card" in low or "olx-list" in low:
        return "olx"
    if "avtoelon" in low:
        return "avtoelon"
    if "uzum_avto" in low or "uzum-avto" in low:
        return "uzum_avto"
    return "official_dealer"


def parse_secondary_html(path: Path, usd_to_uzs: int):
    text = path.read_text(encoding="utf-8")
    source = _detect_platform(text)
    if source == "official_dealer":
        return [], 0

    parser = _DOMBuilder()
    parser.feed(text)

    # Collect leaf-most ad containers
    containers = []
    for node in parser.root.iter_descendants():
        if _is_ad_container(node):
            if not any(_is_ad_container(desc) for desc in node.iter_descendants()):
                containers.append(node)

    listings = []
    outliers = 0
    for idx, card in enumerate(containers):
        title_node = None
        price_node = None
        city_text = ""
        meta_parts = []
        for desc in card.iter_descendants():
            cls = desc.attrs.get("class", "").lower()
            if title_node is None and (desc.tag in ("h1", "h2", "h3", "h4", "h5") or "title" in cls or desc.tag == "a"):
                title_node = desc
            elif price_node is None and (any(k in cls for k in ("price", "cost", "amount")) or desc.tag == "strong"):
                price_node = desc
            else:
                if "city" in cls or "region" in cls or "loc" in cls:
                    city_text += " " + desc.text()
                if not desc.children:
                    meta_parts.append(desc.text())
        if title_node is None or price_node is None:
            continue

        title_txt = title_node.text()
        price_txt = price_node.text()
        meta_txt = " ".join(meta_parts)
        full_no_title = f"{price_txt} {meta_txt}"

        p_uzs, curr, p_out = parse_price(price_txt, usd_to_uzs)
        if p_out or not p_uzs:
            outliers += 1
            continue

        km, km_out = parse_mileage(meta_txt)
        if km_out:
            outliers += 1
            continue

        brand, model, trim = extract_brand_model_trim(title_txt)
        if not brand:
            continue

        year = extract_year(f"{title_txt} {meta_txt}", 2023)
        fuel = detect_fuel(f"{meta_txt} {title_txt}")
        region = detect_region(city_text or meta_txt, "toshkent")
        credit = detect_credit(meta_txt)
        verified = detect_verified(meta_txt)
        ext_id = card.attrs.get("data-ad-id") or card.attrs.get("data-id") or card.attrs.get("data-uid") or card.attrs.get("data-key") or f"{source}-{idx}"

        listings.append({
            "listing_id": ext_id,
            "brand": brand, "model": model, "trim": trim, "year": year,
            "source": source, "availability": "in_stock", "condition": "used",
            "price_uzs": p_uzs, "original_currency": curr, "mileage_km": km,
            "fuel_type": fuel, "region": region,
            "credit_available": credit, "verified": verified,
            "source_file": path.name,
        })
    return listings, outliers


def parse_secondary_json(path: Path, usd_to_uzs: int):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return [], 0
    env_str = json.dumps({k: v for k, v in data.items() if not isinstance(v, (list, dict))}, ensure_ascii=False).lower()
    source = _detect_platform(env_str)
    if source == "official_dealer":
        return [], 0
    records = _find_json_records(data)
    listings = []
    outliers = 0
    for idx, item in enumerate(records):
        brand_raw = item.get("brand") or item.get("make") or ""
        model_raw = item.get("model") or item.get("name") or ""
        trim_raw = item.get("trim") or item.get("configuration") or item.get("edition") or "base"
        brand, model, trim = extract_brand_model_trim("", str(brand_raw), str(model_raw), str(trim_raw))
        if not brand:
            continue

        raw_p = item.get("price") if item.get("price") is not None else item.get("priceAmount")
        curr_hint = str(item.get("currency") or item.get("priceCurrency") or "UZS")
        p_uzs, curr, p_out = parse_price(raw_p, usd_to_uzs, curr_hint)
        if p_out or not p_uzs:
            outliers += 1
            continue

        raw_km = item.get("mileage_km") if "mileage_km" in item else item.get("odometerKm")
        km, km_out = parse_mileage(raw_km)
        if km_out:
            outliers += 1
            continue

        cond = item.get("condition")
        if cond not in ("new", "used"):
            cond = "new" if item.get("isNew") is True else "used"
        year = int(item.get("year") or item.get("modelYear") or 2024)
        fuel = detect_fuel(item.get("fuel") or item.get("fuelKind") or "petrol")
        region = detect_region(str(item.get("city") or item.get("location") or "Toshkent"))
        credit = bool(item.get("credit_available") if "credit_available" in item else item.get("installmentAvailable", False))
        verified = bool(item.get("verified_plate") if "verified_plate" in item else item.get("inspectionPassed", False))
        ext_id = str(item.get("id") or item.get("vehicleId") or f"{source}-{idx}")

        listings.append({
            "listing_id": ext_id,
            "brand": brand, "model": model, "trim": trim, "year": year,
            "source": source, "availability": "in_stock", "condition": cond,
            "price_uzs": p_uzs, "original_currency": curr, "mileage_km": km,
            "fuel_type": fuel, "region": region,
            "credit_available": credit, "verified": verified,
            "source_file": path.name,
        })
    return listings, outliers


def deduplicate_listings(listings):
    """Deduplicate exact/cross-posted listings using canonical vehicle fingerprint."""
    seen_fp = set()
    unique = []
    dups = 0
    for item in listings:
        fp = (
            item["brand"],
            item["model"],
            item["condition"],
            item["year"],
            item["region"],
            item["mileage_km"],
            int(round(item["price_uzs"] / 500_000)),
            item["fuel_type"],
            item["trim"] if item["condition"] == "new" else "",
        )
        if fp in seen_fp:
            dups += 1
            continue
        seen_fp.add(fp)
        unique.append(item)
    return unique, dups


def build_used_market_index(listings):
    """Aggregate secondary-market medians, mileage, fuel/region breakdowns, and depreciation vs new."""
    new_prices = {}
    used_groups = {}
    for item in listings:
        key = f"{item['brand']}-{item['model']}"
        if item["condition"] == "new":
            new_prices.setdefault(key, []).append(item["price_uzs"])
        else:
            used_groups.setdefault(key, []).append(item)

    index = {}
    for key, rows in sorted(used_groups.items()):
        prices = sorted(r["price_uzs"] for r in rows)
        med = int(round(statistics.median(prices)))
        avg_km = int(round(sum(r["mileage_km"] for r in rows) / len(rows)))
        dep = None
        if key in new_prices:
            new_med = statistics.median(new_prices[key])
            dep = round((new_med - med) / new_med * 100.0, 1)
        fuels = {}
        regions = {}
        for r in rows:
            fuels[r["fuel_type"]] = fuels.get(r["fuel_type"], 0) + 1
            regions[r["region"]] = regions.get(r["region"], 0) + 1
        index[key] = {
            "brand": rows[0]["brand"],
            "model": rows[0]["model"],
            "median_price_uzs": med,
            "min_price_uzs": prices[0],
            "max_price_uzs": prices[-1],
            "sample_size": len(rows),
            "avg_mileage_km": avg_km,
            "depreciation_vs_new_pct": dep,
            "fuel_breakdown": fuels,
            "region_breakdown": regions,
        }
    return index


def detect_availability(text: str) -> str:
    low = str(text or "").lower()
    if any(k in low for k in ("заказ", "preorder", "pre-order", "buyurtma")):
        return "preorder"
    return "in_stock"


def parse_price(raw, usd_to_uzs: int = 12900, currency_hint: str = ""):
    """Return (price_uzs, original_currency, is_outlier). Returns (None, None, True) on outlier."""
    if raw is None:
        return None, None, True
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        curr = (currency_hint or "UZS").upper()
        if curr == "USD":
            uzs = int(round(raw * usd_to_uzs))
        else:
            uzs = int(round(raw))
        if MIN_PRICE_UZS <= uzs <= MAX_PRICE_UZS:
            return uzs, curr, False
        return None, curr, True

    s = html_lib.unescape(str(raw)).strip()
    low = s.lower()
    if not low or any(w in low for w in OUTLIER_PRICE_WORDS):
        return None, None, True

    is_usd = ("$" in low or "у.е" in low or "usd" in low or currency_hint.upper() == "USD")
    is_mln = any(k in low for k in ("млн", "mln", "миллион"))

    m = re.search(r"(\d[\d\s.,]*\d|\d+)", low)
    if not m:
        return None, None, True
    num_str = m.group(1).replace(" ", "")
    if is_mln:
        num_str = num_str.replace(",", ".")
        try:
            val = float(num_str)
        except ValueError:
            return None, None, True
        uzs = int(round(val * 1_000_000))
        curr = "UZS"
    elif is_usd:
        num_str = num_str.replace(",", "").replace(".", "")
        try:
            val = int(num_str)
        except ValueError:
            return None, None, True
        uzs = int(round(val * usd_to_uzs))
        curr = "USD"
    else:
        num_str = num_str.replace(",", "").replace(".", "")
        try:
            uzs = int(num_str)
        except ValueError:
            return None, None, True
        curr = "UZS"

    if MIN_PRICE_UZS <= uzs <= MAX_PRICE_UZS:
        return uzs, curr, False
    return None, curr, True


def extract_brand_model_trim(title: str, brand_hint: str = "", model_hint: str = "", trim_hint: str = ""):
    """Extract canonical (brand, model, trim) from free text or structured fields."""
    full = f"{brand_hint} {model_hint} {title}".strip()
    low = full.lower()

    brand = None
    if brand_hint:
        brand = BRAND_ALIASES.get(brand_hint.strip().lower())
    if not brand:
        for alias, canon in sorted(BRAND_ALIASES.items(), key=lambda x: -len(x[0])):
            if re.search(rf"(?<![a-zа-яёўқғҳ]){re.escape(alias)}(?![a-zа-яёўқғҳ])", low):
                brand = canon
                break

    model = None
    matched_model_span = None
    target_for_model = (model_hint or full).lower()
    for alias, canon in MODEL_ALIASES:
        m = re.search(rf"(?<![a-zа-яёўқғҳ0-9]){re.escape(alias)}(?![a-zа-яёўқғҳ0-9])", target_for_model)
        if m:
            model = canon
            matched_model_span = alias
            break
    if not model and model_hint:
        model = slugify(model_hint)
    if not brand and model in MODEL_DEFAULT_BRAND:
        brand = MODEL_DEFAULT_BRAND[model]
    if not brand or not model:
        return None, None, None

    if trim_hint:
        trim = normalize_trim(trim_hint)
    else:
        # Derive trim by removing brand, model aliases, and year from title
        rem = title
        for alias in sorted(BRAND_ALIASES.keys(), key=lambda x: -len(x)):
            rem = re.sub(rf"(?<![a-zа-яёўқғҳ]){re.escape(alias)}(?![a-zа-яёўқғҳ])", " ", rem, flags=re.I)
        for alias, canon in MODEL_ALIASES:
            if canon == model:
                rem = re.sub(rf"(?<![a-zа-яёўқғҳ0-9]){re.escape(alias)}(?![a-zа-яёўқғҳ0-9])", " ", rem, flags=re.I)
        # Drop redundant leading "4 позиция" only when followed by a named trim (not bare AT/MT)
        rem = re.sub(r"\b\d\s*позиц\w*\s+(?!(?:at|mt|cvt|dct)\b)(?=[a-z]{2,})", "", rem, flags=re.I)
        trim = normalize_trim(rem)
    return brand, model, trim


def strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def extract_year(text: str, default: int = 2026) -> int:
    m = re.search(r"\b(20[12]\d)\b", str(text or ""))
    return int(m.group(1)) if m else default


def parse_dealer_html(path: Path, usd_to_uzs: int):
    text = path.read_text(encoding="utf-8")
    low = text.lower()
    if any(p in low for p in ("olx.uz", "avtoelon.uz", "uzum_avto", "uzum-avto")):
        return [], 0

    listings = []
    outliers = 0
    page_region = detect_region(re.search(r'data-(?:city|region)=["\']([^"\']+)', text, re.I).group(1) if re.search(r'data-(?:city|region)=["\']([^"\']+)', text, re.I) else "", "toshkent")
    page_credit = detect_credit(text)

    # 1. Embedded JSON-LD Vehicle/ItemList
    for raw_ld in re.findall(r'<script\s+type=["\']application/ld\+json["\']\s*>(.*?)</script>', text, re.S | re.I):
        try:
            doc = json.loads(raw_ld)
        except Exception:
            continue
        items = doc.get("itemListElement", [doc]) if isinstance(doc, dict) else (doc if isinstance(doc, list) else [])
        for obj in items:
            if not isinstance(obj, dict) or obj.get("@type") not in ("Vehicle", "Car", "Product"):
                continue
            b_raw = obj.get("brand", {})
            b_name = b_raw.get("name", "") if isinstance(b_raw, dict) else str(b_raw)
            brand, model, trim = extract_brand_model_trim(
                str(obj.get("name", "")), b_name, str(obj.get("model", "")), str(obj.get("vehicleConfiguration", ""))
            )
            if not brand:
                continue
            offers = obj.get("offers", {})
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            p_uzs, curr, is_out = parse_price(offers.get("price"), usd_to_uzs, str(offers.get("priceCurrency", "UZS")))
            if is_out or not p_uzs:
                outliers += 1
                continue
            avail = "preorder" if "preorder" in str(offers.get("availability", "")).lower() else "in_stock"
            listings.append({
                "listing_id": f"dealer-{brand}-{model}-{trim}-{extract_year(obj.get('modelDate'))}",
                "brand": brand, "model": model, "trim": trim,
                "year": extract_year(obj.get("modelDate"), 2026),
                "source": "official_dealer", "availability": avail, "condition": "new",
                "price_uzs": p_uzs, "original_currency": curr, "mileage_km": 0,
                "fuel_type": detect_fuel(obj.get("fuelType", "petrol")),
                "region": page_region, "credit_available": page_credit,
                "verified": True, "source_file": path.name,
            })
    if listings:
        return listings, outliers

    # 2. Data-attribute rows (<div ... data-brand="..." data-price="...">)
    for m in re.finditer(r"<(?:div|tr|article|li)\b([^>]*data-brand=[^>]*)>", text, re.I):
        attrs = dict(re.findall(r'data-([a-z0-9_-]+)=["\']([^"\']*)["\']', m.group(1), re.I))
        brand, model, trim = extract_brand_model_trim("", attrs.get("brand", ""), attrs.get("model", ""), attrs.get("trim", ""))
        if not brand:
            continue
        p_uzs, curr, is_out = parse_price(attrs.get("price"), usd_to_uzs, attrs.get("currency", "UZS"))
        if is_out or not p_uzs:
            outliers += 1
            continue
        listings.append({
            "listing_id": f"dealer-{brand}-{model}-{trim}-{extract_year(attrs.get('year'))}",
            "brand": brand, "model": model, "trim": trim,
            "year": extract_year(attrs.get("year"), 2026),
            "source": "official_dealer", "availability": detect_availability(attrs.get("stock", "in_stock")),
            "condition": "new", "price_uzs": p_uzs, "original_currency": curr, "mileage_km": 0,
            "fuel_type": detect_fuel(attrs.get("fuel", "petrol")),
            "region": detect_region(attrs.get("city", attrs.get("region", "")), page_region),
            "credit_available": attrs.get("credit", "").lower() in ("true", "1", "yes"),
            "verified": True, "source_file": path.name,
        })
    if listings:
        return listings, outliers

    # 3. HTML price tables (<tr> with <td> cells)
    for row_html in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.S | re.I):
        cells = [strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.S | re.I)]
        if len(cells) < 5:
            continue
        brand, model, trim = extract_brand_model_trim(cells[0], trim_hint=cells[1])
        if not brand:
            continue
        year = extract_year(cells[2], 2026)
        fuel = detect_fuel(cells[3])
        avail = detect_availability(cells[4])
        p_uzs, curr, is_out = parse_price(cells[5], usd_to_uzs)
        if is_out or not p_uzs:
            outliers += 1
            continue
        credit = detect_credit(cells[6]) if len(cells) > 6 else False
        listings.append({
            "listing_id": f"dealer-{brand}-{model}-{trim}-{year}",
            "brand": brand, "model": model, "trim": trim, "year": year,
            "source": "official_dealer", "availability": avail, "condition": "new",
            "price_uzs": p_uzs, "original_currency": curr, "mileage_km": 0,
            "fuel_type": fuel, "region": page_region,
            "credit_available": credit, "verified": True, "source_file": path.name,
        })
    if listings:
        return listings, outliers

    # 4. Generic dealer cards (<div class="...card..."> or <article ...>)
    card_blocks = re.findall(r'<(?:article|div)\b([^>]*class=["\'][^"\']*(?:card|spec)[^"\']*["\'][^>]*)>(.*?)</(?:article|div)>', text, re.S | re.I)
    for attrs_str, inner in card_blocks:
        h_m = re.search(r"<h[1-4][^>]*>(.*?)</h[1-4]>", inner, re.S | re.I)
        if not h_m:
            continue
        title_txt = strip_tags(h_m.group(1))
        parts = re.split(r"\s+[—–-]\s+", title_txt, maxsplit=1)
        brand, model, trim = extract_brand_model_trim(parts[0], trim_hint=parts[1] if len(parts) > 1 else "")
        if not brand:
            continue
        p_m = re.search(r'class=["\'][^"\']*(?:price|cost|amount)[^"\']*["\'][^>]*>(.*?)</', inner, re.S | re.I)
        p_txt = strip_tags(p_m.group(1)) if p_m else ""
        p_uzs, curr, is_out = parse_price(p_txt, usd_to_uzs)
        if is_out or not p_uzs:
            outliers += 1
            continue
        plain = strip_tags(inner)
        city_m = re.search(r'data-(?:city|region)=["\']([^"\']+)', attrs_str, re.I)
        reg = detect_region(city_m.group(1) if city_m else plain, page_region)
        listings.append({
            "listing_id": f"dealer-{brand}-{model}-{trim}-{extract_year(plain)}",
            "brand": brand, "model": model, "trim": trim, "year": extract_year(plain, 2026),
            "source": "official_dealer", "availability": detect_availability(plain), "condition": "new",
            "price_uzs": p_uzs, "original_currency": curr, "mileage_km": 0,
            "fuel_type": detect_fuel(plain), "region": reg,
            "credit_available": detect_credit(plain), "verified": True, "source_file": path.name,
        })
    return listings, outliers


def _find_json_records(data):
    """Recursively find the list of vehicle record dicts in arbitrary JSON envelopes."""
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data
    if isinstance(data, dict):
        for k in ("models", "items", "vehicles", "listings", "cars"):
            if isinstance(data.get(k), list):
                return data[k]
        for v in data.values():
            if isinstance(v, (dict, list)):
                found = _find_json_records(v)
                if found:
                    return found
    return []


def parse_dealer_json(path: Path, usd_to_uzs: int):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return [], 0
    env_str = json.dumps({k: v for k, v in data.items() if not isinstance(v, (list, dict))}, ensure_ascii=False).lower()
    if "uzum" in env_str or "olx" in env_str or "avtoelon" in env_str:
        return [], 0
    records = _find_json_records(data)
    if not records:
        return [], 0
    top_city = data.get("city") or (data.get("catalog", {}).get("region") if isinstance(data.get("catalog"), dict) else "") or "Toshkent"
    top_curr = str(data.get("currency", "UZS"))
    listings = []
    outliers = 0
    for item in records:
        brand_raw = item.get("brand") or item.get("make") or ""
        model_raw = item.get("model") or item.get("name") or ""
        trim_raw = item.get("trim") or item.get("edition") or item.get("configuration") or "base"
        brand, model, trim = extract_brand_model_trim("", str(brand_raw), str(model_raw), str(trim_raw))
        if not brand:
            continue
        raw_p = item.get("price") if item.get("price") is not None else item.get("priceUzs")
        curr_hint = str(item.get("currency") or ("UZS" if "priceUzs" in item else top_curr))
        p_uzs, curr, is_out = parse_price(raw_p, usd_to_uzs, curr_hint)
        if is_out or not p_uzs:
            outliers += 1
            continue
        in_stock = item.get("in_stock") if "in_stock" in item else item.get("available", True)
        credit = bool(item.get("credit") if "credit" in item else item.get("installment", False))
        year = int(item.get("year") or item.get("modelYear") or 2026)
        fuel = detect_fuel(item.get("fuel") or item.get("powertrain") or "petrol")
        listings.append({
            "listing_id": f"dealer-{brand}-{model}-{trim}-{year}",
            "brand": brand, "model": model, "trim": trim, "year": year,
            "source": "official_dealer", "availability": "in_stock" if in_stock else "preorder",
            "condition": "new", "price_uzs": p_uzs, "original_currency": curr, "mileage_km": 0,
            "fuel_type": fuel, "region": detect_region(str(item.get("city") or top_city)),
            "credit_available": credit, "verified": True, "source_file": path.name,
        })
    return listings, outliers


def _fmt_price(val: int) -> str:
    return f"{val:,}".replace(",", " ")


def build_basic_trim_pages(listings):
    pages = []
    seen = set()
    for item in listings:
        if item["condition"] != "new" or item["availability"] != "in_stock":
            continue
        key = (item["brand"], item["model"], item["trim"])
        if key in seen or len(seen) >= 4:
            continue
        seen.add(key)
        base_slug = f"/avto/{item['brand']}-{item['model']}-{item['trim']}/"
        hreflang = {"uz": base_slug, "kr": f"/kr{base_slug}", "ru": f"/ru{base_slug}"}
        b_disp = item["brand"].upper() if item["brand"] == "byd" else item["brand"].title()
        m_disp = item["model"].replace("-", " ").title()
        t_disp = item["trim"].replace("-", " ").upper()
        p_str = _fmt_price(item["price_uzs"])
        model_id = f"{item['brand']}-{item['model']}"

        specs = {
            "uz": (
                f"{b_disp} {m_disp} {t_disp} {item['year']} — O'zbekistondagi narxi va xususiyatlari",
                f"{b_disp} {m_disp} {t_disp} ({item['year']}) rasmiy narxi va tahlili",
                f"O'zbekistonda {b_disp} {m_disp} {t_disp} {item['year']} rasmiy diler narxi {p_str} so'm. Xarajatlar, kredit shartlari va raqobatchilar bilan taqqoslash.",
                f"""# {b_disp} {m_disp} {t_disp} ({item['year']})

O'zbekiston bozorida rasmiy diler orqali sotilayotgan {b_disp} {m_disp} {t_disp} komplektatsiyasi {item['year']}-yil holatiga ko'ra {p_str} so'm narxda taklif etilmoqda. Ushbu sahifa xaridorlarga ortiqcha reklama va bo'rttirilgan va'dalarsiz aniq raqamlar asosida qaror qabul qilishda yordam beradi.

## Narx va sotuv shartlari

Rasmiy dilerlik markazlarida mazkur avtomobil Toshkent va viloyatlarda yetkazib beriladi. Yoqilg'i turi bo'yicha model {item['fuel_type']} tizimiga ega bo'lib, kundalik shahar tirbandliklari va viloyatlararo safarlarda xarajatni oldindan hisoblash muhim ahamiyatga ega.

## Kimlar uchun mos keladi

Oila, shahar ichidagi kundalik qatnov yoki uzoq muddatli tejamkorlikni ko'zlagan xaridorlar uchun tanlovni aniq vazifa bo'yicha solishtirish zarur. Xususan, ehtiyot qismlar mavjudligi, servis tarmog'i va keyinchalik ikkilamchi bozorda qayta sotish tezligi O'zbekiston sharoitida hal qiluvchi omil hisoblanadi.

## Foydali havolalar

- Vazifa bo'yicha avtomobil tanlash: [Oila va kundalik qatnov uchun mashinalar](/vazifa/oila/)
- Raqobatchilar bilan bevosita taqqoslash: [Avtomobillarni solishtirish katalogi](/solishtirish/)

## Tez-tez so'raladigan savollar

**{b_disp} {m_disp} {t_disp} narxi qancha?**
Rasmiy diler praysiga ko'ra boshlang'ich narx {p_str} so'mni tashkil etadi.

**Ushbu komplektatsiya rasmiy kafolat bilan beriladimi?**
Ha, rasmiy diler orqali xarid qilinganda zavod kafolati va rejaviy texnik xizmat ko'rsatish amal qiladi.
""",
                f"{b_disp} {m_disp} {t_disp} narxi qancha?",
                f"Rasmiy diler praysiga ko'ra narx {p_str} so'm.",
                "Rasmiy kafolat va servis mavjudmi?",
                "Ha, O'zbekiston rasmiy dilerlik markazlarida zavod kafolati va servis mavjud.",
            ),
            "kr": (
                f"{b_disp} {m_disp} {t_disp} {item['year']} — Ўзбекистондаги нархи ва хусусиятлари",
                f"{b_disp} {m_disp} {t_disp} ({item['year']}) расмий нархи ва таҳлили",
                f"Ўзбекистонда {b_disp} {m_disp} {t_disp} {item['year']} расмий дилер нархи {p_str} сўм. Харажатлар, кредит шартлари ва рақобатчилар билан таққослаш.",
                f"""# {b_disp} {m_disp} {t_disp} ({item['year']})

Ўзбекистон бозорида расмий дилер орқали сотилаётган {b_disp} {m_disp} {t_disp} комплектацияси {item['year']}-йил ҳолатига кўра {p_str} сўм нархда таклиф этилмоқда. Ушбу саҳифа харидорларга ортиқча реклама ва бўрттирилган ваъдаларсиз аниқ рақамлар асосида қарор қабул қилишда ёрдам беради.

## Нарх ва сотув шартлари

Расмий дилерлик марказларида мазкур автомобиль Тошкент ва вилоятларда етказиб берилади. Ёқилғи тури бўйича модель {item['fuel_type']} тизимига эга бўлиб, кундалик шаҳар тирбандликлари ва вилоятлараро сафарларда харажатни олдиндан ҳисоблаш муҳим аҳамиятга эга.

## Кимлар учун мос келади

Оила, шаҳар ичидаги кундалик қатнов ёки узоқ муддатли тежамкорликни кўзлаган харидорлар учун танловни аниқ вазифа бўйича солиштириш зарур. Хусусан, эҳтиёт қисмлар мавжудлиги, сервис тармоғи ва кейинчалик иккиламчи бозорда қайта сотиш тезлиги Ўзбекистон шароитида ҳал қилувчи омил ҳисобланади.

## Фойдали ҳаволалар

- Вазифа бўйича автомобиль танлаш: [Оила ва кундалик қатнов учун машиналар](/kr/vazifa/oila/)
- Рақобатчилар билан бевосита таққослаш: [Автомобилларни солиштириш каталоги](/kr/solishtirish/)

## Тез-тез сўраладиган саволлар

**{b_disp} {m_disp} {t_disp} нархи қанча?**
Расмий дилер прайсига кўра бошланғич нарх {p_str} сўмни ташкил этади.

**Ушбу комплектация расмий кафолат билан бериладими?**
Ҳа, расмий дилер орқали харид қилинганда завод кафолати ва режавий техник хизмат кўрсатиш амал қилади.
""",
                f"{b_disp} {m_disp} {t_disp} нархи қанча?",
                f"Расмий дилер прайсига кўра нарх {p_str} сўм.",
                "Расмий кафолат ва сервис мавжудми?",
                "Ҳа, Ўзбекистон расмий дилерлик марказларида завод кафолати ва сервис мавжуд.",
            ),
            "ru": (
                f"{b_disp} {m_disp} {t_disp} {item['year']} — цена и обзор комплектации в Узбекистане",
                f"{b_disp} {m_disp} {t_disp} ({item['year']}) — официальная цена и разбор",
                f"Официальная цена {b_disp} {m_disp} {t_disp} {item['year']} в Узбекистане составляет {p_str} сум. Разбор стоимости владения, наличия у дилеров и конкурентов.",
                f"""# {b_disp} {m_disp} {t_disp} ({item['year']})

Официальные дилеры в Узбекистане предлагают {b_disp} {m_disp} в комплектации {t_disp} ({item['year']} год) по цене {p_str} сум. Этот разбор помогает оценить реальную выгоду покупки на основе подтверждённых прайс-листов без рекламных штампов.

## Цена и условия покупки

Автомобиль доступен через официальную дилерскую сеть с оформлением в Ташкенте и областных центрах. Тип силовой установки ({item['fuel_type']}) важно учитывать с поправкой на местную инфраструктуру заправок, летнюю жару и регулярное обслуживание.

## Кому подходит эта версия

Покупателям для семьи, ежедневных поездок по городу и межобластных маршрутов стоит сравнить модель по стоимости запчастей, ликвидности на вторичном рынке и расходу топлива в реальных пробках Узбекистана.

## Полезные разделы

- Подбор машины под конкретную задачу: [Автомобили для семьи и города](/ru/vazifa/oila/)
- Прямое сравнение с одноклассниками: [Сравнение автомобилей в Узбекистане](/ru/solishtirish/)

## Частые вопросы

**Сколько стоит {b_disp} {m_disp} {t_disp} в Узбекистане?**
По официальному прайсу дилера цена составляет {p_str} сум.

**Действует ли официальная гарантия производителя?**
Да, при покупке у официального дилера предоставляется заводская гарантия и регламентное ТО.
""",
                f"Сколько стоит {b_disp} {m_disp} {t_disp} в Узбекистане?",
                f"Официальная цена у дилера составляет {p_str} сум.",
                "Есть ли официальная гарантия производителя?",
                "Да, на автомобиль действует официальная дилерская гарантия и сервис.",
            ),
        }

        for lang, (title, h1, desc, body, q1, a1, q2, a2) in specs.items():
            slug = hreflang[lang]
            jsonld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "Vehicle",
                        "name": f"{b_disp} {m_disp} {t_disp}",
                        "brand": {"@type": "Brand", "name": b_disp},
                        "model": m_disp,
                        "vehicleConfiguration": t_disp,
                        "modelDate": str(item["year"]),
                        "fuelType": item["fuel_type"],
                        "offers": {
                            "@type": "Offer",
                            "price": item["price_uzs"],
                            "priceCurrency": "UZS",
                            "availability": "https://schema.org/InStock",
                        },
                    },
                    {
                        "@type": "FAQPage",
                        "mainEntity": [
                            {"@type": "Question", "name": q1, "acceptedAnswer": {"@type": "Answer", "text": a1}},
                            {"@type": "Question", "name": q2, "acceptedAnswer": {"@type": "Answer", "text": a2}},
                        ],
                    },
                ],
            }
            mdx = (
                f"---\n"
                f'title: "{title}"\n'
                f'h1: "{h1}"\n'
                f'description: "{desc}"\n'
                f'lang: "{lang}"\n'
                f'slug: "{slug}"\n'
                f'pageType: "trim"\n'
                f'model: "{model_id}"\n'
                f'canonical: "{SITE_BASE}{slug}"\n'
                f'updatedAt: "{UPDATED_AT}"\n'
                f"hreflang:\n"
                f'  uz: "{hreflang["uz"]}"\n'
                f'  kr: "{hreflang["kr"]}"\n'
                f'  ru: "{hreflang["ru"]}"\n'
                f"---\n\n"
                f"{body}\n"
                f'<script type="application/ld+json">\n{json.dumps(jsonld, ensure_ascii=False)}\n</script>\n'
            )
            pages.append({"slug": slug, "lang": lang, "page_type": "trim", "mdx": mdx})
    return pages


def run_pipeline(snapshot_dir: str, usd_to_uzs: int = 12900) -> dict:
    root = Path(snapshot_dir)
    listings = []
    outliers = 0
    for path in sorted(root.iterdir()):
        if path.name == "manifest.json":
            continue
        if path.suffix == ".html":
            rows, out = parse_dealer_html(path, usd_to_uzs)
            if not rows and not out:
                rows, out = parse_secondary_html(path, usd_to_uzs)
            listings.extend(rows)
            outliers += out
        elif path.suffix == ".json":
            rows, out = parse_dealer_json(path, usd_to_uzs)
            if not rows and not out:
                rows, out = parse_secondary_json(path, usd_to_uzs)
            listings.extend(rows)
            outliers += out

    listings, dups = deduplicate_listings(listings)
    used_index = build_used_market_index(listings)
    seo_pages = build_basic_trim_pages(listings)
    return {
        "listings": listings,
        "used_market_index": used_index,
        "seo_pages": seo_pages,
        "rejected_outliers": outliers,
        "duplicates_removed": dups,
    }
