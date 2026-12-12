/*
  Write the language lens into the /next/ pages, so it reads without JavaScript.

  The lens shows every synthetic proposal the engine embeds as a mark on a flat
  picture, before and after the engine subtracts each language's mean vector,
  with the positions in site/data/layout.json (eval/src/benang_merah_eval/
  layout.py). This tool writes, between the lens markers of
  site/next/index.html and site/next/en/index.html:

  - both pictures as inline SVG, each mark dyed and shaped by its language,
    and a red thread from each group the engine suggests (site/data/
    synthetic.clusters.json, joined to the positions by proposal id) to its
    other members;
  - the NusaX texts before and after centring, as a second pair of pictures;
  - the numbers beside them, the caution, the legends and a table of each
    picture.

  Every number in the text comes from the data: the shares of nearest
  neighbours in the same language by the engine's own distances come from
  layout.json; what chance would give, and the shares on the picture, are
  computed here from the points and checked against what layout.json says.
  The texts are in site/next/assets/lens-strings.js, which the live lens
  (assets/lens.js) reads too.

  Marks keep their size at any width: positions are percentages of a square
  picture, so the live lens can move the same marks from one state to the
  other.

  Usage, from the repository root: node tools/site_lens.mjs
  With --check it writes nothing and exits with status 1 when a page is out
  of date, which is what CI runs.
*/

import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { LANGS, buildModel } from "../site/next/assets/weave.js";
import { STRINGS } from "../site/next/assets/strings.js";
import { LENS, against } from "../site/next/assets/lens-strings.js";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const at = (...parts) => join(ROOT, ...parts);
const CHECK = process.argv.includes("--check");
const PAGES = [
  { lang: "id", file: "site/next/index.html" },
  { lang: "en", file: "site/next/en/index.html" },
];
const START = "<!-- lens:start -->";
const END = "<!-- lens:end -->";
const STATES = ["before", "after"];
/* Each side of a picture keeps this share of its width free, in percent, so marks at the edge stay whole. */
const PAD = 4;
/* layout.json rounds its shares to 3 decimals: what is computed here must agree to within this. */
const ROUNDING = 0.0015;
/* The picture's coordinates are rounded too, which can swap a neighbour or two; its shares must agree to within this. */
const PICTURE = 0.02;
/* The marks, centred on the point they stand for: the same area for each shape, a smaller set for NusaX. */
const MARKS = {
  id: '<circle id="lens-m-id" r="4.6"/>',
  jv: '<path id="lens-m-jv" d="M0-5.75 5.75 0 0 5.75-5.75 0z"/>',
  en: '<path id="lens-m-en" d="M0-7.1 6.15 3.55H-6.15z"/>',
  und: '<path id="lens-m-und" d="M-4.1-4.1h8.2v8.2h-8.2z"/>',
};
const SMALL = {
  id: '<circle id="lens-s-id" r="3.2"/>',
  jv: '<path id="lens-s-jv" d="M0-4 4 0 0 4-4 0z"/>',
  en: '<path id="lens-s-en" d="M0-5 4.33 2.5H-4.33z"/>',
};

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ESCAPES[c]);
const read = (path) => readFileSync(at(path), "utf8");
const known = (lang) => (LANGS.includes(lang) ? lang : "und");
const rank = (lang) => (LANGS.includes(lang) ? LANGS.indexOf(lang) : LANGS.length);

function fail(message) {
  throw new Error(`${message}\nRun python -m benang_merah_eval.layout again (eval/README.md), or fix the tool.`);
}

/* A position between -1 and 1 as a percentage of the picture; y grows upwards, as on a chart. */
const across = (x) => `${(PAD + ((x + 1) / 2) * (100 - 2 * PAD)).toFixed(1)}%`;
const down = (y) => `${(PAD + ((1 - y) / 2) * (100 - 2 * PAD)).toFixed(1)}%`;

/* Each point's nearest neighbours on the picture, by straight distance, the earlier point first on a tie. */
function nearest(points, state, k) {
  return points.map((p, i) => points
    .map((q, j) => [j === i ? Infinity : Math.hypot(p[state][0] - q[state][0], p[state][1] - q[state][1]), j])
    .sort((a, b) => a[0] - b[0] || a[1] - b[1])
    .slice(0, k)
    .map(([, j]) => j));
}

/* The share of the neighbours of the chosen points that are like them. */
function shareOf(points, near, alike, chosen = () => true) {
  let hits = 0;
  let all = 0;
  near.forEach((list, i) => {
    if (!chosen(points[i])) return;
    for (const j of list) {
      all += 1;
      if (alike(points[i], points[j])) hits += 1;
    }
  });
  return all ? hits / all : 0;
}

/* The share of like pairs among all pairs: what a neighbour picked at random would give. */
function chanceOf(points, key) {
  const counts = new Map();
  for (const p of points) counts.set(key(p), (counts.get(key(p)) || 0) + 1);
  const n = points.length;
  let pairs = 0;
  for (const c of counts.values()) pairs += c * (c - 1);
  return n > 1 ? pairs / (n * (n - 1)) : 0;
}

function agree(name, computed, told, within) {
  if (typeof told !== "number") fail(`layout.json gives no ${name}`);
  if (Math.abs(computed - told) > within) fail(`${name}: layout.json says ${told}, the points give ${computed.toFixed(4)}`);
}

/* Counts per language, in the legend's order. */
function tally(points) {
  const counts = new Map();
  for (const p of points) counts.set(p.lang, (counts.get(p.lang) || 0) + 1);
  return [...counts].sort((a, b) => rank(a[0]) - rank(b[0]) || b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
}

/* Everything the lens says, from layout.json and the engine's result. */
function measure(layout, doc, proposals) {
  const syn = layout.synthetic;
  const nx = layout.nusax;
  const k = syn.neighbours.count;
  if (!Number.isInteger(k) || k < 1 || nx.neighbours.count !== k) fail("layout.json gives no single neighbour count");
  const dim = layout.model && layout.model.dim;
  if (!Number.isInteger(dim)) fail("layout.json does not name the model's dimensions");

  /* The synthetic proposals, joined to the engine's groups by proposal id. */
  const points = syn.points;
  if (points.length !== syn.points_total) fail("layout.json counts its synthetic points wrongly");
  const ids = new Set(points.map((p) => p.id));
  const placed = new Set([...doc.groups.flatMap((g) => g.members || []), ...(doc.unique || []).map((u) => u.response_id)]);
  for (const p of points) if (!placed.has(p.id)) fail(`${p.id} is in layout.json but not in the synthetic result`);
  const groups = [];
  for (const g of doc.groups) {
    const members = g.members || [];
    for (const m of members) if (!ids.has(m)) fail(`${m}, in group ${g.id}, has no position in layout.json`);
    const told = (g.representatives || []).map((r) => r.response_id).find((m) => members.includes(m));
    const centre = told || members[0];
    if (members.length > 1) groups.push({ id: g.id, centre, others: members.filter((m) => m !== centre) });
  }
  const grouped = new Set(groups.flatMap((g) => [g.centre, ...g.others]));
  const model = buildModel(doc, proposals, "en");

  const byLang = tally(points);
  const chance = chanceOf(points, (p) => p.lang);
  agree("synthetic chance", chance, syn.neighbours.language.chance, ROUNDING);
  const near = Object.fromEntries(STATES.map((state) => [state, nearest(points, state, k)]));
  const sameLang = (a, b) => a.lang === b.lang;
  const picture = Object.fromEntries(STATES.map((state) => [state, shareOf(points, near[state], sameLang)]));
  for (const state of STATES) agree(`synthetic picture share ${state}`, picture[state], syn.neighbours.language.picture[state], PICTURE);
  const perLang = byLang.map(([lang, n]) => ({
    lang,
    n,
    before: shareOf(points, near.before, sameLang, (p) => p.lang === lang),
    after: shareOf(points, near.after, sameLang, (p) => p.lang === lang),
    chance: points.length > 1 ? (n - 1) / (points.length - 1) : 0,
  }));

  /* NusaX: the same sentences in every language. */
  const texts = nx.points;
  if (texts.length !== nx.points_total) fail("layout.json counts its NusaX points wrongly");
  const sentences = new Set(texts.map((p) => p.id)).size;
  if (sentences !== nx.sentences) fail("layout.json counts its NusaX sentences wrongly");
  const languages = tally(texts);
  const sameSentence = (a, b) => a.id === b.id;
  const nxNear = Object.fromEntries(STATES.map((state) => [state, nearest(texts, state, k)]));
  const nxChance = { language: chanceOf(texts, (p) => p.lang), sentence: chanceOf(texts, (p) => p.id) };
  agree("NusaX language chance", nxChance.language, nx.neighbours.language.chance, ROUNDING);
  agree("NusaX sentence chance", nxChance.sentence, nx.neighbours.sentence.chance, ROUNDING);
  const nxPicture = (alike) => Object.fromEntries(STATES.map((state) => [state, shareOf(texts, nxNear[state], alike)]));
  const nxLang = nxPicture(sameLang);
  const nxSent = nxPicture(sameSentence);
  for (const state of STATES) {
    agree(`NusaX picture language share ${state}`, nxLang[state], nx.neighbours.language.picture[state], PICTURE);
    agree(`NusaX picture sentence share ${state}`, nxSent[state], nx.neighbours.sentence.picture[state], PICTURE);
  }

  return {
    dim,
    k,
    syn: {
      points,
      groups,
      n: points.length,
      woven: model.counts.woven,
      missing: Math.max(0, model.counts.woven - points.length),
      byLang,
      perLang,
      grouped: grouped.size,
      unique: points.filter((p) => !grouped.has(p.id)).length,
      vectors: syn.neighbours.language.vectors,
      chance,
      picture,
      kept: syn.neighbours.kept,
    },
    nusax: {
      points: texts,
      n: texts.length,
      sentences,
      languages: languages.length,
      byLang: languages,
      sentence: { vectors: nx.neighbours.sentence.vectors, picture: nxSent, chance: nxChance.sentence },
      language: { vectors: nx.neighbours.language.vectors, picture: nxLang, chance: nxChance.language },
      kept: nx.neighbours.kept,
      attribution: nx.attribution,
    },
  };
}

/* A mark from the shared definitions, for a picture or a legend. */
const mark = (lang, x = "50%", y = "50%", set = "m", extra = "") =>
  `<use href="#lens-${set}-${known(lang)}" class="lens-pt lens-pt--${known(lang)}" x="${x}" y="${y}"${extra}/>`;
const legendMark = (lang, set = "m") =>
  `<svg class="lens-mark" aria-hidden="true" focusable="false">${mark(lang, "50%", "50%", set)}</svg>`;

/* One picture of the synthetic proposals: the red threads under the marks, rarer languages on top. */
function synthetic(s, state, labelledby) {
  const at = new Map(s.syn.points.map((p) => [p.id, p[state]]));
  const ties = s.syn.groups.map((g) => {
    const [x1, y1] = at.get(g.centre);
    const lines = g.others.map((m) => {
      const [x2, y2] = at.get(m);
      return `<line x1="${across(x1)}" y1="${down(y1)}" x2="${across(x2)}" y2="${down(y2)}"/>`;
    });
    return `    <g class="lens-tie" data-g="${esc(g.id)}">${lines.join("")}</g>`;
  });
  const order = s.syn.points.map((p, i) => ({ p, i })).sort((a, b) => rank(a.p.lang) - rank(b.p.lang) || a.i - b.i);
  const marks = order.map(({ p }) => `    ${mark(p.lang, across(p[state][0]), down(p[state][1]), "m", ` data-id="${esc(p.id)}"`)}`);
  return [
    `<svg class="lens-plot" role="img" aria-labelledby="${labelledby}" aria-describedby="lens-legend" focusable="false">`,
    '  <rect class="lens-plot__ground" width="100%" height="100%" rx="3"/>',
    '  <g class="lens-ties">',
    ...ties,
    "  </g>",
    '  <g class="lens-pts">',
    ...marks,
    "  </g>",
    "</svg>",
  ];
}

/* One picture of the NusaX texts: grey dots for the languages without a mark of their own, then the marked ones. */
function nusax(s, state, labelledby) {
  const texts = s.nusax.points;
  const plain = texts.filter((p) => !LANGS.includes(p.lang));
  const marked = texts.map((p, i) => ({ p, i })).filter(({ p }) => LANGS.includes(p.lang)).sort((a, b) => rank(a.p.lang) - rank(b.p.lang) || a.i - b.i);
  return [
    `<svg class="lens-plot lens-plot--nusax" role="img" aria-labelledby="${labelledby}" aria-describedby="lens-nusax-legend" focusable="false">`,
    '  <rect class="lens-plot__ground" width="100%" height="100%" rx="3"/>',
    '  <g class="lens-dots">',
    ...plain.map((p) => `    <circle cx="${across(p[state][0])}" cy="${down(p[state][1])}" r="2.1"/>`),
    "  </g>",
    '  <g class="lens-pts">',
    ...marked.map(({ p }) => `    ${mark(p.lang, across(p[state][0]), down(p[state][1]), "s")}`),
    "  </g>",
    "</svg>",
  ];
}

const indent = (lines, by) => lines.map((line) => (line ? " ".repeat(by) + line : line));

function block(page, s) {
  const T = LENS[page.lang];
  const S = STRINGS[page.lang];
  const pct = (share) => esc(T.pct(share));
  const num = (n) => esc(S.num(n));
  const meterRow = (state) => [
    `<li class="lens-meter__row" data-lens-row="${state}">`,
    `  <span class="lens-meter__name">${esc(T.stateName[state])}</span>`,
    '  <svg class="lens-meter__bar" aria-hidden="true" focusable="false">' +
      '<rect class="lens-meter__track" width="100%" height="100%" rx="2"/>' +
      `<rect class="lens-meter__fill" width="${(s.syn.vectors[state] * 100).toFixed(1)}%" height="100%" rx="2"/>` +
      `<line class="lens-meter__chance" x1="${(s.syn.chance * 100).toFixed(1)}%" x2="${(s.syn.chance * 100).toFixed(1)}%" y1="-4" y2="12"/></svg>`,
    `  <b class="lens-meter__value">${pct(s.syn.vectors[state])}</b>`,
    "</li>",
  ];
  const state = (which) => [
    `<div class="lens__state" data-lens-state="${which}">`,
    `  <p class="lens__name" id="lens-${which}" data-lens-name>${esc(T.stateName[which])}</p>`,
    '  <div class="lens__stage" data-lens-stage>',
    ...indent(synthetic(s, which, `lens-${which} lens-${which}-says`), 4),
    "  </div>",
    `  <p class="lens__says" id="lens-${which}-says" data-lens-says>${esc(T.says(which, s))}</p>`,
    "</div>",
  ];
  const nxState = (which) => [
    '<div class="lens__state">',
    `  <p class="lens__name" id="lens-nusax-${which}">${esc(T.stateName[which])}</p>`,
    '  <div class="lens__stage">',
    ...indent(nusax(s, which, `lens-nusax-title lens-nusax-${which} lens-nusax-${which}-says`), 4),
    "  </div>",
    `  <p class="lens__says" id="lens-nusax-${which}-says">${esc(T.nusaxSays(which, s))}</p>`,
    "</div>",
  ];
  const langRow = (r) => `<tr><th scope="row">${legendMark(r.lang)}${esc(T.langRow(S.langName(r.lang), S.num(r.n)))}</th><td>${pct(r.before)}</td><td>${pct(r.after)}</td><td>${pct(r.chance)}</td></tr>`;
  const others = s.nusax.byLang.filter(([lang]) => !LANGS.includes(lang));
  const otherNames = others.map(([lang]) => S.langName(lang)).sort((a, b) => a.localeCompare(b, T.locale));
  const otherCount = others.reduce((sum, [, n]) => sum + n, 0);
  const nxRow = (label, values, chance) => `<tr><th scope="row">${esc(label)}</th><td>${pct(values.before)}</td><td>${pct(values.after)}</td><td>${pct(chance)}</td></tr>`;
  const credit = s.nusax.attribution || {};
  const missing = T.missing(s);

  const lines = [
    START,
    "<!-- Written by tools/site_lens.mjs from site/data/layout.json and the engine's synthetic result: change the tool or assets/lens-strings.js, then run it again. -->",
    `<section class="lens" id="${esc(T.anchor)}" aria-labelledby="lens-title">`,
    '  <div class="wrap">',
    '    <svg class="lens-defs" aria-hidden="true" focusable="false">',
    `      <defs>${Object.values(MARKS).join("")}${Object.values(SMALL).join("")}</defs>`,
    "    </svg>",
    `    <h2 class="lens__title" id="lens-title"><span class="lens__kicker">${esc(T.kicker)}</span> ${esc(T.title)}</h2>`,
    `    <p class="lens__lede">${esc(T.lede(s))}</p>`,
    '    <div class="lens__body" data-lens>',
    '      <figure class="lens__figure">',
    '        <div class="lens__pair" data-lens-pair>',
    ...indent(state("before"), 10),
    ...indent(state("after"), 10),
    "        </div>",
    '        <figcaption class="legend lens__legend">',
    `          <p id="lens-legend">${esc(T.legendLead)}</p>`,
    '          <ul class="legend__langs">',
    ...s.syn.byLang.map(([lang, n]) => `            <li>${legendMark(lang)}${esc(S.langName(lang))} <b>${num(n)}</b></li>`),
    "          </ul>",
    '          <ul class="legend__marks">',
    `            <li><svg class="lens-mark lens-mark--tie" aria-hidden="true" focusable="false"><line x1="2" y1="13" x2="16" y2="5"/></svg>${esc(T.legendGroups)} <b>${num(s.syn.groups.length)}</b></li>`,
    `            <li><svg class="lens-mark lens-mark--lone" aria-hidden="true" focusable="false"><circle cx="12" cy="10" r="3.6"/></svg>${esc(T.legendUnique)} <b>${num(s.syn.unique)}</b></li>`,
    "          </ul>",
    "        </figcaption>",
    "      </figure>",
    '      <div class="lens__side">',
    '        <div class="lens-meter">',
    `          <p class="lens-meter__lead" id="lens-meter-lead">${esc(T.meterLead(s))}</p>`,
    '          <ul class="lens-meter__rows" aria-labelledby="lens-meter-lead">',
    ...indent(meterRow("before"), 12),
    ...indent(meterRow("after"), 12),
    "          </ul>",
    `          <p class="lens-meter__note"><svg class="lens-meter__tick" aria-hidden="true" focusable="false"><line x1="5" y1="1" x2="5" y2="15"/></svg>${esc(T.chance(s.syn.chance))}</p>`,
    "        </div>",
    `        <p>${esc(T.reading(s))}</p>`,
    `        <p>${esc(T.threads)}</p>`,
    ...(missing ? [`        <p>${esc(missing)}</p>`] : []),
    `        <p class="lens__caution">${esc(T.caution(s))}</p>`,
    '        <details class="lens__more">',
    `          <summary>${esc(T.tableTitle)}</summary>`,
    '          <div class="lens-table-box" role="region" tabindex="0" aria-labelledby="lens-table-caption">',
    '            <table class="lens-table">',
    `              <caption id="lens-table-caption">${esc(T.tableCaption(s))}</caption>`,
    `              <thead><tr>${T.tableHead.map((h) => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead>`,
    "              <tbody>",
    ...s.syn.perLang.map((r) => `                ${langRow(r)}`),
    `                <tr class="lens-table__all"><th scope="row">${esc(T.onPicture(S.num(s.syn.n)))}</th><td>${pct(s.syn.picture.before)}</td><td>${pct(s.syn.picture.after)}</td><td>${pct(s.syn.chance)}</td></tr>`,
    `                <tr><th scope="row">${esc(T.byEngine(S.num(s.syn.n)))}</th><td>${pct(s.syn.vectors.before)}</td><td>${pct(s.syn.vectors.after)}</td><td>${pct(s.syn.chance)}</td></tr>`,
    "              </tbody>",
    "            </table>",
    "          </div>",
    "        </details>",
    "      </div>",
    "    </div>",
    '    <div class="lens-nusax">',
    `      <h3 class="lens-nusax__title" id="lens-nusax-title">${esc(T.nusaxTitle(s))}</h3>`,
    `      <p>${esc(T.nusaxText(s))}</p>`,
    `      <p>${esc(T.nusaxEasy)}</p>`,
    '      <figure class="lens__figure lens__figure--nusax">',
    '        <div class="lens__pair">',
    ...indent(nxState("before"), 10),
    ...indent(nxState("after"), 10),
    "        </div>",
    '        <figcaption class="legend lens__legend">',
    `          <p id="lens-nusax-legend">${esc(T.nusaxLegend(otherNames))}</p>`,
    '          <ul class="legend__langs">',
    ...s.nusax.byLang.filter(([lang]) => LANGS.includes(lang)).map(([lang, n]) => `            <li>${legendMark(lang, "s")}${esc(S.langName(lang))} <b>${num(n)}</b></li>`),
    `            <li><svg class="lens-mark lens-mark--dot" aria-hidden="true" focusable="false"><circle cx="12" cy="10" r="2.6"/></svg>${esc(T.nusaxOthers(others.length))} <b>${num(otherCount)}</b></li>`,
    "          </ul>",
    "        </figcaption>",
    "      </figure>",
    `      <p class="lens__caution">${esc(T.nusaxCaution(s))}</p>`,
    '      <details class="lens__more">',
    `        <summary>${esc(T.tableTitle)}</summary>`,
    '        <div class="lens-table-box" role="region" tabindex="0" aria-labelledby="lens-nusax-table-caption">',
    '          <table class="lens-table">',
    `            <caption id="lens-nusax-table-caption">${esc(T.nusaxTableCaption(s))}</caption>`,
    `            <thead><tr>${T.nusaxTableHead.map((h) => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead>`,
    "            <tbody>",
    `              ${nxRow(T.nusaxRows.sentenceEngine, s.nusax.sentence.vectors, s.nusax.sentence.chance)}`,
    `              ${nxRow(T.nusaxRows.sentencePicture, s.nusax.sentence.picture, s.nusax.sentence.chance)}`,
    `              ${nxRow(T.nusaxRows.languageEngine, s.nusax.language.vectors, s.nusax.language.chance)}`,
    `              ${nxRow(T.nusaxRows.languagePicture, s.nusax.language.picture, s.nusax.language.chance)}`,
    "            </tbody>",
    "          </table>",
    "        </div>",
    "      </details>",
    `      <p class="lens__credit">${esc(T.credit.before)}<a href="${esc(credit.paper)}">${esc(T.credit.source)}</a>${esc(T.credit.middle)}<a href="${esc(credit.licence_url)}">${esc(credit.licence)}</a>${esc(T.credit.after)}</p>`,
    "    </div>",
    "  </div>",
    "</section>",
    END,
  ];
  return lines.map((line) => (line ? `  ${line}` : line)).join("\n");
}

function main() {
  const layout = JSON.parse(read("site/data/layout.json"));
  const doc = JSON.parse(read("site/data/synthetic.clusters.json"));
  const proposals = JSON.parse(read("site/next/data/synthetic.proposals.json")).proposals;
  const s = measure(layout, doc, proposals);
  if (against(s.syn.vectors.before, s.syn.chance) !== "above") {
    console.warn("Before centring, proposals sit no more among their own language than chance: the lens's text assumes they do.");
  }

  const stale = [];
  for (const page of PAGES) {
    const html = read(page.file);
    const start = html.indexOf(`  ${START}`);
    const end = html.indexOf(END, start);
    if (start < 0 || end < 0) throw new Error(`${page.file} has no lens markers`);
    const next = html.slice(0, start) + block(page, s) + html.slice(end + END.length);
    if (next === html) continue;
    if (CHECK) stale.push(page.file);
    else {
      writeFileSync(at(page.file), next);
      console.log(`wrote ${page.file}`);
    }
  }
  if (CHECK && stale.length) {
    console.error(`Out of date: ${stale.join(", ")}.\nRun node tools/site_lens.mjs and commit what it writes.`);
    return 1;
  }
  if (CHECK) console.log("The language lens on both pages matches layout.json and the synthetic result.");
  return 0;
}

process.exitCode = main();
