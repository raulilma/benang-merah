/*
  Weave the parts of both pages that must be there before any script runs.

  The loom on those pages draws every proposal of the engine's synthetic result
  as a thread (site/assets/weave.js). This tool writes, from the same data
  and with the same code:

  - site/data/synthetic.proposals.json: the original language of each
    proposal and about the first 160 characters of its words, taken from
    data/synthetic/responses.jsonl, for the cards on the loom; a proposal that
    may not be quoted (site/assets/quoting.js) keeps no words there;
  - site/assets/woven/{id,en}-{1,2,3}.svg: the woven end state in one, two
    and three rows, the picture readers see without JavaScript;
  - the question, the engine's note when the result says that its proposals
    look no more alike than chance (with the numbers, in a fold), that
    picture, the legend and the text summary between the loom markers of
    site/index.html and site/en/index.html. The summary says how the groups compare with the idea each synthetic proposal
    was written to carry, with the pair precision and recall of the
    evaluation's synthetic check in site/data/evaluation.json, and the tool
    stops when that check counts other groups than the result. The note
    says in one more sentence, with the same precision and recall, how the
    groups can be mostly right and still weak hints. Under the legend, a
    note names the evaluation's focus languages that no synthetic proposal
    is written in, and says why.

  Colours come from site/assets/tokens.css and the picture's rules from
  site/assets/site.css, so the static picture matches the live one.

  Usage, from the repository root: node tools/site_loom.mjs
  With --check it writes nothing and exits with status 1 when a file is out of
  date, which is what CI runs.
*/

import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { FRAMES, buildModel, drawLoom, excerpt, layout, originalLanguage, toMarkup } from "../site/assets/weave.js";
import { mayQuote } from "../site/assets/quoting.js";
import { STRINGS } from "../site/assets/strings.js";
import { READER } from "../site/assets/reader-strings.js";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const at = (...parts) => join(ROOT, ...parts);
const CHECK = process.argv.includes("--check");

/* The stage width each static picture is drawn for: the widest stage, a small tablet and a phone. */
const WIDTHS = { 1: 1096, 2: 600, 3: 355 };
/* When each picture applies, as media queries on the window, which is a little wider than the stage. */
const MEDIA = { 1: "(min-width: 51em)", 2: "(min-width: 27.5em)" };
const PAGES = [
  { lang: "id", file: "site/index.html", base: "", titleId: "tenun-judul", evaluationId: "evaluasi" },
  { lang: "en", file: "site/en/index.html", base: "../", titleId: "weave-title", evaluationId: "evaluation" },
];

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ESCAPES[c]);
const read = (path) => readFileSync(at(path), "utf8");

/* The proposals as their authors wrote them: original language and the start of the words. */
function proposalsFrom(jsonl, doc) {
  const out = {};
  for (const line of jsonl.split("\n")) {
    if (!line.trim()) continue;
    const record = JSON.parse(line);
    const lang = originalLanguage(record.text);
    if (!lang) continue;
    const { words, cut } = mayQuote(doc, record.id) ? excerpt(record.text[lang]) : { words: "", cut: false };
    out[record.id] = { lang, words, cut };
  }
  /* The result names the language of its representatives and unique voices; it must agree. */
  const told = [...doc.groups.flatMap((g) => g.representatives || []), ...(doc.unique || [])];
  for (const r of told) {
    const mine = out[r.response_id];
    if (!mine || mine.lang !== r.lang) {
      throw new Error(`${r.response_id}: the result says ${r.lang}, responses.jsonl gives ${mine ? mine.lang : "no text"}`);
    }
  }
  return out;
}

function proposalsFile(proposals) {
  const lines = Object.entries(proposals).map(([id, p]) => `    ${JSON.stringify(id)}: ${JSON.stringify(p)}`);
  return "{\n" +
    '  "about": "Synthetic. The original language and about the first 160 characters of each proposal in the synthetic Wikithon, written for this project and not by real young people. Taken from data/synthetic/responses.jsonl by tools/site_loom.mjs.",\n' +
    '  "synthetic": true,\n' +
    '  "proposals": {\n' + lines.join(",\n") + "\n  }\n}\n";
}

/* Custom properties of tokens.css, for the light scheme and for the dark one. */
function tokens(css) {
  const cut = css.indexOf("@media (prefers-color-scheme: dark)");
  if (cut < 0) throw new Error("tokens.css has no dark scheme");
  const take = (text) => Object.fromEntries([...text.matchAll(/--([a-z0-9-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
  const light = take(css.slice(0, cut));
  return { light, dark: { ...light, ...take(css.slice(cut)) } };
}

/* The rules for the woven picture in site.css, with the tokens filled in. */
function pictureStyle(css, values) {
  const start = css.indexOf("/* The woven picture:");
  const end = css.indexOf("/* End of the woven picture. */");
  if (start < 0 || end < 0) throw new Error("site.css has no woven picture section");
  const rules = css.slice(css.indexOf("*/", start) + 2, end).replace(/\.loom-art /g, "");
  const fill = (scheme) => rules.replace(/var\(--([a-z0-9-]+)\)/g, (_, name) => {
    if (!(name in values[scheme])) throw new Error(`site.css uses --${name}, which tokens.css does not set`);
    return values[scheme][name];
  });
  const tidy = (text) => text.replace(/\s*\n\s*/g, " ").replace(/\s+/g, " ").replace(/ ?([{};]) ?/g, "$1").trim();
  return `${tidy(fill("light"))}@media (prefers-color-scheme: dark){${tidy(fill("dark"))}}`;
}

function picture(model, geo, lang, style) {
  const S = STRINGS[lang];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${geo.width} ${geo.height}" width="${geo.width}" height="${geo.height}" role="img" lang="${lang}">\n` +
    `  <title>${esc(S.art(model.counts))}</title>\n` +
    `  <style>${style}</style>\n` +
    `${toMarkup(drawLoom(geo), 1)}\n</svg>\n`;
}

/* A group's name, its label or its plain name, in its own language, marked when that is not the page's. */
const inLang = (text, lang, page) => (lang && lang !== page ? `<span lang="${esc(lang)}">${esc(text)}</span>` : esc(text));

/*
  The evaluation's check of the engine as shipped on the same synthetic
  Wikithon: how many of the pairs it groups share the idea they were written
  to carry (precision), and how many of those pairs it groups (recall). It must
  count the groups and unique voices that the result holds.
*/
function qualityOf(evaluation, counts) {
  const check = evaluation && evaluation.headline && evaluation.headline.synthetic && evaluation.headline.synthetic.data_driven;
  const share = (x) => typeof x === "number" && x >= 0 && x <= 1;
  if (!check || !share(check.pair_precision) || !share(check.pair_recall)) {
    throw new Error("site/data/evaluation.json has no pair precision and recall for the synthetic Wikithon");
  }
  if (check.groups !== counts.groups || check.unique !== counts.unique) {
    throw new Error(`the evaluation's synthetic check counts ${check.groups} groups and ${check.unique} unique voices, ` +
      `the result ${counts.groups} and ${counts.unique}: make both from the same run`);
  }
  return { precision: check.pair_precision, recall: check.pair_recall };
}

/*
  The evaluation's focus languages (site/data/evaluation.json) that no
  synthetic proposal on the loom is written in, in the evaluation's order.
  The legend says why the loom has none of them and leads to the evaluation,
  which measures them.
*/
function notWovenOf(evaluation, counts) {
  const woven = new Set(counts.byLang.map(([lang]) => lang));
  const langs = Array.isArray(evaluation && evaluation.languages) ? evaluation.languages : [];
  return langs.filter((l) => l && l.focus === true && typeof l.code === "string" && !woven.has(l.code)).map((l) => l.code);
}

/*
  Each proposal of a group, as a link to it in the proposal reader, which
  tools/site_reader.mjs writes with the same addresses. A knot of the loom
  leads to its group's line in the summary, and the line to its proposals.
*/
function readLinks(page, group) {
  const R = READER[page.lang];
  return group.threads.map((t) => `<a href="#${esc(R.prefix + t.short.replace(/[^A-Za-z0-9_-]/g, "-"))}">${esc(t.short)}</a>`).join(", ");
}

/*
  The engine's chance check (docs/data-format.md#compared-with-chance), when it
  says that the proposals look no more alike than chance; null when it ran and
  found more, did not run, or is not in the result. The note is the result's
  to give: the tool shows it exactly when the result does, and stops when its
  counts are not counts.
*/
function chanceOf(doc) {
  const found = doc.chance;
  if (!found || found.available !== true || found.unrelated !== true) return null;
  const whole = (x) => Number.isInteger(x) && x >= 0;
  const number = (x) => typeof x === "number" && Number.isFinite(x) && x >= 0;
  const floor = doc.generator && doc.generator.settings && doc.generator.settings.threshold && doc.generator.settings.threshold.floor;
  if (!whole(found.pairs) || !whole(found.at_or_above_floor) || !number(found.by_chance) || !number(found.p) || !number(found.alpha) || !number(floor)) {
    throw new Error("the result's chance check, or the floor it counted from, has no numbers");
  }
  /* "About 31" from 10 up, "about 2.8" below, as the extension and the report write it. */
  const about = found.by_chance >= 10 ? Math.round(found.by_chance) : Math.round(found.by_chance * 10) / 10;
  return { close: found.at_or_above_floor, pairs: found.pairs, floor, about, p: found.p, alpha: found.alpha };
}

function block(page, model, doc, pictures, quality, notWoven) {
  const S = STRINGS[page.lang];
  const c = model.counts;
  const asked = (doc.wikithon && doc.wikithon.question) || {};
  const qLang = asked[page.lang] ? page.lang : Object.keys(asked)[0];
  const icon = (name, extra = "") =>
    `<svg class="icon${extra ? ` ${extra}` : ""}" aria-hidden="true" focusable="false"><use href="${page.base}assets/icons.svg#${name}"/></svg>`;
  const known = (lang) => (["id", "jv", "en"].includes(lang) ? lang : "und");
  const smallest = pictures[pictures.length - 1];
  const borderline = model.groups.filter((g) => g.borderline).length;
  const lines = [
    "<!-- loom:start -->",
    "<!-- Written by tools/site_loom.mjs from the engine's synthetic result: change the tool or assets/strings.js, then run it again. -->",
  ];
  if (qLang) lines.push(`<h2 class="loom__title" id="${page.titleId}"><span class="loom__kicker">${esc(S.question)}</span> <q${qLang !== page.lang ? ` lang="${esc(qLang)}"` : ""}>${esc(asked[qLang])}</q></h2>`);
  const chance = chanceOf(doc);
  if (chance) {
    lines.push(
      '<div class="loom__chance" id="loom-chance">',
      `  <p>${esc(S.chance)} ${esc(S.chanceAndQuality(chance, quality))}</p>`,
      "  <details>",
      `    <summary>${esc(S.chanceMore)}</summary>`,
      `    <p>${esc(S.chanceNumbers(chance))} <a href="#ev-synthetic">${esc(S.chanceLink)}</a></p>`,
      "  </details>",
      "</div>");
  }
  lines.push(
    '<figure class="loom" id="wikithon" data-loom>',
    "  <div class=\"loom__stage\" data-loom-stage>",
    "    <picture>",
    ...pictures.slice(0, -1).map((p) => `      <source media="${MEDIA[p.rows]}" srcset="${page.base}assets/woven/${p.name}">`),
    `      <img class="loom__static" src="${page.base}assets/woven/${smallest.name}" width="${smallest.width}" height="${smallest.height}" alt="${esc(S.art(c))}" aria-describedby="loom-received loom-grouped">`,
    "    </picture>",
    "  </div>",
    "  <figcaption class=\"legend\">",
    `    <p>${esc(S.legendLead)}</p>`,
    "    <ul class=\"legend__langs\">",
    ...c.byLang.map(([lang, n]) => `      <li>${icon(`swatch-${known(lang)}`, `icon--${known(lang)}`)}${esc(S.langName(lang))} <b>${esc(S.num(n))}</b></li>`),
    "    </ul>",
    "    <ul class=\"legend__marks\">",
    `      <li>${icon("knot")}${esc(S.legendKnot)} <b>${esc(S.num(c.groups))}</b></li>`,
    ...(borderline ? [`      <li>${icon("borderline")}${esc(S.legendBorderline)} <b>${esc(S.num(borderline))}</b></li>`] : []),
    ...(c.unique ? [`      <li>${icon("single")}${esc(S.legendSingle)} <b>${esc(S.num(c.unique))}</b></li>`] : []),
    "    </ul>",
    ...(notWoven.length ? [`    <p class="legend__note">${notWovenNote(S, page, notWoven)}</p>`] : []),
    "  </figcaption>",
    "</figure>",
    "<div class=\"summary\" id=\"loom-summary\">",
    `  <p id="loom-received">${esc(S.received(c))}</p>`,
    `  <p id="loom-grouped">${esc(S.grouped(c))}</p>`,
    `  <p id="loom-quality">${esc(S.quality(quality))} <a href="#ev-synthetic">${esc(S.qualityMore)}</a></p>`,
    "  <details>",
    `    <summary>${esc(S.groupsTitle(c))}</summary>`,
    "    <ol>",
    ...model.groups.map((g) => `      <li id="grp-${esc(g.id)}">${inLang(g.name.text, g.name.lang, page.lang)}${g.borderline ? ` <span class="tag">${esc(S.borderline)}</span>` : ""}: ${esc(S.groupSize(g))}. ${esc(S.readGroup)} ${readLinks(page, g)}.${borderlineNote(S, g)}</li>`),
    "    </ol>",
    ...(c.unique ? [`    <p>${esc(S.uniqueLine(c))}</p>`] : []),
    "  </details>",
    "</div>",
    "<!-- loom:end -->");
  return lines.map((line) => `      ${line}`).join("\n");
}

/* Why the loom has no proposal in these languages, with a link to the roadmap, and a link to the evaluation, which measures them. */
function notWovenNote(S, page, codes) {
  const [before, roadmap, after] = S.notWoven(codes);
  return `${esc(before)}<a href="${esc(S.roadmap)}">${esc(roadmap)}</a>${esc(after)} <a href="#${esc(page.evaluationId)}">${esc(S.notWovenMore(codes))}</a>`;
}

/* What to check in a group that the engine marked as borderline, in the extension's words. */
function borderlineNote(S, g) {
  if (!g.borderline) return "";
  return `<p><b>${esc(S.borderlineTerm)}</b> ${esc(S.borderlineWhat[g.borderline])} ${esc(S.borderlineHint)}</p>`;
}

function main() {
  const doc = JSON.parse(read("site/data/synthetic.clusters.json"));
  const evaluation = JSON.parse(read("site/data/evaluation.json"));
  const proposals = proposalsFrom(read("data/synthetic/responses.jsonl"), doc);
  const values = tokens(read("site/assets/tokens.css"));
  const style = pictureStyle(read("site/assets/site.css"), values);
  const outputs = new Map([["site/data/synthetic.proposals.json", proposalsFile(proposals)]]);

  for (const page of PAGES) {
    const model = buildModel(doc, proposals, page.lang);
    if (!model.threads.length) throw new Error("the result has no proposals to weave");
    const pictures = FRAMES.map((frame) => {
      const geo = layout(model, WIDTHS[frame.rows]);
      const name = `${page.lang}-${frame.rows}.svg`;
      outputs.set(`site/assets/woven/${name}`, picture(model, geo, page.lang, style));
      return { name, rows: frame.rows, width: geo.width, height: geo.height };
    });
    const html = read(page.file);
    const start = html.indexOf("      <!-- loom:start -->");
    const endMark = "<!-- loom:end -->";
    const end = html.indexOf(endMark, start);
    if (start < 0 || end < 0) throw new Error(`${page.file} has no loom markers`);
    const quality = qualityOf(evaluation, model.counts);
    const notWoven = notWovenOf(evaluation, model.counts);
    outputs.set(page.file, html.slice(0, start) + block(page, model, doc, pictures, quality, notWoven) + html.slice(end + endMark.length));
  }

  const stale = [];
  for (const [path, content] of outputs) {
    const now = existsSync(at(path)) ? readFileSync(at(path), "utf8") : null;
    if (now === content) continue;
    if (CHECK) {
      stale.push(path);
    } else {
      mkdirSync(dirname(at(path)), { recursive: true });
      writeFileSync(at(path), content);
      console.log(`wrote ${relative(ROOT, at(path))}`);
    }
  }
  if (CHECK && stale.length) {
    console.error(`Out of date: ${stale.join(", ")}.\nRun node tools/site_loom.mjs and commit what it writes.`);
    return 1;
  }
  if (CHECK) console.log("The loom's static picture, summary and excerpts are up to date.");
  return 0;
}

process.exitCode = main();
