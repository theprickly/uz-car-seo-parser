"""Baseline Run 0: Minimal new-car-only Uzbekistan dealer parser and basic trim SEO generator."""
import json
import re
from pathlib import Path

SITE_BASE = "https://kottabolla.uz"
UPDATED_AT = "2026-12-05"

KNOWN_BRANDS = {
    "chevrolet": "chevrolet",
    "byd": "byd",
    "kia": "kia",
    "chery": "chery",
    "haval": "haval",
    "hyundai": "hyundai",
    "changan": "changan",
    "geely": "geely",
    "leapmotor": "leapmotor",
    "toyota": "toyota",
}


def slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def parse_uzs_number(text: str):
    cleaned = re.sub(r"[^\d]", "", str(text))
    if not cleaned:
        return None
    val = int(cleaned)
    if 50_000_000 <= val <= 3_000_000_000:
        return val
    return None


def detect_fuel(text: str) -> str:
    low = str(text).lower()
    if "электро" in low or "elektr" in low or "ev" in low:
        return "ev"
    if "гибрид" in low or "hybrid" in low or "phev" in low or "dm-i" in low:
        return "hybrid"
    return "petrol"


def parse_dealer_html_table(path: Path):
    text = path.read_text(encoding="utf-8")
    if "dealer-price-table" not in text:
        return []
    listings = []
    for row_html in re.findall(r"<tr\b[^>]*class=[\"']trim-row[\"'][^>]*>(.*?)</tr>", text, re.S | re.I):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.S | re.I)]
        if len(cells) < 6:
            continue
        title_parts = cells[0].split()
        if len(title_parts) < 2:
            continue
        brand = KNOWN_BRANDS.get(title_parts[0].lower())
        if not brand:
            continue
        model = slugify(" ".join(title_parts[1:]))
        trim = slugify(cells[1])
        year = int(re.search(r"20\d{2}", cells[2]).group(0)) if re.search(r"20\d{2}", cells[2]) else 2026
        fuel = detect_fuel(cells[3])
        avail = "preorder" if "заказ" in cells[4].lower() else "in_stock"
        price_uzs = parse_uzs_number(cells[5])
        if not price_uzs:
            continue
        credit = len(cells) > 6 and ("кредит" in cells[6].lower() or "рассроч" in cells[6].lower())
        listings.append({
            "listing_id": f"{brand}-{model}-{trim}-{year}",
            "brand": brand,
            "model": model,
            "trim": trim,
            "year": year,
            "source": "official_dealer",
            "availability": avail,
            "condition": "new",
            "price_uzs": price_uzs,
            "original_currency": "UZS",
            "mileage_km": 0,
            "fuel_type": fuel,
            "region": "toshkent",
            "credit_available": credit,
            "verified": True,
            "source_file": path.name,
        })
    return listings


def parse_dealer_json(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "models" not in data:
        return []
    listings = []
    for item in data["models"]:
        brand = KNOWN_BRANDS.get(str(item.get("brand", "")).lower())
        if not brand:
            continue
        model = slugify(str(item.get("model", "")).replace("DM-i", "").strip())
        trim = slugify(str(item.get("trim", "base")))
        price_uzs = parse_uzs_number(item.get("price", 0))
        if not price_uzs:
            continue
        listings.append({
            "listing_id": f"{brand}-{model}-{trim}-{item.get('year', 2026)}",
            "brand": brand,
            "model": model,
            "trim": trim,
            "year": int(item.get("year", 2026)),
            "source": "official_dealer",
            "availability": "in_stock" if item.get("in_stock", True) else "preorder",
            "condition": "new",
            "price_uzs": price_uzs,
            "original_currency": "UZS",
            "mileage_km": 0,
            "fuel_type": detect_fuel(item.get("fuel", "petrol")),
            "region": "toshkent",
            "credit_available": bool(item.get("credit", False)),
            "verified": True,
            "source_file": path.name,
        })
    return listings


def _fmt_price(val: int) -> str:
    return f"{val:,}".replace(",", " ")


def build_basic_trim_pages(listings):
    """Emit basic trilingual Astro MDX pages for a subset of new trims."""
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
    for path in sorted(root.iterdir()):
        if path.name == "manifest.json":
            continue
        if path.suffix == ".html":
            listings.extend(parse_dealer_html_table(path))
        elif path.suffix == ".json":
            listings.extend(parse_dealer_json(path))

    seo_pages = build_basic_trim_pages(listings)
    return {
        "listings": listings,
        "used_market_index": {},
        "seo_pages": seo_pages,
        "rejected_outliers": 0,
        "duplicates_removed": 0,
    }
