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
  - the page is wider than the window, so it scrolls sideways,
  - a part that loads on scrolling never gets ready, or
  - a page carries a noindex robots tag, or weighs more on first load than
    its budget: 250 KB in all and 40 KB of scripts, gzipped as GitHub Pages
    serves them, or
  - an address the pages had while they were built, /next/ and /next/en/,
    no longer leads to the page now at / or /en/.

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
import { chromium } from "playwright-core";

const SITE = fileURLToPath(new URL("../../site/", import.meta.url));
const PAGES = ["/", "/en/"];
/* The pages were built at /next/; those addresses now send the reader on, with no script. */
const MOVED = [["/next/", "/"], ["/next/en/", "/en/"]];
/* What a page may weigh on first load, in KB gzipped: everything, and its scripts. */
const BUDGET = { total: 250, scripts: 40 };
const SCHEMES = ["light", "dark"];
const WIDTHS = [320, 1280];
const HEIGHT = 900;
/* axe-core 4.14 has no rule tagged wcag22a; the tag is here for any that a later release adds. */
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"];
/* What the contrast measurement reads for every layout object of the page. */
const SNAPSHOT_STYLES = [
  "-webkit-text-fill-color", "fill", "fill-opacity", "background-color", "opacity", "visibility",
  "clip", "clip-path", "overflow-x", "overflow-y", "content-visibility", "font-size", "font-weight",
];
const SVG_SHAPES = new Set(["circle", "ellipse", "path", "polygon", "polyline", "rect"]);
const SVG_TEXT = new Set(["text", "textpath", "tspan"]);
/* What Chromium paints under the page's own backgrounds, in each colour scheme. */
const CANVAS = { light: [255, 255, 255, 1], dark: [18, 18, 18, 1] };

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

async function launch() {
  const executablePath = process.env.CHROMIUM_PATH || undefined;
  try {
    return await chromium.launch({ executablePath });
  } catch (error) {
    const where = executablePath ? ` from CHROMIUM_PATH (${executablePath})` : "";
    throw new Error(
      `could not start Chromium${where}: ${error.message.split("\n")[0]}\n` +
      "Install the headless shell with npx playwright-core install --only-shell chromium, or set CHROMIUM_PATH.");
  }
}

/* Two animation frames, so views that redraw on resize have drawn. */
function settle(page) {
  return page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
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

/* Runs in the page: how much wider than the window it is, and the innermost elements that stick out. */
function measureOverflow() {
  const root = document.documentElement;
  const width = root.clientWidth;
  if (root.scrollWidth <= width) return null;
  const out = [];
  const walk = (parent) => {
    for (const el of parent.children) {
      if (el.getBoundingClientRect().right > width + 0.5) out.push(el);
      if (getComputedStyle(el).overflowX === "visible") walk(el);
    }
  };
  walk(document.body);
  const innermost = out.filter((el) => !out.some((other) => other !== el && el.contains(other)));
  const name = (el) => el.tagName.toLowerCase() + (el.id ? `#${el.id}` : "") + [...el.classList].slice(0, 2).map((c) => `.${c}`).join("");
  return { page: root.scrollWidth, window: width, parts: innermost.slice(0, 3).map(name) };
}

async function axeProblems(page) {
  const violations = await page.evaluate(async (tags) => {
    const result = await window.axe.run(document, { runOnly: { type: "tag", values: tags }, resultTypes: ["violations"] });
    return result.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, targets: v.nodes.map((node) => node.target.join(" ")) }));
  }, TAGS);
  return violations.map((v) => {
    const more = v.targets.length > 3 ? ` and ${v.targets.length - 3} more` : "";
    return `axe ${v.id} (${v.impact}): ${v.help}, at ${v.targets.slice(0, 3).join(", ")}${more}`;
  });
}

async function overflowProblems(page) {
  const overflow = await page.evaluate(measureOverflow);
  if (!overflow) return [];
  const parts = overflow.parts.length ? `; sticking out: ${overflow.parts.join(", ")}` : "";
  return [`sideways scrolling: the page is ${overflow.page} px wide in a ${overflow.window} px window${parts}`];
}

/* A computed colour as [r, g, b, alpha], or null when it is in a form the check does not read. */
function parseColor(value) {
  const rgb = /^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/.exec(value);
  if (rgb) return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3]), rgb[4] === undefined ? 1 : Number(rgb[4])];
  const srgb = /^color\(srgb ([\d.]+) ([\d.]+) ([\d.]+)(?: \/ ([\d.]+))?\)$/.exec(value);
  if (srgb) return [srgb[1] * 255, srgb[2] * 255, srgb[3] * 255, srgb[4] === undefined ? 1 : Number(srgb[4])];
  return null;
}

/* One colour painted over another. */
function over(top, under) {
  const alpha = top[3] + under[3] * (1 - top[3]);
  if (alpha === 0) return [0, 0, 0, 0];
  const mix = (k) => (top[k] * top[3] + under[k] * under[3] * (1 - top[3])) / alpha;
  return [mix(0), mix(1), mix(2), alpha];
}

/* Relative luminance and contrast ratio, as WCAG defines them. */
function luminance(color) {
  const channel = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  return 0.2126 * channel(color[0] / 255) + 0.7152 * channel(color[1] / 255) + 0.0722 * channel(color[2] / 255);
}

function contrast(a, b) {
  const [x, y] = [luminance(a), luminance(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

const hex = (color) => `#${color.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, "0")).join("")}`;
/* Two decimals; a ratio below its threshold is cut, not rounded, so 4.499 never reads as 4.50. */
const ratio = (value, need) => `${((value < need ? Math.floor(value * 100) : Math.round(value * 100)) / 100).toFixed(2)}:1`;

/*
  The contrast of all text the page draws: text nodes, SVG text, and generated
  content such as counters and list markers. For each line of text, every box
  that paints a colour over the same area (a background, or the fill of an SVG
  shape) is composited in paint order over the canvas. What is painted before
  the text is behind it; what is painted after it covers text and background
  alike, and an opaque box over a whole line, such as a card that opens over
  a picture, hides it. The opacity of an element and its ancestors multiplies into the alpha
  of its colours, which is close to what a browser draws but not exact; the
  site sets no opacity on text. Text that is visually hidden, drawn outside the
  page or not drawn at all, like the content of a closed <details>, is left
  out. Returns, for each element, the line of text with the least contrast for
  its threshold.
*/
async function measureContrast(cdp, scheme) {
  const snapshot = await cdp.send("DOMSnapshot.captureSnapshot", { computedStyles: SNAPSHOT_STYLES, includePaintOrder: true });
  const { strings } = snapshot;
  const { nodes, layout, textBoxes } = snapshot.documents[0];
  const parent = (n) => nodes.parentIndex[n];
  const tag = (n) => strings[nodes.nodeName[n]].toLowerCase();
  const pseudo = new Map(nodes.pseudoType.index.map((n, k) => [n, strings[nodes.pseudoType.value[k]]]));
  const styles = layout.styles.map((values) => (values.length ? Object.fromEntries(SNAPSHOT_STYLES.map((name, k) => [name, strings[values[k]]])) : null));
  /* A node's first layout object is its own box; generated text follows it. */
  const box = new Map();
  layout.nodeIndex.forEach((n, i) => {
    if (!box.has(n)) box.set(n, i);
  });
  const lineage = (n) => {
    const list = [];
    for (let p = n; p >= 0; p = parent(p)) if (box.has(p) && styles[box.get(p)]) list.push(styles[box.get(p)]);
    return list;
  };
  const opacity = (n) => lineage(n).reduce((product, s) => product * Number(s.opacity), 1);
  const attribute = (n, name) => {
    const list = nodes.attributes[n] ?? [];
    for (let k = 0; k < list.length; k += 2) if (strings[list[k]] === name) return strings[list[k + 1]];
    return null;
  };
  const describe = (n) => {
    const host = pseudo.has(n) ? parent(n) : n;
    const id = attribute(host, "id");
    const classes = (attribute(host, "class") ?? "").split(/\s+/).filter(Boolean).slice(0, 2);
    const name = tag(host) + (id ? `#${id}` : "") + classes.map((c) => `.${c}`).join("");
    return pseudo.has(n) ? `${name}::${pseudo.get(n)}` : name;
  };
  /* Not drawn: inside a box at most 1 px wide or high that clips its content
     (the visually hidden pattern), under content-visibility: hidden, or in a
     closed <details> outside its first <summary>. Chromium may still lay such
     content out, for instance after axe-core has measured it. */
  const summaries = new Map();
  nodes.parentIndex.forEach((p, n) => {
    if (p >= 0 && tag(p) === "details" && tag(n) === "summary" && !summaries.has(p)) summaries.set(p, n);
  });
  const undrawn = new Map();
  const hidden = (n) => {
    if (n < 0) return false;
    if (!undrawn.has(n)) {
      const p = parent(n);
      const s = box.has(n) ? styles[box.get(n)] : null;
      const [, , w, h] = box.has(n) ? layout.bounds[box.get(n)] : [];
      const clips = s && (s.clip !== "auto" || s["clip-path"] !== "none" || s["overflow-x"] !== "visible" || s["overflow-y"] !== "visible");
      const squeezed = Boolean(clips) && (w <= 1 || h <= 1);
      const closed = p >= 0 && tag(p) === "details" && attribute(p, "open") === null && summaries.get(p) !== n;
      undrawn.set(n, squeezed || closed || s?.["content-visibility"] === "hidden" || hidden(p));
    }
    return undrawn.get(n);
  };

  const layers = [];
  for (const [n, i] of box) {
    const s = styles[i];
    if (layout.text[i] >= 0 || !s || s.visibility !== "visible" || hidden(n)) continue;
    const shape = SVG_SHAPES.has(tag(n));
    const paint = shape ? s.fill : s["background-color"];
    if (paint === "none") continue;
    const color = parseColor(paint);
    if (color) color[3] *= (shape ? Number(s["fill-opacity"]) : 1) * opacity(n);
    const [x, y, w, h] = layout.bounds[i];
    if ((!color || color[3] > 0) && w > 0 && h > 0) layers.push({ n, x, y, w, h, shape, color, paint, order: layout.paintOrders[i] });
  }

  const lines = new Map();
  textBoxes.layoutIndex.forEach((i, k) => {
    if (!lines.has(i)) lines.set(i, []);
    lines.get(i).push(textBoxes.bounds[k]);
  });
  const worst = new Map();
  const keep = (result) => {
    const kept = worst.get(result.element);
    if (!kept || result.unknown || (!kept.unknown && result.value / result.need < kept.value / kept.need)) worst.set(result.element, result);
  };
  layout.nodeIndex.forEach((n, i) => {
    const content = layout.text[i] >= 0 ? strings[layout.text[i]].trim() : "";
    const s = styles[i];
    if (!content || !s || s.visibility !== "visible") return;
    /* A text node belongs to its element; generated text to its pseudo-element. */
    const element = nodes.nodeType[n] === 3 ? parent(n) : n;
    if (hidden(element)) return;
    const svg = SVG_TEXT.has(tag(element));
    const paint = svg ? s.fill : s["-webkit-text-fill-color"];
    if (paint === "none") return;
    const found = { element, name: describe(element), sample: content.slice(0, 40) };
    const color = parseColor(paint);
    if (!color) return keep({ ...found, unknown: `text colour ${paint}` });
    color[3] *= (svg ? Number(s["fill-opacity"]) : 1) * opacity(element);
    if (color[3] === 0) return;
    const size = parseFloat(s["font-size"]);
    const need = size >= 24 || (Number(s["font-weight"]) >= 700 && size >= 18.66) ? 3 : 4.5;
    const order = layout.paintOrders[i];
    for (const [x, y, w, h] of lines.get(i) ?? [layout.bounds[i]]) {
      if (w <= 0 || h <= 0 || x + w <= 0 || y + h <= 0) continue;
      const hits = layers.filter((l) => l.x < x + w && x < l.x + l.w && l.y < y + h && y < l.y + l.h);
      const unread = hits.find((l) => !l.color);
      if (unread) return keep({ ...found, unknown: `${describe(unread.n)} paints ${unread.paint}` });
      hits.sort((a, b) => a.order - b.order || a.n - b.n);
      let background = CANVAS[scheme];
      const above = [];
      for (const l of hits) {
        /* In one paint layer, boxes paint before text, and SVG paints in document order. */
        if (l.order < order || (l.order === order && (!l.shape || l.n < n))) background = over(l.color, background);
        else above.push(l);
      }
      /* An opaque box over the whole line hides it; over part of it, it hides that part, and the rest reads as measured. */
      const opaque = above.filter((l) => l.color[3] >= 1);
      if (opaque.some((l) => l.x <= x && l.y <= y && l.x + l.w >= x + w && l.y + l.h >= y + h)) continue;
      let foreground = over(color, background);
      for (const l of above) {
        if (l.color[3] >= 1) continue;
        foreground = over(l.color, foreground);
        background = over(l.color, background);
      }
      /* Whole channel values, as the screen shows them, so the ratio is the one for the two colours reported. */
      [foreground, background] = [foreground, background].map((c) => c.map((v, k) => (k < 3 ? Math.round(v) : v)));
      keep({ ...found, need, value: contrast(foreground, background), foreground, background });
    }
  });
  return [...worst.values()];
}

/* Problems from the measured contrast, with like elements grouped, and the lowest ratio for its threshold. */
function contrastReport(measured) {
  const problems = [];
  const below = new Map();
  let lowest = null;
  for (const m of measured) {
    if (m.unknown) {
      problems.push(`contrast not measured: ${m.name} "${m.sample}", ${m.unknown}`);
      continue;
    }
    if (!lowest || m.value / m.need < lowest.value / lowest.need) lowest = m;
    if (m.value >= m.need) continue;
    const key = `${m.name} ${hex(m.foreground)} ${hex(m.background)} ${m.need}`;
    const group = below.get(key);
    if (!group) below.set(key, { ...m, count: 1 });
    else {
      group.count += 1;
      if (m.value < group.value) Object.assign(group, { value: m.value, sample: m.sample });
    }
  }
  const groups = [...below.values()].sort((a, b) => a.value / a.need - b.value / b.need);
  for (const g of groups.slice(0, 5)) {
    const count = g.count > 1 ? ` (${g.count} elements)` : "";
    problems.push(`contrast ${ratio(g.value, g.need)}, below ${g.need}:1: ${g.name} "${g.sample}", ${hex(g.foreground)} on ${hex(g.background)}${count}`);
  }
  const rest = groups.slice(5).reduce((sum, g) => sum + g.count, 0);
  if (rest) problems.push(`contrast below the threshold in ${rest} more elements`);
  return { problems, lowest };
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

/* The lowest contrast for its threshold, as "6.14:1 at span.tag", saying so when it is large text. */
function lowestOf(m) {
  return `${ratio(m.value, m.need)} at ${m.name}${m.need === 3 ? ", large text" : ""}`;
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
    console.log(`also no noindex, a first load under ${BUDGET.total} KB, ${BUDGET.scripts} KB of it scripts, gzipped, and the old /next/ addresses leading on)\n`);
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
    for (const [from, to] of MOVED) {
      const moved = await checkMoved(browser, server.origin, from, to);
      console.log(`${moved.length ? "FAIL" : "ok  "}  ${from.padEnd(9)} leads to ${to}`);
      for (const problem of moved) console.log(`      ${problem}`);
      runs += 1;
      if (moved.length) failed += 1;
      problems += moved.length;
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
