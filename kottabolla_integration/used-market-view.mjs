// Drop-in view helper for kottabolla.uz (matches lib/dealers-view.mjs pattern).
// Copy dist/data/kottabolla-used-market.mjs -> kottabolla/data/used-market.mjs
// and this file -> kottabolla/lib/used-market-view.mjs, then wire into build.mjs.
import { USED_MARKET_INDEX, USED_MARKET_UPDATED, USED_MARKET_USD_RATE } from "../dist/data/kottabolla-used-market.mjs";

const FUEL_UZ = { petrol: "benzin", methane: "metan", propane: "propan", hybrid: "gibrid", ev: "elektr" };
const FUEL_RU = { petrol: "бензин", methane: "метан", propane: "пропан", hybrid: "гибрид", ev: "электро" };

export function usedMarketViews({ t, esc, mln, ic }) {
  const fmtKm = (n) => `${Math.round(n).toLocaleString("ru-RU").replace(/,/g, " ")} ${t ? "" : "km"}`.trim();

  /** Renders secondary-market median & depreciation block for any car page (/avto/<id>/). */
  const usedMarketBlock = (lang, carId) => {
    const u = USED_MARKET_INDEX[carId];
    if (!u) return "";
    const medUsd = Math.round(u.median_price_uzs / USED_MARKET_USD_RATE).toLocaleString("ru-RU").replace(/,/g, " ");
    const fuels = Object.entries(u.fuel_breakdown || {})
      .sort((a, b) => b[1] - a[1])
      .map(([f, c]) => `${t(lang, FUEL_UZ[f] || f, FUEL_RU[f] || f)} (${c})`)
      .join(", ");
    const depRow = u.depreciation_vs_new_pct != null
      ? `<div><dt>${esc(t(lang, "Yangisiga nisbatan arzonlashuv", "Снижение vs новый авто"))}</dt><dd>≈ −${esc(String(u.depreciation_vs_new_pct))}%</dd></div>`
      : "";
    return `<section class="block" id="ikkilamchi">
  <h2>${ic ? ic("trending-down") : ""}${esc(t(lang, "Ikkilamchi bozor narxlari", "Цены на вторичном рынке"))}</h2>
  <dl class="decide-dl">
    <div><dt>${esc(t(lang, "Median narx", "Медианная цена"))}</dt><dd>≈ ${esc(mln(u.median_price_uzs, lang))} <small class="muted">(≈ $${esc(medUsd)})</small></dd></div>
    <div><dt>${esc(t(lang, "Narx oralig'i", "Диапазон цен"))}</dt><dd>${esc(mln(u.min_price_uzs, lang))} – ${esc(mln(u.max_price_uzs, lang))}</dd></div>
    <div><dt>${esc(t(lang, "O'rtacha yurgan masofa", "Средний пробег"))}</dt><dd>≈ ${esc(fmtKm(u.avg_mileage_km))} ${esc(t(lang, "km", "км"))}</dd></div>
    ${depRow}
  </dl>
  <p class="muted small">${esc(t(lang, `Tozalangan ${u.sample_size} ta e'lon asosida (${USED_MARKET_UPDATED} holatiga; yoqilg'i: ${fuels}). Shubhali narxlar va dubllar chiqarib tashlangan.`, `По ${u.sample_size} очищенным объявлениям на ${USED_MARKET_UPDATED} (топливо: ${fuels}). Выбросы и дубли отфильтрованы.`))}</p>
</section>`;
  };

  return { usedMarketBlock, USED_MARKET_INDEX, USED_MARKET_UPDATED };
}
