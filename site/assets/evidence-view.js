/*
  The parts of the explorer in the Lintas bahasa (Across languages) section
  that both the page and tools/site_evidence.mjs build: which sentence it is,
  its result and its table. They are trees, ["tag", { attributes }, ...children],
  so the tool can write them into the pages as HTML and assets/across.js can
  make them into elements, from the same code. Attributes are always an
  object, {} when there are none. A child is a tree, a string, an array of
  children, or null.

  Text from the data files is always inserted as text, never as HTML.
*/

const SVG_NS = "http://www.w3.org/2000/svg";
const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const escape = (value) => String(value).replace(/[&<>"]/g, (c) => ESCAPES[c]);

/* Elements that open a block in the written HTML, one child per line; the rest take one line each. */
const BLOCK = new Set(["div", "figure", "details", "table", "thead", "tbody", "ul", "ol", "blockquote", "svg", "g", "noscript"]);
const EMPTY_SVG = new Set(["line", "circle", "path", "rect", "use", "polyline"]);

const isTree = (node) => Array.isArray(node) && typeof node[0] === "string" &&
  node[1] !== null && typeof node[1] === "object" && !Array.isArray(node[1]);

/* Children, with nested lists flattened and empty ones left out. */
function kids(list) {
  const out = [];
  for (const kid of list) {
    if (kid === null || kid === undefined || kid === false || kid === "") continue;
    if (Array.isArray(kid) && !isTree(kid)) out.push(...kids(kid));
    else out.push(kid);
  }
  return out;
}

function attributes(attrs) {
  return Object.entries(attrs)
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

/* A tree, or a list of them, as indented HTML, as the pages keep it. */
export function toHTML(node, depth = 0) {
  if (!isTree(node) && Array.isArray(node)) return kids(node).map((kid) => toHTML(kid, depth)).join("\n");
  const pad = "  ".repeat(depth);
  if (typeof node === "string") return pad + escape(node);
  const [tag, attrs, ...rest] = node;
  const children = kids(rest);
  if (!BLOCK.has(tag) || children.every((kid) => typeof kid === "string")) return pad + inline(node);
  return [`${pad}<${tag}${attributes(attrs)}>`, ...children.map((kid) => toHTML(kid, depth + 1)), `${pad}</${tag}>`].join("\n");
}

/* A tree as a node of the page, in the SVG namespace inside <svg>; a list becomes a fragment. */
export function toDOM(node, inSvg = false) {
  if (typeof node === "string") return document.createTextNode(node);
  if (!isTree(node)) {
    const fragment = document.createDocumentFragment();
    for (const kid of kids(Array.isArray(node) ? node : [node])) fragment.append(toDOM(kid, inSvg));
    return fragment;
  }
  const [tag, attrs, ...rest] = node;
  const svg = inSvg || tag === "svg";
  const el = svg ? document.createElementNS(SVG_NS, tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value !== null && value !== undefined && value !== false) el.setAttribute(key, value === true ? "" : String(value));
  }
  for (const kid of kids(rest)) el.append(toDOM(kid, svg));
  return el;
}

/* The translations of the explorer, in the order of the data: every NusaX language but Indonesian. */
export const translations = (data) => (data.languages || []).map((l) => l.code).filter((code) => code !== "id");

export const textOf = (data, sid, lang) => ((data.sentences || {})[sid] || {})[lang] || "";

/* The results of one sentence that the data holds, in the order of its languages. */
export function results(data, index) {
  const entry = data.entries[index];
  return translations(data)
    .filter((code) => entry.to_id && entry.to_id[code] && Number.isFinite(entry.to_id[code].rank))
    .map((code) => ({ code, ...entry.to_id[code], held: entry.to_id[code].rank === 1 }));
}

/* Which sentence this is, and that it is the original. */
export function acrossWhere(S, data, index) {
  return [["span", { class: "across__number" }, S.across.where(data.entries[index].id)], " ", ["span", { class: "across__sub" }, S.across.original]];
}

export const acrossOriginal = (data, index) => ["p", {}, textOf(data, data.entries[index].id, "id")];

export const acrossTally = (S, data, index) => {
  const all = results(data, index);
  return S.across.tally(all.filter((r) => r.held).length, all.length);
};

/* How many translations found their original first, and which did not. */
export function acrossResult(S, data, index) {
  const misses = results(data, index).filter((r) => !r.held);
  return [
    ["p", { class: "across__tally" }, acrossTally(S, data, index)],
    misses.length ? ["p", { class: "across__broken" }, S.across.broken(misses.map((r) => [S.lang(r.code), r.rank]))] : null,
  ];
}

export const acrossCaption = (S, data, index) => S.across.tableCaption(data.entries[index].id);

export function acrossHead(S) {
  const T = S.across;
  return ["thead", {}, ["tr", {},
    ["th", { scope: "col" }, T.colLang],
    ["th", { scope: "col" }, T.colText],
    ["th", { scope: "col", class: "num" }, T.colSim],
    ["th", { scope: "col" }, T.colRank]]];
}

/* One row for the original, then one for each translation: its words, its similarity to the original, and where the original came. */
export function acrossRows(S, data, index) {
  const T = S.across;
  const entry = data.entries[index];
  const n = data.candidates_per_language;
  const rows = [["tr", { class: "is-original" },
    ["th", { scope: "row" }, S.lang("id")],
    ["td", { lang: "id" }, textOf(data, entry.id, "id")],
    ["td", { colspan: "2" }, T.originalCell]]];
  for (const r of results(data, index)) {
    rows.push(["tr", { class: r.held ? null : "is-broken" },
      ["th", { scope: "row" }, S.lang(r.code)],
      ["td", { lang: r.code }, textOf(data, entry.id, r.code)],
      ["td", { class: "num" }, S.sim(r.similarity)],
      ["td", {}, T.rankCell(r.rank, n),
        r.held ? null : [" ", ["span", { class: "across__first" }, T.firstCell(r.nearest, r.nearest_similarity), " ", ["q", { lang: "id" }, textOf(data, r.nearest, "id")]]]]]);
  }
  return rows;
}
