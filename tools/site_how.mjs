/*
  Write two sections into both pages, so they read without JavaScript:
  How it works between the proposal reader and the evaluation, between the
  how:start and how:end markers, and Design questions after the limitations,
  between probes:start and probes:end.

  - How it works: the path of one synthetic proposal from the wiki, through
    the export, the engine on the organisation's own server and the result
    page, to the curators, with the youth panel over every change. Each step
    has an original drawing on the proposal's thread, names the code that
    does it and links to its docs.
  - Design questions: two sketches that are not built, one for contributors
    and one for juries, drawn on the engine's synthetic result, each with the
    questions young people would answer before anything is built and what is
    not known yet.

  Step 5 shows the extension as a curator sees it: a screenshot the
  extension's CI takes into docs/img, copied to site/assets because Pages
  publishes only site/, and loaded only when the reader comes near it, so
  the first load stays light. This tool makes the copy, and with --check
  fails when the copy and docs/img differ.

  The texts are in site/assets/how-strings.js. The sketches take their
  proposals, groups and counts from site/data/synthetic.clusters.json, and
  the thread of the diagram is the proposal the contributor sketch shows, so
  both stay in step with the result: "your proposal" is a proposal of the
  largest group written in a local language, with its author's own
  Indonesian version where one exists; the jury sketch shows the three
  largest groups, each with one proposal in its original words first. Only
  proposals that may be quoted (site/assets/quoting.js) are shown.

  Usage, from the repository root: node tools/site_how.mjs
  With --check it writes nothing and exits with status 1 when a page is out
  of date, which is what CI runs.
*/

import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { LANGS, borderlineOf, excerpt, labelOf, nameOf, shortId } from "../site/assets/weave.js";
import { mayQuote } from "../site/assets/quoting.js";
import { STRINGS } from "../site/assets/strings.js";
import { HOW } from "../site/assets/how-strings.js";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const at = (...parts) => join(ROOT, ...parts);
const CHECK = process.argv.includes("--check");
const PAGES = [
  { lang: "id", file: "site/index.html", assets: "assets/" },
  { lang: "en", file: "site/en/index.html", assets: "../assets/" },
];
/* Each section's markers in the pages, and what writes it. */
const PARTS = [
  { name: "how", start: "<!-- how:start -->", end: "<!-- how:end -->", write: howSection },
  { name: "probes", start: "<!-- probes:start -->", end: "<!-- probes:end -->", write: probesSection },
];
const REPO = "https://github.com/raulilma/benang-merah/blob/main/";
const ISSUES = "https://github.com/raulilma/benang-merah/issues/";
/* The languages proposals are written in that are neither the national language nor English. */
const NATIONAL = ["id", "en"];
/* How many groups the jury sketch shows, and how many other ideas the contributor sketch offers. */
const JURY_GROUPS = 3;
const OTHER_IDEAS = 2;

const read = (path) => readFileSync(at(path), "utf8");
const esc = (s) =>
  String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const href = (url) => (url.startsWith("repo:") ? REPO + url.slice(5) : url.startsWith("issue:") ? ISSUES + url.slice(6) : url);

/*
  A long code name may break on a phone, so it gets a clean place to: after
  the prefix of a setting ($wgBenangMerah) and after the namespace of a page
  (BenangMerah:). A browser breaks it anywhere only if a part is still too wide.
*/
const breakable = (code) => code.replace(/(\$wgBenangMerah|BenangMerah:)(?=\S)/g, "$1<wbr>");

/* Escape a text, then turn `code` into <code> and [text](url) into a link. */
function inline(text) {
  return esc(text)
    .replace(/`([^`]+)`/g, (_, code) => `<code>${breakable(code)}</code>`)
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, words, url) => `<a href="${esc(href(url))}">${words}</a>`);
}

/* The width and height of a PNG, from its header, so the page keeps room for a picture before it loads. */
function pngSize(path) {
  const bytes = readFileSync(at(path));
  if (bytes.toString("latin1", 1, 4) !== "PNG" || bytes.toString("latin1", 12, 16) !== "IHDR") throw new Error(`${path} is not a PNG`);
  return { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) };
}

/* A screenshot in a step, with its caption and a link to it at full size. */
function shot(page, picture) {
  const src = `${page.assets}${picture.file}`;
  const { width, height } = pngSize(`docs/img/${picture.file}`);
  return [
    `            <figure class="how-shot" id="${esc(picture.anchor)}">`,
    `              <img src="${esc(src)}" width="${width}" height="${height}" alt="${esc(picture.alt)}" loading="lazy" decoding="async">`,
    `              <figcaption>${inline(picture.caption)} <a href="${esc(src)}">${esc(picture.open)}</a>.</figcaption>`,
    "            </figure>",
  ];
}

/* A language's dye and pattern: the loom knows Indonesian, Javanese and English, and keeps one undyed thread for the rest. */
const dyeOf = (lang) => (LANGS.includes(lang) ? lang : "und");
const isLocal = (r) => r && typeof r.lang === "string" && !NATIONAL.includes(r.lang);
const hasAuthorVersion = (r) => r.gloss && r.gloss.source === "author" && r.gloss.text;

/* A group's languages, Indonesian, Javanese and English first, then the rest by size. */
function mixOf(group) {
  const entries = Object.entries(group.languages || {}).filter(([, n]) => n > 0);
  const rank = (code) => (LANGS.includes(code) ? LANGS.indexOf(code) : LANGS.length);
  return entries.sort((a, b) => rank(a[0]) - rank(b[0]) || b[1] - a[1]);
}

/* What the sketches and the diagram show, read from the engine's result. */
function select(doc) {
  const shown = (g) => (g.representatives || []).filter((r) => mayQuote(doc, r.response_id));
  const groups = (doc.groups || []).filter((g) => shown(g).length && (g.curation || {}).status !== "merged");
  if (groups.length < JURY_GROUPS) throw new Error(`the synthetic result has ${groups.length} groups with proposals to show; the sketches need ${JURY_GROUPS}`);
  const prefer = (reps) => reps.find((r) => isLocal(r) && hasAuthorVersion(r)) || reps.find(isLocal) || reps[0];
  const home = groups[0];
  const yours = prefer(shown(home));
  const others = groups.slice(1, 1 + OTHER_IDEAS).map((group) => ({
    group,
    rep: shown(group).find((r) => r.lang !== yours.lang) || shown(group)[0],
  }));
  const jury = groups.slice(0, JURY_GROUPS).map((group) => ({ group, rep: prefer(shown(group)) }));
  const unique = (doc.summary || {}).responses_unique ?? (doc.unique || []).length;
  return { yours, home, others, jury, unique, question: (doc.wikithon || {}).question || {} };
}

/* ---------- The drawings ---------- */

/*
  The six stations of the path, each on a 64 by 64 grid, in the line work of
  the project's icons. hs-lang is the thread of the proposal the diagram
  follows, in its language's dye and pattern; hs-a and hs-b are two threads in
  other languages; the red parts are knots and links, as on the loom.
*/
const STATIONS = [
  /* 1. A wiki page, and the proposal's words leaving it as a thread */
  '<circle class="hs-disc" cx="32" cy="32" r="30"/>' +
    '<path class="hs-lang" d="M25 37h7v25"/>' +
    '<path class="hs-ink hs-page" d="M20 12h16l7 7v29H20z"/>' +
    '<path class="hs-ink" d="M36 12v7h7"/>' +
    '<path class="hs-soft" d="M25 24h10M25 30h13"/>' +
    '<path class="hs-lang" d="M25 37h7v11"/>',
  /* 2. The export: the proposal passes; a thread without its author's yes stops at the rim and stays on the wiki */
  '<circle class="hs-disc" cx="32" cy="32" r="30"/>' +
    '<path class="hs-lang" d="M32 2v60"/>' +
    '<path class="hs-a" d="M17 6c0 4 1 7 1 10"/>' +
    '<circle class="hs-stop" cx="18" cy="17.5" r="2.4"/>' +
    '<path class="hs-ink hs-page" d="M14 23h36l-12 13v9H26v-9z"/>' +
    '<path class="hs-lang" d="M32 23v22"/>',
  /* 3. The engine: three threads in three languages, tied by the red knot of a group */
  '<rect class="hs-disc hs-disc--server" x="3" y="3" width="58" height="58" rx="11"/>' +
    '<path class="hs-a" d="M17 9c0 10 9 12 9 23s-9 13-9 23"/>' +
    '<path class="hs-b" d="M47 9c0 10-9 12-9 23s9 13 9 23"/>' +
    '<path class="hs-lang" d="M32 3v58"/>' +
    '<rect class="hs-knot" x="23" y="27" width="18" height="10" rx="2.5"/>',
  /* 4. The result page: it points to the proposal with a red link instead of holding its words */
  '<circle class="hs-disc" cx="32" cy="32" r="30"/>' +
    '<path class="hs-lang" d="M32 2v60"/>' +
    '<path class="hs-ink hs-page" d="M8 17h12l5 5v25H8z"/>' +
    '<path class="hs-ink" d="M20 17v5h5"/>' +
    '<path class="hs-soft" d="M12 28h8M12 34h6"/>' +
    '<path class="hs-red" d="M12 41h5l12-8"/>' +
    '<path class="hs-red" d="M24.5 32.5L29 33l-1.3 4.3"/>',
  /* 5. Curation: a smaller group merged into the knot, and its tag renamed with a pencil */
  '<circle class="hs-disc" cx="32" cy="32" r="30"/>' +
    '<path class="hs-lang" d="M32 2v24"/>' +
    '<path class="hs-red" d="M47 16c-2 5-6 8-10 10"/>' +
    '<rect class="hs-knot" x="43" y="10" width="9" height="6" rx="1.5"/>' +
    '<rect class="hs-knot" x="24" y="24" width="16" height="9" rx="2.5"/>' +
    '<path class="hs-ink" d="M32 33v5"/>' +
    '<path class="hs-ink hs-page" d="M22 38h20v12H22z"/>' +
    '<path class="hs-soft" d="M26 44h12"/>' +
    '<path class="hs-ink" d="M40 55l9.5-9.5 3 3L43 58h-3z"/>',
  /* 6. The youth panel, drawn dashed because it has not formed yet, at a barrier a change cannot pass without it */
  '<circle class="hs-disc hs-disc--open" cx="32" cy="32" r="30"/>' +
    '<circle class="hs-ink hs-dash" cx="20" cy="22" r="4.2"/>' +
    '<circle class="hs-ink hs-dash" cx="32" cy="18" r="4.2"/>' +
    '<circle class="hs-ink hs-dash" cx="44" cy="22" r="4.2"/>' +
    '<path class="hs-ink hs-dash" d="M12.5 36c0-4.5 3.4-7.5 7.5-7.5s7.5 3 7.5 7.5M24.5 32c0-4.5 3.4-7.5 7.5-7.5s7.5 3 7.5 7.5M36.5 36c0-4.5 3.4-7.5 7.5-7.5s7.5 3 7.5 7.5"/>' +
    '<path class="hs-bar" d="M13 45h38"/>' +
    '<path class="hs-ink" d="M18 41v12M46 41v12"/>',
];

/* The pencil that marks a sketch, and the two marks at the server's edge: in once, and nothing out. */
const PENCIL = '<svg class="sk-pencil" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4.5 19.5l1-4.25L15.75 5a2 2 0 0 1 2.83 0l.42.42a2 2 0 0 1 0 2.83L8.75 18.5z"/><path d="M14 6.75l3.25 3.25"/></svg>';
const GATE_IN = '<svg class="how-gate__mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 3v13M7 11.5l5 5 5-5"/><path class="how-gate__edge" d="M3.5 20.5h17"/></svg>';
const GATE_OUT = '<svg class="how-gate__mark" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path class="how-gate__edge" d="M3.5 3.5h17"/><path d="M12 20V8M7 12.5l5-5 5 5"/><path class="how-gate__no" d="M5 21L19 7"/></svg>';

/* One short thread per proposal of a group, dyed and patterned by language, tied by a red knot. */
function miniKnot(group) {
  const threads = [];
  for (const [code, n] of mixOf(group)) for (let i = 0; i < n; i += 1) threads.push(dyeOf(code));
  const step = 6;
  const width = threads.length * step;
  const lines = threads.map((dye, i) => `<path class="sk-t sk-t--${dye}" d="M${i * step + 3} 2v20"/>`).join("");
  return `<svg class="sk-knot" width="${width}" height="24" viewBox="0 0 ${width} 24" aria-hidden="true" focusable="false">${lines}<rect class="sk-knot__tie" x="0.5" y="9" width="${width - 1}" height="6" rx="1.5"/></svg>`;
}

/* ---------- The markup ---------- */

function quote(text, max) {
  const cut = excerpt(text, max);
  return `“${cut.words}${cut.cut ? "…" : ""}”`;
}

function swatch(page, lang) {
  const dye = dyeOf(lang);
  return `<svg class="icon icon--${dye}" aria-hidden="true" focusable="false"><use href="${page.assets}icons.svg#swatch-${dye}"/></svg>`;
}

function icon(page, name) {
  return `<svg class="icon" aria-hidden="true" focusable="false"><use href="${page.assets}icons.svg#${name}"/></svg>`;
}

/*
  A group's name: its label, or without one its plain name, as the extension
  shows it until a curator names the group. Marked with its own language when
  that is not the page's, and followed by the extension's borderline mark when
  the engine marked the group so: a hint about the grouping only.
*/
function label(page, group) {
  const name = nameOf(group, page.lang);
  const mark = borderlineOf(group) ? ` <span class="tag">${esc(STRINGS[page.lang].borderline)}</span>` : "";
  return (name.lang && name.lang !== page.lang ? `<span lang="${esc(name.lang)}">${esc(name.text)}</span>` : esc(name.text)) + mark;
}

/* Whether the engine suggested a label for the group, which the sketches tag as its suggestion. */
const labelled = (page, group) => labelOf(group.label, page.lang) !== null;

const langAttr = (page, lang) => (lang && lang !== page.lang && lang !== "und" ? ` lang="${esc(lang)}"` : "");

function howSection(page, pick) {
  const T = HOW[page.lang].how;
  const S = STRINGS[page.lang];
  const dye = dyeOf(pick.yours.lang);
  const others = LANGS.filter((code) => code !== dye).slice(0, 2);
  const lines = [
    `<section class="how" id="${T.anchor}" aria-labelledby="how-title">`,
    '  <div class="wrap">',
    `    <h2 class="how__title" id="how-title"><span class="how__kicker">${esc(T.kicker)}</span> ${esc(T.title)}</h2>`,
    `    <p class="how__lede">${inline(T.lede)}</p>`,
    `    <figure class="how-map how-map--${dye} how-map--a-${others[0]} how-map--b-${others[1]}">`,
    '      <ol class="how-path">',
  ];
  let zone = "";
  const onPath = T.steps.map((step) => step.zone !== "rules");
  const lastOnPath = onPath.lastIndexOf(true);
  T.steps.forEach((step, i) => {
    const first = step.zone !== zone;
    zone = step.zone;
    const classes = ["how-step", `how-step--${step.zone}`];
    if (onPath[i]) classes.push("how-step--path");
    if (onPath[i] && i === onPath.indexOf(true)) classes.push("how-step--start");
    if (i === lastOnPath) classes.push("how-step--end");
    lines.push(`        <li class="${classes.join(" ")}">`);
    if (first) lines.push(`          <p class="how-step__zone">${esc(T.zones[step.zone])}</p>`);
    lines.push(`          <div class="how-step__mark"><svg class="how-station" viewBox="0 0 64 64" aria-hidden="true" focusable="false">${STATIONS[i]}</svg></div>`);
    lines.push('          <div class="how-step__text">');
    lines.push(`            <h3 class="how-step__title"><span class="how-step__n" aria-hidden="true">${i + 1}</span> ${esc(step.title)}</h3>`);
    lines.push(`            <p>${inline(step.body)}</p>`);
    if (step.gate) {
      lines.push('            <ul class="how-gate">');
      lines.push(`              <li>${GATE_IN}<span><b>${esc(step.gate.in[0])}</b> ${inline(step.gate.in[1])}</span></li>`);
      lines.push(`              <li>${GATE_OUT}<span><b>${esc(step.gate.out[0])}</b> ${inline(step.gate.out[1])}</span></li>`);
      lines.push("            </ul>");
    }
    if (step.note) lines.push(`            <p class="how-step__note">${inline(step.note)}</p>`);
    if (step.shot) lines.push(...shot(page, step.shot));
    lines.push("          </div>");
    lines.push('          <div class="how-step__code">');
    lines.push(`            <p><b>${esc(T.codeLead)}</b> ${inline(step.code)}</p>`);
    const docs = step.docs.map(([words, url]) => `<a href="${esc(href(url))}">${esc(words)}</a>`).join(", ");
    lines.push(`            <p><b>${esc(step.docsLead || T.docsLead)}</b> ${docs}</p>`);
    lines.push("          </div>");
    lines.push("        </li>");
  });
  lines.push("      </ol>");
  lines.push(
    `      <figcaption class="how-map__legend"><span class="how-map__key" aria-hidden="true"><svg class="icon icon--${dye}" focusable="false"><use href="${page.assets}icons.svg#swatch-${dye}"/></svg>${icon(page, "knot")}</span><span>${esc(T.legend(S.langName(pick.yours.lang), T.patterns[dye]))} ${esc(T.drawings)}</span></figcaption>`,
  );
  lines.push("    </figure>");
  lines.push("  </div>");
  lines.push("</section>");
  return lines;
}

function sketchButton(P, words) {
  return `<span class="sk-btn"><span class="how-vh">${esc(P.sketchedButton)} </span>${esc(words)}</span>`;
}

function sketchLink(P, words) {
  return `<span class="sk-link"><span class="how-vh">${esc(P.sketchedLink)} </span>${esc(words)}</span>`;
}

const mark = (n) => `<span class="sk-q" aria-hidden="true">${n}</span>`;

/* A numbered mark on one line with what comes before it, so that it never starts a line alone. */
const kept = (html, n) => `<span class="sk-keep">${html} ${mark(n)}</span>`;

/* Words with a numbered mark after them: only their last word goes with the mark. */
function marked(words, n) {
  const at = words.lastIndexOf(" ") + 1;
  return `${esc(words.slice(0, at))}${kept(esc(words.slice(at)), n)}`;
}

function asks(P, part, idBase) {
  return [
    '          <div class="probe__ask">',
    `            <h4 class="probe__h" id="${idBase}-ask">${esc(P.askTitle)}</h4>`,
    `            <ol class="probe__qs" aria-labelledby="${idBase}-ask">`,
    ...part.questions.map((q) => `              <li>${inline(q)}</li>`),
    "            </ol>",
    `            <h4 class="probe__h" id="${idBase}-unknown">${esc(P.unknownTitle)}</h4>`,
    `            <ul class="probe__unknowns" aria-labelledby="${idBase}-unknown">`,
    ...part.unknowns.map((u) => `              <li>${inline(u)}</li>`),
    "            </ul>",
    "          </div>",
  ];
}

function sheetStart(P) {
  return [
    '            <div class="sketch__sheet">',
    `              <p class="sketch__stamp">${PENCIL}${esc(P.stamp)}</p>`,
  ];
}

function contributorProbe(page, pick) {
  const P = HOW[page.lang].probes;
  const C = P.contributor;
  const S = STRINGS[page.lang];
  const y = pick.yours;
  const count = (g) => esc(P.count(S.num(g.size), S.mix(mixOf(g))));
  const lines = [
    `    <div class="probe" id="${C.anchor}">`,
    '      <div class="probe__head">',
    `        <h3 class="probe__title" id="${C.anchor}-title">${esc(C.title)}</h3>`,
    `        <p class="probe__sub">${esc(C.sub)}</p>`,
    "      </div>",
    '      <div class="probe__body">',
    '        <figure class="sketch">',
    ...sheetStart(P),
    '              <div class="sk-page">',
    `                <p class="sk-head">${esc(C.head)}</p>`,
    `                <p class="sk-meta"><span class="tag">${esc(S.synthetic)}</span><span>${esc(shortId(y.response_id))}</span></p>`,
    `                <p class="sk-lang">${swatch(page, y.lang)}<span>${esc(C.yourWords(S.langName(y.lang)))}</span></p>`,
    `                <blockquote class="sk-words"${langAttr(page, y.lang)}><p>${esc(quote(y.text, 240))}</p></blockquote>`,
    '                <div class="sk-box">',
    `                  <p class="sk-small">${esc(C.putIn)}</p>`,
    `                  <p class="sk-label">${labelled(page, pick.home) ? `${label(page, pick.home)} ${kept(`<span class="tag">${esc(P.labelNote)}</span>`, 3)}` : kept(label(page, pick.home), 3)}</p>`,
    `                  <p class="sk-count">${miniKnot(pick.home)}<span>${count(pick.home)}</span></p>`,
    `                  <p class="sk-ask">${marked(C.ask, 1)}</p>`,
    `                  <p class="sk-btns">${sketchButton(P, C.yes)} ${sketchButton(P, C.no)}</p>`,
    "                </div>",
    `                <p class="sk-head sk-head--minor">${esc(C.others)} ${mark(4)}</p>`,
    '                <ul class="sk-others">',
  ];
  pick.others.forEach(({ group, rep }, i) => {
    lines.push("                  <li>");
    lines.push(`                    <p class="sk-label">${label(page, group)}</p>`);
    lines.push(`                    <p class="sk-count">${miniKnot(group)}<span>${count(group)}</span></p>`);
    lines.push(`                    <p class="sk-snippet"><span class="tag">${esc(S.synthetic)}</span> <span${langAttr(page, rep.lang)}>${esc(quote(rep.text, 90))}</span></p>`);
    lines.push(`                    <p class="sk-btns">${sketchButton(P, C.mine)}${i === 0 ? ` ${mark(2)}` : ""}</p>`);
    lines.push("                  </li>");
  });
  lines.push(
    "                </ul>",
    "              </div>",
    "            </div>",
    `            <figcaption class="sketch__caption" id="${C.anchor}-cap">${inline(C.caption)}</figcaption>`,
    "          </figure>",
    ...asks(P, C, C.anchor),
    "      </div>",
    "    </div>",
  );
  return lines;
}

function juryProbe(page, pick) {
  const P = HOW[page.lang].probes;
  const J = P.jury;
  const S = STRINGS[page.lang];
  const question = pick.question[page.lang] || pick.question.id || "";
  const lines = [
    `    <div class="probe" id="${J.anchor}">`,
    '      <div class="probe__head">',
    `        <h3 class="probe__title" id="${J.anchor}-title">${esc(J.title)}</h3>`,
    `        <p class="probe__sub">${esc(J.sub)}</p>`,
    "      </div>",
    '      <div class="probe__body">',
    '        <figure class="sketch">',
    ...sheetStart(P),
    '              <div class="sk-page">',
    `                <p class="sk-head">${esc(J.head)} ${mark(1)}</p>`,
    `                <p class="sk-small">${esc(J.wikithon)} <q${langAttr(page, pick.question[page.lang] ? page.lang : "id")}>${esc(question)}</q></p>`,
    `                <p class="sk-note">${esc(J.standIn)}</p>`,
    '                <ul class="sk-prios">',
  ];
  pick.jury.forEach(({ group, rep }, i) => {
    const gloss = rep.gloss && rep.gloss.text ? rep.gloss : null;
    lines.push("                  <li>");
    lines.push(`                    <p class="sk-label">${label(page, group)}${labelled(page, group) ? ` <span class="tag">${esc(P.labelNote)}</span>` : ""}</p>`);
    const counted = P.count(S.num(group.size), S.mix(mixOf(group)));
    lines.push(`                    <p class="sk-count">${miniKnot(group)}<span>${i === 0 ? marked(counted, 3) : esc(counted)}</span></p>`);
    lines.push(`                    <p class="sk-lang">${swatch(page, rep.lang)}<span>${esc(J.words(S.langName(rep.lang)))}</span><span class="tag">${esc(S.synthetic)}</span></p>`);
    const room = i === 0 ? 240 : 110;
    lines.push(`                    <blockquote class="sk-words"${langAttr(page, rep.lang)}><p>${esc(quote(rep.text, room))}</p></blockquote>`);
    if (gloss) {
      const aid = gloss.source === "author" ? J.authorVersion : J.dictionary;
      lines.push(`                    <p class="sk-lang sk-lang--aid">${icon(page, "lens")}<span>${i === 0 ? marked(aid, 2) : esc(aid)}</span></p>`);
      lines.push(`                    <blockquote class="sk-aid"${langAttr(page, gloss.lang)}><p>${esc(quote(gloss.text, room))}</p></blockquote>`);
    }
    lines.push(`                    <p>${sketchLink(P, J.readAll(S.num(group.size)))}</p>`);
    lines.push("                  </li>");
  });
  lines.push(
    "                </ul>",
    `                <p class="sk-unique">${icon(page, "single")}<span>${esc(J.unique(S.num(pick.unique)))} ${kept(sketchLink(P, J.readUnique), 4)}</span></p>`,
    "              </div>",
    "            </div>",
    `            <figcaption class="sketch__caption" id="${J.anchor}-cap">${inline(J.caption)}</figcaption>`,
    "          </figure>",
    ...asks(P, J, J.anchor),
    "      </div>",
    "    </div>",
  );
  return lines;
}

function probesSection(page, pick) {
  const P = HOW[page.lang].probes;
  return [
    `<section class="probes" id="${P.anchor}" aria-labelledby="probes-title">`,
    '  <div class="wrap">',
    '    <svg class="how-defs" aria-hidden="true" focusable="false"><filter id="how-rough" x="-2%" y="-2%" width="104%" height="104%"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="5" result="grain"/><feDisplacementMap in="SourceGraphic" in2="grain" scale="2.4" xChannelSelector="R" yChannelSelector="G"/></filter></svg>',
    `    <h2 class="how__title" id="probes-title"><span class="how__kicker">${esc(P.kicker)}</span> ${esc(P.title)}</h2>`,
    '    <div class="how__lede">',
    ...P.lede.map((p) => `      <p>${inline(p)}</p>`),
    "    </div>",
    ...contributorProbe(page, pick),
    ...juryProbe(page, pick),
    `    <p class="probes__closing">${inline(P.closing)}</p>`,
    "  </div>",
    "</section>",
  ];
}

function block(part, page, pick) {
  const lines = [
    part.start,
    "<!-- Written by tools/site_how.mjs from the engine's synthetic result: change the tool or assets/how-strings.js, then run it again. -->",
    ...part.write(page, pick),
    part.end,
  ];
  return lines.map((line) => (line ? `  ${line}` : line)).join("\n");
}

/* Copy each screenshot a step shows from docs/img to site/assets, or, with --check, name the copies that differ. */
function copyShots() {
  const stale = [];
  const files = PAGES.flatMap((page) => HOW[page.lang].how.steps.filter((step) => step.shot).map((step) => step.shot.file));
  for (const file of new Set(files)) {
    const from = `docs/img/${file}`;
    const to = `site/assets/${file}`;
    if (existsSync(at(to)) && readFileSync(at(from)).equals(readFileSync(at(to)))) continue;
    if (CHECK) stale.push(to);
    else {
      copyFileSync(at(from), at(to));
      console.log(`copied ${from} to ${to}`);
    }
  }
  return stale;
}

function main() {
  const doc = JSON.parse(read("site/data/synthetic.clusters.json"));
  const pick = select(doc);
  const stale = copyShots();
  for (const page of PAGES) {
    const html = read(page.file);
    let next = html;
    for (const part of PARTS) {
      const start = next.indexOf(`  ${part.start}`);
      const end = next.indexOf(part.end, start);
      if (start < 0 || end < 0) throw new Error(`${page.file} has no ${part.name} markers`);
      next = next.slice(0, start) + block(part, page, pick) + next.slice(end + part.end.length);
    }
    if (next === html) continue;
    if (CHECK) stale.push(page.file);
    else {
      writeFileSync(at(page.file), next);
      console.log(`wrote ${page.file}`);
    }
  }
  if (CHECK && stale.length) {
    console.error(`Out of date: ${stale.join(", ")}.\nRun node tools/site_how.mjs and commit what it writes.`);
    return 1;
  }
  if (CHECK) console.log("How it works and the design sketches on both pages match the synthetic result, and the screenshots match docs/img.");
  return 0;
}

process.exitCode = main();
