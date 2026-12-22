/*
  Check the demo site in site/ in a headless Chromium, the way a reader meets
  it: its two pages, in Indonesian and English, in light and dark, at 320 and
  1280 px wide, first as loaded and then with every disclosure of the
  interactive parts open and a toggle pressed in each (the language lens
  after centring with its first proposal lit, the proposal reader on the
  closest proposal to the one it shows first, and the first thread of the
  loom in focus, so both cards show). Parts that load only when the reader
  comes near them, like the explorer, are scrolled into view first and
  checked once they are drawn; the explorer is stepped to a sentence with a
  broken thread.
  A run fails when

  - axe-core finds a violation of WCAG 2.0, 2.1 or 2.2 at level A or AA,
  - text has less contrast than WCAG AA asks for: 4.5:1, or 3:1 for large
    text (24 px, or 18.66 px bold),
  - the page logs a console error or throws an error,
  - the page requests anything from outside the site,
  - the page is wider than the window, so it scrolls sideways, also at
    320 px with the browser's text size set to 150%, as a reader with low
    vision may set it,
  - a part that loads on scrolling never gets ready, or
  - a page carries a noindex robots tag, or weighs more on first load than
    its budget: 250 KB in all and 40 KB of scripts, gzipped as GitHub Pages
    serves them, or
  - an address the pages had while they were built, /next/ and /next/en/,
    no longer leads to the page now at / or /en/, or
  - in the explorer's picture, at any of its sentences and at any of the
    widths phones and screens commonly have, a language's name comes closer
    than 1 px to another name, a dot, the centre or a value of the scale,
    either as drawn or with every name in bold, as a name is when its
    language is chosen.

  axe-core leaves the contrast of text over the decorative layers (the thread
  lines and dots) for review, so the check measures the contrast of all text
  itself, from a DOMSnapshot of the page. Each run prints its lowest ratio, so
  a change shows before it fails.

  The site is served as it is with python3 -m http.server, so nothing is built
  first. The pages keep their Content Security Policy, so a request that the
  policy refuses shows up as a console error. Requests to other origins are
  reported and then blocked, so the check never reaches the network.

  Usage, from tools/site-check: npm ci, then npm run check. The exit status is
  1 when a run fails and 2 when the check cannot start. CHROMIUM_PATH can name
  a Chromium or Chromium headless shell to use instead of the one that
  npx playwright-core install --only-shell chromium puts in Playwright's cache.
*/

import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";
import axe from "axe-core";
import { axeProblems, contrastReport, launch, lowestOf, measureContrast, overflowProblems, settle } from "./measure.mjs";

const SITE = fileURLToPath(new URL("../../site/", import.meta.url));
const PAGES = ["/", "/en/"];
/* The pages were built at /next/; those addresses now send the reader on, with no script. */
const MOVED = [["/next/", "/"], ["/next/en/", "/en/"]];
/* What a page may weigh on first load, in KB gzipped: everything, and its scripts. */
const BUDGET = { total: 250, scripts: 40 };
const SCHEMES = ["light", "dark"];
const WIDTHS = [320, 1280];
const HEIGHT = 900;
/* The explorer's picture changes size up to 480 px, so its names are checked at the widths of common phones as well. */
const LABEL_WIDTHS = [320, 360, 375, 390, 414, 768, 1280];
/* A larger text size, set in the browser, in place of its usual 16 px: 150%, at the narrowest width. */
const LARGE_TEXT = { width: 320, size: 24 };

/* Serve site/ on a free port of 127.0.0.1, and resolve once the server listens. */
function serve(root) {
  return new Promise((resolve, reject) => {
    const args = ["-u", "-m", "http.server", "0", "--bind", "127.0.0.1", "--directory", root];
    const server = spawn("python3", args, { stdio: ["ignore", "pipe", "pipe"] });
    let output = "";
    let log = "";
    server.stdout.setEncoding("utf8");
    server.stderr.setEncoding("utf8");
    server.stderr.on("data", (chunk) => {
      log = (log + chunk).slice(-2000);
    });
    server.stdout.on("data", (chunk) => {
      output += chunk;
      const port = output.match(/ port (\d+) /);
      if (port) resolve({ origin: `http://127.0.0.1:${port[1]}`, stop: () => server.kill() });
    });
    server.on("error", (error) => reject(new Error(`could not start python3 -m http.server: ${error.message}`)));
    server.on("exit", (code) => reject(new Error(`python3 -m http.server stopped with exit code ${code}\n${log.trim()}`)));
  });
}


/*
  Parts that load only when the reader comes near them carry data-lazy and set
  it to "ready" once drawn (or "failed"). Scroll each into view and wait for
  it, so the opened run checks them as drawn. Returns what never got ready.
*/
async function wakeLazyParts(page) {
  const problems = [];
  const count = await page.evaluate(() => document.querySelectorAll("[data-lazy]").length);
  for (let k = 0; k < count; k += 1) {
    await page.evaluate((i) => document.querySelectorAll("[data-lazy]")[i].scrollIntoView({ block: "center" }), k);
    try {
      await page.waitForFunction((i) => document.querySelectorAll("[data-lazy]")[i].dataset.lazy === "ready", k, { timeout: 10000 });
    } catch {
      const state = await page.evaluate((i) => {
        const el = document.querySelectorAll("[data-lazy]")[i];
        return `${el.tagName.toLowerCase()}.${el.classList[0] || ""} with data-lazy="${el.dataset.lazy}"`;
      }, k);
      problems.push(`a part that loads on scrolling never got ready: ${state}`);
    }
  }
  return problems;
}

/*
  Wake the parts that load on scrolling and step the explorer to a sentence
  with a broken thread, so its card shows the sentence found first. Then
  open every <details>. The language lens then shows its picture after
  centring with the card of its first proposal, the proposal reader moves to
  the closest proposal to the one it shows first, and the first thread of the
  loom takes the focus.
  Returns the problems found on the way.
*/
async function openDisclosures(page) {
  const problems = await wakeLazyParts(page);
  await page.evaluate(() => {
    const across = document.querySelector("[data-across]");
    const next = across?.querySelector("[data-across-next]");
    for (let i = 0; next && i < 100 && !across.querySelector(".across-key.is-broken"); i += 1) next.click();
  });
  await settle(page);
  await page.evaluate(() => {
    for (const details of document.querySelectorAll("details")) details.open = true;
  });
  /* The language lens: the picture after centring, with the first proposal kept lit, so its card shows next to the loom's. */
  await page.evaluate(() => {
    for (const lens of document.querySelectorAll("[data-lens]")) {
      lens.querySelector('[role="switch"][aria-checked="false"]')?.click();
      lens.querySelector(".lens-key")?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    }
  });
  /* The proposal reader: the closest proposal to the one it shows first becomes the one being read. */
  await page.evaluate(() => document.querySelector("[data-reader] .reader-view:not([hidden]) .reader-near__foot a")?.click());
  await settle(page);
  await page.evaluate(() => document.querySelector("[data-loom] .loom-key:not(.loom-key--knot)")?.focus());
  return problems;
}

/* The weight of what the page loaded, gzipped, in KB: everything, and its scripts. */
async function weigh(requests) {
  let total = 0;
  let scripts = 0;
  for (const request of requests) {
    const response = await request.response();
    if (!response) continue;
    const body = await response.body().catch(() => Buffer.alloc(0));
    const size = gzipSync(body, { level: 9 }).length / 1024;
    total += size;
    if (request.resourceType() === "script") scripts += size;
  }
  return { total, scripts };
}

async function pageProblems(page, requests) {
  const problems = [];
  const robots = await page.evaluate(() => document.querySelector('meta[name="robots"]')?.content ?? "");
  if (/\bnoindex\b/.test(robots)) problems.push('<meta name="robots" content="noindex">: the pages are the site and belong in search engines');
  const weight = await weigh(requests);
  if (weight.total > BUDGET.total) problems.push(`page weight ${weight.total.toFixed(1)} KB gzipped on first load, over its budget of ${BUDGET.total} KB`);
  if (weight.scripts > BUDGET.scripts) problems.push(`scripts ${weight.scripts.toFixed(1)} KB gzipped, over their budget of ${BUDGET.scripts} KB`);
  return { problems, weight };
}


/* One page in one colour scheme at one width: a run as loaded, then one with the disclosures open and a toggle pressed. */
async function checkPage(browser, origin, path, scheme, width) {
  const context = await browser.newContext({ viewport: { width, height: HEIGHT }, colorScheme: scheme, reducedMotion: "reduce" });
  const found = [];
  let recording = true;
  const record = (problem) => {
    if (recording) found.push(problem);
  };
  const short = (url) => (url.startsWith(`${origin}/`) ? url.slice(origin.length) : url);
  const outside = (url) => !["data:", "about:"].includes(url.protocol) && url.origin !== origin;
  context.on("request", (request) => {
    if (outside(new URL(request.url()))) record(`outside request, blocked: ${request.method()} ${request.url()}`);
  });
  await context.route(outside, (route) => route.abort("blockedbyclient"));
  const page = await context.newPage();
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const { url } = message.location();
    record(`console error: ${message.text()}${url ? ` (${short(url)})` : ""}`);
  });
  page.on("pageerror", (error) => record(`page error: ${error.message}`));
  const loaded = [];
  page.on("requestfinished", (request) => loaded.push(request));
  const cdp = await context.newCDPSession(page);

  const runs = [];
  const state = () => (runs.length ? "opened" : "as loaded");
  try {
    await page.goto(origin + path, { waitUntil: "networkidle" });
    const preview = await pageProblems(page, loaded.splice(0));
    await page.evaluate(axe.source);
    for (const opened of [false, true]) {
      const woken = opened ? await openDisclosures(page) : [];
      await settle(page);
      /* axe-core fetches stylesheets from other origins itself, to read their
         rules, so what happens while it runs is not the page's doing. */
      recording = false;
      const violations = await axeProblems(page);
      recording = true;
      const overflow = await overflowProblems(page);
      const contrast = contrastReport(await measureContrast(cdp, scheme));
      const first = !opened ? preview : { problems: [] };
      runs.push({ path, scheme, width, state: state(), lowest: contrast.lowest, weight: first.weight, problems: [...found.splice(0), ...first.problems, ...woken, ...violations, ...contrast.problems, ...overflow] });
    }
  } catch (error) {
    const problem = `could not check: ${error.message.split("\n")[0]}`;
    while (runs.length < 2) runs.push({ path, scheme, width, state: state(), problems: [...found.splice(0), problem] });
  } finally {
    await context.close();
  }
  return runs;
}


/*
  A page with the browser's text size raised, as a reader with low vision may
  set it: the text grows with it, the window does not, and nothing may stick
  out sideways, as loaded or with the disclosures open.
*/
async function checkLargeText(browser, origin, path) {
  const context = await browser.newContext({ viewport: { width: LARGE_TEXT.width, height: HEIGHT }, reducedMotion: "reduce" });
  await context.route((url) => url.origin !== origin, (route) => route.abort("blockedbyclient"));
  const page = await context.newPage();
  const problems = [];
  try {
    const cdp = await context.newCDPSession(page);
    await cdp.send("Page.enable");
    await cdp.send("Page.setFontSizes", { fontSizes: { standard: LARGE_TEXT.size } });
    await page.goto(origin + path, { waitUntil: "networkidle" });
    /* The run means something only if the browser took the larger size. */
    const size = await page.evaluate(() => getComputedStyle(document.documentElement).fontSize);
    if (size !== `${LARGE_TEXT.size}px`) return [`the browser kept its text at ${size}, not ${LARGE_TEXT.size}px, so this run checks nothing`];
    for (const opened of [false, true]) {
      if (opened) problems.push(...(await openDisclosures(page)));
      await settle(page);
      problems.push(...(await overflowProblems(page)).map((problem) => `${opened ? "opened" : "as loaded"}: ${problem}`));
    }
  } catch (error) {
    problems.push(`could not check: ${error.message.split("\n")[0]}`);
  } finally {
    await context.close();
  }
  return problems;
}

/*
  An address of the pages while they were built: it must stay out of search
  engines, name the page's new address as canonical, and move the reader
  there with a meta refresh, which needs no script.
*/
async function checkMoved(browser, origin, from, to) {
  const problems = [];
  const context = await browser.newContext({ javaScriptEnabled: false });
  await context.route((url) => url.origin !== origin, (route) => route.abort("blockedbyclient"));
  const page = await context.newPage();
  try {
    const response = await page.request.get(origin + from);
    const html = await response.text();
    if (!response.ok()) problems.push(`${from} answers HTTP ${response.status()}`);
    if (!/<meta name="robots" content="noindex">/.test(html)) problems.push(`${from} has no noindex robots tag`);
    if (!html.includes(`<link rel="canonical" href="https://raulilma.github.io/benang-merah${to}">`)) problems.push(`${from} does not name ${to} as its canonical address`);
    await page.goto(origin + from);
    await page.waitForURL(origin + to, { timeout: 5000 }).catch(() => problems.push(`${from} does not move on to ${to}, but stays at ${page.url().slice(origin.length)}`));
  } finally {
    await context.close();
  }
  return problems;
}

/*
  Runs in the page: in the explorer's picture as drawn, the places where a
  language's name comes closer than 1 px to another name, a dot, the centre or
  a value of the scale, with every name as drawn or in bold. A dot and the
  centre count with the paper around them, as the reader sees them; a box
  counts as text's own box from getBBox, so this asks for more room than the
  letters' ink needs. Also returns the closest such gap.
*/
function measureExplorerLabels() {
  const art = document.querySelector("[data-across] .across-art");
  if (!art) return { clashes: ["the explorer drew no picture"], closest: null };
  const where = document.querySelector("[data-across] .across__number")?.textContent.trim() ?? "";
  const shown = (el) => el.getAttribute("visibility") !== "hidden" && !el.closest("[visibility='hidden']") && getComputedStyle(el).display !== "none";
  const box = (el) => {
    const b = el.getBBox();
    return [b.x, b.y, b.x + b.width, b.y + b.height];
  };
  const disc = (circle) => {
    const stroke = parseFloat(getComputedStyle(circle).strokeWidth) || 0;
    return { x: circle.cx.baseVal.value, y: circle.cy.baseVal.value, r: circle.r.baseVal.value + stroke / 2 };
  };
  const boxGap = (a, b) => {
    const dx = Math.max(a[0] - b[2], b[0] - a[2]);
    const dy = Math.max(a[1] - b[3], b[1] - a[3]);
    return dx < 0 && dy < 0 ? Math.max(dx, dy) : Math.hypot(Math.max(dx, 0), Math.max(dy, 0));
  };
  const discGap = (a, d) => Math.hypot(Math.max(a[0] - d.x, 0, d.x - a[2]), Math.max(a[1] - d.y, 0, d.y - a[3])) - d.r;
  const labels = [...art.querySelectorAll(".across-label")].filter(shown);
  const discs = [...art.querySelectorAll(".across-dot, .across-centre")].filter(shown).map(disc);
  const values = [...art.querySelectorAll(".across-ring__label")].map(box);
  const clashes = [];
  let closest = Infinity;
  for (const bold of [false, true]) {
    for (const label of labels) label.style.fontWeight = bold ? "700" : "";
    const boxes = labels.map(box);
    const name = (i) => labels[i].textContent;
    const note = (gap, what) => {
      closest = Math.min(closest, gap);
      if (gap < 1) clashes.push(`${where}: ${what}, ${gap < 0 ? `overlapping by ${(-gap).toFixed(1)}` : `${gap.toFixed(1)}`} px${bold ? ", in bold" : ""}`);
    };
    boxes.forEach((a, i) => {
      for (const d of discs) note(discGap(a, d), `"${name(i)}" against a dot`);
      for (const v of values) note(boxGap(a, v), `"${name(i)}" against a value of the scale`);
      for (let j = i + 1; j < boxes.length; j += 1) note(boxGap(a, boxes[j]), `"${name(i)}" against "${name(j)}"`);
    });
    for (const label of labels) label.style.fontWeight = "";
  }
  return { clashes, closest };
}

/*
  The explorer's picture at one width: every sentence in turn, with the
  names measured as drawn, after a step, with less motion so nothing is
  still on its way. Returns the problems and the closest gap found.
*/
async function checkExplorerLabels(browser, origin, path, width) {
  const context = await browser.newContext({ viewport: { width, height: HEIGHT }, reducedMotion: "reduce" });
  await context.route((url) => url.origin !== origin, (route) => route.abort("blockedbyclient"));
  const page = await context.newPage();
  const problems = [];
  let closest = Infinity;
  let sentences = 0;
  try {
    await page.goto(origin + path, { waitUntil: "load" });
    await page.evaluate(() => document.querySelector("[data-across]").scrollIntoView({ block: "center" }));
    await page.waitForFunction(() => document.querySelector("[data-across]")?.dataset.lazy === "ready", null, { timeout: 10000 });
    const count = await page.evaluate(() => {
      const total = document.querySelector("[data-across] .across__count")?.textContent.match(/(\d+)\D*$/);
      return total ? Number(total[1]) : 0;
    });
    for (let i = 0; i < Math.max(count, 1); i += 1) {
      await settle(page);
      const found = await page.evaluate(measureExplorerLabels);
      problems.push(...found.clashes);
      if (found.closest !== null) closest = Math.min(closest, found.closest);
      sentences += 1;
      await page.click("[data-across] [data-across-next]");
    }
  } catch (error) {
    problems.push(`could not check: ${error.message.split("\n")[0]}`);
  } finally {
    await context.close();
  }
  return { problems, closest, sentences };
}

function report(run) {
  const where = `${run.path.padEnd(9)} ${run.scheme.padEnd(5)} ${String(run.width).padStart(4)} px  ${run.state.padEnd(9)}`;
  const lowest = run.lowest ? `  lowest contrast ${lowestOf(run.lowest)}` : "";
  const weight = run.weight ? `  weight ${run.weight.total.toFixed(1)} KB, scripts ${run.weight.scripts.toFixed(1)} KB` : "";
  console.log(`${run.problems.length ? "FAIL" : "ok  "}  ${where}${lowest}${weight}`);
  for (const problem of run.problems) console.log(`      ${problem}`);
}

async function main() {
  const started = Date.now();
  const server = await serve(SITE);
  let browser;
  try {
    browser = await launch();
    console.log(`Checking site/ at ${server.origin}/ in Chromium ${browser.version()} with axe-core ${axe.version}`);
    console.log("(axe for WCAG 2.0, 2.1 and 2.2 at levels A and AA, and the contrast of all text;");
    console.log("each page as loaded, then scrolled through, with its disclosures open and a toggle pressed;");
    console.log(`also no noindex, a first load under ${BUDGET.total} KB, ${BUDGET.scripts} KB of it scripts, gzipped, the old /next/ addresses leading on,`);
    console.log(`no sideways scrolling at ${LARGE_TEXT.width} px with the browser's text at ${LARGE_TEXT.size} px instead of 16,`);
    console.log(`and in the explorer's picture, every sentence at ${LABEL_WIDTHS.join(", ")} px, no name closer than 1 px to another name, a dot or the scale)\n`);
    let runs = 0;
    let failed = 0;
    let problems = 0;
    const lowest = {};
    for (const path of PAGES) {
      for (const scheme of SCHEMES) {
        for (const width of WIDTHS) {
          for (const run of await checkPage(browser, server.origin, path, scheme, width)) {
            report(run);
            runs += 1;
            if (run.problems.length) failed += 1;
            problems += run.problems.length;
            const low = run.lowest;
            if (low && (!lowest[scheme] || low.value / low.need < lowest[scheme].value / lowest[scheme].need)) lowest[scheme] = low;
          }
        }
      }
    }
    for (const path of PAGES) {
      const large = await checkLargeText(browser, server.origin, path);
      console.log(`${large.length ? "FAIL" : "ok  "}  ${path.padEnd(9)} text at ${LARGE_TEXT.size} px, ${LARGE_TEXT.width} px wide`);
      for (const problem of large) console.log(`      ${problem}`);
      runs += 1;
      if (large.length) failed += 1;
      problems += large.length;
    }
    for (const [from, to] of MOVED) {
      const moved = await checkMoved(browser, server.origin, from, to);
      console.log(`${moved.length ? "FAIL" : "ok  "}  ${from.padEnd(9)} leads to ${to}`);
      for (const problem of moved) console.log(`      ${problem}`);
      runs += 1;
      if (moved.length) failed += 1;
      problems += moved.length;
    }
    for (const path of PAGES) {
      for (const width of LABEL_WIDTHS) {
        const labels = await checkExplorerLabels(browser, server.origin, path, width);
        const closest = Number.isFinite(labels.closest) ? `, closest gap ${labels.closest.toFixed(1)} px` : "";
        console.log(`${labels.problems.length ? "FAIL" : "ok  "}  ${path.padEnd(9)} explorer names at ${String(width).padStart(4)} px: ${labels.sentences} sentences${closest}`);
        for (const problem of labels.problems) console.log(`      ${problem}`);
        runs += 1;
        if (labels.problems.length) failed += 1;
        problems += labels.problems.length;
      }
    }
    const schemes = SCHEMES.filter((scheme) => lowest[scheme]).map((scheme) => `${lowestOf(lowest[scheme])} in ${scheme}`);
    console.log("");
    if (schemes.length) console.log(`Lowest text contrast: ${schemes.join("; ")}.`);
    const seconds = Math.round((Date.now() - started) / 1000);
    if (failed) console.log(`${failed} of ${runs} runs failed, with ${problems} problems, in ${seconds} s.`);
    else console.log(`All ${runs} runs passed in ${seconds} s.`);
    return failed ? 1 : 0;
  } finally {
    await browser?.close();
    server.stop();
  }
}

main().then(
  (status) => {
    process.exitCode = status;
  },
  (error) => {
    console.error(`site check could not run: ${error.message}`);
    process.exitCode = 2;
  });
