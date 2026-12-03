/*
  Check the demo site in site/ in a headless Chromium, the way a reader meets
  it: both pages, in light and dark, at 320 and 1280 px wide, first as loaded
  and then with every disclosure of the interactive parts open. A run fails
  when

  - axe-core finds a violation of WCAG 2.0, 2.1 or 2.2 at level A or AA,
  - the page logs a console error or throws an error,
  - the page requests anything from outside the site, or
  - the page is wider than the window, so it scrolls sideways.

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
import axe from "axe-core";
import { chromium } from "playwright-core";

const SITE = fileURLToPath(new URL("../../site/", import.meta.url));
const PAGES = ["/", "/en/"];
const SCHEMES = ["light", "dark"];
const WIDTHS = [320, 1280];
const HEIGHT = 900;
/* axe-core 4.14 has no rule tagged wcag22a; the tag is here for any that a later release adds. */
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"];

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

/* Open every <details>, and a disclosure button in each interactive part that has none open yet. */
async function openDisclosures(page) {
  await page.evaluate(() => {
    for (const view of document.querySelectorAll("[data-view]")) {
      if (!view.querySelector('[aria-expanded="true"]')) view.querySelector('button[aria-expanded="false"]')?.click();
    }
  });
  await settle(page);
  await page.evaluate(() => {
    for (const details of document.querySelectorAll("details")) details.open = true;
  });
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

/* One page in one colour scheme at one width: a run as loaded, then one with the disclosures open. */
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

  const runs = [];
  const state = () => (runs.length ? "opened" : "as loaded");
  try {
    await page.goto(origin + path, { waitUntil: "networkidle" });
    await page.evaluate(axe.source);
    for (const opened of [false, true]) {
      if (opened) await openDisclosures(page);
      await settle(page);
      /* axe-core fetches stylesheets from other origins itself, to read their
         rules, so what happens while it runs is not the page's doing. */
      recording = false;
      const violations = await axeProblems(page);
      recording = true;
      const overflow = await overflowProblems(page);
      runs.push({ path, scheme, width, state: state(), problems: [...found.splice(0), ...violations, ...overflow] });
    }
  } catch (error) {
    const problem = `could not check: ${error.message.split("\n")[0]}`;
    while (runs.length < 2) runs.push({ path, scheme, width, state: state(), problems: [...found.splice(0), problem] });
  } finally {
    await context.close();
  }
  return runs;
}

function report(run) {
  const where = `${run.path.padEnd(5)} ${run.scheme.padEnd(5)} ${String(run.width).padStart(4)} px  ${run.state}`;
  console.log(`${run.problems.length ? "FAIL" : "ok  "}  ${where}`);
  for (const problem of run.problems) console.log(`      ${problem}`);
}

async function main() {
  const started = Date.now();
  const server = await serve(SITE);
  let browser;
  try {
    browser = await launch();
    console.log(`Checking site/ at ${server.origin}/ in Chromium ${browser.version()} with axe-core ${axe.version}`);
    console.log("(WCAG 2.0, 2.1 and 2.2 at levels A and AA; each page as loaded, then with its disclosures open)\n");
    let runs = 0;
    let failed = 0;
    let problems = 0;
    for (const path of PAGES) {
      for (const scheme of SCHEMES) {
        for (const width of WIDTHS) {
          for (const run of await checkPage(browser, server.origin, path, scheme, width)) {
            report(run);
            runs += 1;
            if (run.problems.length) failed += 1;
            problems += run.problems.length;
          }
        }
      }
    }
    const seconds = Math.round((Date.now() - started) / 1000);
    if (failed) console.log(`\n${failed} of ${runs} runs failed, with ${problems} problems, in ${seconds} s.`);
    else console.log(`\nAll ${runs} runs passed in ${seconds} s.`);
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
