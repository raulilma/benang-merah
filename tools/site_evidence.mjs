/*
  Write the evidence sections of the site's pages: the parts that must be
  there before any script runs.

  Evaluasi (The evaluation) shows the evaluation as two charts, NusaX and LoraxBench, one row per language: the share of sentences
  whose right match the engine's model finds first, with its interval where
  the evaluation gives one, and the spelling-only baseline beside it, so the
  gap between them, or the lack of one, is the first thing a reader sees. They
  are plain HTML and SVG that need no script, and each comes with a table of
  the same numbers, open when scripts do not run.

  Lintas bahasa (Across languages) gets the first sentence of the NusaX
  explorer as a table, which assets/across.js turns into the live explorer
  when the reader comes near.

  After the charts, the synthetic Wikithon shows how the engine as shipped
  groups proposals that share an idea in different words: pair precision,
  pair recall and pair F1, how many pairs it forms among proposals on
  unrelated topics, and how many close pairs the synthetic set holds against
  what chance gives. Those numbers come from the evaluation's choice of
  grouping rule, eval/results/rules.json (the shipped rule is its "floor"),
  and must agree with the synthetic check in site/data/evaluation.json. The
  chance check must also agree with the engine's own in
  site/data/synthetic.clusters.json, and when that says the proposals look
  no more alike than chance, the sentence links to the note above the loom.

  Every other number comes from site/data/evaluation.json and
  site/data/explorer.json, every text from site/assets/evidence-strings.js. Where a sentence of a
  caption depends on the numbers (where spelling finds as many, where the model
  leads most, whether there are intervals), the tool decides it from the data.
  When the data no longer fits a sentence, it stops and says which.

  The sources end with a link to the evaluation write-up, the details URL in
  evaluation.json. On a page whose strings give a summaryLink, the Indonesian
  one, they also link the summary next to it in the repository
  (docs/evaluation.id.md beside docs/evaluation.md), and the tool stops when
  that file is not there.

  Intervals: NusaX's are top1_interval (or interval) next to top1 in each
  model's retrieval_by_language.<language>.centred.mean, with their
  confidence in bootstrap.confidence at the top of evaluation.json;
  LoraxBench's are interval next to top1, with theirs in
  loraxbench.bootstrap.confidence. A chart draws the model's intervals when
  every language has one, and the tables give the baseline's too. When the
  data has none, the chart draws none and its caption says so; when only some
  languages have one, the tool stops.

  Usage, from the repository root: node tools/site_evidence.mjs
  With --check it writes nothing and exits with status 1 when a page is out of
  date, which is what CI runs.
*/

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { EVIDENCE } from "../site/assets/evidence-strings.js";
import {
  acrossCaption, acrossHead, acrossOriginal, acrossResult, acrossRows, acrossWhere, toHTML, translations,
} from "../site/assets/evidence-view.js";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const at = (...parts) => join(ROOT, ...parts);
const CHECK = process.argv.includes("--check");
const PAGES = [
  { lang: "id", file: "site/index.html", base: "" },
  { lang: "en", file: "site/en/index.html", base: "../" },
];
const INDENT = "      ";
const NOTE = "<!-- Written by tools/site_evidence.mjs from site/data/evaluation.json, site/data/explorer.json and eval/results/rules.json: change the tool, the data or assets/evidence-strings.js, then run it again. -->";
/* A scale starts above zero only when every value drawn on it is at least this high. */
const ZOOM_FROM = 0.75;
/* How many languages the caption names where the model leads most. */
const LEADS = 3;

const read = (path) => readFileSync(at(path), "utf8");
const isNum = (x) => typeof x === "number" && Number.isFinite(x);
const get = (obj, ...path) => path.reduce((o, k) => (o && typeof o === "object" ? o[k] : undefined), obj);
const fail = (message) => {
  throw new Error(message);
};

/* A score as { top1, interval }, the interval only when the data gives one, and then one that holds top 1. */
function score(found, where) {
  if (!found || !isNum(found.top1)) fail(`${where}: no top 1 in the data`);
  const interval = found.interval || found.top1_interval || null;
  if (interval && (!Array.isArray(interval) || interval.length !== 2 || !interval.every(isNum) ||
      interval[0] > found.top1 + 1e-9 || interval[1] < found.top1 - 1e-9)) {
    fail(`${where}: the interval ${JSON.stringify(interval)} does not hold top 1 ${found.top1}`);
  }
  return { top1: found.top1, interval };
}

function models(data) {
  const model = data.headline || (data.models || []).find((m) => m.name === get(data, "recommended", "model"));
  const base = (data.models || []).find((m) => m.baseline);
  if (!model || !base) fail("evaluation.json names no headline model or no baseline");
  return { model, base };
}

/* The language whose function words the sentences labelled `code` use most, when it is another one. */
function dominant(lorax, code) {
  const counts = Object.entries(get(lorax, "checks", "function_words", code, "sentences_with") || {});
  const [top] = counts.sort((a, b) => b[1] - a[1]);
  return top && top[0] !== code && top[1] > 0 ? top[0] : null;
}

function nusaxChart(data, explorer) {
  const { model, base } = models(data);
  const rows = (data.languages || []).filter((l) => l.code !== "id").map((l) => ({
    code: l.code,
    group: l.focus ? "focus" : "others",
    model: score(get(model, "retrieval_by_language", l.code, "centred", "mean"), `NusaX ${l.code}, ${model.name}`),
    base: score(get(base, "retrieval_by_language", l.code, "centred", "mean"), `NusaX ${l.code}, ${base.name}`),
  }));
  if (!rows.length) fail("evaluation.json has no NusaX languages");
  const drawn = rows.filter((r) => r.model.interval).length;
  if (drawn && drawn !== rows.length) fail("evaluation.json gives NusaX intervals for some languages only");
  const confidence = drawn ? get(data, "bootstrap", "confidence") : null;
  if (drawn && !isNum(confidence)) {
    fail("evaluation.json gives NusaX intervals without bootstrap.confidence: add it, or teach tools/site_evidence.mjs where it is");
  }
  /* NusaX retrieval looks for each sentence among every Indonesian sentence of the test split, which the explorer counts. */
  if (!isNum(explorer.candidates_per_language)) fail("explorer.json has no candidates_per_language");
  return {
    key: "nusax", title: "NusaX", candidates: explorer.candidates_per_language, sub: "nusaxSub",
    modelName: model.name, baseName: base.name, rows, confidence, groups: ["focus", "others"],
  };
}

function loraxChart(data) {
  const lorax = data.loraxbench;
  if (!lorax || !Array.isArray(lorax.languages)) return null;
  const { model, base } = models(data);
  const rows = lorax.languages.map((l) => {
    const row = { code: l.code, group: l.in_nusax ? "again" : "missing", nusax: l.in_nusax || null };
    /* A set whose sentences are not in the language of their label measures nothing about that language. */
    if (l.matches_label === false) return { ...row, none: { other: dominant(lorax, l.code) } };
    return {
      ...row,
      model: score(get(model, "loraxbench", l.code), `LoraxBench ${l.code}, ${model.name}`),
      base: score(get(base, "loraxbench", l.code), `LoraxBench ${l.code}, ${base.name}`),
    };
  });
  const groups = ["missing", "again"];
  rows.sort((a, b) => groups.indexOf(a.group) - groups.indexOf(b.group) || Number(Boolean(a.none)) - Number(Boolean(b.none)));
  /* A language that only LoraxBench measures carries a caution when spelling alone does as well as the model, within its interval. */
  for (const r of rows) {
    if (r.group === "missing" && r.model) r.caution = r.base.top1 >= (r.model.interval ? r.model.interval[0] : r.model.top1);
  }
  const confidence = rows.some((r) => r.model && r.model.interval) ? get(lorax, "bootstrap", "confidence") : null;
  if (rows.some((r) => r.model && r.model.interval) && !isNum(confidence)) fail("evaluation.json gives LoraxBench intervals without loraxbench.bootstrap.confidence");
  if (!isNum(lorax.sentences)) fail("evaluation.json gives no number of LoraxBench sentences");
  return {
    key: "lorax", title: "LoraxBench", candidates: lorax.sentences, sub: "loraxSub",
    modelName: model.name, baseName: base.name, rows, confidence, groups, model,
  };
}

/* Where the scale starts, its ticks, and where a value sits on it, as a percentage of the track. */
function scaleOf(rows) {
  const values = rows.flatMap((r) => (r.model ? [r.model.top1, ...(r.model.interval || []), r.base.top1] : []));
  const min = Math.min(...values);
  const low = min >= ZOOM_FROM ? Math.floor((min - 0.005) * 20) / 20 : 0;
  const span = 1 - low;
  const step = span <= 0.1 ? 0.01 : span <= 0.25 ? 0.05 : 0.25;
  const ticks = [];
  for (let k = 0; low + k * step <= 1 + 1e-9; k += 1) ticks.push(Math.round((low + k * step) * 10000) / 10000);
  const x = (v) => `${Math.round(((v - low) / span) * 10000) / 100}%`;
  return { low, ticks, x, width: (a, b) => `${Math.round(((b - a) / span) * 10000) / 100}%` };
}

/* A small mark for the key and the figures: the model's dot, the baseline's ring, or the interval's band. */
function mark(kind) {
  const shapes = {
    dot: [["circle", { class: "ev-dot", cx: 7, cy: 7, r: 4.5 }]],
    ring: [["circle", { class: "ev-ring", cx: 7, cy: 7, r: 4 }]],
    band: [["rect", { class: "ev-band", x: 0.5, y: 2, width: 13, height: 10, rx: 2 }],
      ["line", { class: "ev-band__end", x1: 0.5, x2: 0.5, y1: 2, y2: 12 }],
      ["line", { class: "ev-band__end", x1: 13.5, x2: 13.5, y1: 2, y2: 12 }]],
  };
  return ["svg", { class: "ev-mark", width: 14, height: 14, viewBox: "0 0 14 14", "aria-hidden": "true", focusable: "false" }, shapes[kind]];
}

function track(scale, r) {
  const { x } = scale;
  const y = 14;
  const parts = scale.ticks.map((t) => ["line", { class: "ev-grid", x1: x(t), x2: x(t), y1: 0, y2: 28 }]);
  if (r.model.interval) {
    const [lo, hi] = r.model.interval;
    /* An interval of one value, such as 100% to 100%, hides behind the dot. */
    if (hi > lo) {
      parts.push(["rect", { class: "ev-band", x: x(lo), y: 7, width: scale.width(lo, hi), height: 14, rx: 2 }],
        ["line", { class: "ev-band__end", x1: x(lo), x2: x(lo), y1: 7, y2: 21 }], ["line", { class: "ev-band__end", x1: x(hi), x2: x(hi), y1: 7, y2: 21 }]);
    }
  }
  if (r.model.top1 !== r.base.top1) {
    const [a, b] = [r.model.top1, r.base.top1].sort((p, q) => p - q);
    parts.push(["line", { class: "ev-gap", x1: x(a), x2: x(b), y1: y, y2: y }]);
  }
  parts.push(["circle", { class: "ev-ring", cx: x(r.base.top1), cy: y, r: 4.5 }], ["circle", { class: "ev-dot", cx: x(r.model.top1), cy: y, r: 5 }]);
  return ["svg", { class: "ev-track", width: "100%", height: 28, "aria-hidden": "true", focusable: "false" }, parts];
}

function chart(page, data, c, lorax) {
  const S = EVIDENCE[page.lang];
  const R = S.results;
  const scale = scaleOf(c.rows);
  const name = (code) => S.lang(code);
  const rowsOf = (group) => c.rows.filter((r) => r.group === group);

  const plotRows = c.groups.flatMap((group) => [
    ["p", { class: "ev-group" }, R.groups[group]],
    ...rowsOf(group).map((r) => (r.none
      ? ["div", { class: "ev-row ev-row--none" },
        ["span", { class: "ev-row__name" }, name(r.code)],
        ["span", { class: "ev-row__note" }, R.notMeasured(name(r.code), r.none.other && name(r.none.other))]]
      : ["div", { class: "ev-row" },
        ["span", { class: "ev-row__name" }, name(r.code)],
        track(scale, r),
        ["span", { class: "ev-fig" }, mark("dot"), S.share(r.model.top1)],
        ["span", { class: "ev-fig ev-fig--base" }, mark("ring"), S.share(r.base.top1)],
        r.caution ? ["span", { class: "ev-row__note" }, R.caution(r.base.top1)] : null])),
  ]);
  /* A note read out within a row is a sentence of its own, ended by the row's own stop, so no stop is doubled. */
  const clause = (sentence) => sentence.replace(/\.$/, "");
  const spoken = R.spoken(c.title, scale.low || null, c.groups.map((group) => R.spokenGroup(R.groups[group], rowsOf(group).map((r) => (r.none
    ? `${name(r.code)}. ${clause(R.notMeasured(name(r.code), r.none.other && name(r.none.other)))}`
    : `${R.spokenRow(name(r.code), r.model.top1, r.model.interval, r.base.top1)}${r.caution ? `. ${clause(R.caution(r.base.top1))}` : ""}`)))));

  /* The caption: how it was measured, and what the numbers say, decided from the numbers. */
  const measured = c.rows.filter((r) => r.model);
  const caption = [R.both];
  if (c.key === "nusax") {
    const spelling = measured.filter((r) => r.base.top1 >= r.model.top1).map((r) => name(r.code));
    const leads = measured.filter((r) => r.model.top1 > r.base.top1)
      .sort((a, b) => (b.model.top1 - b.base.top1) - (a.model.top1 - a.base.top1)).slice(0, LEADS).map((r) => name(r.code));
    if (spelling.length) caption.push(R.spelling(spelling));
    if (leads.length) caption.push(R.leads(leads));
    caption.push(c.confidence ? R.band(c.confidence) : R.noInterval);
    const elsewhere = lorax ? lorax.rows.filter((r) => !r.nusax && !c.rows.some((n) => n.code === r.code)).map((r) => name(r.code)) : [];
    if (elsewhere.length) caption.push(R.notInNusax(elsewhere));
  } else {
    if (c.confidence) {
      caption.push(R.band(c.confidence), R.few(c.candidates));
      if (measured.some((r) => r.model.interval && r.model.interval[0] === 1)) caption.push(R.full);
    }
    /* Spelling finds nearly all of them: say so only while it is true. */
    if (Math.min(...measured.map((r) => r.base.top1)) >= 0.9) caption.push(R.easy);
    const again = measured.filter((r) => r.nusax);
    const nusaxTop1 = (r) => get(c.model, "retrieval_by_language", r.nusax, "centred", "mean", "top1");
    if (again.length && again.every((r) => isNum(nusaxTop1(r)) && r.model.top1 > nusaxTop1(r))) caption.push(R.higher);
    const cautioned = measured.filter((r) => r.caution).map((r) => name(r.code));
    if (cautioned.length) caption.push(R.unknown(cautioned));
    caption.push(R.paraphrase);
  }

  const range = (s) => (s.interval ? [" ", ["span", { class: "ev-range" }, R.range(s.interval[0], s.interval[1])]] : null);
  const captionId = `ev-${c.key}-caption`;
  const table = ["details", { class: "ev-table", open: true, "data-ev-table": true },
    ["summary", {}, R.tableSummary],
    ["div", { class: "ev-scroll", role: "region", tabindex: "0", "aria-labelledby": captionId },
      ["table", {},
        ["caption", { id: captionId }, R.tableCaption(c.title, c.confidence)],
        ["thead", {}, ["tr", {},
          ["th", { scope: "col" }, R.colLang],
          ["th", { scope: "col", class: "num" }, R.colModel(c.modelName)],
          ["th", { scope: "col", class: "num" }, R.colBase(c.baseName)]]],
        c.groups.map((group) => ["tbody", {},
          ["tr", { class: "ev-table__group" }, ["th", { scope: "rowgroup", colspan: "3" }, R.groups[group]]],
          rowsOf(group).map((r) => (r.none
            ? ["tr", {}, ["th", { scope: "row" }, name(r.code)], ["td", { colspan: "2" }, R.notMeasured(name(r.code), r.none.other && name(r.none.other))]]
            : ["tr", {}, ["th", { scope: "row" }, name(r.code)],
              ["td", { class: "num" }, S.share(r.model.top1), range(r.model)],
              ["td", { class: "num" }, S.share(r.base.top1), range(r.base)]]))])]]];

  return ["figure", { class: "ev-chart", "aria-labelledby": `ev-${c.key}-title` },
    ["h3", { class: "ev-chart__title", id: `ev-${c.key}-title` }, c.title, " ", ["span", { class: "ev-chart__sub" }, R[c.sub](c.candidates)]],
    ["ul", { class: "ev-key" },
      ["li", {}, mark("dot"), R.keyModel(c.modelName)],
      ["li", {}, mark("ring"), R.keyBase(c.baseName)],
      c.confidence ? ["li", {}, mark("band"), R.keyInterval(c.confidence)] : null],
    ["div", { class: "ev-plot", role: "img", "aria-label": spoken },
      scale.low ? ["p", { class: "ev-zoom" }, R.zoom(scale.low)] : null,
      ["div", { class: "ev-row ev-row--axis" },
        ["svg", { class: "ev-scale", width: "100%", height: 18, "aria-hidden": "true", focusable: "false" },
          scale.ticks.map((t) => ["text", { x: scale.x(t), y: 13, "text-anchor": "middle" }, S.percent(t)])]],
      plotRows],
    ["figcaption", { class: "ev-chart__caption" }, caption.join(" ")],
    table];
}

/* A text in English, marked as such on the Indonesian page. */
const english = (page, text) => (page.lang === "en" ? text : ["span", { lang: "en" }, text]);
const link = (href, text, page) => ["a", { href, hreflang: page && page.lang !== "en" ? "en" : null }, text];

/* The Indonesian summary next to a write-up on this repository's main branch, which must be there. */
function summaryOf(details) {
  const path = details.match(/\/blob\/main\/(.+)\.md$/);
  if (!path || !existsSync(at(`${path[1]}.id.md`))) fail(`${details} has no Indonesian summary next to it in the repository`);
  return details.replace(/\.md$/, ".id.md");
}

function sources(page, data) {
  const R = EVIDENCE[page.lang].results;
  const parts = [];
  if (Array.isArray(data.limits) && data.limits.length) {
    parts.push(["p", {}, R.limitsLead], ["ul", { class: "ev-limits" }, data.limits.map((l) => ["li", {}, l[page.lang] || l.en])]);
  }
  for (const a of [data.attribution, get(data, "loraxbench", "attribution")]) {
    if (!a) continue;
    const licence = a.licence_url ? link(a.licence_url, a.licence) : a.licence;
    parts.push(["p", {}, R.derived(english(page, a.dataset), licence),
      a.citation ? english(page, a.citation) : null,
      a.indonesian_sentences ? [" ", R.indonesian, " ", english(page, a.indonesian_sentences)] : null,
      a.paper ? [" ", link(a.paper, R.paper, page), "."] : null]);
  }
  const shared = data.attribution && data.attribution.licence_url ? link(data.attribution.licence_url, data.attribution.licence) : null;
  const report = data.details
    ? R.report(link(data.details, R.reportLink, page), R.summaryLink ? link(summaryOf(data.details), R.summaryLink) : null)
    : null;
  parts.push(["p", {}, shared ? [R.shared(shared), " "] : null, report]);
  return ["div", { class: "ev-sources" }, parts];
}

/*
  The engine as shipped on the synthetic Wikithon, from the choice of grouping
  rule: its pair scores, the pairs it forms among proposals on unrelated
  topics, and the chance check. The synthetic check of evaluation.json must
  give the same precision, recall and groups.
*/
function syntheticOf(rules, data, woven) {
  const name = get(data, "recommended", "model");
  const result = get(rules, "models", name, "result");
  const synthetic = get(result, "synthetic");
  const shipped = get(synthetic, "rules", "floor");
  const chance = get(synthetic, "rules", "floor_check", "check");
  const unrelated = get(result, "no_structure", "unrelated");
  const apart = get(unrelated, "rules", "floor");
  const mirror = get(data, "headline", "synthetic", "data_driven");
  const confidence = get(rules, "bootstrap", "confidence");
  if (!shipped || !chance || !apart || !mirror) fail(`rules.json has no shipped rule, chance check or unrelated proposals for ${name}`);
  for (const key of ["precision", "recall", "f1", "floor"]) if (!isNum(shipped[key])) fail(`rules.json: the shipped rule has no ${key}`);
  const interval = shipped.f1_interval;
  if (!Array.isArray(interval) || !interval.every(isNum) || interval[0] > shipped.f1 || interval[1] < shipped.f1) fail("rules.json: the shipped rule's F1 interval does not hold its F1");
  if (!isNum(confidence)) fail("rules.json gives no confidence for its intervals");
  const same = (a, b) => isNum(a) && isNum(b) && Math.abs(a - b) < 1e-4;
  if (!same(shipped.precision, mirror.pair_precision) || !same(shipped.recall, mirror.pair_recall) || shipped.groups !== mirror.groups) {
    fail("rules.json and evaluation.json disagree on the synthetic Wikithon: make both from the same run");
  }
  /* "form N pairs" holds only while every group among the unrelated proposals is a pair. */
  if (!Number.isInteger(apart.groups) || (apart.groups && apart.largest !== 2)) fail("rules.json: the unrelated proposals form groups larger than pairs, which the text does not say");
  if (!Number.isInteger(chance.at_or_above_floor) || !isNum(chance.by_chance)) fail("rules.json: the chance check has no counts");
  /*
    The engine makes the same check on the result the loom weaves, with the
    shares rounded in its registry, and the loom shows its note when it says
    so: both must count the same pairs, about as many by chance, and agree.
  */
  const engine = woven && woven.chance;
  if (engine && engine.available === true) {
    if (engine.at_or_above_floor !== chance.at_or_above_floor || Math.round(engine.by_chance) !== Math.round(chance.by_chance) || engine.unrelated !== chance.unrelated) {
      fail("rules.json and site/data/synthetic.clusters.json disagree on the chance check: make both from the same run");
    }
  }
  /* rules.json lists the scored proposals by id, so that two models' groups can be compared on the same resamples. */
  if (!Array.isArray(synthetic.scored) || !synthetic.scored.length) fail("rules.json lists no scored proposals of the synthetic Wikithon");
  return {
    scored: synthetic.scored.length, ideas: synthetic.ideas, precision: shipped.precision, recall: shipped.recall, f1: shipped.f1,
    interval, confidence, floor: shipped.floor, close: chance.at_or_above_floor, chance: Math.round(chance.by_chance),
    unrelated: unrelated.proposals, pairs: apart.groups, noted: Boolean(engine && engine.available === true && engine.unrelated === true),
  };
}

function syntheticBlock(page, s) {
  const R = EVIDENCE[page.lang].results.synthetic;
  return ["div", { class: "ev-synthetic", id: "ev-synthetic" },
    ["h3", { class: "ev-chart__title", id: "ev-synthetic-title" }, R.title, " ", ["span", { class: "ev-chart__sub" }, R.sub(s.scored, s.ideas)]],
    ["p", {}, R.lead(s.ideas)],
    ["ul", { class: "ev-pairs" },
      ["li", {}, R.precision(s.precision)],
      ["li", {}, R.recall(s.recall)]],
    ["p", {}, R.f1(s.f1, s.interval[0], s.interval[1], s.confidence)],
    ["p", {}, R.checks(s.unrelated, s.pairs, s.floor, s.close, s.chance), s.noted ? [" ", R.noted(["a", { href: "#loom-chance" }, R.notedLink])] : null]];
}

function resultsBlock(page, data, explorer, synthetic) {
  const nusax = nusaxChart(data, explorer);
  const lorax = loraxChart(data);
  return [chart(page, data, nusax, lorax), lorax ? chart(page, data, lorax, lorax) : null, syntheticBlock(page, synthetic), sources(page, data)];
}

function acrossBlock(page, data) {
  const S = EVIDENCE[page.lang];
  const T = S.across;
  if (!Array.isArray(data.entries) || !data.entries.length) fail("explorer.json has no sentences");
  if (!data.model || !data.model.name || !isNum(data.candidates_per_language)) fail("explorer.json names no model or no number of candidates");
  const a = data.attribution || {};
  const index = 0;
  const source = a.source && a.commit ? `${a.source}/tree/${a.commit}` : a.source;
  return ["div", { class: "across", "data-across": true, "data-lazy": true },
    ["p", { class: "across__where", "data-across-where": true }, acrossWhere(S, data, index)],
    ["blockquote", { class: "across__original", lang: "id", "data-across-original": true }, acrossOriginal(data, index)],
    ["div", { class: "across__result", "data-across-result": true }, acrossResult(S, data, index)],
    ["details", { class: "ev-table across__table", open: true, "data-across-table": true },
      ["summary", {}, T.tableSummary(translations(data).length + 1)],
      ["div", { class: "ev-scroll", role: "region", tabindex: "0", "aria-labelledby": "across-caption" },
        ["table", {},
          ["caption", { id: "across-caption", "data-across-caption": true }, acrossCaption(S, data, index)],
          acrossHead(S),
          ["tbody", { "data-across-rows": true }, acrossRows(S, data, index)]]]],
    ["div", { class: "across__notes" },
      ["p", {}, T.method(data.model.name, data.candidates_per_language, data.entries.length)],
      a.dataset ? ["p", {}, T.quoted(english(page, a.dataset), a.licence_url ? link(a.licence_url, a.licence) : a.licence,
        a.paper ? link(a.paper, T.paper, page) : null, source ? link(source, T.source, page) : null)] : null,
      ["noscript", {}, ["p", {}, T.noscript(data.entries.length, ["a", { href: `${page.base}data/explorer.json` }, T.file])]]]];
}

/* The page with the part between <!-- name:start --> and <!-- name:end --> written anew. */
function between(html, file, name, tree) {
  const start = html.indexOf(`${INDENT}<!-- ${name}:start -->`);
  const endMark = `<!-- ${name}:end -->`;
  const end = html.indexOf(endMark, start);
  if (start < 0 || end < 0) fail(`${file} has no ${name} markers`);
  const lines = [`<!-- ${name}:start -->`, NOTE, ...toHTML(tree).split("\n"), endMark];
  return html.slice(0, start) + lines.map((line) => INDENT + line).join("\n") + html.slice(end + endMark.length);
}

function main() {
  const data = JSON.parse(read("site/data/evaluation.json"));
  const explorer = JSON.parse(read("site/data/explorer.json"));
  const synthetic = syntheticOf(JSON.parse(read("eval/results/rules.json")), data, JSON.parse(read("site/data/synthetic.clusters.json")));
  const stale = [];
  for (const page of PAGES) {
    const now = read(page.file);
    let html = between(now, page.file, "results", resultsBlock(page, data, explorer, synthetic));
    html = between(html, page.file, "across", acrossBlock(page, explorer));
    if (html === now) continue;
    if (CHECK) {
      stale.push(page.file);
    } else {
      writeFileSync(at(page.file), html);
      console.log(`wrote ${page.file}`);
    }
  }
  if (CHECK && stale.length) {
    console.error(`Out of date: ${stale.join(", ")}.\nRun node tools/site_evidence.mjs and commit what it writes.`);
    return 1;
  }
  if (CHECK) console.log("The evidence charts, tables and the explorer's first sentence are up to date.");
  return 0;
}

process.exitCode = main();
