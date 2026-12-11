/*
  Shared helpers for the Benang Merah demo site: page language, number
  formats, a tiny element builder and data loading.

  Text from the data files is always inserted as text, never as HTML.
*/

export const LANG = document.documentElement.lang === "en" ? "en" : "id";
export const LOCALE = LANG === "en" ? "en-GB" : "id-ID";
export const REPO = "https://github.com/raulilma/benang-merah";
const DATA_URL = new URL("../data/", import.meta.url);
const SVG_NS = "http://www.w3.org/2000/svg";

/* Numbers and dates, in the page's language */

const numberFormat = new Intl.NumberFormat(LOCALE);
const percentFormat = new Intl.NumberFormat(LOCALE, { style: "percent", maximumFractionDigits: 0 });
const percentFine = new Intl.NumberFormat(LOCALE, { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const decimals = [0, 1, 2, 3].map((d) => new Intl.NumberFormat(LOCALE, { minimumFractionDigits: d, maximumFractionDigits: d }));
const thresholdFormat = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 3 });

export const num = (x) => numberFormat.format(x);
/* Whole percentages, except that a share short of all is never shown as 100%. */
export const pct = (x) => (x < 1 && x >= 0.995 ? percentFine.format(Math.floor(x * 1000) / 1000) : percentFormat.format(x));
/* One decimal, for shares that differ by a few sentences near the top. Short of all is never 100%. */
export const pctFine = (x) => (x >= 1 ? percentFormat.format(1) : percentFine.format(Math.min(Math.round(x * 1000) / 1000, 0.999)));
export const fixed = (x, digits = 2) => decimals[digits].format(x);
/* A threshold as precise as it was set: 0.32 stays 0.32, 0.159 stays 0.159. */
export const threshold = (x) => thresholdFormat.format(x);
export const isNumber = (x) => typeof x === "number" && Number.isFinite(x);

export const dateFormat = new Intl.DateTimeFormat(LOCALE, { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
export const timeFormat = new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit", second: "2-digit" });

export function ordinal(n) {
  if (LANG === "id") return `ke-${num(n)}`;
  const rem100 = n % 100;
  const rem10 = n % 10;
  let suffix = "th";
  if (rem100 < 11 || rem100 > 13) {
    if (rem10 === 1) suffix = "st";
    else if (rem10 === 2) suffix = "nd";
    else if (rem10 === 3) suffix = "rd";
  }
  return `${num(n)}${suffix}`;
}

export function truncate(text, max) {
  return text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text;
}

/* Language names, Indonesian first, as in docs/data-format.md */

const LANGUAGE_NAMES = {
  id: {
    id: "Indonesia", en: "Inggris", jv: "Jawa", su: "Sunda", ban: "Bali", bjn: "Banjar",
    bug: "Bugis", mad: "Madura", mak: "Makassar", sas: "Sasak", ace: "Aceh",
    min: "Minangkabau", bbc: "Batak Toba", nij: "Ngaju",
    "jv-x-krama": "Jawa krama", "jv-x-ngoko": "Jawa ngoko",
  },
  en: {
    id: "Indonesian", en: "English", jv: "Javanese", su: "Sundanese", ban: "Balinese",
    bjn: "Banjar", bug: "Buginese", mad: "Madurese", mak: "Makassarese", sas: "Sasak",
    ace: "Acehnese", min: "Minangkabau", bbc: "Toba Batak", nij: "Ngaju",
    "jv-x-krama": "Javanese, Krama", "jv-x-ngoko": "Javanese, Ngoko",
  },
}[LANG];

export const langName = (code) => LANGUAGE_NAMES[code] || code;

/* "WikithonResponse:Sintetis_018" reads as "Sintetis_018". */
export const shortId = (id) => String(id).replace(/^[A-Za-z]+:/, "");

/* Elements */

function fill(el, attrs, kids) {
  if (attrs) {
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") el.setAttribute("class", value);
      else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
      else el.setAttribute(key, value === true ? "" : String(value));
    }
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

export const h = (tag, attrs, ...kids) => fill(document.createElement(tag), attrs, kids);
export const s = (tag, attrs, ...kids) => fill(document.createElementNS(SVG_NS, tag), attrs, kids);

/* A bar whose length is a share of the widest one. */
export function bar(share, className) {
  const inner = h("span");
  inner.style.width = `${Math.max(0, Math.min(1, share)) * 100}%`;
  return h("span", { class: className, "aria-hidden": "true" }, inner);
}

/* Polite announcements for screen readers, from one live region per page. */
export function announce(text) {
  const region = document.querySelector("[data-announcer]");
  if (!region) return;
  region.textContent = "";
  window.setTimeout(() => {
    region.textContent = text;
  }, 60);
}

export function message(root, text) {
  root.replaceChildren(h("p", { class: "view-message" }, text));
}

export async function loadJSON(name) {
  const response = await fetch(new URL(name, DATA_URL), { credentials: "same-origin" });
  if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
  return response.json();
}

/* A wide table scrolls on its own, and can be reached by keyboard to do so.
   The frame of a narrow table hugs it instead of running on empty. */
export function tableScroll(table, label) {
  const fit = table.classList.contains("narrow") ? " table-scroll--fit" : "";
  return h("div", { class: `table-scroll${fit}`, tabindex: "0", role: "region", "aria-label": label }, table);
}

/* Redraw a chart when its box changes width, so text in it keeps its size. */
export function responsive(box, draw) {
  let width = 0;
  const redraw = () => {
    const next = Math.round(box.clientWidth);
    if (next && next !== width) {
      width = next;
      draw(width);
    }
  };
  if ("ResizeObserver" in window) new ResizeObserver(() => window.requestAnimationFrame(redraw)).observe(box);
  else window.addEventListener("resize", redraw);
  redraw();
}
