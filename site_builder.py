#!/usr/bin/env python3
"""Production Static Site, Astro MDX, and Kottabolla Data Exporter.

Builds from target_pipeline.run_pipeline():
  - dist/mdx/    : Trilingual Astro MDX content collection (uz / kr / ru)
  - dist/data/   : JSON & ES-module market feeds (market-listings.json, used-market-index.json, kottabolla-used-market.mjs)
  - dist/site/   : Ready-to-deploy trilingual dark-theme static HTML5 website + sitemap.xml + robots.txt + llms.txt + 404.html
"""
import html as html_lib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import target_pipeline as tp

SITE_BASE = "https://kottabolla.uz"
JSONLD_RE = re.compile(r'<script\s+type=["\']application/ld\+json["\']\s*>(.*?)</script>', re.I | re.S)

STYLE_CSS = """
:root{
  --bg:#0E1014;--surface:#161A22;--card:#22262E;--line:#2D333F;
  --text:#E8EAED;--muted:#A7ADB6;--faint:#8C929C;--accent:#7AA2F7;
  --green:#4ADE80;--red:#F87171;--amber:#FBBF24;--radius:14px;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Inter,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
header.topbar{position:sticky;top:0;z-index:20;background:rgba(14,16,20,.92);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.topbar-in{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:12px 20px;max-width:1120px;margin:0 auto;flex-wrap:wrap}
.brand{font-weight:800;font-size:1.1rem;color:var(--text);letter-spacing:-.02em}
.brand span{color:var(--accent)}
nav.mainnav{display:flex;gap:14px;flex-wrap:wrap;font-size:.92rem}
nav.mainnav a{color:var(--muted)}
nav.mainnav a:hover{color:var(--text)}
.langs{display:flex;gap:6px}
.langs a{padding:4px 10px;border-radius:8px;border:1px solid var(--line);color:var(--muted);font-size:.82rem;font-weight:600}
.langs a.active{background:var(--accent);color:#0B0E14;border-color:var(--accent)}
main{padding:28px 0 64px}
.hero{background:linear-gradient(180deg,var(--surface),var(--bg));border:1px solid var(--line);border-radius:var(--radius);padding:28px;margin-bottom:24px}
.kicker{font-size:.8rem;text-transform:uppercase;letter-spacing:.08em;color:var(--accent);margin:0 0 8px;font-weight:700}
h1{font-size:clamp(1.5rem,3vw,2.2rem);line-height:1.2;margin:0 0 12px;letter-spacing:-.02em}
h2{font-size:1.3rem;margin:28px 0 12px;color:var(--text)}
h3{font-size:1.05rem;margin:18px 0 8px}
p.lead{color:var(--muted);font-size:1.02rem;margin:0}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:20px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}
.stat .v{font-size:1.5rem;font-weight:800;color:var(--text)}
.stat .k{font-size:.84rem;color:var(--muted)}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:22px;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:14px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;display:flex;flex-direction:column;gap:6px}
.tile:hover{border-color:var(--accent);text-decoration:none}
.tile .t{font-weight:700;color:var(--text)}
.tile .s{font-size:.88rem;color:var(--muted)}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:.76rem;font-weight:600;border:1px solid var(--line);color:var(--muted)}
.pill.new{color:var(--green);border-color:rgba(74,222,128,.35)}
.pill.used{color:var(--amber);border-color:rgba(251,191,36,.35)}
.filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:16px}
.filters input,.filters select{background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:10px;padding:10px 12px;font-size:.92rem;width:100%}
.tablewrap{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
table{width:100%;border-collapse:collapse;font-size:.92rem}
th,td{padding:11px 14px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
th{background:var(--card);color:var(--muted);font-weight:600;font-size:.82rem;text-transform:uppercase;letter-spacing:.04em}
tr:last-child td{border-bottom:none}
.dep-down{color:var(--green);font-weight:700}
article.prose{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:28px}
article.prose ul{padding-left:20px}
article.prose li{margin:6px 0}
article.prose p{color:#D5D9E0;margin:12px 0}
footer{border-top:1px solid var(--line);padding:24px 0;color:var(--faint);font-size:.86rem}
@media(max-width:640px){.hero,article.prose{padding:18px}}
""".strip()


def _parse_frontmatter(mdx: str):
    end = mdx.find("\n---\n", 4)
    fm_text = mdx[4:end]
    body = mdx[end + 5:]
    data = {}
    cur = None
    for line in fm_text.splitlines():
        if not line.strip():
            continue
        if line.startswith("  ") and cur is not None:
            st = line.strip()
            if st.startswith("- "):
                if not isinstance(data[cur], list):
                    data[cur] = []
                data[cur].append(st[2:].strip().strip('"'))
            elif ":" in st:
                k, v = st.split(":", 1)
                if not isinstance(data[cur], dict):
                    data[cur] = {}
                data[cur][k.strip()] = v.strip().strip('"')
            continue
        cur = None
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v == "":
            data[k] = {}
            cur = k
        else:
            data[k] = v.strip('"')
    return data, body


def _inline_md(text: str) -> str:
    esc = html_lib.escape(text)
    esc = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", esc)
    esc = re.sub(r"\[([^\]]+)\]\((/[^)\s]+)\)", r'<a href="\2">\1</a>', esc)
    return esc


def _md_to_html(md: str) -> str:
    body = JSONLD_RE.sub("", md).strip()
    out = []
    in_ul = False
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            continue
        if line.startswith("# "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<h1>{_inline_md(line[2:])}</h1>")
        elif line.startswith("## "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<h2>{_inline_md(line[3:])}</h2>")
        elif line.startswith("### "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<h3>{_inline_md(line[4:])}</h3>")
        elif line.startswith("- "):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline_md(line[2:])}</li>")
        else:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f"<p>{_inline_md(line)}</p>")
    if in_ul:
        out.append("</ul>")
    return "\n".join(out)


def _nav_labels(lang: str):
    if lang == "ru":
        return {
            "home": "Каталог", "used": "Вторичка", "compare": "Сравнения",
            "budget": "До 200 млн", "toshkent": "Ташкент", "tasks": "Подбор",
            "research": "Исследование 2026",
            "footer": "kottabolla.uz — независимый анализ рынка новых и б/у автомобилей Узбекистана.",
        }
    base = {
        "home": "Katalog", "used": "Ikkilamchi bozor", "compare": "Solishtirish",
        "budget": "200 mln gacha", "toshkent": "Toshkent", "tasks": "Vazifa",
        "research": "Tadqiqot 2026",
        "footer": "kottabolla.uz — O'zbekiston yangi va ikkilamchi avtobozorining mustaqil tahlili.",
    }
    return {k: tp.uz_lat_to_cyr(v) for k, v in base.items()} if lang == "kr" else base


def _lang_prefix(lang: str) -> str:
    return "" if lang == "uz" else f"/{lang}"


def _html_shell(lang: str, title: str, desc: str, canonical: str, hreflang: dict, content_html: str, jsonld_blocks=None) -> str:
    pref = _lang_prefix(lang)
    nav = _nav_labels(lang)
    html_lang = {"uz": "uz", "kr": "uz-Cyrl", "ru": "ru"}[lang]
    hl_tags = "\n".join([
        f'  <link rel="alternate" hreflang="uz" href="{SITE_BASE}{hreflang["uz"]}">',
        f'  <link rel="alternate" hreflang="uz-Cyrl" href="{SITE_BASE}{hreflang["kr"]}">',
        f'  <link rel="alternate" hreflang="ru" href="{SITE_BASE}{hreflang["ru"]}">',
        f'  <link rel="alternate" hreflang="x-default" href="{SITE_BASE}{hreflang["uz"]}">',
    ])
    ld_html = "\n".join(f'<script type="application/ld+json">\n{b.strip()}\n</script>' for b in (jsonld_blocks or []))
    return f"""<!doctype html>
<html lang="{html_lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{html_lib.escape(title)}</title>
  <meta name="description" content="{html_lib.escape(desc)}">
  <link rel="canonical" href="{html_lib.escape(canonical)}">
{hl_tags}
  <meta property="og:title" content="{html_lib.escape(title)}">
  <meta property="og:description" content="{html_lib.escape(desc)}">
  <meta property="og:type" content="website">
  <link rel="stylesheet" href="/assets/style.css">
{ld_html}
</head>
<body>
<header class="topbar">
  <div class="topbar-in">
    <a class="brand" href="{pref or '/'}">kotta<span>bolla</span>.uz</a>
    <nav class="mainnav">
      <a href="{pref or '/'}">{html_lib.escape(nav['home'])}</a>
      <a href="{pref}/bozor/">{html_lib.escape(nav['used'])}</a>
      <a href="{pref}/solishtirish/">{html_lib.escape(nav['compare'])}</a>
      <a href="{pref}/avto/200-mln-gacha/">{html_lib.escape(nav['budget'])}</a>
      <a href="{pref}/hudud/toshkent/">{html_lib.escape(nav['toshkent'])}</a>
      <a href="{pref}/vazifa/oila/">{html_lib.escape(nav['tasks'])}</a>
      <a href="{pref}/research/">{html_lib.escape(nav['research'])}</a>
    </nav>
    <div class="langs">
      <a href="{hreflang['uz']}" class="{'active' if lang == 'uz' else ''}">O'z</a>
      <a href="{hreflang['kr']}" class="{'active' if lang == 'kr' else ''}">Ўз</a>
      <a href="{hreflang['ru']}" class="{'active' if lang == 'ru' else ''}">Ru</a>
    </div>
  </div>
</header>
<main class="wrap">
{content_html}
</main>
<footer>
  <div class="wrap">{html_lib.escape(nav['footer'])}</div>
</footer>
</body>
</html>
"""


def _write_page(site_dir: Path, slug: str, html_doc: str, urls: list):
    rel = slug.strip("/")
    target = (site_dir / rel / "index.html") if rel else (site_dir / "index.html")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html_doc, encoding="utf-8")
    urls.append(slug)


def _build_home_and_hubs(site_dir: Path, res: dict, usd_to_uzs: int, urls: list):
    listings = res["listings"]
    used_idx = res["used_market_index"]
    seo_pages = res["seo_pages"]
    new_cnt = sum(1 for x in listings if x["condition"] == "new")
    used_cnt = sum(1 for x in listings if x["condition"] == "used")
    brand_cnt = len({x["brand"] for x in listings})

    # Pre-group SEO pages by (type, lang) for hub directories
    by_tl = {}
    for p in seo_pages:
        fm, _ = _parse_frontmatter(p["mdx"])
        by_tl.setdefault((p["page_type"], p["lang"]), []).append((p["slug"], fm.get("title", p["slug"]), fm.get("description", "")))

    # 1. Interactive Trilingual Homepages (/, /kr/, /ru/)
    home_hl = {"uz": "/", "kr": "/kr/", "ru": "/ru/"}
    for lang in ("uz", "kr", "ru"):
        pref = _lang_prefix(lang)
        if lang == "ru":
            t, d = "kottabolla.uz — Новые и б/у автомобили Узбекистана: цены, индекс вторички и сравнения", f"Актуальная база {len(listings)} предложений ({new_cnt} новых, {used_cnt} б/у) по {brand_cnt} маркам Узбекистана, медианные цены вторички и сравнения."
            kicker, h1, lead = f"База рынка Узбекистана · курс 1 USD = {tp._fmt_price(usd_to_uzs)} сум", "Новые дилерские цены и индекс вторичного рынка Узбекистана", "Единый поиск по официальным дилерам, OLX.uz, Uzum Avto и Avtoelon.uz — без дублей, фейковых цен и скрученных пробегов."
            s_lbl = ("Всего предложений", "Новые у дилеров", "Очищенная вторичка", "SEO-страниц (3 языка)")
            h_idx, h_cat, h_hubs = "Индекс вторичного рынка (медианы и потеря стоимости)", "Живой фильтр каталога", "Основные разделы"
            cols = ("Модель", "Медиана (сум)", "Диапазон", "Средний пробег", "Снижение vs новый", "Выборка")
            f_ph = ("Поиск по марке/модели...", "Все состояния", "Новые", "С пробегом", "Любое топливо", "Все регионы")
        else:
            t_uz = "kottabolla.uz — O'zbekiston yangi va b/u avtomobillari: narxlar, bozor indeksi va taqqoslash"
            d_uz = f"O'zbekistonning {brand_cnt} markasi bo'yicha {len(listings)} ta tasdiqlangan taklif ({new_cnt} yangi, {used_cnt} b/u), ikkilamchi bozor medianalari va taqqoslashlar."
            kicker_uz = f"O'zbekiston avtobozori · kurs 1 USD = {tp._fmt_price(usd_to_uzs)} so'm"
            h1_uz = "O'zbekistondagi yangi diler narxlari va ikkilamchi bozor indeksi"
            lead_uz = "Rasmiy dilerlar, OLX.uz, Uzum Avto va Avtoelon.uz bo'yicha yagona qidiruv — dubllar, soxta narxlar va noto'g'ri yurgan masofalarsiz."
            s_uz = ("Jami takliflar", "Yangi dilerlarda", "Tozalangan b/u", "SEO sahifalar (3 til)")
            h_idx_uz, h_cat_uz, h_hubs_uz = "Ikkilamchi bozor indeksi (median narx va qiymat yo'qotish)", "Jonli katalog filtri", "Asosiy bo'limlar"
            c_uz = ("Model", "Median narx (so'm)", "Diapazon", "O'rtacha yurgan", "Yangisiga nisbatan", "E'lonlar")
            f_uz = ("Marka yoki model qidirish...", "Barcha holatlar", "Yangi", "Minilgan (b/u)", "Barcha yoqilg'ilar", "Barcha hududlar")
            if lang == "kr":
                t, d, kicker, h1, lead = map(tp.uz_lat_to_cyr, (t_uz, d_uz, kicker_uz, h1_uz, lead_uz))
                s_lbl = tuple(tp.uz_lat_to_cyr(x) for x in s_uz)
                h_idx, h_cat, h_hubs = map(tp.uz_lat_to_cyr, (h_idx_uz, h_cat_uz, h_hubs_uz))
                cols = tuple(tp.uz_lat_to_cyr(x) for x in c_uz)
                f_ph = tuple(tp.uz_lat_to_cyr(x) for x in f_uz)
            else:
                t, d, kicker, h1, lead, s_lbl, h_idx, h_cat, h_hubs, cols, f_ph = t_uz, d_uz, kicker_uz, h1_uz, lead_uz, s_uz, h_idx_uz, h_cat_uz, h_hubs_uz, c_uz, f_uz

        idx_rows = []
        for mk, st in sorted(used_idx.items()):
            mname = f"{tp._display_brand(st['brand'])} {tp._display_model(st['model'])}"
            dep_html = f'<span class="dep-down">−{st["depreciation_vs_new_pct"]}%</span>' if st["depreciation_vs_new_pct"] is not None else "—"
            idx_rows.append(
                f'<tr><td><a href="{pref}/bozor/{mk}/"><strong>{html_lib.escape(mname)}</strong></a></td>'
                f'<td>{tp._fmt_price(st["median_price_uzs"])}</td>'
                f'<td>{tp._fmt_mln(st["min_price_uzs"])}–{tp._fmt_mln(st["max_price_uzs"])} mln</td>'
                f'<td>{tp._fmt_price(st["avg_mileage_km"])} km</td>'
                f'<td>{dep_html}</td><td>{st["sample_size"]}</td></tr>'
            )

        tier_tiles = "".join(
            f'<a class="tile" href="{sl}"><span class="t">{html_lib.escape(ti)}</span><span class="s">{html_lib.escape(ds[:110])}</span></a>'
            for sl, ti, ds in by_tl.get(("price_tier", lang), [])
        )
        reg_tiles = "".join(
            f'<a class="tile" href="{sl}"><span class="t">{html_lib.escape(ti)}</span><span class="s">{html_lib.escape(ds[:110])}</span></a>'
            for sl, ti, ds in by_tl.get(("region", lang), [])
        )
        cmp_tiles = "".join(
            f'<a class="tile" href="{sl}"><span class="t">{html_lib.escape(ti)}</span><span class="s">{html_lib.escape(ds[:110])}</span></a>'
            for sl, ti, ds in by_tl.get(("compare", lang), [])[:6]
        )

        # Compact client-side dataset for instant filtering
        client_rows = [
            {
                "b": tp._display_brand(x["brand"]), "m": tp._display_model(x["model"]),
                "t": tp._display_trim(x["trim"]), "y": x["year"], "c": x["condition"],
                "p": x["price_uzs"], "km": x["mileage_km"], "f": x["fuel_type"],
                "r": x["region"], "s": x["source"], "cr": x["credit_available"],
                "href": f"{pref}/avto/{x['brand']}-{x['model']}-{x['trim']}/" if x["condition"] == "new" else f"{pref}/bozor/{x['brand']}-{x['model']}/",
            }
            for x in listings
        ]
        content = f"""
<section class="hero">
  <p class="kicker">{html_lib.escape(kicker)}</p>
  <h1>{html_lib.escape(h1)}</h1>
  <p class="lead">{html_lib.escape(lead)}</p>
  <div class="stats">
    <div class="stat"><div class="v">{len(listings)}</div><div class="k">{html_lib.escape(s_lbl[0])}</div></div>
    <div class="stat"><div class="v">{new_cnt}</div><div class="k">{html_lib.escape(s_lbl[1])}</div></div>
    <div class="stat"><div class="v">{used_cnt}</div><div class="k">{html_lib.escape(s_lbl[2])}</div></div>
    <div class="stat"><div class="v">{len(seo_pages)}</div><div class="k">{html_lib.escape(s_lbl[3])}</div></div>
  </div>
</section>

<section class="card">
  <h2>{html_lib.escape(h_idx)}</h2>
  <div class="tablewrap">
    <table>
      <thead><tr>{''.join(f'<th>{html_lib.escape(c)}</th>' for c in cols)}</tr></thead>
      <tbody>{''.join(idx_rows)}</tbody>
    </table>
  </div>
</section>

<section class="card">
  <h2>{html_lib.escape(h_cat)}</h2>
  <div class="filters">
    <input id="q" type="search" placeholder="{html_lib.escape(f_ph[0])}">
    <select id="cond"><option value="">{html_lib.escape(f_ph[1])}</option><option value="new">{html_lib.escape(f_ph[2])}</option><option value="used">{html_lib.escape(f_ph[3])}</option></select>
    <select id="fuel"><option value="">{html_lib.escape(f_ph[4])}</option><option value="petrol">Petrol / Benzin</option><option value="methane">Methane / Metan</option><option value="propane">Propane / Propan</option><option value="hybrid">Hybrid / DM-i</option><option value="ev">EV / Elektr</option></select>
    <select id="reg"><option value="">{html_lib.escape(f_ph[5])}</option><option value="toshkent">Toshkent</option><option value="samarqand">Samarqand</option><option value="buxoro">Buxoro</option><option value="fargona-vodiysi">Farg'ona vodiysi</option><option value="qarshi">Qarshi</option><option value="nukus">Nukus</option><option value="termiz">Termiz</option></select>
  </div>
  <div id="grid" class="grid"></div>
</section>

<section class="card">
  <h2>{html_lib.escape(h_hubs)}</h2>
  <div class="grid">{tier_tiles}{cmp_tiles}{reg_tiles}</div>
</section>
<script>
const ROWS={json.dumps(client_rows, ensure_ascii=False)};
const fmt=n=>n.toString().replace(/\\B(?=(\\d{{3}})+(?!\\d))/g,' ');
function render(){{
  const q=(document.getElementById('q').value||'').toLowerCase();
  const c=document.getElementById('cond').value,f=document.getElementById('fuel').value,r=document.getElementById('reg').value;
  const out=ROWS.filter(x=>(!q||(x.b+' '+x.m+' '+x.t).toLowerCase().includes(q))&&(!c||x.c===c)&&(!f||x.f===f)&&(!r||x.r===r)).slice(0,24);
  document.getElementById('grid').innerHTML=out.map(x=>`<a class="tile" href="${{x.href}}"><span class="pill ${{x.c}}">${{x.c.toUpperCase()}} · ${{x.f}} · ${{x.y}}</span><span class="t">${{x.b}} ${{x.m}} ${{x.t}}</span><span class="s"><strong>${{fmt(x.p)}} UZS</strong> · ${{x.r}}${{x.km?(' · '+fmt(x.km)+' km'):''}}</span></a>`).join('');
}}
['q','cond','fuel','reg'].forEach(id=>document.getElementById(id).addEventListener('input',render));
render();
</script>
"""
        _write_page(site_dir, home_hl[lang], _html_shell(lang, t, d, f"{SITE_BASE}{home_hl[lang]}", home_hl, content), urls)

    # 2. Index Hubs for /bozor/, /solishtirish/, and /vazifa/{oila,taksi,shahar,trassa}/ (zero 404 internal links!)
    hub_defs = [
        ("/bozor/", "used_market", "O'zbekiston ikkilamchi avtobozori — barcha modellar indeksi", "Вторичный рынок авто Узбекистана — индекс всех моделей"),
        ("/solishtirish/", "compare", "Avtomobillarni solishtirish — O'zbekiston bozori juftliklari", "Сравнение автомобилей в Узбекистане — все пары"),
    ]
    for base, ptype, uz_t, ru_t in hub_defs:
        hl = {"uz": base, "kr": f"/kr{base}", "ru": f"/ru{base}"}
        for lang in ("uz", "kr", "ru"):
            title = ru_t if lang == "ru" else (tp.uz_lat_to_cyr(uz_t) if lang == "kr" else uz_t)
            tiles = "".join(
                f'<a class="tile" href="{sl}"><span class="t">{html_lib.escape(ti)}</span><span class="s">{html_lib.escape(ds)}</span></a>'
                for sl, ti, ds in by_tl.get((ptype, lang), [])
            )
            html_body = f'<section class="hero"><h1>{html_lib.escape(title)}</h1></section><div class="grid">{tiles}</div>'
            _write_page(site_dir, hl[lang], _html_shell(lang, title, title, f"{SITE_BASE}{hl[lang]}", hl, html_body), urls)

    tasks = {
        "oila": ("Oila uchun eng yaxshi avtomobillar", "Лучшие автомобили для семьи в Узбекистане", lambda x: x["price_uzs"] <= 450_000_000),
        "taksi": ("Taksi va kundalik tejamkor mashinalar", "Автомобили для такси и экономичных поездок", lambda x: x["price_uzs"] <= 230_000_000 or x["fuel_type"] in ("methane", "propane")),
        "shahar": ("Shahar tirbandliklari uchun qulay mashinalar", "Лучшие автомобили для городских пробок", lambda x: x["fuel_type"] in ("hybrid", "ev") or x["price_uzs"] <= 320_000_000),
        "trassa": ("Viloyatlararo trassa safarlari uchun mashinalar", "Автомобили для трассы и межобластных поездок", lambda x: x["fuel_type"] in ("petrol", "hybrid", "propane")),
    }
    for t_slug, (uz_t, ru_t, pred) in tasks.items():
        base = f"/vazifa/{t_slug}/"
        hl = {"uz": base, "kr": f"/kr{base}", "ru": f"/ru{base}"}
        matched = sorted([x for x in listings if pred(x)], key=lambda r: r["price_uzs"])[:18]
        for lang in ("uz", "kr", "ru"):
            pref = _lang_prefix(lang)
            title = ru_t if lang == "ru" else (tp.uz_lat_to_cyr(uz_t) if lang == "kr" else uz_t)
            tiles = []
            seen = set()
            for x in matched:
                mk = f"{x['brand']}-{x['model']}"
                if mk in seen:
                    continue
                seen.add(mk)
                href = f"{pref}/avto/{mk}-{x['trim']}/" if x["condition"] == "new" else f"{pref}/bozor/{mk}/"
                tiles.append(
                    f'<a class="tile" href="{href}"><span class="pill {x["condition"]}">{x["condition"].upper()} · {x["fuel_type"]}</span>'
                    f'<span class="t">{html_lib.escape(tp._display_brand(x["brand"]) + " " + tp._display_model(x["model"]))}</span>'
                    f'<span class="s">{tp._fmt_price(x["price_uzs"])} UZS · {x["region"]}</span></a>'
                )
            html_body = f'<section class="hero"><h1>{html_lib.escape(title)}</h1></section><div class="grid">{"".join(tiles)}</div>'
            _write_page(site_dir, hl[lang], _html_shell(lang, title, title, f"{SITE_BASE}{hl[lang]}", hl, html_body), urls)


def _load_research_json(filename: str) -> dict:
    p = Path(__file__).resolve().parent / "research" / filename
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _build_research_hub(site_dir: Path, usd_to_uzs: int, urls: list, sync_info: dict = None):
    bm = _load_research_json("market_benchmarks_2026.json")
    mb = _load_research_json("missing_brands_candidates.json")
    tf = _load_research_json("tco_and_finance_2026.json")
    sr = _load_research_json("seo_roadmap_2026.json")
    if not (bm and mb and tf and sr):
        return

    rates = (sync_info or {}).get("rates") or {"USD": usd_to_uzs}
    rates_line = " · ".join(f"1 {k} = {tp._fmt_price(int(round(v)))} UZS" for k, v in rates.items())
    hl = {"uz": "/research/", "kr": "/kr/research/", "ru": "/ru/research/"}

    for lang in ("uz", "kr", "ru"):
        if lang == "ru":
            title = "Исследование авторынка Узбекистана 2026 — kottabolla.uz"
            desc = "Полный срез авторынка Узбекистана 2025–2026: доли OEM, 21 модель вторички, 17 недостающих брендов, кредиты 9 банков, TCO под ключ и Топ-15 SEO-роста."
            kicker = f"Аналитика рынка 2026 · БРВ = 440 000 сум · {rates_line}"
            h1 = "Исследование автомобильного рынка Узбекистана (2025–2026)"
            lead = "Верифицированные данные Stat.uz, ЦЭИР, ЦБ РУз и дилерских каталогов: сдвиг долей рынка, 21 модель вторички, топливный перелом, сборы «под ключ» и план скачка для kottabolla.uz."
            kpi = (("410 861", "Выпуск янв–окт 2026 (+9,7%)"), ("74,0%", "Доля UzAuto (−7,8 п.п.)"), ("109 000+", "Парк EV (1 675 ЭЗС)"), ("21,6%", "Ср. ставка автокредита"))
            sec = (
                "1. Ориентиры вторичного рынка (21 ключевая модель)",
                "2. Приоритетные недостающие официальные бренды (Волна 1)",
                "3. Автокредиты (2П 2026) и сборы «под ключ» (БРВ = 440 000 сум)",
                "4. Топ-15 приоритетов роста для kottabolla.uz",
            )
            c_used = ("Модель", "Диапазон (USD)", "Оценка (млн сум)", "Ликвидность", "Топливо")
            c_br = ("Бренд", "Офиц. сайт", "Модели", "Цены (млн сум)", "СУ")
            c_fin = ("Параметр / Банк", "Значение 2026")
            c_road = ("Приоритет", "Инициатива", "Эффект для роста")
        else:
            t_uz = "O'zbekiston avtobozori tadqiqoti 2026 — kottabolla.uz"
            d_uz = "O'zbekiston avtobozori 2025–2026 to'liq tahlili: zavod ulushlari, 21 ta b/u model narxlari, 17 ta yetishmayotgan rasmiy brend, bank kreditlari va TCO."
            kicker_uz = f"Bozor tadqiqoti 2026 · BHM = 440 000 so'm · {rates_line}"
            h1_uz = "O'zbekiston avtomobil bozori tadqiqoti (2025–2026)"
            lead_uz = "Stat.uz, Markaziy bank va rasmiy dilerlar ma'lumotlari asosida bozor ulushlari, ikkilamchi bozor orientirlari, yoqilg'i iqtisodiyoti va kottabolla.uz o'sish rejasi."
            kpi_uz = (("410 861", "Ishlab chiqarish (yan-okt 2026)"), ("74,0%", "UzAuto ulushi (−7,8 f.p.)"), ("109 000+", "EV parki (1 675 EZS)"), ("21,6%", "O'rtacha avtokredit stavkasi"))
            sec_uz = (
                "1. Ikkilamchi bozor narx orientirlari (21 model)",
                "2. Katalogga birinchi qo'shiladigan rasmiy brendlar (1-to'lqin)",
                "3. Avtokreditlar (2026) va «kalitgacha» to'lovlar (BHM = 440 000 so'm)",
                "4. kottabolla.uz uchun Top-15 o'sish rejasi",
            )
            cu_uz = ("Model", "Diapazon (USD)", "Taxminiy (mln so'm)", "Likvidlik", "Yoqilg'i")
            cb_uz = ("Brend", "Rasmiy sayt", "Modellar", "Narxlar (mln so'm)", "Turi")
            cf_uz = ("Ko'rsatkich / Bank", "2026 qiymati")
            cr_uz = ("Ustuvorlik", "Yo'nalish", "O'sish samarasi")
            if lang == "kr":
                title, desc, kicker, h1, lead = map(tp.uz_lat_to_cyr, (t_uz, d_uz, kicker_uz, h1_uz, lead_uz))
                kpi = tuple((v, tp.uz_lat_to_cyr(k)) for v, k in kpi_uz)
                sec = tuple(tp.uz_lat_to_cyr(x) for x in sec_uz)
                c_used = tuple(tp.uz_lat_to_cyr(x) for x in cu_uz)
                c_br = tuple(tp.uz_lat_to_cyr(x) for x in cb_uz)
                c_fin = tuple(tp.uz_lat_to_cyr(x) for x in cf_uz)
                c_road = tuple(tp.uz_lat_to_cyr(x) for x in cr_uz)
            else:
                title, desc, kicker, h1, lead, kpi, sec, c_used, c_br, c_fin, c_road = (
                    t_uz, d_uz, kicker_uz, h1_uz, lead_uz, kpi_uz, sec_uz, cu_uz, cb_uz, cf_uz, cr_uz
                )

        used_rows = []
        for item in bm.get("used_car_benchmarks_21_models", []):
            mn_u, mx_u = item["used_min_usd"], item["used_max_usd"]
            mn_m = round(mn_u * usd_to_uzs / 1_000_000, 1)
            mx_m = round(mx_u * usd_to_uzs / 1_000_000, 1)
            used_rows.append(
                f"<tr><td><strong>{html_lib.escape(item['brand'] + ' ' + item['model'])}</strong></td>"
                f"<td>${tp._fmt_price(mn_u)} – ${tp._fmt_price(mx_u)}</td>"
                f"<td>{mn_m} – {mx_m} mln</td>"
                f"<td>{html_lib.escape(item['liquidity'])}</td>"
                f"<td>{html_lib.escape(item['dominant_fuel'])}</td></tr>"
            )

        br_rows = []
        for b in mb.get("wave_1_immediate_priority", []):
            pr = b["price_range_uzs_mln"]
            br_rows.append(
                f"<tr><td><strong>{html_lib.escape(b['brand'])}</strong></td>"
                f"<td>{html_lib.escape(b['official_domain'])}</td>"
                f"<td>{html_lib.escape(', '.join(b['models']))}</td>"
                f"<td>{pr[0]} – {pr[1]} mln</td>"
                f"<td>{html_lib.escape('/'.join(b['powertrains']))}</td></tr>"
            )

        fees = tf.get("statutory_fees_and_taxes_2026", {})
        fuel = tf.get("fuel_and_charging_late_2026", {})
        loans = tf.get("auto_loans_and_installments_2h_2026", {})
        fin_pairs = [
            ("GAI (ICE / EV-Hybrid)", f"{tp._fmt_price(fees['gai_initial_registration_ice']['uzs'])} / {tp._fmt_price(fees['gai_initial_registration_ev_hybrid']['uzs'])} UZS"),
            ("OSAGO PKM #458 (Toshkent / Regions)", f"{tp._fmt_price(fees['osago_2026_pkm_458']['tashkent_and_region_limited_uzs'])} / {tp._fmt_price(fees['osago_2026_pkm_458']['other_regions_limited_uzs'])} UZS"),
            ("Front Tinting (my.gov.uz -10%)", f"{tp._fmt_price(fees['front_side_tinting_my_gov_uz']['uzs'])} UZS (7.2 BHM)"),
            ("EV Recycling Fee (<=3y / >3y import)", f"{tp._fmt_price(fees['ev_recycling_fee_pkm_52']['under_3_years']['uzs'])} / {tp._fmt_price(fees['ev_recycling_fee_pkm_52']['over_3_years']['uzs'])} UZS"),
            ("AI-92 / Methane / Propane", f"{fuel['ai92_local_uzs_per_l'][0]}–{fuel['ai92_local_uzs_per_l'][1]} / {fuel['methane_cng_uzs_per_m3'][0]}–{fuel['methane_cng_uzs_per_m3'][1]} / {fuel['propane_lpg_uzs_per_l'][0]}–{fuel['propane_lpg_uzs_per_l'][1]} UZS"),
            ("Home EV Electricity (PKM #243)", "650 -> 900 -> 1 100 -> 1 600 UZS/kWh"),
        ]
        for bk in loans.get("banks", []):
            fin_pairs.append((f"Bank: {bk['bank']}", f"~{bk['avg_apr_pct']}% p.a."))
        fin_rows = "".join(f"<tr><td><strong>{html_lib.escape(k)}</strong></td><td>{html_lib.escape(v)}</td></tr>" for k, v in fin_pairs)

        road_rows = "".join(
            f"<tr><td><span class='pill {'new' if r['priority']=='P0' else 'used'}'>{html_lib.escape(r['priority'])} #{r['rank']}</span></td>"
            f"<td><strong>{html_lib.escape(r['feature'])}</strong></td>"
            f"<td>{html_lib.escape(r['impact'])}</td></tr>"
            for r in sr.get("top_15_prioritized_roadmap", [])
        )

        ld_dataset = json.dumps({
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": title,
            "description": desc,
            "url": f"{SITE_BASE}{hl[lang]}",
            "creator": {"@type": "Organization", "name": "kottabolla.uz", "url": SITE_BASE},
            "dateModified": bm.get("meta", {}).get("updated_at", "2026-12-05"),
        }, ensure_ascii=False)

        content = f"""
<section class="hero">
  <p class="kicker">{html_lib.escape(kicker)}</p>
  <h1>{html_lib.escape(h1)}</h1>
  <p class="lead">{html_lib.escape(lead)}</p>
  <div class="stats">
    {''.join(f'<div class="stat"><div class="v">{html_lib.escape(v)}</div><div class="k">{html_lib.escape(k)}</div></div>' for v, k in kpi)}
  </div>
</section>

<section class="card">
  <h2>{html_lib.escape(sec[0])}</h2>
  <div class="tablewrap"><table><thead><tr>{''.join(f'<th>{html_lib.escape(c)}</th>' for c in c_used)}</tr></thead><tbody>{''.join(used_rows)}</tbody></table></div>
</section>

<section class="card">
  <h2>{html_lib.escape(sec[1])}</h2>
  <div class="tablewrap"><table><thead><tr>{''.join(f'<th>{html_lib.escape(c)}</th>' for c in c_br)}</tr></thead><tbody>{''.join(br_rows)}</tbody></table></div>
</section>

<section class="card">
  <h2>{html_lib.escape(sec[2])}</h2>
  <div class="tablewrap"><table><thead><tr>{''.join(f'<th>{html_lib.escape(c)}</th>' for c in c_fin)}</tr></thead><tbody>{fin_rows}</tbody></table></div>
</section>

<section class="card">
  <h2>{html_lib.escape(sec[3])}</h2>
  <div class="tablewrap"><table><thead><tr>{''.join(f'<th>{html_lib.escape(c)}</th>' for c in c_road)}</tr></thead><tbody>{road_rows}</tbody></table></div>
</section>
"""
        _write_page(site_dir, hl[lang], _html_shell(lang, title, desc, f"{SITE_BASE}{hl[lang]}", hl, content, [ld_dataset]), urls)


def _apply_base_path(html_doc: str, base_path: str) -> str:
    bp = base_path.rstrip("/")
    if not bp:
        return html_doc
    # Prefix internal href="/..." (skip protocol-relative // and already-prefixed)
    html_doc = re.sub(rf'href="/(?!/{bp.lstrip("/")}/|/)', f'href="{bp}/', html_doc)
    html_doc = html_doc.replace(f'href="{bp}{bp}/', f'href="{bp}/')
    # Prefix JS client card hrefs too
    html_doc = html_doc.replace('"href": "/', f'"href": "{bp}/')
    return html_doc


def _build_morning_report(res: dict, report: dict, sync_info: dict = None) -> str:
    listings = res["listings"]
    used_idx = res["used_market_index"]
    by_src = {}
    for x in listings:
        by_src[x["source"]] = by_src.get(x["source"], 0) + 1
    src_line = ", ".join(f"`{k}`: {v}" for k, v in sorted(by_src.items()))
    rates = (sync_info or {}).get("rates") or {}
    rates_str = " · ".join(f"`{k}`: {v}" for k, v in rates.items()) if rates else f"`USD`: {report['usd_to_uzs']}"
    skoka_meta = (sync_info or {}).get("skoka") or {}
    skoka_str = f"{skoka_meta.get('source', 'n/a')} ({', '.join(skoka_meta.get('datasets', []))})" if skoka_meta else "n/a"
    lines = [
        "# Отчёт авторынка Узбекистана — kottabolla.uz",
        "",
        f"- **Обновлено (UTC)**: `{report['built_at']}`",
        f"- **Курсы ЦБ РУз (UZS)**: {rates_str}" + (f" ({sync_info.get('rate_source')})" if sync_info else ""),
        f"- **Данные SKOKA (топливо/ЭЗС/ОСАГО)**: `{skoka_str}`",
        f"- **Всего очищенных объявлений**: **{report['listings_total']}** (`{report['listings_new']}` новых дилерских + `{report['listings_used']}` вторичка)",
        f"- **По источникам**: {src_line}",
        f"- **Источник вторички**: `{report['used_market_source']}`" + ("" if report["used_market_source"] == "live" else " — не рыночные данные, kottabolla.uz их не публикует"),
        f"- **Отсеяно выбросов**: `{report['rejected_outliers']}` · **Удалено дублей**: `{report['duplicates_removed']}`",
        f"- **Сгенерировано страниц**: **{report['html_site_urls']}** HTML (`{report['seo_mdx_pages']}` Astro MDX на 3 языках + хаб `/research/`)",
        "",
        "## Глубокое исследование авторынка Узбекистана 2026 (`research/`)",
        "- Полный аналитический отчёт: `research/UZ_CAR_MARKET_RESEARCH_2026.md`",
        "- Машиночитаемые JSON-датасеты для `kottabolla.uz`: `market_benchmarks_2026.json` (21 модель вторички + доли OEM), `missing_brands_candidates.json` (17 недостающих брендов Волны 1–3), `tco_and_finance_2026.json` (БРВ 440k, 9 банков, тарифы ПКМ №243/ОСАГО/ГБО), `seo_roadmap_2026.json` (аудит конкурентов и Топ-15 роста).",
        "",
        "## Индекс вторичного рынка (`used_market_index`)",
        "",
        "| Модель | Медиана (сум) | Медиана ($) | Диапазон (млн) | Средний пробег | Снижение vs новый | Выборка | Топливо |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    usd = report["usd_to_uzs"]
    for mk, st in sorted(used_idx.items(), key=lambda kv: (-kv[1]["sample_size"], kv[0])):
        name = f"{tp._display_brand(st['brand'])} {tp._display_model(st['model'])}"
        med_s = tp._fmt_price(st["median_price_uzs"])
        med_u = tp._fmt_price(int(round(st["median_price_uzs"] / usd)))
        rng = f"{tp._fmt_mln(st['min_price_uzs'])}–{tp._fmt_mln(st['max_price_uzs'])}"
        km = tp._fmt_price(st["avg_mileage_km"])
        dep = f"−{st['depreciation_vs_new_pct']}%" if st["depreciation_vs_new_pct"] is not None else "—"
        fuels = ", ".join(f"{f}:{c}" for f, c in sorted(st["fuel_breakdown"].items(), key=lambda kv: -kv[1]))
        lines.append(f"| {name} | {med_s} | ${med_u} | {rng} | {km} км | {dep} | {st['sample_size']} | {fuels} |")
    if sync_info and sync_info.get("live_fetch"):
        lf = sync_info["live_fetch"]
        lines.extend([
            "",
            "## Статус живого сбора (`--live`)",
            f"- OLX.uz API: `{lf.get('olx_files', 0)}` файлов (`{lf.get('olx_offers', 0)}` сырых объявлений)",
            f"- Avtoelon.uz: `{lf.get('avtoelon_files', 0)}` файлов",
        ])
        if lf.get("errors"):
            lines.append("- Предупреждения / ограничения: " + "; ".join(lf["errors"][:5]))
    return "\n".join(lines) + "\n"


def build_all(snapshots_dir: Path, dist_dir: Path, usd_to_uzs: int = 12900, base_path: str = "", sync_info: dict = None) -> dict:
    bp = base_path.rstrip("/")
    res = tp.run_pipeline(str(snapshots_dir), usd_to_uzs=usd_to_uzs)
    mdx_dir = dist_dir / "mdx"
    data_dir = dist_dir / "data"
    site_dir = dist_dir / "site"
    for d in (mdx_dir, data_dir, site_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    # 1. Export CSS
    (site_dir / "assets").mkdir(parents=True, exist_ok=True)
    (site_dir / "assets" / "style.css").write_text(STYLE_CSS, encoding="utf-8")

    # 2. Export Astro MDX + Static HTML pages
    urls = []
    for p in res["seo_pages"]:
        lang, ptype, slug, mdx = p["lang"], p["page_type"], p["slug"], p["mdx"]
        safe_name = slug.strip("/").replace("/", "__") + ".mdx"
        mdx_target = mdx_dir / lang / ptype / safe_name
        mdx_target.parent.mkdir(parents=True, exist_ok=True)
        mdx_target.write_text(mdx, encoding="utf-8")

        fm, body = _parse_frontmatter(mdx)
        ld_blocks = JSONLD_RE.findall(mdx)
        content_html = f'<article class="prose">\n{_md_to_html(body)}\n</article>'
        html_doc = _html_shell(
            lang, fm.get("title", slug), fm.get("description", ""),
            fm.get("canonical", f"{SITE_BASE}{slug}"), fm.get("hreflang", {"uz": "/", "kr": "/kr/", "ru": "/ru/"}),
            content_html, ld_blocks,
        )
        _write_page(site_dir, slug, _apply_base_path(html_doc, bp), urls)

    # 3. Export homepages, directory hubs & 2026 research hub
    _build_home_and_hubs(site_dir, res, usd_to_uzs, urls)
    _build_research_hub(site_dir, usd_to_uzs, urls, sync_info=sync_info)
    if bp:
        # Apply base_path to homepages & hub pages written by _build_home_and_hubs / _build_research_hub
        for hub_slug in set(urls) - {p["slug"] for p in res["seo_pages"]}:
            rel = hub_slug.strip("/")
            hf = (site_dir / rel / "index.html") if rel else (site_dir / "index.html")
            if hf.is_file():
                hf.write_text(_apply_base_path(hf.read_text(encoding="utf-8"), bp), encoding="utf-8")

    # 4. 404.html, robots.txt, sitemap.xml, llms.txt
    err_404 = _html_shell("uz", "404 — Sahifa topilmadi", "Sahifa topilmadi", f"{SITE_BASE}/404.html", {"uz": "/", "kr": "/kr/", "ru": "/ru/"}, '<section class="hero"><h1>404</h1><p class="lead">Sahifa topilmadi / Страница не найдена. <a href="/">Bosh sahifaga qaytish</a></p></section>')
    (site_dir / "404.html").write_text(_apply_base_path(err_404, bp), encoding="utf-8")
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")
    (site_dir / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_BASE}/sitemap.xml\n", encoding="utf-8")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sm_entries = "\n".join(f"  <url><loc>{SITE_BASE}{u}</loc><lastmod>{today}</lastmod></url>" for u in sorted(set(urls)))
    (site_dir / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm_entries}\n</urlset>\n',
        encoding="utf-8",
    )
    (site_dir / "llms.txt").write_text(
        f"# kottabolla.uz — Uzbekistan Car Market Index\n"
        f"Updated: {today} | USD/UZS: {usd_to_uzs}\n"
        f"Listings: {len(res['listings'])} | Used market models: {len(res['used_market_index'])} | Pages: {len(set(urls))}\n"
        f"Sitemap: {SITE_BASE}/sitemap.xml\n",
        encoding="utf-8",
    )

    # 5. Export JSON, ES-module & Morning Report
    (data_dir / "market-listings.json").write_text(json.dumps(res["listings"], ensure_ascii=False, indent=2), encoding="utf-8")
    (data_dir / "used-market-index.json").write_text(json.dumps(res["used_market_index"], ensure_ascii=False, indent=2), encoding="utf-8")
    (data_dir / "kottabolla-used-market.mjs").write_text(
        "// Auto-generated secondary-market index for kottabolla.uz\n"
        f"export const USED_MARKET_UPDATED = {json.dumps(today)};\n"
        f"export const USED_MARKET_USD_RATE = {usd_to_uzs};\n"
        f"export const USED_MARKET_INDEX = {json.dumps(res['used_market_index'], ensure_ascii=False, indent=2)};\n",
        encoding="utf-8",
    )
    report = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "usd_to_uzs": usd_to_uzs,
        "base_path": bp,
        "listings_total": len(res["listings"]),
        "listings_new": sum(1 for x in res["listings"] if x["condition"] == "new"),
        "listings_used": sum(1 for x in res["listings"] if x["condition"] == "used"),
        "used_market_models": len(res["used_market_index"]),
        "seo_mdx_pages": len(res["seo_pages"]),
        "html_site_urls": len(set(urls)),
        "rejected_outliers": res["rejected_outliers"],
        "duplicates_removed": res["duplicates_removed"],
        # "live" | "cached_live" | "offline_fixtures" | "none" — only "live" is real fresh market data
        "used_market_source": (sync_info or {}).get("secondary_source", "offline_fixtures"),
    }
    (data_dir / "pipeline-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (data_dir / "MORNING_REPORT.md").write_text(_build_morning_report(res, report, sync_info), encoding="utf-8")
    return report


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sm = root / "snapshots" / "sync_manifest.json"
    rate = json.loads(sm.read_text(encoding="utf-8")).get("usd_to_uzs", 12900) if sm.exists() else 12900
    rep = build_all(root / "snapshots", root / "dist", usd_to_uzs=rate)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
