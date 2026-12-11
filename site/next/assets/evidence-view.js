/*
  The parts of the evidence sections that both the page and
  tools/site_evidence.mjs build: the sentence, its result and its table in the
  explorer. They are trees, ["tag", { attributes }, ...children], so the tool
  can write them into the pages as HTML and assets/across.js can make them
  into elements, from the same code. A child is a tree, a string, an array of
  children, or null.

  Text from the data files is always inserted as text, never as HTML.
*/

const SVG_NS = "http://www.w3.org/2000/svg";
const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const escape = (value) => String(value).replace(/[&<>"]/g, (c) => ESCAPES[c]);

/* Elements that open a block in the written HTML, one child per line, and those that take one line of their own. */
const BLOCK = new Set(["div", "figure", "details", "table", "thead", "tbody", "ul", "ol", "blockquote"]);
const LINE = new Set(["p", "li", "tr", "summary", "figcaption", "h3", "caption", "svg", "noscript"]);
const EMPTY_SVG = new Set(["line", "circle", "path", "rect", "use"]);

const kids = (list) => list.flat(Infinity).filter((kid) => kid !== null && kid !== undefined && kid !== false);

function attributes(attrs) {
  return Object.entries(attrs || {})
    .filter(([, value]) => value !== null && value !== undefined && value !== false)
    .map(([key, value]) => (value === true ? ` ${key}` : ` ${key}="${escape(value)}"`))
    .join("");
}

function inline(node) {
  if (typeof node === "string") return escape(node);
  const [tag, attrs, ...rest] = node;
  const children = kids(rest);
  if (!children.length && EMPTY_SVG.has(tag)) return `<${tag}${attributes(attrs)}/>`;
  return `<${tag}${attributes(attrs)}>${children.map(inline).join("")}</${tag}>`;
}

/* A tree as indented HTML, as the pages keep it. */
export function toHTML(node, depth = 0) {
  if (Array.isArray(node) && !(typeof node[0] === "string" && !Array.isArray(node[1]) && typeof node[1] === "object")) {
    return kids(node).map((kid) => toHTML(kid, depth)).join("\n");
  }
  const pad = "  ".repeat(depth);
  if (typeof node === "string") return pad + escape(node);
  const [tag, attrs, ...rest] = node;
  const children = kids(rest);
  if (!BLOCK.has(tag) || children.every((kid) => typeof kid === "string")) return pad + inline(node);
  return [`${pad}<${tag}${attributes(attrs)}>`, ...children.map((kid) => toHTML(kid, depth + 1)), `${pad}</${tag}>`].join("\n");
}

/* A tree as elements, in the SVG namespace inside <svg>. */
export function toDOM(node, inSvg = false) {
  if (typeof node === "string") return document.createTextNode(node);
  const [tag, attrs, ...rest] = node;
  const svg = inSvg || tag === "svg";
  const el = svg ? document.createElementNS(SVG_NS, tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value !== null && value !== undefined && value !== false) el.setAttribute(key, value === true ? "" : String(value));
  }
  for (const kid of kids(rest)) el.append(toDOM(kid, svg));
  return el;
}

export { LINE };

/* The translations of the explorer, in the order of the data: every NusaX language but Indonesian. */
export const translations = (data) => (data.languages || []).map((l) => l.code).filter((code) => code !== "id");

const textOf = (data, sid, lang) => ((data.sentences || {})[sid] || {})[lang] || "";

/* Which sentence this is, and that it is the original. */
export function acrossWhere(S, data, index) {
  const entry = data.entries[index];
  return [["span", { class: "across__number" }, S.across.where(entry.id)], " ", ["span", { class: "across__sub" }, S.across.original]];
}

export const acrossOriginal = (data, index) => textOf(data, data.entries[index].id, "id");

/* How many translations found their original first, and which did not. */
export function acrossResult(S, data, index) {
  const entry = data.entries[index];
  const codes = translations(data).filter((code) => entry.to_id && entry.to_id[code]);
  const misses = codes.filter((code) => entry.to_id[code].rank !== 1);
  return [
    ["p", { class: "across__tally" }, S.across.tally(codes.length - misses.length, codes.length)],
    misses.length ? ["p", { class: "across__broken" }, S.across.broken(misses.map((code) => [S.lang(code), entry.to_id[code].rank]))] : null,
  ];
}

export const acrossCaption = (S, data, index) => S.across.tableCaption(data.entries[index].id);

/* One row for the original, then one for each translation: its words, its similarity to the original, and where the original came. */
export function acrossRows(S, data, index) {
  const T = S.across;
  const entry = data.entries[index];
  const n = data.candidates_per_language;
  const rows = [["tr", { class: "is-original" },
    ["th", { scope: "row" }, S.lang("id")],
    ["td", { lang: "id" }, textOf(data, entry.id, "id")],
    ["td", { colspan: "2" }, T.originalCell]]];
  for (const code of translations(data)) {
    const r = entry.to_id && entry.to_id[code];
    if (!r) continue;
    const held = r.rank === 1;
    rows.push(["tr", { class: held ? null : "is-broken" },
      ["th", { scope: "row" }, S.lang(code)],
      ["td", { lang: code }, textOf(data, entry.id, code)],
      ["td", { class: "num" }, S.sim(r.similarity)],
      ["td", null, T.rankCell(r.rank, n),
        held ? null : ["span", { class: "ev-first" }, T.firstCell(r.nearest, r.nearest_similarity), " ", ["q", { lang: "id" }, textOf(data, r.nearest, "id")]]]]);
  }
  return rows;
}
