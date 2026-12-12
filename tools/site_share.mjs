/*
  Draw the link preview cards of the /next/ pages, and write the tags that show them.

  A link to the site shared in a chat app, an email or a social post shows a
  picture, a title and a line from the page's Open Graph and Twitter card tags.
  This tool draws that picture for each page, 1200 by 630 pixels, from the
  engine's synthetic result and with the loom's own code
  (site/next/assets/weave.js): every thread is a synthetic proposal, dyed and
  patterned by its original language, and the red thread ties the proposals of
  each suggested group into a knot. It writes:

  - site/share/benang-merah-{id,en}.png: the card, drawn as HTML, rendered by
    Google Chrome headless and stored as an indexed PNG of at most 256 colours,
    with the SHA-256 of the HTML it was rendered from in a text chunk;
  - the tags between the share markers in the head of site/next/index.html and
    site/next/en/index.html.

  The cards live in site/share/, outside site/next/, and every address in the
  tags is the one the page and its card will have once the /next/ pages
  replace the current ones (site/README.md, "Link previews"), so nothing here
  changes at that move.

  Usage, from the repository root: node tools/site_share.mjs
  It needs Google Chrome or Chromium: set CHROME_PATH, or it looks in the usual
  places. With --check it renders nothing and needs no browser: it exits with
  status 1 when the tags are out of date, when a tag points to a file that does
  not exist or sits where the move would break it, or when a card was drawn
  from other data than the page shows now. That is what CI runs.
*/

import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { deflateSync, inflateSync } from "node:zlib";
import { buildModel, layout, drawLoom, toMarkup } from "../site/next/assets/weave.js";
import { STRINGS } from "../site/next/assets/strings.js";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const at = (...parts) => join(ROOT, ...parts);
const read = (path) => readFileSync(at(path), "utf8");
const CHECK = process.argv.includes("--check");

/* Where GitHub Pages serves site/. Every address in the tags starts here. */
const BASE = "https://raulilma.github.io/benang-merah/";
const SIZE = { width: 1200, height: 630 };
/* A card above this many bytes fails the check: chat apps drop large pictures. */
const BUDGET = 100 * 1024;
const PAGES = [
  { lang: "id", file: "site/next/index.html", locale: "id_ID", other: "en_GB" },
  { lang: "en", file: "site/next/en/index.html", locale: "en_GB", other: "id_ID" },
];
/* The card's words in both languages: one line about what Benang Merah does, broken where it reads best, the label and the counts. */
const CARD = {
  id: {
    line: ["Membantu menemukan gagasan yang dibagi anak muda", "lintas bahasa, dan menjaga setiap suara."],
    synthetic: "Data sintetis",
    counts: (c, S) => `${S.num(c.woven)} usulan sintetis, ${S.num(c.groups)} kelompok, ${S.num(c.unique)} suara unik`,
  },
  en: {
    line: ["Helps find the ideas young people share across languages,", "and keeps every voice."],
    synthetic: "Synthetic data",
    counts: (c, S) => `${S.num(c.woven)} synthetic proposals, ${S.num(c.groups)} groups, ${S.num(c.unique)} unique voices`,
  },
};
/* The loom is drawn for a stage this wide, in one row, then scaled up to the card, so its threads read when the card is small. */
const STAGE = 960;
const LOOM = { left: 40, top: 214, width: 1120 };
const KEY = "Generator";
const SIGNED = "tools/site_share.mjs sha256:";

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ESCAPES[c]);
const unesc = (s) => s.replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
const sha256 = (text) => createHash("sha256").update(text).digest("hex");

/* site/next/en/index.html is at next/en/ now and at en/ once the /next/ pages replace the current ones. */
const finalPath = (file) => file.replace(/^site\//, "").replace(/index\.html$/, "").replace(/^next\//, "");
const cardPath = (page) => `share/benang-merah-${page.lang}.png`;

/* The light scheme of tokens.css and the woven picture's rules in site.css, as the card's style. */
function styles() {
  const tokens = read("site/next/assets/tokens.css");
  const dark = tokens.indexOf("@media (prefers-color-scheme: dark)");
  const site = read("site/next/assets/site.css");
  const start = site.indexOf("/* The woven picture:");
  const end = site.indexOf("/* End of the woven picture. */");
  if (dark < 0 || start < 0 || end < 0) throw new Error("tokens.css or site.css has moved its markers");
  return tokens.slice(0, dark).replace(/\/\*[\s\S]*?\*\//g, "") + site.slice(site.indexOf("*/", start) + 2, end);
}

/* The knot of the project's icons, for the wordmark. */
function knot() {
  const icons = read("site/next/assets/icons.svg");
  const m = icons.match(/<symbol id="knot" viewBox="([^"]+)">([\s\S]*?)<\/symbol>/);
  if (!m) throw new Error("icons.svg has no knot");
  return `<svg class="knot" viewBox="${m[1]}" aria-hidden="true">${m[2].trim()}</svg>`;
}

function model(lang) {
  const doc = JSON.parse(read("site/data/synthetic.clusters.json"));
  const proposals = JSON.parse(read("site/next/data/synthetic.proposals.json")).proposals;
  const built = buildModel(doc, proposals, lang);
  if (!built.threads.length) throw new Error("the result has no proposals to weave");
  return built;
}

/* The card as one HTML document: the page's colours and type, the woven loom without its tags, and the words, the line broken where it reads best. */
function cardHtml(page, built) {
  const S = STRINGS[page.lang];
  const T = CARD[page.lang];
  const geo = layout(built, STAGE);
  geo.tags = [];
  const bottom = Math.ceil(Math.max(...geo.threads.map((t) => t.bottom)) + 8);
  const height = Math.round((bottom * LOOM.width) / STAGE);
  const loom = `<svg class="loom-art" viewBox="0 0 ${STAGE} ${bottom}" width="${LOOM.width}" height="${height}" aria-hidden="true">\n` +
    `${toMarkup(drawLoom(geo), 1)}\n</svg>`;
  return `<!doctype html>
<html lang="${page.lang}">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>${esc(`Benang Merah: ${T.line.join(" ")}`)}</title>
<style>
${styles()}
html, body { margin: 0; }
body { width: ${SIZE.width}px; height: ${SIZE.height}px; overflow: hidden; background: var(--paper); color: var(--ink); font-family: var(--font-serif); font-kerning: normal; }
h1 { position: absolute; left: 56px; top: 40px; margin: 0; display: flex; align-items: center; gap: 14px; font-size: 72px; font-weight: 400; line-height: 1.05; letter-spacing: -0.025em; }
.knot { width: 60px; height: 60px; fill: none; stroke: var(--ink); stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; color: var(--thread); }
.line { position: absolute; left: 58px; top: 128px; width: 820px; margin: 0; font-size: 30px; line-height: 1.3; color: var(--ink-soft); }
.tag { position: absolute; right: 56px; top: 58px; margin: 0; padding: 3px 14px; border: 1.5px solid var(--rule-strong); border-radius: 3px; font: 600 21px/1.5 var(--font-sans); color: var(--ink-soft); }
.loom-art { position: absolute; left: ${LOOM.left}px; top: ${LOOM.top}px; }
.foot { position: absolute; left: 58px; right: 56px; bottom: 30px; margin: 0; display: flex; justify-content: space-between; font: 21px/1.4 var(--font-sans); color: var(--ink-soft); }
</style>
</head>
<body>
<h1>${knot()}Benang Merah</h1>
<p class="line">${T.line.map(esc).join("<br>")}</p>
<p class="tag">${esc(T.synthetic)}</p>
${loom}
<p class="foot"><span>${esc(T.counts(built.counts, S))}</span><span>${esc(BASE.replace(/^https:\/\//, "").replace(/\/$/, ""))}</span></p>
</body>
</html>
`;
}

/* The page's own title and description, which the tags repeat. */
function head(html, file) {
  const title = html.match(/<title>([^<]*)<\/title>/);
  const description = html.match(/<meta name="description" content="([^"]*)">/);
  if (!title || !description) throw new Error(`${file} has no title or description`);
  return { title: unesc(title[1]), description: unesc(description[1]) };
}

function tags(page, html, built) {
  const S = STRINGS[page.lang];
  const { title, description } = head(html, page.file);
  const image = BASE + cardPath(page);
  const alt = `Benang Merah. ${CARD[page.lang].line.join(" ")} ${S.art(built.counts)}`;
  const meta = (kind, key, value) => `  <meta ${kind}="${key}" content="${esc(value)}">`;
  return [
    "  <!-- share:start -->",
    "  <!-- Written by tools/site_share.mjs from this page's title and description and the synthetic result: change the tool, then run it again. -->",
    meta("property", "og:type", "website"),
    meta("property", "og:site_name", "Benang Merah"),
    meta("property", "og:locale", page.locale),
    meta("property", "og:locale:alternate", page.other),
    meta("property", "og:url", BASE + finalPath(page.file)),
    meta("property", "og:title", title),
    meta("property", "og:description", description),
    meta("property", "og:image", image),
    meta("property", "og:image:type", "image/png"),
    meta("property", "og:image:width", String(SIZE.width)),
    meta("property", "og:image:height", String(SIZE.height)),
    meta("property", "og:image:alt", alt),
    meta("name", "twitter:card", "summary_large_image"),
    meta("name", "twitter:title", title),
    meta("name", "twitter:description", description),
    meta("name", "twitter:image", image),
    meta("name", "twitter:image:alt", alt),
    "  <!-- share:end -->",
  ].join("\n");
}

/* Put the tags between the markers, or after the description the first time. */
function withTags(html, block, file) {
  const start = html.indexOf("  <!-- share:start -->");
  const endMark = "<!-- share:end -->";
  if (start >= 0) {
    const end = html.indexOf(endMark, start);
    if (end < 0) throw new Error(`${file} has a share:start marker without its end`);
    return html.slice(0, start) + block + html.slice(end + endMark.length);
  }
  const description = html.match(/  <meta name="description" content="[^"]*">\n/);
  if (!description) throw new Error(`${file} has no description to put the tags after`);
  const after = description.index + description[0].length;
  return `${html.slice(0, after)}${block}\n${html.slice(after)}`;
}

/* PNG: just enough to read Chrome's screenshot and write a small indexed copy. */
const SIGNATURE = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
const CRC = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (const byte of buf) c = CRC[(c ^ byte) & 255] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const head = Buffer.alloc(8);
  head.writeUInt32BE(data.length, 0);
  head.write(type, 4, "latin1");
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])), 0);
  return Buffer.concat([head, data, crc]);
}
function chunks(buf, file) {
  if (buf.length < 8 || !buf.subarray(0, 8).equals(SIGNATURE)) throw new Error(`${file} is not a PNG`);
  const out = [];
  for (let pos = 8; pos + 8 <= buf.length;) {
    const length = buf.readUInt32BE(pos);
    const type = buf.toString("latin1", pos + 4, pos + 8);
    out.push({ type, data: buf.subarray(pos + 8, pos + 8 + length) });
    pos += 12 + length;
    if (type === "IEND") break;
  }
  if (!out.length || out[0].type !== "IHDR") throw new Error(`${file} has no IHDR`);
  return out;
}
const paeth = (a, b, c) => {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
};

/* Chrome's screenshot as RGB: 8 bits per channel, not interlaced, opaque. */
function decode(buf) {
  const list = chunks(buf, "the screenshot");
  const ihdr = list[0].data;
  const width = ihdr.readUInt32BE(0);
  const height = ihdr.readUInt32BE(4);
  const channels = { 2: 3, 6: 4 }[ihdr[9]];
  if (ihdr[8] !== 8 || !channels || ihdr[12] !== 0) throw new Error("the screenshot is not an 8-bit RGB or RGBA PNG");
  const raw = inflateSync(Buffer.concat(list.filter((c) => c.type === "IDAT").map((c) => c.data)));
  const stride = width * channels;
  const rgb = Buffer.alloc(width * height * 3);
  let prev = Buffer.alloc(stride);
  let cur = Buffer.alloc(stride);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    const line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    for (let x = 0; x < stride; x++) {
      const a = x >= channels ? cur[x - channels] : 0;
      const b = prev[x];
      const c = x >= channels ? prev[x - channels] : 0;
      const add = [0, a, b, (a + b) >> 1, paeth(a, b, c)][filter];
      if (add === undefined) throw new Error(`the screenshot uses an unknown filter ${filter}`);
      cur[x] = (line[x] + add) & 255;
    }
    for (let x = 0; x < width; x++) {
      if (channels === 4 && cur[x * 4 + 3] !== 255) throw new Error("the screenshot is not opaque");
      cur.copy(rgb, (y * width + x) * 3, x * channels, x * channels + 3);
    }
    [prev, cur] = [cur, prev];
  }
  return { width, height, rgb };
}

/*
  At most 256 colours by median cut: split the box of colours that spans the
  most along one channel at its weighted median, until there are enough boxes.
  A colour that holds most of its box, like the paper, keeps its exact value.
*/
function quantize(rgb, most = 256) {
  const counts = new Map();
  for (let i = 0; i < rgb.length; i += 3) {
    const key = (rgb[i] << 16) | (rgb[i + 1] << 8) | rgb[i + 2];
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const span = (box) => {
    let best = { range: 0, channel: 0 };
    for (let ch = 0; ch < 3; ch++) {
      const shift = 16 - ch * 8;
      let lo = 255;
      let hi = 0;
      for (const [key] of box) {
        const v = (key >> shift) & 255;
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
      if (hi - lo > best.range) best = { range: hi - lo, channel: ch };
    }
    return best;
  };
  let boxes = [[...counts]];
  while (boxes.length < most) {
    let pick = -1;
    let widest = { range: 0 };
    boxes.forEach((box, i) => {
      if (box.length < 2) return;
      const s = span(box);
      if (s.range > widest.range) [pick, widest] = [i, s];
    });
    if (pick < 0) break;
    const shift = 16 - widest.channel * 8;
    const box = boxes[pick].sort((p, q) => ((p[0] >> shift) & 255) - ((q[0] >> shift) & 255) || p[0] - q[0]);
    const total = box.reduce((sum, [, n]) => sum + n, 0);
    let seen = 0;
    let cut = 1;
    for (; cut < box.length - 1; cut++) {
      seen += box[cut - 1][1];
      if (seen * 2 >= total) break;
    }
    boxes = [...boxes.slice(0, pick), box.slice(0, cut), box.slice(cut), ...boxes.slice(pick + 1)];
  }
  const palette = [];
  const index = new Map();
  boxes.forEach((box, i) => {
    const total = box.reduce((sum, [, n]) => sum + n, 0);
    const top = box.reduce((a, b) => (b[1] > a[1] ? b : a));
    let rgbOut;
    if (top[1] * 2 >= total) {
      rgbOut = [top[0] >> 16, (top[0] >> 8) & 255, top[0] & 255];
    } else {
      const sum = [0, 0, 0];
      for (const [key, n] of box) {
        sum[0] += (key >> 16) * n;
        sum[1] += ((key >> 8) & 255) * n;
        sum[2] += (key & 255) * n;
      }
      rgbOut = sum.map((v) => Math.round(v / total));
    }
    palette.push(rgbOut);
    for (const [key] of box) index.set(key, i);
  });
  const pixels = Buffer.alloc(rgb.length / 3);
  for (let i = 0, p = 0; i < rgb.length; i += 3, p++) pixels[p] = index.get((rgb[i] << 16) | (rgb[i + 1] << 8) | rgb[i + 2]);
  return { palette, pixels };
}

/* An indexed PNG, trying a few row filters and keeping the smallest. */
function encode(width, height, palette, pixels, text) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = 3;
  const rows = (pick) => {
    const raw = Buffer.alloc((width + 1) * height);
    for (let y = 0; y < height; y++) {
      const line = pixels.subarray(y * width, (y + 1) * width);
      const above = y ? pixels.subarray((y - 1) * width, y * width) : null;
      const filter = pick(line, above);
      raw[y * (width + 1)] = filter;
      for (let x = 0; x < width; x++) {
        raw[y * (width + 1) + 1 + x] = filter === 2 && above ? (line[x] - above[x]) & 255 : line[x];
      }
    }
    return deflateSync(raw, { level: 9, memLevel: 9 });
  };
  const same = (line, above) => (above && line.equals(above) ? 2 : 0);
  const idat = [rows(() => 0), rows(same)].reduce((a, b) => (b.length < a.length ? b : a));
  return Buffer.concat([
    SIGNATURE,
    chunk("IHDR", ihdr),
    chunk("sRGB", Buffer.from([0])),
    chunk("PLTE", Buffer.from(palette.flat())),
    chunk("tEXt", Buffer.from(`${KEY}\0${text}`, "latin1")),
    chunk("IDAT", idat),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

function chrome() {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  const apps = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
  ];
  const names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"];
  const onPath = (process.env.PATH || "").split(delimiter).flatMap((dir) => names.map((n) => join(dir, n)));
  const found = [...apps, ...onPath].find((p) => existsSync(p));
  if (!found) throw new Error("no Google Chrome or Chromium found: set CHROME_PATH to its executable");
  return found;
}

/* Render the card in a throwaway profile, at one CSS pixel per pixel, in sRGB. */
function render(html) {
  const dir = mkdtempSync(join(tmpdir(), "benang-merah-share-"));
  try {
    const page = join(dir, "card.html");
    const shot = join(dir, "card.png");
    writeFileSync(page, html);
    execFileSync(chrome(), [
      "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
      "--disable-extensions", `--user-data-dir=${join(dir, "profile")}`, "--force-device-scale-factor=1",
      "--force-color-profile=srgb", `--window-size=${SIZE.width},${SIZE.height}`, `--screenshot=${shot}`,
      pathToFileURL(page).href,
    ], { stdio: "pipe", timeout: 60000 });
    const { width, height, rgb } = decode(readFileSync(shot));
    if (width !== SIZE.width || height !== SIZE.height) throw new Error(`Chrome drew ${width} by ${height}, not ${SIZE.width} by ${SIZE.height}`);
    const { palette, pixels } = quantize(rgb);
    return encode(width, height, palette, pixels, SIGNED + sha256(html));
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

/* What the check reads from a card: its size in pixels and the digest of the HTML it was drawn from. */
function cardFacts(buf, file) {
  const list = chunks(buf, file);
  const text = list.filter((c) => c.type === "tEXt").map((c) => c.data.toString("latin1")).find((t) => t.startsWith(`${KEY}\0`));
  return {
    width: list[0].data.readUInt32BE(0),
    height: list[0].data.readUInt32BE(4),
    digest: text && text.slice(KEY.length + 1).startsWith(SIGNED) ? text.slice(KEY.length + 1 + SIGNED.length) : "",
  };
}

/* The tags as the page holds them, whoever wrote them. */
function pageTags(html) {
  const found = {};
  for (const m of html.matchAll(/<meta (?:property|name)="((?:og|twitter):[^"]+)" content="([^"]*)">/g)) found[m[1]] = unesc(m[2]);
  return found;
}

function problemsOf(page, html, digest) {
  const t = pageTags(html);
  const problems = [];
  const want = BASE + finalPath(page.file);
  if (t["og:url"] !== want) problems.push(`og:url is ${t["og:url"] || "missing"}, not ${want}, the page's address once the /next/ pages replace the current ones`);
  if (t["twitter:card"] !== "summary_large_image") problems.push("twitter:card is not summary_large_image");
  for (const [a, b] of [["og:title", "twitter:title"], ["og:description", "twitter:description"], ["og:image", "twitter:image"], ["og:image:alt", "twitter:image:alt"]]) {
    if (!t[a] || t[a] !== t[b]) problems.push(`${a} and ${b} are missing or differ`);
  }
  for (const key of ["og:url", "og:image", "twitter:image"]) {
    if (t[key] && !t[key].startsWith(BASE)) problems.push(`${key} is not under ${BASE}`);
  }
  const image = t["og:image"] || "";
  if (!image.startsWith(BASE)) return problems;
  const path = image.slice(BASE.length);
  if (path.startsWith("next/")) problems.push(`${image} is under next/, which moves when the /next/ pages replace the current ones`);
  if (!existsSync(at("site", path))) {
    problems.push(`${image} points to site/${path}, which does not exist`);
    return problems;
  }
  const buf = readFileSync(at("site", path));
  const facts = cardFacts(buf, `site/${path}`);
  if (facts.width !== SIZE.width || facts.height !== SIZE.height) problems.push(`site/${path} is ${facts.width} by ${facts.height}, not ${SIZE.width} by ${SIZE.height}`);
  if (t["og:image:width"] !== String(facts.width) || t["og:image:height"] !== String(facts.height)) problems.push(`og:image:width and og:image:height do not match site/${path}`);
  if (buf.length > BUDGET) problems.push(`site/${path} has ${buf.length} bytes, more than ${BUDGET}`);
  if (facts.digest !== digest) problems.push(`site/${path} was drawn from other data than the page shows now`);
  return problems;
}

function main() {
  const outputs = new Map();
  const problems = [];
  const stale = [];
  for (const page of PAGES) {
    const built = model(page.lang);
    const html = cardHtml(page, built);
    const digest = sha256(html);
    const now = read(page.file);
    const updated = withTags(now, tags(page, now, built), page.file);
    if (updated !== now) outputs.set(page.file, updated);
    if (CHECK) {
      if (updated !== now) stale.push(page.file);
      problems.push(...problemsOf(page, now, digest).map((p) => `${page.file}: ${p}`));
    } else {
      const file = `site/${cardPath(page)}`;
      const existing = existsSync(at(file)) ? cardFacts(readFileSync(at(file)), file) : null;
      if (!existing || existing.digest !== digest) outputs.set(file, render(html));
    }
  }
  if (CHECK) {
    if (stale.length) problems.push(`Out of date: ${stale.join(", ")}`);
    if (problems.length) {
      console.error(`${problems.join("\n")}\nRun node tools/site_share.mjs and commit what it writes.`);
      return 1;
    }
    console.log("The link preview cards and their tags are up to date, and every address in them stays right when /next/ moves to /.");
    return 0;
  }
  for (const [path, content] of outputs) {
    mkdirSync(join(at(path), ".."), { recursive: true });
    writeFileSync(at(path), content);
    console.log(`wrote ${path}${Buffer.isBuffer(content) ? ` (${content.length} bytes)` : ""}`);
  }
  return 0;
}

process.exitCode = main();
