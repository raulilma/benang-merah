/*
  Check, on a changed copy of the synthetic data, that the site's pages quote
  no proposal that may not be quoted (site/assets/quoting.js), wherever
  it would show: the loom's and the lens's cards, the proposal reader, the
  design sketches, and the loom's data file.

  The copy is made in a temporary folder and deleted at the end, so nothing of
  it is ever committed. It takes seven proposals that the real result quotes
  freely and changes one thing about each, so that one rule at a time keeps
  each back:

  - a representative is flagged personal_data, a member that no excerpt
    quotes is flagged link (or a representative of the fifth group, when
    every such member is flagged already), a unique voice is flagged
    needs_care, a representative is flagged unscreened_script, and a
    representative of the sixth group is flagged too_long, each with its quote
    left unmasked, so only the flag keeps it back;
  - the quote of a representative is masked, with no flag;
  - a representative is opted out after the result was made: it leaves the
    proposals, while the result still places and quotes it.

  The changed result also gives each of the first six a dictionary gloss,
  which the engine itself would not, so the reader's reading aids are checked
  too. The repository's own tools then write the loom's data, the language
  lens, the proposal reader and the sketches into the copy, from the changed
  data, and the check reads what they wrote: the words and glosses of the
  first six appear nowhere, and the reader shows a note and the id of each.
  For the last, the loom's tool and the reader's tool both refuse proposals
  that leave out one the result places.

  Then the pages are opened in a headless Chromium with the loom's data as it
  was before the change, with the words of all seven but the opted out one,
  as a page pointed at a newer result might find it, so only the rule keeps
  the words back. The cards of the loom and of the lens show each of the
  seven with its id and a note instead of its words. A proposal that may be
  quoted, also given a gloss, still shows its words on both cards and its
  gloss in the reader, so the check can fail.

  Usage, from tools/site-check: npm ci, then npm run quoting. The exit status
  is 1 when a check fails and 2 when it cannot run. CHROMIUM_PATH works as for
  npm run check.
*/

import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { extname, join, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { STRINGS } from "../../site/assets/strings.js";
import { READER } from "../../site/assets/reader-strings.js";

const REPO = fileURLToPath(new URL("../../", import.meta.url));
const TOOLS = ["site_loom.mjs", "site_lens.mjs", "site_reader.mjs", "site_how.mjs"];
const PAGES = [
  { lang: "id", path: "/", file: "site/index.html" },
  { lang: "en", path: "/en/", file: "site/en/index.html" },
];
/* The copy is served from this made-up origin, from the temporary folder, so nothing listens on a port. */
const ORIGIN = "http://quoting.test";
const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".svg": "image/svg+xml",
};

const list = (x) => (Array.isArray(x) ? x : []);
const short = (id) => String(id).replace(/^[A-Za-z]+:/, "");
const plain = (text) => String(text || "").replace(/\s+/g, " ").trim();
const ENTITIES = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'" };
/* What a page says, as plain text in one line, so a quote is found however the tools escape or wrap it. */
const flat = (html) => plain(html.replace(/&(?:amp|lt|gt|quot|#39);/g, (e) => ENTITIES[e]));
/* The dictionary gloss the changed result gives a proposal kept back, and the one it gives the proposal that may be quoted. */
const KEPT_GLOSS = (n) => `tahanglosa${n}`;
const FREE_GLOSS = "bolehglosa";
const NATIONAL = ["id", "en"];

/* A few pieces of a proposal's words, long enough that finding one means it is quoted. */
function probes(record) {
  const out = [];
  for (const text of Object.values(record.text || {})) {
    const words = plain(text);
    for (const at of [0, 40, 90]) if (words.length >= at + 24) out.push(words.slice(at, at + 24));
  }
  return out;
}

/*
  Seven proposals the real result quotes freely, picked by the same rules on
  any result, and one to compare with. Each is on the lens, and shares none
  of the pieces looked for with another proposal, such as a duplicate of it.
*/
function choose(doc, records, points) {
  const flagged = new Set(list(doc.flags).map((f) => f.response_id));
  const texts = [...records.values()].map((r) => [r.id, Object.values(r.text || {}).map(plain).join(" ")]);
  const alone = (id) => probes(records.get(id)).every((probe) => texts.every(([other, text]) => other === id || !text.includes(probe)));
  const free = (id) => !flagged.has(id) && points.has(id) && records.has(id) && probes(records.get(id)).length > 0 && alone(id);
  const reps = (g) => list(g.representatives).map((r) => r.response_id).filter(free);
  const others = (g) => list(g.members).filter((id) => free(id) && !list(g.representatives).some((r) => r.response_id === id));
  const unique = list(doc.unique).filter((u) => free(u.response_id));
  const groups = list(doc.groups);
  const picked = {
    personal_data: reps(groups[0] || {})[0],
    link: groups.flatMap(others)[0] || reps(groups[4] || {})[0],
    needs_care: unique[0] && unique[0].response_id,
    unscreened_script: reps(groups[1] || {})[0],
    too_long: reps(groups[5] || {})[0],
    masked: reps(groups[2] || {})[0],
    opted_out: reps(groups[3] || {})[0],
  };
  /* A local language, as the proposals the reader glosses are. */
  const local = unique.slice(1).find((u) => !NATIONAL.includes(u.lang));
  const control = local && local.response_id;
  const ids = [...Object.values(picked), control];
  if (ids.some((id) => !id) || new Set(ids).size !== ids.length) {
    throw new Error("the synthetic result has too few proposals of the kinds this check changes");
  }
  return { picked, control };
}

/*
  The changed result: five flags, a mask, and a gloss for each of those six
  and for the proposal that may be quoted. The opted out proposal stays in it,
  as in a result made before the author opted out.
*/
function change(doc, picked, control) {
  const out = JSON.parse(JSON.stringify(doc));
  for (const reason of ["personal_data", "link", "needs_care", "unscreened_script", "too_long"]) {
    const id = picked[reason];
    let flag = out.flags.find((f) => f.response_id === id);
    if (!flag) {
      flag = { response_id: id, reasons: [] };
      out.flags.push(flag);
      out.summary.responses_flagged += 1;
    }
    flag.reasons.push(reason);
    flag.detail = "Changed for a test of the site.";
  }
  const quotes = [...out.groups.flatMap((g) => g.representatives), ...out.unique];
  quotes.find((q) => q.response_id === picked.masked).masked = true;
  out.glosses = out.glosses || {};
  kept(picked).forEach(([, id], n) => {
    out.glosses[id] = { lang: "id", text: `${KEPT_GLOSS(n)}: ${KEPT_GLOSS(n)}`, source: "dictionary" };
  });
  out.glosses[control] = { lang: "id", text: `${FREE_GLOSS}: ${FREE_GLOSS}`, source: "dictionary" };
  return out;
}

/* The six kinds the result itself keeps back, without the opted out one. */
const kept = (picked) => Object.entries(picked).filter(([kind]) => kind !== "opted_out");

function run(root, tool) {
  return spawnSync(process.execPath, [join(root, "tools", tool)], { cwd: root, encoding: "utf8" });
}

/* The reader's view of one proposal, as plain text. */
function readerView(html, R, id) {
  const anchor = `${R.prefix}${short(id).replace(/[^A-Za-z0-9_-]/g, "-")}`;
  const start = html.indexOf(`<article class="reader-view" id="${anchor}">`);
  return start < 0 ? "" : flat(html.slice(start, html.indexOf("</article>", start)));
}

/* What the tools wrote from the changed copy: no words or glosses of the six kept back, a note and the id of each. */
function checkWritten(root, picked, control, records, problems) {
  const data = JSON.parse(readFileSync(join(root, "site/data/synthetic.proposals.json"), "utf8")).proposals;
  for (const [kind, id] of kept(picked)) {
    if (!data[id] || data[id].words !== "") problems.push(`${kind}: the loom's data has words of ${short(id)}`);
  }
  for (const page of PAGES) {
    const html = readFileSync(join(root, page.file), "utf8");
    const text = flat(html);
    const R = READER[page.lang];
    kept(picked).forEach(([kind, id], n) => {
      for (const probe of probes(records.get(id))) {
        if (text.includes(probe)) problems.push(`${kind}: ${page.path} quotes ${short(id)} ("${probe}")`);
      }
      if (text.includes(KEPT_GLOSS(n))) problems.push(`${kind}: ${page.path} shows the gloss of ${short(id)}`);
      const view = readerView(html, R, id);
      if (!view.includes(R.heading(short(id))) || !view.includes(R.screened)) {
        problems.push(`${kind}: the reader on ${page.path} does not show ${short(id)} with its id and a note`);
      }
    });
    if (!readerView(html, R, control).includes(FREE_GLOSS)) problems.push(`the reader on ${page.path} does not show the gloss of ${short(control)}, which may be quoted`);
  }
}

/* The copy, served to a page from the temporary folder; anything from another origin is refused. */
async function serve(context, site) {
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== ORIGIN) return route.abort("blockedbyclient");
    const path = decodeURIComponent(url.pathname).replace(/\/$/, "/index.html");
    const file = join(site, ...path.split("/"));
    if (!file.startsWith(site + sep)) return route.fulfill({ status: 404, body: "" });
    let body;
    try {
      body = readFileSync(file);
    } catch {
      return route.fulfill({ status: 404, body: "" });
    }
    return route.fulfill({ status: 200, contentType: TYPES[extname(file)] || "application/octet-stream", body });
  });
}

/* The text of a card after the key of one proposal takes the focus. */
async function card(page, part, id) {
  const key = page.locator(`[data-${part}] .${part}-key[aria-label^="${short(id)},"]`);
  if ((await key.count()) !== 1) return null;
  await key.focus();
  const box = page.locator(`#${part}-card`);
  await box.waitFor({ state: "visible", timeout: 5000 });
  return (await box.textContent()) || "";
}

async function checkCards(root, picked, control, records, problems) {
  const book = JSON.parse(readFileSync(join(root, "site/data/synthetic.proposals.json"), "utf8")).proposals;
  const shown = plain(book[control].words).slice(0, 24);
  const executablePath = process.env.CHROMIUM_PATH || undefined;
  let browser;
  try {
    browser = await chromium.launch({ executablePath });
  } catch (error) {
    throw new Error(`could not start Chromium: ${error.message.split("\n")[0]}`);
  }
  try {
    for (const page of PAGES) {
      const S = STRINGS[page.lang];
      const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: "reduce" });
      await serve(context, join(root, "site"));
      const tab = await context.newPage();
      const errors = [];
      tab.on("console", (message) => message.type() === "error" && errors.push(message.text()));
      tab.on("pageerror", (error) => errors.push(error.message));
      await tab.goto(ORIGIN + page.path, { waitUntil: "networkidle" });
      await tab.locator("[data-loom] .loom-key:not(.loom-key--knot)").first().waitFor({ state: "attached", timeout: 10000 });
      await tab.locator("[data-lens] .lens-key").first().waitFor({ state: "attached", timeout: 10000 });
      for (const part of ["loom", "lens"]) {
        for (const [kind, id] of Object.entries(picked)) {
          const text = await card(tab, part, id);
          const note = kind === "opted_out" ? S.noWords : S.notQuoted;
          if (text === null) problems.push(`${kind}: no ${part} key for ${short(id)} on ${page.path}`);
          else if (!text.includes(short(id)) || !text.includes(note)) problems.push(`${kind}: the ${part} card for ${short(id)} on ${page.path} lacks its id or the note`);
          for (const probe of text === null ? [] : probes(records.get(id))) {
            if (text.includes(probe)) problems.push(`${kind}: the ${part} card on ${page.path} quotes ${short(id)} ("${probe}")`);
          }
        }
        const text = (await card(tab, part, control)) || "";
        if (!shown || !text.includes(shown)) problems.push(`the ${part} card on ${page.path} does not quote ${short(control)}, which may be quoted`);
      }
      for (const error of errors) problems.push(`${page.path}: console or page error: ${error}`);
      await context.close();
    }
  } finally {
    await browser.close();
  }
}

function report(problems) {
  for (const problem of problems) console.log(`FAIL  ${problem}`);
  console.log(`\n${problems.length} problems: a proposal that may not be quoted is quoted, or its note is missing.`);
  return 1;
}

async function main() {
  const root = mkdtempSync(join(tmpdir(), "benang-merah-quoting-"));
  try {
    cpSync(join(REPO, "site"), join(root, "site"), { recursive: true });
    cpSync(join(REPO, "data/synthetic"), join(root, "data/synthetic"), { recursive: true });
    /* The screenshots site_how.mjs keeps a copy of in site/assets. */
    cpSync(join(REPO, "docs/img"), join(root, "docs/img"), { recursive: true });
    mkdirSync(join(root, "tools"));
    for (const tool of TOOLS) cpSync(join(REPO, "tools", tool), join(root, "tools", tool));

    const result = join(root, "site/data/synthetic.clusters.json");
    const responses = join(root, "data/synthetic/responses.jsonl");
    const doc = JSON.parse(readFileSync(result, "utf8"));
    const lines = readFileSync(responses, "utf8").split("\n").filter((line) => line.trim());
    const records = new Map(lines.map((line) => JSON.parse(line)).map((r) => [r.id, r]));
    const layout = JSON.parse(readFileSync(join(root, "site/data/layout.json"), "utf8"));
    const points = new Set(list(layout.synthetic && layout.synthetic.points).map((p) => p.id));
    const { picked, control } = choose(doc, records, points);
    console.log(`Changed copy in ${root}:`);
    for (const [kind, id] of Object.entries(picked)) console.log(`  ${kind.padEnd(17)} ${short(id)}`);
    console.log(`  ${"may be quoted".padEnd(17)} ${short(control)}\n`);

    writeFileSync(result, `${JSON.stringify(change(doc, picked, control), null, 2)}\n`);
    const problems = [];
    for (const tool of TOOLS) {
      const done = run(root, tool);
      const said = `${done.stderr}\n${done.stdout}`.split("\n").find((line) => /^\w*Error\b/.test(line)) || `status ${done.status}`;
      if (done.status !== 0) problems.push(`${tool} stopped on the changed copy: ${said}`);
    }
    if (problems.length) return report(problems);
    checkWritten(root, picked, control, records, problems);

    /* The opted out proposal leaves the proposals; the result still places it. Both tools refuse that pair. */
    const loomData = join(root, "site/data/synthetic.proposals.json");
    const written = [loomData, ...PAGES.map((page) => join(root, page.file))];
    const before = written.map((file) => readFileSync(file, "utf8"));
    writeFileSync(responses, `${lines.filter((line) => JSON.parse(line).id !== picked.opted_out).join("\n")}\n`);
    for (const tool of ["site_loom.mjs", "site_reader.mjs"]) {
      if (run(root, tool).status === 0) problems.push(`opted_out: ${tool} wrote from proposals that leave out one the result places`);
    }
    if (written.some((file, i) => readFileSync(file, "utf8") !== before[i])) problems.push("opted_out: a tool changed what it writes although it refused the data");

    /* The loom's data from before the change: the words of every proposal picked, but the opted out one. */
    const book = JSON.parse(readFileSync(join(REPO, "site/data/synthetic.proposals.json"), "utf8"));
    if (kept(picked).some(([, id]) => !(book.proposals[id] && book.proposals[id].words))) {
      throw new Error("the loom's data in the repository has no words for a proposal this check picked");
    }
    delete book.proposals[picked.opted_out];
    writeFileSync(loomData, `${JSON.stringify(book, null, 2)}\n`);

    await checkCards(root, picked, control, records, problems);
    if (problems.length) return report(problems);
    console.log("No proposal that may not be quoted is quoted: the loom's and the lens's cards and the reader show its id and a note instead, and the sketches and the loom's data leave it out.");
    return 0;
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

main().then(
  (status) => {
    process.exitCode = status;
  },
  (error) => {
    console.error(`quoting check could not run: ${error.message}`);
    process.exitCode = 2;
  });
