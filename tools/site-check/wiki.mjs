/*
  Check Benang Merah's views on the development wiki in a headless Chromium:
  each view in Vector 2022 and in MinervaNeue, at 320 and 1280 px wide, first
  as loaded and then with every fold open. A run fails when, in what the
  extension shows,

  - axe-core finds a violation of WCAG 2.0, 2.1 or 2.2 at level A or AA,
  - text has less contrast than WCAG AA asks for: 4.5:1, or 3:1 for large
    text (24 px, or 18.66 px bold),
  - a part is wider than the window, so it scrolls sideways or is cut off,
  - the view does not answer, or does not show what it should, or
  - the page requests anything from outside the wiki.

  What the extension shows is the page title, the subtitle and the page
  content, or on a page whose content the wiki writes, such as a proposal
  page with the reading box, the extension's own box in it. The skins' own
  menus, header and footer are left to the skins. Requests to other origins
  are reported and then blocked, so the check never reaches the network;
  axe-core comes from node_modules.

  mediawiki/dev/a11y.sh runs it, after a11y.py has written the synthetic
  Wikithon it looks at and the list of views (see a11y.py), as
  node wiki.mjs BASE VIEWS.json, with the curator's account in CURATOR_USER
  and CURATOR_PASS. The exit status is 1 when a run fails and 2 when the
  check cannot start. CHROMIUM_PATH works as for check.mjs.
*/

import { readFileSync } from "node:fs";
import axe from "axe-core";
import { SCOPE_ATTRIBUTE, axeProblems, contrastReport, launch, lowestOf, measureContrast, overflowProblems, settle } from "./measure.mjs";

const SKINS = { "vector-2022": "Vector 2022", minerva: "MinervaNeue" };
const WIDTHS = [320, 1280];
const HEIGHT = 900;
/* The parts of a page the extension makes: its title, the subtitle and the content. */
const PAGE_PARTS = ["#firstHeading", "#contentSub", "#mw-content-subtitle", "#mw-content-text"];
/* The first view in each skin waits while MediaWiki builds the skin's styles. */
const LOAD_TIMEOUT = 120000;

/* Log in through the API, as a person would through the login form; the cookies, for the views that need them. */
async function login(browser, base, user, password) {
  const context = await browser.newContext();
  try {
    const api = `${base}/api.php`;
    const tokens = await (await context.request.get(api, { params: { action: "query", meta: "tokens", type: "login", format: "json" } })).json();
    const answer = await (await context.request.post(api, {
      form: { action: "clientlogin", username: user, password, logintoken: tokens.query.tokens.logintoken, loginreturnurl: `${base}/`, format: "json" },
    })).json();
    if (answer.clientlogin?.status !== "PASS") throw new Error(`could not log in as ${user}: ${JSON.stringify(answer.clientlogin ?? answer)}`);
    return await context.storageState();
  } finally {
    await context.close();
  }
}

/* One view in one skin at one width: a run as loaded, then one with every fold of the extension's parts open. */
async function checkView(browser, base, view, skin, width, storageState) {
  const context = await browser.newContext({ viewport: { width, height: HEIGHT }, colorScheme: "light", reducedMotion: "reduce", storageState });
  const origin = new URL(base).origin;
  const found = [];
  const outside = (url) => !["data:", "about:", "blob:"].includes(url.protocol) && url.origin !== origin;
  context.on("request", (request) => {
    if (outside(new URL(request.url()))) found.push(`outside request, blocked: ${request.method()} ${request.url()}`);
  });
  await context.route(outside, (route) => route.abort("blockedbyclient"));
  const page = await context.newPage();
  page.setDefaultNavigationTimeout(LOAD_TIMEOUT);
  const cdp = await context.newCDPSession(page);
  const url = new URL(`${base}/index.php`);
  for (const [name, value] of Object.entries({ title: view.title, ...view.params, useskin: skin, uselang: "en" })) url.searchParams.set(name, value);

  const runs = [];
  const run = (state, problems, lowest) => runs.push({ name: view.name, skin, width, state, problems, lowest });
  try {
    const response = await page.goto(url.href, { waitUntil: "networkidle" });
    if (response?.status() !== 200) throw new Error(`${url.href} answered ${response?.status()}`);
    if (!(await page.$(view.ready))) throw new Error(`the view shows nothing that matches ${view.ready}: ${url.href}`);
    const parts = await page.evaluate(({ selectors, attribute }) => {
      const present = selectors.filter((selector) => document.querySelector(selector));
      for (const selector of present) for (const el of document.querySelectorAll(selector)) el.setAttribute(attribute, "");
      return present;
    }, { selectors: view.scope ?? PAGE_PARTS, attribute: SCOPE_ATTRIBUTE });
    await page.evaluate(axe.source);
    for (const opened of [false, true]) {
      if (opened) {
        await page.evaluate((attribute) => {
          for (const details of document.querySelectorAll(`[${attribute}] details`)) details.open = true;
        }, SCOPE_ATTRIBUTE);
      }
      await settle(page);
      const violations = await axeProblems(page, parts);
      const overflow = await overflowProblems(page, SCOPE_ATTRIBUTE);
      const contrast = contrastReport(await measureContrast(cdp, "light", SCOPE_ATTRIBUTE));
      run(opened ? "opened" : "as loaded", [...found.splice(0), ...violations, ...contrast.problems, ...overflow], contrast.lowest);
    }
  } catch (error) {
    const problem = `could not check: ${error.message.split("\n")[0]}`;
    while (runs.length < 2) run(runs.length ? "opened" : "as loaded", [...found.splice(0), problem]);
  } finally {
    await context.close();
  }
  return runs;
}

function report(run) {
  const where = `${run.name.padEnd(20)} ${SKINS[run.skin].padEnd(11)} ${String(run.width).padStart(4)} px  ${run.state.padEnd(9)}`;
  const lowest = run.lowest ? `  lowest contrast ${lowestOf(run.lowest)}` : "";
  console.log(`${run.problems.length ? "FAIL" : "ok  "}  ${where}${lowest}`);
  for (const problem of run.problems) console.log(`      ${problem}`);
}

async function main() {
  const [base, file] = process.argv.slice(2);
  if (!base || !file) throw new Error("usage: node wiki.mjs BASE VIEWS.json");
  const views = JSON.parse(readFileSync(file, "utf8"));
  const curatorViews = views.some((view) => view.curator);
  const { CURATOR_USER: user, CURATOR_PASS: password } = process.env;
  if (curatorViews && (!user || !password)) throw new Error("CURATOR_USER and CURATOR_PASS must name the curator's account");
  const started = Date.now();
  const browser = await launch();
  try {
    console.log(`Checking Benang Merah's views on ${base}/ in Chromium ${browser.version()} with axe-core ${axe.version}`);
    console.log("(axe for WCAG 2.0, 2.1 and 2.2 at levels A and AA, the contrast of all text, and the width of every part,");
    console.log("in what the extension shows; each view as loaded, then with every fold open)\n");
    const curator = curatorViews ? await login(browser, base, user, password) : undefined;
    let runs = 0;
    let failed = 0;
    let problems = 0;
    let lowest = null;
    for (const skin of Object.keys(SKINS)) {
      for (const width of WIDTHS) {
        for (const view of views) {
          for (const run of await checkView(browser, base, view, skin, width, view.curator ? curator : undefined)) {
            report(run);
            runs += 1;
            if (run.problems.length) failed += 1;
            problems += run.problems.length;
            const low = run.lowest;
            if (low && (!lowest || low.value / low.need < lowest.value / lowest.need)) lowest = low;
          }
        }
      }
    }
    console.log("");
    if (lowest) console.log(`Lowest text contrast: ${lowestOf(lowest)}.`);
    const seconds = Math.round((Date.now() - started) / 1000);
    if (failed) console.log(`${failed} of ${runs} runs failed, with ${problems} problems, in ${seconds} s.`);
    else console.log(`All ${runs} runs passed in ${seconds} s.`);
    return failed ? 1 : 0;
  } finally {
    await browser.close();
  }
}

main().then(
  (status) => {
    process.exitCode = status;
  },
  (error) => {
    console.error(`the check of the wiki's views could not run: ${error.message}`);
    process.exitCode = 2;
  });
