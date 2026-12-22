/*
  Write the proposal reader into both pages, so it reads without JavaScript.

  The reader shows one synthetic proposal at a time: its author's words first,
  with the language named; the author's own versions in other languages,
  marked as the author's; the engine's dictionary glosses, labelled as a
  reading aid and never as a translation; then the proposals in other
  languages that the engine found closest to it (`neighbours`, schema 1.1),
  each in its own author's words, with how close they are. This tool writes,
  between the reader markers of site/index.html and
  site/en/index.html:

  - one featured proposal, read in full;
  - every other proposal with text the same way, in a list that each
    proposal's own link (a fragment) leads to, and an index of them all.

  The words come from data/synthetic/responses.jsonl and the glosses and
  neighbours from site/data/synthetic.clusters.json; the texts around them are
  in site/assets/reader-strings.js. A proposal that may not be quoted,
  by the rule in site/assets/quoting.js that the loom and the lens follow
  too (flagged for a person to read first, or quoted masked), is not quoted
  anywhere, as on the wiki: a note and its id stand in. assets/reader.js then shows one proposal at a
  time and moves between them; it reads nothing but what this tool wrote.

  Usage, from the repository root: node tools/site_reader.mjs
  With --check it writes nothing and exits with status 1 when a page is out
  of date, which is what CI runs.
*/

import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { LANGS, excerpt, originalLanguage, shortId } from "../site/assets/weave.js";
import { mayQuote } from "../site/assets/quoting.js";
import { STRINGS } from "../site/assets/strings.js";
import { READER } from "../site/assets/reader-strings.js";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const at = (...parts) => join(ROOT, ...parts);
const CHECK = process.argv.includes("--check");
const PAGES = [
  { lang: "id", file: "site/index.html", base: "" },
  { lang: "en", file: "site/en/index.html", base: "../" },
];
const START = "<!-- reader:start -->";
const END = "<!-- reader:end -->";
/* Flags that explain why the engine compared a proposal with no other one. */
const UNCOMPARED = ["empty", "too_short", "placeholder", "unreadable_script"];
/* The languages a reader of either page reads; a proposal in any other gets a word about its reading aids. */
const NATIONAL = ["id", "en"];
/* Quotes stop after about this many characters, at a space, as the engine's and the wiki's do. */
const LONGEST = 1000;
/* How much of a proposal's words the index shows. */
const INDEX_WORDS = 60;

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ESCAPES[c]);
const REPO = "https://github.com/raulilma/benang-merah/blob/main/";

/* Escape a text, then turn [words](repo:path) into a link to that file of the repository. */
const linked = (text) => esc(text).replace(/\[([^\]]+)\]\(repo:([^)\s]+)\)/g, (_, words, path) => `<a href="${REPO}${path}">${words}</a>`);
const read = (path) => readFileSync(at(path), "utf8");
const list = (x) => (Array.isArray(x) ? x : []);
const known = (lang) => (LANGS.includes(lang) ? lang : "und");

function fail(message) {
  throw new Error(`site_reader: ${message}`);
}

/* The words as a quote shows them: whole, or cut at a space after about LONGEST characters. */
function capped(text) {
  const clean = text.replace(/\s+/g, " ").trim();
  if (clean.length <= LONGEST) return { words: clean, shortened: false };
  const head = clean.slice(0, LONGEST);
  const space = head.lastIndexOf(" ");
  return { words: `${(space > LONGEST * 0.8 ? head.slice(0, space) : head).replace(/[\s,;:.]+$/, "")}…`, shortened: true };
}

/* "kudu: harus; nduwe: punya" as pairs, or null when the text does not split back into exactly itself. */
function pairsOf(text) {
  const pairs = text.split("; ").map((part) => {
    const colon = part.indexOf(": ");
    return colon > 0 ? [part.slice(0, colon), part.slice(colon + 2)] : null;
  });
  if (pairs.some((pair) => !pair || !pair[1])) return null;
  return pairs.map(([word, gloss]) => `${word}: ${gloss}`).join("; ") === text ? pairs : null;
}

/*
  Every proposal with text, in the order of responses.jsonl, joined to the
  engine's result by id. Stops when the two disagree, so the reader never
  shows a proposal the result does not account for, or the other way round.
*/
function buildModel(doc, jsonl) {
  const records = jsonl.split("\n").filter((line) => line.trim()).map((line) => JSON.parse(line));
  const excerpts = new Map();
  for (const g of list(doc.groups)) for (const r of list(g.representatives)) excerpts.set(r.response_id, r);
  for (const u of list(doc.unique)) excerpts.set(u.response_id, u);
  const flags = new Map(list(doc.flags).map((f) => [f.response_id, f]));
  /* Dictionary glosses for every proposal that may be quoted; a result without them has glosses only in its quotes. */
  const glosses = doc.glosses && typeof doc.glosses === "object" ? doc.glosses : null;
  const placed = new Set([...list(doc.groups).flatMap((g) => list(g.members)), ...list(doc.unique).map((u) => u.response_id)]);

  const proposals = [];
  let empty = 0;
  for (const record of records) {
    const text = record.text || {};
    const lang = originalLanguage(text);
    if (!lang) {
      empty += 1;
      if (placed.has(record.id)) fail(`${record.id} has no text, but the result places it`);
      continue;
    }
    if (!placed.has(record.id)) fail(`${record.id} has text, but the result neither groups it nor lists it as unique`);
    const quote = excerpts.get(record.id);
    if (quote && quote.lang !== lang) fail(`${record.id}: the result says ${quote.lang}, responses.jsonl gives ${lang}`);
    const flag = flags.get(record.id);
    const reasons = flag ? list(flag.reasons) : [];
    const aid = glosses ? glosses[record.id] : quote && quote.gloss;
    const gloss = aid && aid.source === "dictionary" && aid.text ? aid : null;
    proposals.push({
      id: record.id,
      short: shortId(record.id),
      lang,
      ...capped(text[lang]),
      versions: Object.keys(text)
        .filter((key) => key !== lang && typeof text[key] === "string" && text[key].trim())
        .map((key) => ({ lang: key, ...capped(text[key]) })),
      gloss: gloss ? { lang: gloss.lang, text: gloss.text, pairs: pairsOf(gloss.text) } : null,
      quoted: Boolean(quote),
      reasons,
      duplicateOf: flag && typeof flag.duplicate_of === "string" ? flag.duplicate_of : "",
      screened: !mayQuote(doc, record.id),
      near: null,
    });
  }
  if (proposals.length + empty !== records.length) fail("some responses were neither read nor counted as empty");
  const total = doc.summary && doc.summary.responses_total;
  if (total !== records.length) fail(`the result counts ${total} responses, responses.jsonl has ${records.length}`);
  const flaggedEmpty = list(doc.flags).filter((f) => list(f.reasons).includes("empty")).length;
  if (flaggedEmpty !== empty) fail(`the result flags ${flaggedEmpty} responses as empty, responses.jsonl has ${empty}`);

  const byId = new Map(proposals.map((p) => [p.id, p]));
  const settings = (doc.generator && doc.generator.settings && doc.generator.settings.neighbours) || null;
  const recorded = doc.neighbours && typeof doc.neighbours === "object" && settings && settings.applied;
  if (recorded) {
    const floor = settings.floor;
    if (typeof floor !== "number") fail("the result records neighbours without a floor");
    for (const [key, pointers] of Object.entries(doc.neighbours)) {
      const p = byId.get(key);
      if (!p) fail(`neighbours name ${key}, which has no text`);
      if (list(pointers).length > settings.most) fail(`${key} has more than ${settings.most} neighbours`);
      p.near = list(pointers).map((pointer, rank) => {
        const q = byId.get(pointer.response_id);
        if (!q) fail(`${key} names ${pointer.response_id} as a neighbour, which has no text`);
        if (q.id === p.id) fail(`${key} is its own neighbour`);
        if (pointer.lang !== q.lang) fail(`${key} names ${q.id} in ${pointer.lang}, responses.jsonl gives ${q.lang}`);
        if (q.lang === p.lang) fail(`${key} names ${q.id}, a neighbour in its own language`);
        if (!(pointer.similarity >= floor)) fail(`${key} names ${q.id} below the floor ${floor}`);
        return { to: q, rank, similarity: pointer.similarity };
      });
    }
  }

  if (!proposals.length) fail("the result has no proposal with text");
  return {
    proposals,
    byId,
    floor: recorded ? settings.floor : null,
    dictionary: Boolean(doc.generator && doc.generator.settings && doc.generator.settings.dictionary),
    glossesForAll: Boolean(glosses),
    counts: { read: proposals.length, total: records.length, empty },
  };
}

/*
  The proposal a page reads first, by one rule for both pages: one written in
  another language than the page's, flagged for nothing, whose closest
  proposals include the most in the page's language, so a reader of the page
  can read them. A local language comes first, then one with a reading aid,
  then the most such neighbours, then the closest, then the first in the
  file. Without such a proposal, the first with any neighbour, or the first.
*/
function featuredFor(model, lang) {
  const score = (p) => {
    const mine = p.near.filter((n) => n.to.lang === lang);
    return [NATIONAL.includes(p.lang) ? 0 : 1, p.versions.length || p.gloss ? 1 : 0, mine.length, mine.length ? mine[0].similarity : 0];
  };
  let best = null;
  let top = null;
  for (const p of model.proposals) {
    if (p.lang === lang || p.screened || p.reasons.length || !p.near || !p.near.some((n) => n.to.lang === lang)) continue;
    const s = score(p);
    const i = top ? s.findIndex((x, k) => x !== top[k]) : 0;
    if (!best || (i >= 0 && s[i] > top[i])) [best, top] = [p, s];
  }
  return best || model.proposals.find((p) => p.near && p.near.length && !p.screened) || model.proposals[0];
}

function block(page, model) {
  const R = READER[page.lang];
  const S = STRINGS[page.lang];
  const num = (n) => S.num(n);
  const language = (code) => R.language(S.langName(code), code);
  const anchor = (p) => `${R.prefix}${p.short.replace(/[^A-Za-z0-9_-]/g, "-")}`;
  const anchors = new Set(model.proposals.map(anchor));
  if (anchors.size !== model.proposals.length) fail("two proposals would share a link");
  const icon = (lang) =>
    `<svg class="icon icon--${known(lang)}" aria-hidden="true" focusable="false"><use href="${page.base}assets/icons.svg#swatch-${known(lang)}"/></svg>`;
  const tag = `<span class="tag">${esc(S.synthetic)}</span>`;
  const order = model.proposals;
  const total = num(order.length);

  /* The proposal named by a pointer: a link when it has text, its id otherwise. */
  const linkTo = (id) => {
    const p = model.byId.get(id);
    return p ? `<a href="#${anchor(p)}">${esc(p.short)}</a>` : esc(shortId(id));
  };

  function flagNote(p) {
    if (!p.reasons.length) return [];
    const said = p.reasons.map((r) => {
      if (r === "duplicate") return p.duplicateOf ? `${esc(R.reasons.duplicate)}${linkTo(p.duplicateOf)}` : esc(R.reasons.duplicateUnknown);
      return esc(R.reasons[r] || r);
    });
    return [`<p class="reader-note">${R.flagged(R.list(said))}</p>`];
  }

  function words(p, kind) {
    if (p.screened) return [`<p class="reader-note reader-note--screened">${esc(R.screened)}</p>`];
    return [
      `<blockquote class="${kind} ${kind}--${known(p.lang)}" lang="${esc(p.lang)}"><p>“${esc(p.words)}”</p></blockquote>`,
      ...(p.shortened ? [`<p class="reader-note">${esc(R.shortened)}</p>`] : []),
    ];
  }

  function aids(p) {
    if (p.screened) return [];
    const out = [];
    for (const v of p.versions) {
      out.push(
        "<div class=\"reader-aid\">",
        `  <p class="reader-aid__title">${esc(R.authorVersion(language(v.lang)))}</p>`,
        `  <blockquote class="reader-aid__words" lang="${esc(v.lang)}"><p>“${esc(v.words)}”</p></blockquote>`,
        "</div>");
    }
    if (p.gloss) {
      out.push(
        "<div class=\"reader-aid reader-aid--gloss\">",
        `  <p class="reader-aid__title">${esc(R.glossTitle)}</p>`,
        `  <p class="reader-aid__note">${esc(R.glossNote(language(p.gloss.lang)))}</p>`,
        ...(p.gloss.pairs
          ? ["  <dl class=\"reader-gloss\">",
            ...p.gloss.pairs.map(([word, gloss]) => `    <div><dt lang="${esc(p.lang)}">${esc(word)}</dt><dd lang="${esc(p.gloss.lang)}">${esc(gloss)}</dd></div>`),
            "  </dl>"]
          : [`  <p class="reader-aid__words" lang="${esc(p.gloss.lang)}">${esc(p.gloss.text)}</p>`]),
        "</div>");
    }
    if (!out.length && !NATIONAL.includes(p.lang)) {
      const why = !model.dictionary ? "none" : p.quoted || model.glossesForAll ? "unknown" : "unquoted";
      out.push(`<p class="reader-note">${esc(R.noAid[why])}</p>`);
    }
    return out;
  }

  function near(p) {
    if (model.floor === null) return [];
    const lines = [`<h4 class="reader-near__title">${esc(R.nearTitle)}</h4>`];
    if (!p.near) {
      const why = p.reasons.filter((r) => UNCOMPARED.includes(r)).map((r) => R.why[r]);
      lines.push(`<p class="reader-note">${esc(R.notCompared(why.length ? R.list(why) : ""))}</p>`);
      return lines;
    }
    if (!p.near.length) return [...lines, `<p class="reader-note">${esc(R.nearNone)}</p>`];
    lines.push("<ol class=\"reader-near\">");
    for (const n of p.near) {
      const q = n.to;
      lines.push(
        "  <li class=\"reader-near__item\">",
        `    <p class="reader-near__how">${icon(q.lang)}<span>${esc(R.nearHow(R.rank[n.rank] || R.rank[R.rank.length - 1], language(q.lang), R.similarity(n.similarity)))}</span></p>`,
        ...words(q, "reader-near__words").map((line) => `    ${line}`),
        `    <p class="reader-near__foot">${tag} <a href="#${anchor(q)}">${esc(R.readThis(q.short))}</a></p>`,
        "  </li>");
    }
    lines.push("</ol>");
    return lines;
  }

  function article(p) {
    const i = order.indexOf(p);
    const before = order[i - 1];
    const after = order[i + 1];
    const step = [
      ...(before ? [`<a href="#${anchor(before)}" rel="prev">${esc(R.previous(before.short))}</a>`] : []),
      ...(after ? [`<a href="#${anchor(after)}" rel="next">${esc(R.next(after.short))}</a>`] : []),
    ];
    const own = [...words(p, "reader-words"), ...aids(p), ...flagNote(p)];
    const close = near(p);
    return [
      `<article class="reader-view" id="${anchor(p)}">`,
      "  <header class=\"reader-view__head\">",
      `    <p class="reader-view__meta">${tag} <span>${esc(R.position(num(i + 1), total))}</span></p>`,
      `    <h3 class="reader-view__title" tabindex="-1">${esc(R.heading(p.short))}</h3>`,
      `    <p class="reader-view__lang">${icon(p.lang)}<span>${esc(R.writtenIn(language(p.lang)))}</span></p>`,
      "  </header>",
      "  <div class=\"reader-view__body\">",
      "    <div class=\"reader-view__own\">",
      ...own.map((line) => `      ${line}`),
      "    </div>",
      ...(close.length ? ["    <div class=\"reader-view__near\">", ...close.map((line) => `      ${line}`), "    </div>"] : []),
      "  </div>",
      ...(step.length ? [`  <p class="reader-view__step">${step.join(" ")}</p>`] : []),
      "</article>",
    ];
  }

  function entry(p) {
    const start = p.screened ? { words: R.notQuoted, cut: false } : excerpt(p.words, INDEX_WORDS);
    const words = p.screened
      ? `<span class="reader-index__words">${esc(start.words)}</span>`
      : `<span class="reader-index__words" lang="${esc(p.lang)}">${esc(start.words)}${start.cut ? "…" : ""}</span>`;
    return `<li><a href="#${anchor(p)}"><span class="reader-index__id">${esc(p.short)}</span> ` +
      `<span class="reader-index__lang">${icon(p.lang)}${esc(S.langName(p.lang))}</span> ${words}</a></li>`;
  }

  const c = model.counts;
  const featured = featuredFor(model, page.lang);
  const rest = order.filter((p) => p !== featured);
  const lines = [
    START,
    "<!-- Written by tools/site_reader.mjs from data/synthetic/responses.jsonl and the engine's synthetic result: change the tool or assets/reader-strings.js, then run it again. -->",
    `<section class="reader" id="${esc(R.anchor)}" aria-labelledby="reader-title" data-reader>`,
    "  <div class=\"wrap\">",
    `    <h2 class="reader__title" id="reader-title"><span class="reader__kicker">${esc(R.kicker)}</span> ${esc(R.title)}</h2>`,
    `    <p class="reader__lede">${esc(R.lede)}</p>`,
    `    <p class="reader__where"><b>${esc(R.whereLead)}</b> ${linked(R.where)}</p>`,
    model.floor === null
      ? `    <p class="reader__floor">${esc(R.noNeighbours)}</p>`
      : `    <p class="reader__floor"><b>${esc(R.floorLead)}</b> ${esc(R.floor(model.floor))}</p>`,
    "    <div class=\"reader__pane\" data-reader-pane>",
    ...article(featured).map((line) => `      ${line}`),
    "    </div>",
    "    <details class=\"reader__all\" data-reader-all>",
    `      <summary>${esc(R.allTitle(num(c.read)))}</summary>`,
    `      <p class="reader__count">${esc(R.allLead({ read: num(c.read), total: num(c.total), empty: c.empty ? num(c.empty) : 0 }))}</p>`,
    `      <p class="reader__hint" data-reader-live hidden>${esc(R.hint)}</p>`,
    `      <nav class="reader__index" aria-label="${esc(R.indexName)}">`,
    "        <ol data-reader-index>",
    ...order.map((p) => `          ${entry(p)}`),
    "        </ol>",
    "      </nav>",
    "      <div class=\"reader__rest\" data-reader-rest>",
    ...rest.flatMap((p) => article(p)).map((line) => `        ${line}`),
    "      </div>",
    "    </details>",
    "  </div>",
    "</section>",
    END,
  ];
  const html = lines.map((line) => (line ? `  ${line}` : line)).join("\n");

  /* A proposal kept from being quoted must not be quoted anywhere, by any route. */
  for (const p of order.filter((q) => q.screened)) {
    for (const text of [p.words, ...p.versions.map((v) => v.words)]) {
      const probe = esc(text.slice(0, 24));
      if (probe.trim() && html.includes(probe)) fail(`${p.id} is flagged for words to read first, but the reader quotes it`);
    }
  }
  return html;
}

function main() {
  const doc = JSON.parse(read("site/data/synthetic.clusters.json"));
  const model = buildModel(doc, read("data/synthetic/responses.jsonl"));

  const stale = [];
  for (const page of PAGES) {
    const html = read(page.file);
    const start = html.indexOf(`  ${START}`);
    const end = html.indexOf(END, start);
    if (start < 0 || end < 0) throw new Error(`${page.file} has no reader markers`);
    const next = html.slice(0, start) + block(page, model) + html.slice(end + END.length);
    if (next === html) continue;
    if (CHECK) stale.push(page.file);
    else {
      writeFileSync(at(page.file), next);
      console.log(`wrote ${page.file}`);
    }
  }
  if (CHECK && stale.length) {
    console.error(`Out of date: ${stale.join(", ")}.\nRun node tools/site_reader.mjs and commit what it writes.`);
    return 1;
  }
  if (CHECK) console.log("The proposal reader on both pages matches responses.jsonl and the synthetic result.");
  return 0;
}

process.exitCode = main();
