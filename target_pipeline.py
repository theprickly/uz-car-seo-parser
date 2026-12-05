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
    return f"{int(round(val)):,}".replace(",", " ")


def _fmt_mln(val: int) -> str:
    return f"{val / 1_000_000:.1f}"


def _display_brand(brand: str) -> str:
    return {"byd": "BYD", "mg": "MG", "kia": "Kia", "li": "Li Auto"}.get(brand, brand.title())


def _display_model(model: str) -> str:
    special = {
        "song-plus": "Song Plus DM-i", "song-pro": "Song Pro", "yuan-up": "Yuan Up",
        "seal-6": "Seal 6", "e2": "e2", "k5": "K5", "cs55-plus": "CS55 Plus",
        "tiggo-7-pro": "Tiggo 7 Pro", "equinox-phev": "Equinox PHEV", "c10": "C10",
    }
    return special.get(model, model.replace("-", " ").title())


def _display_trim(trim: str) -> str:
    tokens = []
    for tok in trim.split("-"):
        if tok in ("at", "mt", "cvt", "dct", "ev", "phev", "awd", "dlx", "ls", "ltz", "gx", "dmi", "dm", "1ls", "3lt", "4lt", "d2"):
            tokens.append(tok.upper())
        elif tok == "i":
            tokens.append("i")
        else:
            tokens.append(tok.capitalize())
    return " ".join(tokens).replace("DM i", "DM-i")


_UZ_MAP = {
    "a": "а", "b": "б", "d": "д", "f": "ф", "g": "г", "h": "ҳ", "i": "и", "j": "ж", "k": "к", "l": "л",
    "m": "м", "n": "н", "o": "о", "p": "п", "q": "қ", "r": "р", "s": "с", "t": "т", "u": "у", "v": "в",
    "x": "х", "y": "й", "z": "з", "c": "с", "w": "в",
}
_APOS = "'ʻ‘’ʼ`"
_UZ_LOAN = [
    ("komplektatsiya", "комплектация"), ("konditsioner", "кондиционер"), ("stansiya", "станция"),
    ("budjet", "бюджет"), ("reyting", "рейтинг"), ("klirens", "клиренс"), ("izolyatsiya", "изоляция"),
    ("oktyabr", "октябрь"), ("noyabr", "ноябрь"), ("dekabr", "декабрь"), ("sentabr", "сентябрь"),
]
_PROTECT_TOKENS = {
    "chevrolet", "cobalt", "onix", "tracker", "gentra", "lacetti", "damas", "captiva", "equinox", "malibu",
    "byd", "chazor", "song", "plus", "pro", "yuan", "up", "seagull", "seal", "e2", "kia", "sonet", "k5",
    "sportage", "chery", "tiggo", "haval", "jolion", "hyundai", "elantra", "tucson", "accent", "changan",
    "cs55", "geely", "coolray", "leapmotor", "c10", "toyota", "camry", "uzauto", "motors", "olx", "uzum",
    "avto", "avtoelon", "kottabolla", "adm", "jizzakh", "vs", "gx", "style", "midnight", "premier", "turbo",
    "classic", "prestige", "luxe", "luxury", "comfort", "flagship", "champion", "flying", "edition", "active",
    "travel", "activ", "high", "tech", "elegant", "dlx", "ltz", "ls", "at", "mt", "cvt", "dct", "ev", "phev",
    "dm", "dmi", "awd", "usd", "uzs", "km",
}


def _convert_uz_token(tok: str) -> str:
    lw = tok.lower()
    for lat, cyr in _UZ_LOAN:
        if lw.startswith(lat):
            head = cyr[0].upper() + cyr[1:] if tok[0] != lw[0] else cyr
            return head + _convert_uz_token(tok[len(lat):])
    out = []
    i = 0
    n = len(tok)
    while i < n:
        c = lw[i]
        nxt = lw[i + 1] if i + 1 < n else ""
        is_up = tok[i] != c
        skip = 0
        if c in ("o", "g") and nxt and nxt in _APOS:
            piece = "ў" if c == "o" else "ғ"
            skip = 1
        elif c == "s" and nxt == "h":
            piece = "ш"
            skip = 1
        elif c == "c" and nxt == "h":
            piece = "ч"
            skip = 1
        elif c == "y" and nxt == "o" and (i + 2 >= n or lw[i + 2] not in _APOS):
            piece = "ё"
            skip = 1
        elif c == "y" and nxt == "u":
            piece = "ю"
            skip = 1
        elif c == "y" and nxt == "a":
            piece = "я"
            skip = 1
        elif c == "y" and nxt == "e":
            piece = "е"
            skip = 1
        elif c == "e":
            piece = "э" if i == 0 else "е"
        elif c in _APOS:
            piece = "ъ"
        else:
            piece = _UZ_MAP.get(c, tok[i])
        out.append(piece.upper() if is_up else piece)
        i += 1 + skip
    return "".join(out)


def uz_lat_to_cyr(text: str) -> str:
    """Transliterate Uzbek Latin to Uzbek Cyrillic while preserving URLs, markdown links, and brand tokens."""
    # Protect markdown link destinations (/...) and domains
    parts = re.split(r"(\]\(/[^)]+\)|(?:https?://)?[A-Za-z0-9-]+\.uz(?:/[^\s)]*)?)", text)
    res = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            if part.startswith("](/"):
                res.append("](/kr" + part[2:])
            else:
                res.append(part)
            continue

        def _repl(m):
            tok = m.group(0)
            lw = tok.lower()
            if lw in _PROTECT_TOKENS or sum(1 for ch in tok if "A" <= ch <= "Z") >= 2:
                return tok
            # Handle suffix on protected root like Cobalt'dan or BYD-ning
            sm = re.match(r"^([A-Za-z0-9]+)(['ʻ‘’ʼ`-])([a-z'ʻ‘’ʼ`]+)$", tok)
            if sm and (sm.group(1).lower() in _PROTECT_TOKENS or sum(1 for ch in sm.group(1) if "A" <= ch <= "Z") >= 2):
                return sm.group(1) + sm.group(2) + _convert_uz_token(sm.group(3))
            return _convert_uz_token(tok)

        res.append(re.sub(r"[A-Za-z](?:[A-Za-z0-9'ʻ‘’ʼ`-]*[A-Za-z0-9])?(?:(?<=[oOgG])['ʻ‘’ʼ`])?", _repl, part))
    return "".join(res)


def _render_mdx(slug, lang, page_type, title, h1, desc, hreflang, body, jsonld, extra_fm=None):
    lines = [
        "---",
        f'title: "{title.replace(chr(34), chr(39))}"',
        f'h1: "{h1.replace(chr(34), chr(39))}"',
        f'description: "{desc.replace(chr(34), chr(39))}"',
        f'lang: "{lang}"',
        f'slug: "{slug}"',
        f'pageType: "{page_type}"',
        f'canonical: "{SITE_BASE}{slug}"',
        f'updatedAt: "{UPDATED_AT}"',
    ]
    if extra_fm:
        for k, v in extra_fm.items():
            if isinstance(v, list):
                lines.append(f"{k}:")
                for elem in v:
                    lines.append(f'  - "{elem}"')
            elif isinstance(v, (int, float)):
                lines.append(f"{k}: {v}")
            else:
                lines.append(f'{k}: "{v}"')
    lines.extend([
        "hreflang:",
        f'  uz: "{hreflang["uz"]}"',
        f'  kr: "{hreflang["kr"]}"',
        f'  ru: "{hreflang["ru"]}"',
        "---",
        "",
        body.strip(),
        "",
        '<script type="application/ld+json">',
        json.dumps(jsonld, ensure_ascii=False),
        "</script>",
        "",
    ])
    return "\n".join(lines)


FUEL_LABELS = {
    "petrol": ("benzin", "бензиновый двигатель", "AI-92/95 yoqilg'isi hamma viloyatlarda mavjud, metan o'rnatish masalasi esa motor konstruksiyasiga bog'liq."),
    "methane": ("metan (gaz-benzin)", "газ-бензин (метан)", "AGTKSh tarmog'i butun O'zbekiston bo'ylab keng bo'lgani uchun har 100 km yo'l xarajati keskin kamayadi."),
    "propane": ("propan", "газ-бензин (пропан)", "Propan balloni yukxonadan kamroq joy oladi va uzoq trassa safarlarida qulayroq zaxira beradi."),
    "hybrid": ("gibrid (DM-i / PHEV)", "подключаемый гибрид", "Toshkent tirbandliklarida elektrda yurib yoqilg'i tejaydi, viloyat safarlarida esa quvvatlash stansiyasiga qaram bo'lmaydi."),
    "ev": ("elektromobil (EV)", "электромобиль", "Uyda quvvatlanganda eng arzon kilometr xarajatini beradi, biroq yozgi +45 °C issiqda konditsioner bilan zaxira masofasi qisqaradi."),
}

FUEL_RU_NOTE = {
    "petrol": "Бензиновый мотор не привязан к сети зарядок и стабильно работает в областных поездках, а выбор между АИ-92 и АИ-95 зависит от наличия турбонаддува.",
    "methane": "Метановое оборудование снижает расходы на пробег в 2–2.5 раза на плотной сети АГНКС по всей стране.",
    "propane": "Пропан сохраняет больший полезный объём багажника и удобен на межгородских маршрутах без очередей на АГНКС.",
    "hybrid": "Гибридная схема объединяет экономичную езду в пробках Ташкента с полной автономностью на трассах между областями.",
    "ev": "Электропривод даёт минимальную стоимость километра при домашней зарядке, но в летнюю жару до +45 °C и за пределами столицы запас хода нужно планировать заранее.",
}

REGION_LABELS = {
    "toshkent": ("Toshkent", "Ташкент", "Toshkentda"),
    "samarqand": ("Samarqand", "Самарканд", "Samarqandda"),
    "buxoro": ("Buxoro", "Бухара", "Buxoroda"),
    "fargona-vodiysi": ("Farg'ona vodiysi", "Ферганская долина", "Farg'ona vodiysida"),
    "qarshi": ("Qarshi", "Карши", "Qarshida"),
    "nukus": ("Nukus", "Нукус", "Nukusda"),
    "termiz": ("Termiz", "Термез", "Termizda"),
}


def build_trim_pages(listings, used_index, usd_to_uzs: int):
    """Generate distinct, data-backed trilingual Astro MDX pages for new dealer trims."""
    pages = []
    seen = set()
    new_items = [x for x in listings if x["condition"] == "new"]
    by_model_prices = {}
    for x in new_items:
        by_model_prices.setdefault(f"{x['brand']}-{x['model']}", []).append(x["price_uzs"])

    for idx, item in enumerate(new_items):
        key = (item["brand"], item["model"], item["trim"])
        if key in seen:
            continue
        seen.add(key)
        model_id = f"{item['brand']}-{item['model']}"
        base_slug = f"/avto/{model_id}-{item['trim']}/"
        hreflang = {"uz": base_slug, "kr": f"/kr{base_slug}", "ru": f"/ru{base_slug}"}

        b_disp = _display_brand(item["brand"])
        m_disp = _display_model(item["model"])
        t_disp = _display_trim(item["trim"])
        p_uzs = item["price_uzs"]
        p_str = _fmt_price(p_uzs)
        p_usd = _fmt_price(int(round(p_uzs / usd_to_uzs)))
        f_uz, f_ru, f_note_uz = FUEL_LABELS[item["fuel_type"]]
        f_note_ru = FUEL_RU_NOTE[item["fuel_type"]]
        reg_uz, reg_ru, _ = REGION_LABELS.get(item["region"], ("Toshkent", "Ташкент", "Toshkentda"))

        # Compute sibling price context and secondary-market resale context
        siblings = sorted(by_model_prices.get(model_id, [p_uzs]))
        is_entry = (p_uzs == siblings[0])
        tier_pos_uz = "boshlang'ich kirish versiyasi" if is_entry else f"yuqori komplektatsiya (bazadan {_fmt_price(p_uzs - siblings[0])} so'm qimmatroq)"
        tier_pos_ru = "базовое исполнение линейки" if is_entry else f"старшая комплектация (на {_fmt_price(p_uzs - siblings[0])} сум дороже стартовой)"

        stock_uz = "diler omborida mavjud" if item["availability"] == "in_stock" else "oldindan buyurtma asosida keltiriladi"
        stock_ru = "есть в наличии у дилеров" if item["availability"] == "in_stock" else "поставляется по предзаказу"
        credit_uz = "Rasmiy avtokredit va bo'lib to'lash dasturlari amal qiladi." if item["credit_available"] else "Ushbu versiya asosan naqd yoki bank o'tkazmasi orqali rasmiylashtiriladi."
        credit_ru = "Доступны официальные программы автокредита и рассрочки." if item["credit_available"] else "Оформление преимущественно за наличный расчёт или банковский перевод."

        u_stat = used_index.get(model_id)
        if u_stat:
            u_med_str = _fmt_price(u_stat["median_price_uzs"])
            dep = u_stat["depreciation_vs_new_pct"]
            dep_uz = f"Ikkinchi bozorda ({u_stat['sample_size']} ta tekshirilgan e'lon asosida) {b_disp} {m_disp} median narxi {u_med_str} so'm, o'rtacha yurgan masofasi { _fmt_price(u_stat['avg_mileage_km']) } km. Yangi diler narxiga nisbatan qiymat yo'qotish {dep}% ni tashkil etadi — bu qayta sotishdagi real likvidlik ko'rsatkichidir."
            dep_ru = f"На вторичном рынке ({u_stat['sample_size']} очищенных объявлений) медианная цена {b_disp} {m_disp} держится на уровне {u_med_str} сум при среднем пробеге {_fmt_price(u_stat['avg_mileage_km'])} км. Потеря стоимости относительно нового авто составляет {dep}%, что напрямую отражает ликвидность модели при перепродаже."
            used_link_uz = f"- Ikkilamchi bozor tahlili: [{b_disp} {m_disp} minilgan narxlari](/bozor/{model_id}/)"
            used_link_ru = f"- Вторичный рынок: [Медианные цены на б/у {b_disp} {m_disp}](/ru/bozor/{model_id}/)"
        else:
            dep_uz = f"{b_disp} {m_disp} hozircha ikkilamchi bozorda kam uchraydigan yangi avlod taklifidir, shuning uchun xarid oldidan rasmiy servis va ehtiyot qismlar yetkazib berish muddatini aniqlashtirish foydali."
            dep_ru = f"{b_disp} {m_disp} пока редко встречается на вторичном рынке Узбекистана, поэтому до сделки важно уточнить сроки поставки кузовных деталей и регламент ТО у дилера."
            used_link_uz = f"- Hududiy dilerlar va bozor: [{reg_uz} avtobozori](/hudud/{item['region']}/)"
            used_link_ru = f"- Региональный обзор: [Рынок автомобилей — {reg_ru}](/ru/hudud/{item['region']}/)"

        # Pick task slug dynamically based on price & fuel for natural variety
        if p_uzs <= 200_000_000:
            task_slug, task_uz, task_ru = "taksi", "Taksi va byudjet kundalik qatnov", "Такси и бюджетные поездки"
        elif item["fuel_type"] in ("hybrid", "ev"):
            task_slug, task_uz, task_ru = "shahar", "Shahar tirbandliklari va tejamkor qatnov", "Городские пробки и экономия топлива"
        else:
            task_slug, task_uz, task_ru = "oila", "Oila va viloyatlararo safarlar", "Семья и межобластные поездки"

        # Vary framing angle across trims to keep editorial prose rich & non-repetitive
        angles_uz = [
            f"Xaridor {p_str} so'm (≈${p_usd}) byudjet bilan nimani qo'lga kiritadi va qayerga ortiqcha to'lamaslik kerak?",
            f"{b_disp} {m_disp} liniyasidagi {t_disp} versiyasi qaysi holatda o'z narxini ({p_str} so'm) to'liq oqlaydi?",
            f"{reg_uz} va viloyat sharoitida {b_disp} {m_disp} {t_disp} ekspluatatsiya xarajatlari qanday shakllanadi?",
        ]
        angles_ru = [
            f"Что именно покупатель получает за {p_str} сум (≈${p_usd}) и за какие опции не стоит переплачивать?",
            f"В каких сценариях версия {t_disp} в линейке {b_disp} {m_disp} полностью оправдывает прайс {p_str} сум?",
            f"Как складываются реальные расходы на {b_disp} {m_disp} {t_disp} в условиях {reg_ru} и межгорода?",
        ]
        lead_uz = angles_uz[idx % len(angles_uz)]
        lead_ru = angles_ru[idx % len(angles_ru)]

        uz_title = f"{b_disp} {m_disp} {t_disp} {item['year']} — narxi ({_fmt_mln(p_uzs)} mln so'm) va tahlil"
        uz_h1 = f"{b_disp} {m_disp} {t_disp} ({item['year']}): O'zbekistondagi rasmiy narx va ekspert xulosasi"
        uz_desc = f"{b_disp} {m_disp} {t_disp} {item['year']} O'zbekiston rasmiy diler narxi {p_str} so'm (≈${p_usd}). {f_uz.capitalize()}, {stock_uz}, ikkilamchi bozor va raqobatchilar."
        uz_body = f"""# {uz_h1}

{lead_uz} {item['year']}-yilgi rasmiy diler praysida {b_disp} {m_disp} {t_disp} — {tier_pos_uz} bo'lib, narxi {p_str} so'm (taxminan ${p_usd}) etib belgilangan. Hozirda avtomobil {reg_uz} dilerlarida {stock_uz}. {credit_uz}

## Dvigatel va O'zbekiston sharoitiga mosligi

Ushbu modifikatsiya {f_uz} tizimi bilan jihozlangan. {f_note_uz} Yozgi jazirama, konditsioner yuklamasi va shahar ichidagi qisqa masofalar sharoitida yoqilg'i hamda rejaviy texnik xizmat byudjetini xarid oldidan hisoblab chiqish tavsiya etiladi.

## Ikkilamchi bozor va qayta sotish istiqboli

{dep_uz}

## Vazifa va taqqoslash bo'yicha keyingi qadam

- Maqsadli tanlov: [{task_uz} uchun avtomobillar](/vazifa/{task_slug}/)
- To'g'ridan-to'g'ri raqobatchilar: [Sinfdoshlar bilan solishtirish](/solishtirish/)
{used_link_uz}

## Tez-tez so'raladigan savollar

**{b_disp} {m_disp} {t_disp} rasmiy narxi qancha?**
{item['year']}-yilgi tasdiqlangan diler praysida narx {p_str} so'm (≈${p_usd}) ni tashkil etadi.

**{b_disp} {m_disp} {t_disp} uchun kredit va kafolat bormi?**
{credit_uz} Barcha rasmiy yetkazib berishlarda ishlab chiqaruvchi kafolati amal qiladi.
"""
        uz_q1 = f"{b_disp} {m_disp} {t_disp} rasmiy narxi qancha?"
        uz_a1 = f"{item['year']}-yilgi rasmiy diler narxi {p_str} so'm (taxminan ${p_usd})."
        uz_q2 = f"{b_disp} {m_disp} {t_disp} qaysi yoqilg'ida yuradi va mavjudmi?"
        uz_a2 = f"Yoqilg'i turi — {f_uz}, holati — {stock_uz}."

        kr_title = uz_lat_to_cyr(uz_title)
        kr_h1 = uz_lat_to_cyr(uz_h1)
        kr_desc = uz_lat_to_cyr(uz_desc)
        kr_body = uz_lat_to_cyr(uz_body)
        kr_q1, kr_a1 = uz_lat_to_cyr(uz_q1), uz_lat_to_cyr(uz_a1)
        kr_q2, kr_a2 = uz_lat_to_cyr(uz_q2), uz_lat_to_cyr(uz_a2)

        ru_title = f"{b_disp} {m_disp} {t_disp} {item['year']} — цена ({_fmt_mln(p_uzs)} млн сум) в Узбекистане"
        ru_h1 = f"{b_disp} {m_disp} {t_disp} ({item['year']}): официальная цена и разбор для Узбекистана"
        ru_desc = f"Официальная цена {b_disp} {m_disp} {t_disp} {item['year']} в Узбекистане — {p_str} сум (≈${p_usd}). {f_ru.capitalize()}, {stock_ru}, ликвидность и альтернативы."
        ru_body = f"""# {ru_h1}

{lead_ru} В официальном прайсе {item['year']} года {b_disp} {m_disp} {t_disp} выступает как {tier_pos_ru} по цене {p_str} сум (около ${p_usd}). По данным дилеров ({reg_ru}), комплектация {stock_ru}. {credit_ru}

## Силовая установка и эксплуатация в Узбекистане

Версия оснащена типом привода: {f_ru}. {f_note_ru} При расчёте годового бюджета важно учитывать стоимость регламентного ТО, доступность оригинальных расходников в областях и нагрузку на систему охлаждения летом.

## Вторичный рынок и потеря стоимости

{dep_ru}

## Полезные разделы для выбора

- Подбор под сценарий: [{task_ru}](/ru/vazifa/{task_slug}/)
- Прямое сравнение: [Сравнение конкурентов по классу](/ru/solishtirish/)
{used_link_ru}

## Частые вопросы

**Сколько стоит новый {b_disp} {m_disp} {t_disp} у официального дилера?**
Актуальная цена {item['year']} года составляет {p_str} сум (≈${p_usd}).

**Какие условия покупки и гарантии действуют на {b_disp} {m_disp} {t_disp}?**
Комплектация {stock_ru}. {credit_ru} Заводская гарантия поддерживается официальным сервисом.
"""
        ru_q1 = f"Сколько стоит новый {b_disp} {m_disp} {t_disp} в Узбекистане?"
        ru_a1 = f"Официальная дилерская цена составляет {p_str} сум (≈${p_usd})."
        ru_q2 = f"Какой тип двигателя и статус наличия у {b_disp} {m_disp} {t_disp}?"
        ru_a2 = f"Тип силовой установки — {f_ru}, статус у дилера — {stock_ru}."

        avail_url = "https://schema.org/InStock" if item["availability"] == "in_stock" else "https://schema.org/PreOrder"
        variants = [
            ("uz", uz_title, uz_h1, uz_desc, uz_body, uz_q1, uz_a1, uz_q2, uz_a2),
            ("kr", kr_title, kr_h1, kr_desc, kr_body, kr_q1, kr_a1, kr_q2, kr_a2),
            ("ru", ru_title, ru_h1, ru_desc, ru_body, ru_q1, ru_a1, ru_q2, ru_a2),
        ]
        for lang, title, h1, desc, body, q1, a1, q2, a2 in variants:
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
                            "price": p_uzs,
                            "priceCurrency": "UZS",
                            "availability": avail_url,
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
            mdx = _render_mdx(slug, lang, "trim", title, h1, desc, hreflang, body, jsonld, {"model": model_id})
            pages.append({"slug": slug, "lang": lang, "page_type": "trim", "mdx": mdx})
    return pages


def build_used_market_pages(listings, used_index, usd_to_uzs: int):
    """Generate aggregated secondary-market trilingual pages (never raw copy-pasted ads)."""
    pages = []
    used_by_model = {}
    for x in listings:
        if x["condition"] == "used":
            used_by_model.setdefault(f"{x['brand']}-{x['model']}", []).append(x)

    for idx, (model_id, stat) in enumerate(sorted(used_index.items())):
        rows = used_by_model.get(model_id, [])
        if not rows:
            continue
        base_slug = f"/bozor/{model_id}/"
        hreflang = {"uz": base_slug, "kr": f"/kr{base_slug}", "ru": f"/ru{base_slug}"}
        b_disp = _display_brand(stat["brand"])
        m_disp = _display_model(stat["model"])
        med = stat["median_price_uzs"]
        lo, hi = stat["min_price_uzs"], stat["max_price_uzs"]
        n_samp = stat["sample_size"]
        avg_km = stat["avg_mileage_km"]
        dep = stat["depreciation_vs_new_pct"]
        med_usd = _fmt_price(int(round(med / usd_to_uzs)))
        lo_str, hi_str, med_str = _fmt_price(lo), _fmt_price(hi), _fmt_price(med)
        km_str = _fmt_price(avg_km)

        years = sorted({r["year"] for r in rows})
        yr_span = f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0])
        credit_cnt = sum(1 for r in rows if r["credit_available"])
        ver_cnt = sum(1 for r in rows if r["verified"])
        sources_used = sorted({r["source"] for r in rows})
        src_str = ", ".join({"olx": "OLX.uz", "uzum_avto": "Uzum Avto", "avtoelon": "Avtoelon.uz"}.get(s, s) for s in sources_used)

        fuel_parts_uz = [f"{FUEL_LABELS[f][0]} ({c} ta)" for f, c in sorted(stat["fuel_breakdown"].items(), key=lambda x: -x[1])]
        fuel_parts_ru = [f"{FUEL_LABELS[f][1]} ({c} шт.)" for f, c in sorted(stat["fuel_breakdown"].items(), key=lambda x: -x[1])]
        reg_parts_uz = [f"{REGION_LABELS.get(r, (r.title(), r.title(), r.title()))[0]} ({c})" for r, c in sorted(stat["region_breakdown"].items(), key=lambda x: -x[1])]
        reg_parts_ru = [f"{REGION_LABELS.get(r, (r.title(), r.title(), r.title()))[1]} ({c})" for r, c in sorted(stat["region_breakdown"].items(), key=lambda x: -x[1])]

        if dep is not None:
            dep_uz = f"Rasmiy dilerdagi yangi {b_disp} {m_disp} median narxiga nisbatan ikkilamchi bozorda o'rtacha qiymat pasayishi {dep}% ni tashkil qiladi."
            dep_ru = f"Относительно медианной цены нового {b_disp} {m_disp} у дилера среднее снижение стоимости на вторичке составляет {dep}%."
            buy_tip_uz = f"Yangi mashina olishga byudjet yetmaganda yoki diler navbatini kutmaslik kerak bo'lganda, {dep}% chegirma bilan {yr_span}-yilgi nusxalar oqilona muqobil bo'ladi."
            buy_tip_ru = f"Если бюджет ограничен или не хочется ждать дилерскую квоту, экземпляры {yr_span} годов с дисконтом {dep}% дают ощутимую экономию на старте."
        else:
            dep_uz = f"{b_disp} {m_disp} rasmiy diler sotuvidan chiqqani bois narx to'liq ikkilamchi bozor talabi va taklifi asosida shakllanadi."
            dep_ru = f"Поскольку {b_disp} {m_disp} больше не поставляется как новый от дилера, рыночная цена полностью определяется спросом и состоянием конкретных машин."
            buy_tip_uz = f"Ishlab chiqarish to'xtatilgan bo'lsa-da, ehtiyot qismlar mo'lligi va yuqori likvidlik tufayli {b_disp} {m_disp} {yr_span}-yillar oralig'ida narxini mustahkam ushlab turibdi."
            buy_tip_ru = f"Даже после завершения выпуска модель {b_disp} {m_disp} ({yr_span} г.) сохраняет высокую ликвидность благодаря доступным запчастям и привычной конструкции."

        top_fuel = max(stat["fuel_breakdown"].items(), key=lambda x: x[1])[0]
        gas_uz = "Bozorda metan va propan o'rnatilgan nusxalar katta ulushga ega: xarid oldidan balon attestatsiyasi va klapan holatini tekshirish shart." if top_fuel in ("methane", "propane") else f"Takliflar orasida {FUEL_LABELS[top_fuel][0]} versiyalar ustunlik qiladi; tarix, servis daftarchasi va haqiqiy yurgan masofani diagnostikada solishtiring."
        gas_ru = "Значительная часть предложений оснащена ГБО (метан или пропан): перед сделкой обязательно проверьте освидетельствование баллона, компрессию и зазоры клапанов." if top_fuel in ("methane", "propane") else f"Основу выборки составляют версии с типом топлива «{FUEL_LABELS[top_fuel][1]}»; проверяйте историю обслуживания, лакокрасочное покрытие и реальный пробег по блокам."

        intros_uz = [
            f"{b_disp} {m_disp} minilgan avtomobillari O'zbekistonda haqiqatda necha puldan sotilmoqda?",
            f"O'zbekiston ikkilamchi bozorida {b_disp} {m_disp} ({yr_span}) real median narxi va xaridor uchun cheklist.",
            f"{src_str} ma'lumotlari asosida {b_disp} {m_disp} bozor indeksi: narxlar oralig'i va yoqilg'i taqsimoti.",
        ]
        intros_ru = [
            f"Сколько реально стоит подержанный {b_disp} {m_disp} в Узбекистане без перекупских накруток и фейковых цен?",
            f"Анализ вторичного рынка {b_disp} {m_disp} ({yr_span} г.): медиана, пробег и география предложений.",
            f"Рыночный индекс б/у {b_disp} {m_disp} по очищенной выборке {src_str}: реальный разброс цен и топливо.",
        ]

        uz_title = f"{b_disp} {m_disp} minilgan narxi ({_fmt_mln(med)} mln so'm) — ikkilamchi bozor tahlili"
        uz_h1 = f"{b_disp} {m_disp} ikkilamchi bozor narxlari va median indeksi ({yr_span})"
        uz_desc = f"O'zbekistonda b/u {b_disp} {m_disp} median narxi {med_str} so'm (≈${med_usd}), {n_samp} ta tozalangan e'lon, o'rtacha {km_str} km yurgan masofa."
        uz_body = f"""# {uz_h1}

{intros_uz[idx % len(intros_uz)]} {src_str} platformalaridan olingan va shubhali e'lonlardan («kelishiladi», «almashish», noto'g'ri narx va yurgan masofa) tozalangan {n_samp} ta taklif bo'yicha {b_disp} {m_disp} median narxi {med_str} so'm (≈${med_usd}) ni tashkil etmoqda. Narxlar diapazoni {lo_str} so'mdan {hi_str} so'mgacha, o'rtacha yurgan masofa esa {km_str} km.

## Qiymat yo'qotish va sotib olish strategiyasi

{dep_uz} {buy_tip_uz} Tanlangan {n_samp} ta taklif ichida {credit_cnt} tasida avtokredit yoki bo'lib to'lash imkoniyati ko'rsatilgan, {ver_cnt} tasi esa tekshirilgan maqomga ega.

## Yoqilg'i va hududlar bo'yicha taqsimot

- Yoqilg'i turlari: {', '.join(fuel_parts_uz)}.
- Hududiy takliflar: {', '.join(reg_parts_uz)}.

{gas_uz}

## Foydali bo'limlar

- Vazifa bo'yicha tanlash: [Byudjet va oila uchun avtomobillar](/vazifa/oila/)
- Modellar taqqoslovi: [Boshqa sinfdoshlar bilan solishtirish](/solishtirish/)

## Tez-tez so'raladigan savollar

**Minilgan {b_disp} {m_disp} median narxi qancha?**
{n_samp} ta haqiqiy e'lon asosida median narx {med_str} so'm (≈${med_usd}), diapazon {lo_str}–{hi_str} so'm.

**{b_disp} {m_disp} o'rtacha qancha yurgan holda sotilmoqda?**
Bozordagi faol takliflarning o'rtacha yurgan masofasi {km_str} km ({yr_span}-yillar).
"""
        uz_q1 = f"Minilgan {b_disp} {m_disp} median narxi qancha?"
        uz_a1 = f"Tozalangan {n_samp} ta e'lon bo'yicha median narx {med_str} so'm (≈${med_usd})."
        uz_q2 = f"B/u {b_disp} {m_disp} o'rtacha yurgan masofasi qancha?"
        uz_a2 = f"O'rtacha yurgan masofa {km_str} km, narx oralig'i {lo_str}–{hi_str} so'm."

        ru_title = f"{b_disp} {m_disp} б/у в Узбекистане — медианная цена {_fmt_mln(med)} млн сум"
        ru_h1 = f"Вторичный рынок {b_disp} {m_disp} ({yr_span}): медианная цена и индекс пробега"
        ru_desc = f"Медианная цена б/у {b_disp} {m_disp} в Узбекистане — {med_str} сум (≈${med_usd}) по {n_samp} проверенным объявлениям, средний пробег {km_str} км."
        ru_body = f"""# {ru_h1}

{intros_ru[idx % len(intros_ru)]} После фильтрации дублей и выбросов («договорная», «обмен», заниженные депозиты и нереалистичный пробег) по выборке из {n_samp} предложений ({src_str}) медиана {b_disp} {m_disp} составляет {med_str} сум (≈${med_usd}). Реальный диапазон цен — от {lo_str} до {hi_str} сум при среднем пробеге {km_str} км.

## Потеря стоимости и условия сделки

{dep_ru} {buy_tip_ru} Из {n_samp} актуальных лотов рассрочка или автокредит указаны в {credit_cnt} предложениях, а статус проверки подтверждён у {ver_cnt} автомобилей.

## Топливо и распределение по регионам

- Структура по топливу: {', '.join(fuel_parts_ru)}.
- География предложений: {', '.join(reg_parts_ru)}.

{gas_ru}

## Куда перейти дальше

- Подбор под задачи: [Автомобили для семьи, такси и трассы](/ru/vazifa/oila/)
- Сравнение с альтернативами: [Сравнение моделей на рынке Узбекистана](/ru/solishtirish/)

## Частые вопросы

**Какова медианная цена б/у {b_disp} {m_disp} в Узбекистане?**
По {n_samp} очищенным объявлениям медиана равна {med_str} сум (≈${med_usd}), коридор цен {lo_str}–{hi_str} сум.

**Какой средний пробег у {b_disp} {m_disp} на вторичном рынке?**
Средний показатель по актуальной выборке ({yr_span} г.) составляет {km_str} км.
"""
        ru_q1 = f"Какова медианная цена б/у {b_disp} {m_disp} в Узбекистане?"
        ru_a1 = f"По {n_samp} очищенным объявлениям медиана составляет {med_str} сум (≈${med_usd})."
        ru_q2 = f"Какой средний пробег у подержанного {b_disp} {m_disp}?"
        ru_a2 = f"Средний пробег составляет {km_str} км при ценовом коридоре {lo_str}–{hi_str} сум."

        variants = [
            ("uz", uz_title, uz_h1, uz_desc, uz_body, uz_q1, uz_a1, uz_q2, uz_a2),
            ("kr", uz_lat_to_cyr(uz_title), uz_lat_to_cyr(uz_h1), uz_lat_to_cyr(uz_desc), uz_lat_to_cyr(uz_body), uz_lat_to_cyr(uz_q1), uz_lat_to_cyr(uz_a1), uz_lat_to_cyr(uz_q2), uz_lat_to_cyr(uz_a2)),
            ("ru", ru_title, ru_h1, ru_desc, ru_body, ru_q1, ru_a1, ru_q2, ru_a2),
        ]
        for lang, title, h1, desc, body, q1, a1, q2, a2 in variants:
            slug = hreflang[lang]
            jsonld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "Vehicle",
                        "name": f"{b_disp} {m_disp} ({yr_span})",
                        "brand": {"@type": "Brand", "name": b_disp},
                        "model": m_disp,
                        "itemCondition": "https://schema.org/UsedCondition",
                        "mileageFromOdometer": {"@type": "QuantitativeValue", "value": avg_km, "unitCode": "KMT"},
                        "offers": {
                            "@type": "AggregateOffer",
                            "lowPrice": lo,
                            "highPrice": hi,
                            "offerCount": n_samp,
                            "priceCurrency": "UZS",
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
            extra_fm = {"model": model_id, "sampleSize": n_samp, "medianPriceUzs": med}
            mdx = _render_mdx(slug, lang, "used_market", title, h1, desc, hreflang, body, jsonld, extra_fm)
            pages.append({"slug": slug, "lang": lang, "page_type": "used_market", "mdx": mdx})
    return pages


def build_compare_pages(listings, used_index, usd_to_uzs: int):
    """Generate trilingual head-to-head comparison pages for sensible same-price-band rivals."""
    # Summarize each model from real listings
    models = {}
    for x in listings:
        mk = f"{x['brand']}-{x['model']}"
        info = models.setdefault(mk, {"brand": x["brand"], "model": x["model"], "new": [], "used": [], "fuels": set(), "credit": False})
        if x["condition"] == "new":
            info["new"].append(x["price_uzs"])
        else:
            info["used"].append(x["price_uzs"])
        info["fuels"].add(x["fuel_type"])
        info["credit"] = info["credit"] or x["credit_available"]

    summaries = []
    for mk, info in sorted(models.items()):
        all_p = sorted(info["new"] + info["used"])
        ref_p = all_p[len(all_p) // 2]
        min_p = min(info["new"]) if info["new"] else min(info["used"])
        summaries.append({
            "id": mk, "brand": info["brand"], "model": info["model"],
            "ref_price": ref_p, "min_price": min_p,
            "has_new": bool(info["new"]), "has_used": bool(info["used"]),
            "fuels": sorted(info["fuels"]), "credit": info["credit"],
        })

    # Find sensible rival pairs (price ratio <= 1.45, prioritizing closest price rivals)
    cand_pairs = []
    for i in range(len(summaries)):
        for j in range(i + 1, len(summaries)):
            a, b = summaries[i], summaries[j]
            ratio = max(a["ref_price"], b["ref_price"]) / max(1, min(a["ref_price"], b["ref_price"]))
            if ratio <= 1.45:
                cand_pairs.append((ratio, a, b))
    cand_pairs.sort(key=lambda x: (x[0], x[1]["id"], x[2]["id"]))

    # Select balanced set of up to 12 diverse rival pairs (avoid repeating one model too often)
    model_uses = {}
    selected = []
    for ratio, a, b in cand_pairs:
        if len(selected) >= 12:
            break
        if model_uses.get(a["id"], 0) >= 3 or model_uses.get(b["id"], 0) >= 3:
            continue
        selected.append((a, b))
        model_uses[a["id"]] = model_uses.get(a["id"], 0) + 1
        model_uses[b["id"]] = model_uses.get(b["id"], 0) + 1

    pages = []
    for idx, (a, b) in enumerate(selected):
        a_name = f"{_display_brand(a['brand'])} {_display_model(a['model'])}"
        b_name = f"{_display_brand(b['brand'])} {_display_model(b['model'])}"
        base_slug = f"/solishtirish/{a['id']}-vs-{b['id']}/"
        hreflang = {"uz": base_slug, "kr": f"/kr{base_slug}", "ru": f"/ru{base_slug}"}

        pa, pb = a["min_price"], b["min_price"]
        cheaper, pricier = (a, b) if pa <= pb else (b, a)
        ch_name = f"{_display_brand(cheaper['brand'])} {_display_model(cheaper['model'])}"
        pr_name = f"{_display_brand(pricier['brand'])} {_display_model(pricier['model'])}"
        diff = abs(pa - pb)
        diff_pct = round(diff / max(1, min(pa, pb)) * 100.0, 1)
        pa_str, pb_str, diff_str = _fmt_price(pa), _fmt_price(pb), _fmt_price(diff)
        diff_usd = _fmt_price(int(round(diff / usd_to_uzs)))

        fa_uz = ", ".join(FUEL_LABELS[f][0] for f in a["fuels"])
        fb_uz = ", ".join(FUEL_LABELS[f][0] for f in b["fuels"])
        fa_ru = ", ".join(FUEL_LABELS[f][1] for f in a["fuels"])
        fb_ru = ", ".join(FUEL_LABELS[f][1] for f in b["fuels"])

        ua, ub = used_index.get(a["id"]), used_index.get(b["id"])
        resale_uz = []
        resale_ru = []
        if ua:
            resale_uz.append(f"{a_name} ikkilamchi bozorda median {_fmt_price(ua['median_price_uzs'])} so'm ({ua['sample_size']} e'lon, o'rtacha {_fmt_price(ua['avg_mileage_km'])} km)")
            resale_ru.append(f"на вторичке {a_name} держит медиану {_fmt_price(ua['median_price_uzs'])} сум ({ua['sample_size']} лотов, средний пробег {_fmt_price(ua['avg_mileage_km'])} км)")
        else:
            resale_uz.append(f"{a_name} asosan yangi diler yetkazib berishida uchraydi")
            resale_ru.append(f"{a_name} представлен преимущественно новыми дилерскими поставками")
        if ub:
            resale_uz.append(f"{b_name} esa {_fmt_price(ub['median_price_uzs'])} so'm medianaga ega ({ub['sample_size']} e'lon)")
            resale_ru.append(f"тогда как {b_name} торгуется с медианой {_fmt_price(ub['median_price_uzs'])} сум ({ub['sample_size']} лотов)")
        else:
            resale_uz.append(f"{b_name} bo'yicha ikkilamchi bozor hali shakllanish bosqichida")
            resale_ru.append(f"вторичный рынок для {b_name} пока формируется")

        verdict_uz = f"Byudjetni maksimal tejash ustuvor bo'lsa, {ch_name} boshlang'ich narxda {diff_str} so'm ({diff_pct}%) yutadi; {pr_name} esa qo'shimcha to'lov evaziga boshqa jihozlanish va yurish xarakterini taklif qiladi."
        verdict_ru = f"Если главный критерий — минимальный порог входа, {ch_name} выигрывает на старте {diff_str} сум ({diff_pct}%); переплата за {pr_name} оправдана только тогда, когда вы реально используете разницу в оснащении и силовой установке."

        leads_uz = [
            f"O'zbekistonda {a_name} va {b_name} o'rtasida tanlov qilayotgan xaridor nimani hisobga olishi kerak?",
            f"{a_name} yoki {b_name}: {diff_str} so'mlik narx farqi amalda o'zini oqlaydimi?",
            f"Bitta narx oralig'idagi ikki raqib — {a_name} ({_fmt_mln(pa)} mln) va {b_name} ({_fmt_mln(pb)} mln) — aniq raqamlarda.",
        ]
        leads_ru = [
            f"Что выбрать в Узбекистане — {a_name} или {b_name} — если считать реальную стоимость владения и перепродажи?",
            f"{a_name} против {b_name}: оправдывает ли себя разница в цене {diff_str} сум (≈${diff_usd})?",
            f"Два прямых соперника в одном бюджете — {a_name} ({_fmt_mln(pa)} млн) и {b_name} ({_fmt_mln(pb)} млн): разбор без рекламы.",
        ]

        uz_title = f"{a_name} vs {b_name} — O'zbekistonda qaysi biri foydaliroq ({_fmt_mln(pa)} vs {_fmt_mln(pb)} mln)?"
        uz_h1 = f"{a_name} va {b_name} taqqoslovi: narx, yoqilg'i va qayta sotish"
        uz_desc = f"{a_name} ({pa_str} so'm) va {b_name} ({pb_str} so'm) solishtiruvi: {diff_str} so'm farq, {fa_uz} vs {fb_uz}, ikkilamchi bozor va kim qaysi birini tanlashi kerak."
        uz_body = f"""# {uz_h1}

{leads_uz[idx % len(leads_uz)]} Hozirgi tasdiqlangan ma'lumotlarga ko'ra {a_name} boshlang'ich narxi {pa_str} so'm, {b_name} esa {pb_str} so'm — ular orasidagi tafovut {diff_str} so'm (taxminan ${diff_usd}, ya'ni {diff_pct}%).

## Asosiy xulosa va narx farqi

{verdict_uz}

## Yoqilg'i tizimi va kunlik xarajatlar

- {a_name}: {fa_uz}.
- {b_name}: {fb_uz}.

Toshkent tirbandliklari, yozgi +45 °C harorat va viloyatlararo qatnovda aynan yoqilg'i turi hamda servis tarmog'i yillik xarajatlarni belgilab beradi.

## Ikkilamchi bozor va likvidlik

Bozordagi real ko'rsatkichlar shuni ko'rsatadiki, {resale_uz[0]}; {resale_uz[1]}. Qayta sotish tezligi va ehtiyot qismlar narxi bo'yicha har ikki modelni o'z vazifangizdan kelib chiqib baholang.

## Keyingi qadamlar

- Vazifa bo'yicha tanlash: [Oila, taksi va shahar uchun reytinglar](/vazifa/oila/)
- Barcha juftliklar: [Boshqa avtomobillarni solishtirish](/solishtirish/)

## Tez-tez so'raladigan savollar

**{a_name} va {b_name} narxi qanchaga farq qiladi?**
Boshlang'ich narxlar orasidagi farq {diff_str} so'm (≈${diff_usd} yoki {diff_pct}%): {ch_name} arzonroq kirish nuqtasini beradi.

**{a_name} yoki {b_name} qaysi biri arzonroq xizmat ko'rsatiladi?**
Xarajatlar yoqilg'i turiga ({fa_uz} vs {fb_uz}) va yillik yurish masofasiga bog'liq; shahar va viloyat servis mavjudligini oldindan tekshiring.
"""
        uz_q1 = f"{a_name} va {b_name} narx farqi qancha?"
        uz_a1 = f"Farq {diff_str} so'm ({diff_pct}%): {a_name} — {pa_str} so'm, {b_name} — {pb_str} so'm."
        uz_q2 = f"{a_name} va {b_name} qaysi yoqilg'i turlarida mavjud?"
        uz_a2 = f"{a_name} ({fa_uz}) va {b_name} ({fb_uz}) variantlarida taklif etiladi."

        ru_title = f"{a_name} или {b_name} — сравнение цен ({_fmt_mln(pa)} vs {_fmt_mln(pb)} млн сум) в Узбекистане"
        ru_h1 = f"Сравнение {a_name} и {b_name}: цена, топливо и ликвидность в Узбекистане"
        ru_desc = f"Сравниваем {a_name} ({pa_str} сум) и {b_name} ({pb_str} сум) для Узбекистана: разница {diff_str} сум ({diff_pct}%), топливо, вторичный рынок и итоговый вывод."
        ru_body = f"""# {ru_h1}

{leads_ru[idx % len(leads_ru)]} По подтверждённым данным рынка, минимальная цена {a_name} составляет {pa_str} сум, а {b_name} — {pb_str} сум. Разница между моделями равна {diff_str} сум (около ${diff_usd}, или {diff_pct}%).

## Главный вывод

{verdict_ru}

## Топливо и эксплуатация

- {a_name}: {fa_ru}.
- {b_name}: {fb_ru}.

В условиях пробок Ташкента, жары до +45 °C и дальних поездок по областям решающую роль играют тип силовой установки, стоимость расходников и наличие профильных сервисов.

## Вторичный рынок и перепродажа

По актуальной статистике, {resale_ru[0]}; {resale_ru[1]}. Перед покупкой сравните остаточную стоимость через 2–3 года и доступность автокредита.

## Полезные разделы

- Подбор под сценарий: [Автомобили под бюджет и задачи](/ru/vazifa/oila/)
- Все пары: [Каталог сравнений автомобилей](/ru/solishtirish/)

## Частые вопросы

**Насколько отличаются цены {a_name} и {b_name} в Узбекистане?**
Разница на старте составляет {diff_str} сум (≈${diff_usd}, {diff_pct}%): доступнее оказывается {ch_name}.

**Чем отличаются {a_name} и {b_name} по типу топлива?**
{a_name} предлагается в вариантах ({fa_ru}), а {b_name} — ({fb_ru}).
"""
        ru_q1 = f"Насколько отличаются цены {a_name} и {b_name}?"
        ru_a1 = f"Разница составляет {diff_str} сум ({diff_pct}%): {a_name} от {pa_str} сум, {b_name} от {pb_str} сум."
        ru_q2 = f"Какие типы топлива доступны у {a_name} и {b_name}?"
        ru_a2 = f"Для {a_name} это {fa_ru}, для {b_name} — {fb_ru}."

        variants = [
            ("uz", uz_title, uz_h1, uz_desc, uz_body, uz_q1, uz_a1, uz_q2, uz_a2),
            ("kr", uz_lat_to_cyr(uz_title), uz_lat_to_cyr(uz_h1), uz_lat_to_cyr(uz_desc), uz_lat_to_cyr(uz_body), uz_lat_to_cyr(uz_q1), uz_lat_to_cyr(uz_a1), uz_lat_to_cyr(uz_q2), uz_lat_to_cyr(uz_a2)),
            ("ru", ru_title, ru_h1, ru_desc, ru_body, ru_q1, ru_a1, ru_q2, ru_a2),
        ]
        for lang, title, h1, desc, body, q1, a1, q2, a2 in variants:
            slug = hreflang[lang]
            jsonld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "ItemList",
                        "name": h1,
                        "itemListElement": [
                            {
                                "@type": "Vehicle", "name": a_name,
                                "brand": {"@type": "Brand", "name": _display_brand(a["brand"])},
                                "model": _display_model(a["model"]),
                                "offers": {"@type": "Offer", "price": pa, "priceCurrency": "UZS"},
                            },
                            {
                                "@type": "Vehicle", "name": b_name,
                                "brand": {"@type": "Brand", "name": _display_brand(b["brand"])},
                                "model": _display_model(b["model"]),
                                "offers": {"@type": "Offer", "price": pb, "priceCurrency": "UZS"},
                            },
                        ],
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
            mdx = _render_mdx(slug, lang, "compare", title, h1, desc, hreflang, body, jsonld, {"models": [a["id"], b["id"]]})
            pages.append({"slug": slug, "lang": lang, "page_type": "compare", "mdx": mdx})
    return pages


PRICE_TIERS = [
    {
        "slug_part": "200-mln-gacha",
        "lo": 50_000_000, "hi": 200_000_000,
        "uz_label": "200 mln so'mgacha", "ru_label": "до 200 млн сум",
        "uz_focus": "Birinchi mashina, taksi va kundalik tejamkor qatnov segmenti: bu byudjetda asosiy tanlov yangi boshlang'ich komplektatsiyalar va metan/propanli ishonchli ikkilamchi bozor sedanlari o'rtasida kechadi.",
        "ru_focus": "Сегмент первого автомобиля, такси и ежедневных поездок: здесь главный выбор идёт между базовыми новыми комплектациями и ликвидными б/у седанами на метане или пропане.",
        "task_slug": "taksi",
    },
    {
        "slug_part": "300-mln-gacha",
        "lo": 200_000_001, "hi": 300_000_000,
        "uz_label": "200–300 mln so'm oralig'ida", "ru_label": "от 200 до 300 млн сум",
        "uz_focus": "O'zbekistondagi eng raqobatbardosh o'rta byudjet: ixcham krossoverlar, turbo sedanlar, shuningdek ilk gibrid va elektromobil takliflari aynan shu narx koridorida to'qnashadi.",
        "ru_focus": "Самый конкурентный средний сегмент Узбекистана: в этом коридоре сходятся компактные кроссоверы, турбированные седаны, а также доступные гибриды и электромобили.",
        "task_slug": "shahar",
    },
    {
        "slug_part": "400-mln-gacha",
        "lo": 300_000_001, "hi": 700_000_000,
        "uz_label": "300 mln so'mdan yuqori", "ru_label": "от 300 млн сум и выше",
        "uz_focus": "Oila uchun keng krossoverlar, 7 o'rinli modelllar va uzoq masofali DM-i gibridlar toifasi: bu yerda qulaylik, xavfsizlik tizimlari va trassadagi barqarorlik birinchi o'ringa chiqadi.",
        "ru_focus": "Класс просторных семейных кроссоверов, бизнес-седанов и дальнобойных подключаемых гибридов: на первый план выходят комфорт салона, динамика на трассе и оснащение безопасности.",
        "task_slug": "oila",
    },
]


def build_price_tier_pages(listings, used_index, usd_to_uzs: int):
    """Generate trilingual budget-tier hub pages backed by real extracted listings."""
    pages = []
    for tier in PRICE_TIERS:
        in_tier = [x for x in listings if tier["lo"] <= x["price_uzs"] <= tier["hi"]]
        if not in_tier:
            continue
        new_rows = sorted([x for x in in_tier if x["condition"] == "new"], key=lambda x: x["price_uzs"])
        used_rows = sorted([x for x in in_tier if x["condition"] == "used"], key=lambda x: x["price_uzs"])
        min_p = min(x["price_uzs"] for x in in_tier)
        max_p = max(x["price_uzs"] for x in in_tier)
        hi_usd = _fmt_price(int(round(tier["hi"] / usd_to_uzs)))
        min_str, max_str = _fmt_price(min_p), _fmt_price(max_p)

        # Deduplicate models inside tier for crisp editorial list
        seen_m = {}
        for x in sorted(in_tier, key=lambda r: (0 if r["condition"] == "new" else 1, r["price_uzs"])):
            mk = f"{x['brand']}-{x['model']}"
            if mk not in seen_m:
                seen_m[mk] = x
        top_models = list(seen_m.values())[:8]

        bullets_uz = []
        bullets_ru = []
        ld_items = []
        for x in top_models:
            name = f"{_display_brand(x['brand'])} {_display_model(x['model'])}"
            p_s = _fmt_price(x["price_uzs"])
            cond_uz = "yangi diler" if x["condition"] == "new" else f"b/u ({x['year']}-yil, {_fmt_price(x['mileage_km'])} km)"
            cond_ru = "новый от дилера" if x["condition"] == "new" else f"с пробегом ({x['year']} г., {_fmt_price(x['mileage_km'])} км)"
            bullets_uz.append(f"- **{name}** ({_display_trim(x['trim'])}) — {p_s} so'm, {cond_uz}, {FUEL_LABELS[x['fuel_type']][0]}")
            bullets_ru.append(f"- **{name}** ({_display_trim(x['trim'])}) — {p_s} сум, {cond_ru}, {FUEL_LABELS[x['fuel_type']][1]}")
            ld_items.append({
                "@type": "Vehicle",
                "name": f"{name} {_display_trim(x['trim'])}",
                "brand": {"@type": "Brand", "name": _display_brand(x["brand"])},
                "model": _display_model(x["model"]),
                "offers": {"@type": "Offer", "price": x["price_uzs"], "priceCurrency": "UZS"},
            })

        base_slug = f"/avto/{tier['slug_part']}/"
        hreflang = {"uz": base_slug, "kr": f"/kr{base_slug}", "ru": f"/ru{base_slug}"}
        model_ids = sorted(seen_m.keys())
        best = top_models[0]
        best_name = f"{_display_brand(best['brand'])} {_display_model(best['model'])}"

        uz_title = f"{tier['uz_label'].capitalize()} eng yaxshi avtomobillar — O'zbekiston bozori ({len(top_models)} model)"
        uz_h1 = f"{tier['uz_label'].capitalize()} mashinalar: yangi diler va ikkilamchi bozor ({len(in_tier)} taklif)"
        uz_desc = f"O'zbekistonda {tier['uz_label']} (≈${hi_usd} gacha) {len(top_models)} ta model: {len(new_rows)} yangi diler va {len(used_rows)} b/u taklif, narxlar {min_str}–{max_str} so'm."
        uz_body = f"""# {uz_h1}

{tier['uz_focus']} Joriy tekshirilgan ma'lumotlar bazasida ushbu byudjet koridorida jami {len(in_tier)} ta haqiqiy taklif ({len(new_rows)} ta yangi diler komplektatsiyasi va {len(used_rows)} ta tozalangan ikkilamchi bozor e'loni) qayd etilgan. Narxlar {min_str} so'mdan {max_str} so'mgacha joylashgan.

## Ushbu byudjetdagi asosiy modellar

{chr(10).join(bullets_uz)}

## Yangi va minilgan variantlar muvozanati

Ushbu narx toifasida eng hamyonbop kirish nuqtasi — {best_name} ({_fmt_price(best['price_uzs'])} so'm). Yangi avtomobil zavod kafolati va shaffof tarix beradi, ikkilamchi bozorda esa xuddi shu pulga yuqoriroq sinf yoki tayyor metan/propan uskunali variantni topish mumkin.

## Foydali havolalar

- Vazifa bo'yicha saralash: [Byudjet va maqsadga ko'ra mashina tanlash](/vazifa/{tier['task_slug']}/)
- Modellarni solishtirish: [Raqobatchilarni yonma-yon taqqoslash](/solishtirish/)

## Tez-tez so'raladigan savollar

**{tier['uz_label'].capitalize()} qaysi avtomobillarni olish mumkin?**
Bazadagi tasdiqlangan {len(top_models)} ta model orasida {best_name} va uning sinfdoshlari {min_str}–{max_str} so'm oralig'ida taklif etilmoqda.

**Bu narx oralig'ida yangi va minilgan mashinalar nisbati qanday?**
Hozirda {len(new_rows)} ta rasmiy diler komplektatsiyasi hamda {len(used_rows)} ta tekshirilgan ikkilamchi bozor taklifi mavjud.
"""
        uz_q1 = f"{tier['uz_label'].capitalize()} nechta avtomobil taklifi mavjud?"
        uz_a1 = f"Tasdiqlangan {len(in_tier)} ta taklif ({len(top_models)} ta model) {min_str}–{max_str} so'm oralig'ida."
        uz_q2 = f"{tier['uz_label'].capitalize()} eng arzon variant qaysi?"
        uz_a2 = f"Eng past kirish narxi {best_name} modelida — {_fmt_price(best['price_uzs'])} so'm."

        ru_title = f"Автомобили {tier['ru_label']} в Узбекистане — {len(top_models)} актуальных моделей"
        ru_h1 = f"Лучшие авто {tier['ru_label']}: новые дилерские и вторичный рынок ({len(in_tier)} предложений)"
        ru_desc = f"Подборка {len(top_models)} моделей {tier['ru_label']} в Узбекистане: {len(new_rows)} новых комплектаций и {len(used_rows)} б/у предложений от {min_str} до {max_str} сум."
        ru_body = f"""# {ru_h1}

{tier['ru_focus']} По очищенной базе рынка Узбекистана в этом бюджете собрано {len(in_tier)} подтверждённых предложений: {len(new_rows)} новых версий у официальных дилеров и {len(used_rows)} проверенных лотов со вторичного рынка. Фактический коридор цен — от {min_str} до {max_str} сум.

## Модели в этом бюджете

{chr(10).join(bullets_ru)}

## Новый автомобиль или вторичка в этом бюджете

Минимальный порог входа в данной категории открывает {best_name} по цене {_fmt_price(best['price_uzs'])} сум. Новый авто даёт дилерскую гарантию и нулевой пробег, тогда как вторичный рынок позволяет в том же бюджете подняться на класс выше или взять машину с уже установленным ГБО.

## Полезные разделы

- Выбор под задачу: [Автомобили под конкретный сценарий](/ru/vazifa/{tier['task_slug']}/)
- Прямое сравнение: [Сравнение конкурентов по цене и расходам](/ru/solishtirish/)

## Частые вопросы

**Какие автомобили доступны в бюджете {tier['ru_label']}?**
В подборке представлены {len(top_models)} моделей в диапазоне {min_str}–{max_str} сум, начиная с {best_name}.

**Сколько новых и подержанных предложений входит в эту категорию?**
Актуальная выборка включает {len(new_rows)} новых дилерских версий и {len(used_rows)} объявлений вторичного рынка.
"""
        ru_q1 = f"Сколько предложений доступно в бюджете {tier['ru_label']}?"
        ru_a1 = f"Доступно {len(in_tier)} проверенных предложений по {len(top_models)} моделям от {min_str} до {max_str} сум."
        ru_q2 = f"Какая модель имеет минимальную цену в категории {tier['ru_label']}?"
        ru_a2 = f"Минимальный порог входа у {best_name} — {_fmt_price(best['price_uzs'])} сум."

        variants = [
            ("uz", uz_title, uz_h1, uz_desc, uz_body, uz_q1, uz_a1, uz_q2, uz_a2),
            ("kr", uz_lat_to_cyr(uz_title), uz_lat_to_cyr(uz_h1), uz_lat_to_cyr(uz_desc), uz_lat_to_cyr(uz_body), uz_lat_to_cyr(uz_q1), uz_lat_to_cyr(uz_a1), uz_lat_to_cyr(uz_q2), uz_lat_to_cyr(uz_a2)),
            ("ru", ru_title, ru_h1, ru_desc, ru_body, ru_q1, ru_a1, ru_q2, ru_a2),
        ]
        for lang, title, h1, desc, body, q1, a1, q2, a2 in variants:
            slug = hreflang[lang]
            jsonld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "ItemList",
                        "name": h1,
                        "itemListElement": ld_items,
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
            mdx = _render_mdx(slug, lang, "price_tier", title, h1, desc, hreflang, body, jsonld, {"models": model_ids})
            pages.append({"slug": slug, "lang": lang, "page_type": "price_tier", "mdx": mdx})
    return pages


REGION_PROFILES = {
    "toshkent": (
        "Toshkentda har kuni tirbandlik va tor avtoturargohlar odatiy hol, biroq barcha rasmiy dilerlar, kafolatli servislar va quvvatlash stansiyalarining asosiy qismi poytaxtda jamlangan. Shu bois gibrid va elektromobillar aynan Toshkentda eng tez o'zini oqlaydi.",
        "В Ташкенте ежедневные пробки и тесные парковки, зато сосредоточены все официальные дилеры, профильные сервисы и самая плотная сеть зарядок. Именно в столице гибриды и электромобили окупаются быстрее всего.",
        "shahar",
    ),
    "samarqand": (
        "Samarqandda ham shahar qatnovi, ham Toshkentga tez-tez trassa safarlari muhim rol o'ynaydi. Rasmiy servislar mavjud, zaryadlash stansiyalari ko'paymoqda, lekin tuman yo'llarida osma mustahkamligi ham ahamiyatli.",
        "В Самарканде одинаково важны городской комфорт и уверенный ход по трассе до Ташкента. Дилеры и сервисы присутствуют, сеть зарядок растёт, но для пригородных дорог по-прежнему нужна выносливая подвеска.",
        "trassa",
    ),
    "buxoro": (
        "Buxoroda yoz quruq va issiq (+45 °C gacha), viloyatlararo masofalar esa uzoq. Konditsioner doimiy ishlaganda samaradorlik va sovutish tizimining barqarorligi birinchi o'ringa chiqadi.",
        "В Бухаре сухое жаркое лето до +45 °C и длинные перегоны между городами. При постоянной нагрузке кондиционера на первый план выходят надёжное охлаждение, экономичность и доступный сервис.",
        "trassa",
    ),
    "fargona-vodiysi": (
        "Farg'ona, Andijon va Namanganda avtomobil zichligi yuqori, Toshkentga asosiy yo'l esa Qamchiq dovoni orqali o'tadi. Dovon ko'tarilishida dvigatel tortishi, vodiyda esa ta'mir arzonligi va tez qayta sotish hal qiluvchi ahamiyatga ega.",
        "В Фергане, Андижане и Намангане высокая плотность движения, а дорога в Ташкент проходит через горный перевал Камчик. На перевале критична тяга двигателя, а внутри долины — дешёвый ремонт и мгновенная ликвидность.",
        "oila",
    ),
    "qarshi": (
        "Qarshi va Qashqadaryoda issiq iqlim, tumanlararo keng masofalar va qishloq yo'llari ko'p uchraydi. AGTKSh metan shoxobchalari keng tarqalgani sababli metanga mos, sodda konstruksiyali modellar yuqori talabga ega.",
        "Для Карши и Кашкадарьи характерны жаркий климат, большие расстояния по области и сельские дороги. При широкой сети метановых АГНКС наибольшим спросом пользуются простые в ремонте модели с поддержкой ГБО.",
        "oila",
    ),
    "nukus": (
        "Nukus va Qoraqalpog'iston poytaxtdan 1000 km dan ortiq masofada joylashgan, yozda jazirama va qishda keskin sovuq kuzatiladi. Ehtiyot qism kutish qimmatga tushishi mumkinligi uchun ishonchli va har ustada tuzatiladigan mashina afzal.",
        "Нукус и Каракалпакстан находятся более чем в 1000 км от Ташкента, с резким континентальным климатом. Ожидание редких запчастей обходится дорого, поэтому здесь выигрывают проверенные модели с простой ходовой.",
        "taksi",
    ),
    "termiz": (
        "Termiz va Surxondaryo — O'zbekistonning eng issiq hududi (+45…+50 °C). Uzoq yo'llar va cheklangan dilerlar soni sharoitida issiqqa chidamli dvigatel, kuchli konditsioner va oson topiladigan ehtiyot qismlar eng muhim mezon hisoblanadi.",
        "Термез и Сурхандарья — самый жаркий регион Узбекистана (+45…+50 °C). На больших перегонах при ограниченном числе дилеров ключевую роль играют выносливый мотор, эффективный кондиционер и доступные расходники.",
        "oila",
    ),
}


def build_region_pages(listings, used_index, usd_to_uzs: int):
    """Generate trilingual Uzbekistan regional market hub pages."""
    by_region = {}
    for x in listings:
        by_region.setdefault(x["region"], []).append(x)

    pages = []
    for reg_id, rows in sorted(by_region.items()):
        reg_uz, reg_ru, reg_in_uz = REGION_LABELS.get(reg_id, (reg_id.title(), reg_id.title(), reg_id.title()))
        prof_uz, prof_ru, task_slug = REGION_PROFILES.get(
            reg_id,
            (
                f"{reg_uz} bozorida rasmiy dilerlar va ikkilamchi bozor takliflari xaridor byudjetiga qarab keng tanlov beradi.",
                f"На рынке региона {reg_ru} представлены как новые дилерские модели, так и проверенные автомобили с пробегом.",
                "oila",
            ),
        )
        new_rows = [x for x in rows if x["condition"] == "new"]
        used_rows = [x for x in rows if x["condition"] == "used"]
        prices = sorted(x["price_uzs"] for x in rows)
        lo_p, hi_p = prices[0], prices[-1]
        med_p = prices[len(prices) // 2]
        lo_str, hi_str, med_str = _fmt_price(lo_p), _fmt_price(hi_p), _fmt_price(med_p)

        fuels = {}
        for x in rows:
            fuels[x["fuel_type"]] = fuels.get(x["fuel_type"], 0) + 1
        fuel_uz = ", ".join(f"{FUEL_LABELS[f][0]} ({c})" for f, c in sorted(fuels.items(), key=lambda t: -t[1]))
        fuel_ru = ", ".join(f"{FUEL_LABELS[f][1]} ({c})" for f, c in sorted(fuels.items(), key=lambda t: -t[1]))
        credit_cnt = sum(1 for x in rows if x["credit_available"])

        seen_m = {}
        for x in sorted(rows, key=lambda r: r["price_uzs"]):
            mk = f"{x['brand']}-{x['model']}"
            if mk not in seen_m:
                seen_m[mk] = x
        top_models = list(seen_m.values())[:7]

        bullets_uz = []
        bullets_ru = []
        ld_items = []
        for x in top_models:
            name = f"{_display_brand(x['brand'])} {_display_model(x['model'])}"
            p_s = _fmt_price(x["price_uzs"])
            cond_uz = "yangi" if x["condition"] == "new" else f"b/u {x['year']}, {_fmt_price(x['mileage_km'])} km"
            cond_ru = "новый" if x["condition"] == "new" else f"б/у {x['year']} г., {_fmt_price(x['mileage_km'])} км"
            bullets_uz.append(f"- **{name}** — {p_s} so'm ({cond_uz}, {FUEL_LABELS[x['fuel_type']][0]})")
            bullets_ru.append(f"- **{name}** — {p_s} сум ({cond_ru}, {FUEL_LABELS[x['fuel_type']][1]})")
            ld_items.append({
                "@type": "Vehicle",
                "name": name,
                "brand": {"@type": "Brand", "name": _display_brand(x["brand"])},
                "model": _display_model(x["model"]),
                "offers": {"@type": "Offer", "price": x["price_uzs"], "priceCurrency": "UZS"},
            })

        base_slug = f"/hudud/{reg_id}/"
        hreflang = {"uz": base_slug, "kr": f"/kr{base_slug}", "ru": f"/ru{base_slug}"}
        model_ids = sorted(seen_m.keys())

        uz_title = f"{reg_uz} avtobozori — yangi va b/u mashina narxlari ({len(rows)} taklif)"
        uz_h1 = f"{reg_in_uz} avtomobil tanlash: haqiqiy narxlar va mahalliy sharoitlar"
        uz_desc = f"{reg_in_uz} {len(rows)} ta tasdiqlangan avtomobil taklifi ({len(new_rows)} yangi, {len(used_rows)} b/u): narxlar {lo_str}–{hi_str} so'm, yoqilg'i va kredit holati."
        uz_body = f"""# {uz_h1}

{prof_uz}

## {reg_uz} joriy bozor ko'rsatkichlari

Tekshirilgan ma'lumotlarga ko'ra {reg_in_uz} jami {len(rows)} ta faol taklif ({len(new_rows)} ta yangi diler va {len(used_rows)} ta ikkilamchi bozor e'loni) qayd etilgan. Narxlar diapazoni {lo_str} so'mdan {hi_str} so'mgacha, median ko'rsatkich esa {med_str} so'm. Takliflarning {credit_cnt} tasida avtokredit yoki bo'lib to'lash mavjud. Yoqilg'i bo'yicha tarkib: {fuel_uz}.

## {reg_in_uz} dolzarb modellar

{chr(10).join(bullets_uz)}

## Foydali bo'limlar

- Vazifa bo'yicha tanlash: [{reg_uz} sharoitiga mos avtomobillar](/vazifa/{task_slug}/)
- Modellarni taqqoslash: [Raqobatchilarni narx va sarf bo'yicha solishtirish](/solishtirish/)

## Tez-tez so'raladigan savollar

**{reg_in_uz} avtomobillar qaysi narx oralig'ida sotilmoqda?**
Hozirgi tekshirilgan bazada narxlar {lo_str} so'mdan {hi_str} so'mgacha (median {med_str} so'm).

**{reg_uz} bozorida kredit va gaz uskunali takliflar bormi?**
Ha, {len(rows)} ta taklif ichida {credit_cnt} tasida kredit yoki rassrochka imkoniyati ko'rsatilgan; yoqilg'i taqsimoti: {fuel_uz}.
"""
        uz_q1 = f"{reg_in_uz} avtomobil narxlari qancha?"
        uz_a1 = f"Tasdiqlangan {len(rows)} ta taklif bo'yicha diapazon {lo_str}–{hi_str} so'm, median {med_str} so'm."
        uz_q2 = f"{reg_uz} bozorida qaysi yoqilg'i turlari uchraydi?"
        uz_a2 = f"Mavjud takliflar tarkibi: {fuel_uz}."

        ru_title = f"Авторынок — {reg_ru}: цены на новые и б/у авто ({len(rows)} предложений)"
        ru_h1 = f"Выбор автомобиля — {reg_ru}: актуальные цены и местные условия"
        ru_desc = f"Актуальный рынок авто ({reg_ru}): {len(rows)} подтверждённых предложений ({len(new_rows)} новых, {len(used_rows)} б/у), цены {lo_str}–{hi_str} сум."
        ru_body = f"""# {ru_h1}

{prof_ru}

## Статистика рынка: {reg_ru}

По очищенной базе региона ({reg_ru}) зафиксировано {len(rows)} актуальных предложений: {len(new_rows)} новых дилерских версий и {len(used_rows)} лотов вторичного рынка. Цены распределены от {lo_str} до {hi_str} сум при медиане {med_str} сум. Автокредит или рассрочка отмечены в {credit_cnt} предложениях. Структура по топливу: {fuel_ru}.

## Актуальные модели в регионе

{chr(10).join(bullets_ru)}

## Полезные разделы

- Подбор под сценарий: [Лучшие машины под ваши задачи](/ru/vazifa/{task_slug}/)
- Прямое сравнение: [Сравнение моделей по расходам и цене](/ru/solishtirish/)

## Частые вопросы

**Сколько стоят автомобили в регионе {reg_ru}?**
По {len(rows)} проверенным предложениям цены находятся в коридоре {lo_str}–{hi_str} сум, медиана — {med_str} сум.

**Доступна ли покупка в кредит в регионе {reg_ru}?**
Да, программы автокредита или рассрочки указаны в {credit_cnt} из {len(rows)} актуальных предложений.
"""
        ru_q1 = f"Каков диапазон цен на авто в регионе {reg_ru}?"
        ru_a1 = f"По {len(rows)} подтверждённым предложениям диапазон составляет {lo_str}–{hi_str} сум (медиана {med_str} сум)."
        ru_q2 = f"Какие типы топлива представлены на рынке ({reg_ru})?"
        ru_a2 = f"Распределение по топливу: {fuel_ru}."

        variants = [
            ("uz", uz_title, uz_h1, uz_desc, uz_body, uz_q1, uz_a1, uz_q2, uz_a2),
            ("kr", uz_lat_to_cyr(uz_title), uz_lat_to_cyr(uz_h1), uz_lat_to_cyr(uz_desc), uz_lat_to_cyr(uz_body), uz_lat_to_cyr(uz_q1), uz_lat_to_cyr(uz_a1), uz_lat_to_cyr(uz_q2), uz_lat_to_cyr(uz_a2)),
            ("ru", ru_title, ru_h1, ru_desc, ru_body, ru_q1, ru_a1, ru_q2, ru_a2),
        ]
        for lang, title, h1, desc, body, q1, a1, q2, a2 in variants:
            slug = hreflang[lang]
            jsonld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "ItemList",
                        "name": h1,
                        "itemListElement": ld_items,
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
            mdx = _render_mdx(slug, lang, "region", title, h1, desc, hreflang, body, jsonld, {"models": model_ids})
            pages.append({"slug": slug, "lang": lang, "page_type": "region", "mdx": mdx})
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
    seo_pages = build_trim_pages(listings, used_index, usd_to_uzs)
    seo_pages.extend(build_used_market_pages(listings, used_index, usd_to_uzs))
    seo_pages.extend(build_compare_pages(listings, used_index, usd_to_uzs))
    seo_pages.extend(build_price_tier_pages(listings, used_index, usd_to_uzs))
    seo_pages.extend(build_region_pages(listings, used_index, usd_to_uzs))
    return {
        "listings": listings,
        "used_market_index": used_index,
        "seo_pages": seo_pages,
        "rejected_outliers": outliers,
        "duplicates_removed": dups,
    }
