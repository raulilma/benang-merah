/*
  Tenun Suara: the loom, as plain data.

  Every proposal is a warp thread, coloured and patterned by the language it
  was written in. The red weft crosses the loom, and where the engine suggests
  a group it binds that group's threads into one knot. A proposal in no group
  stays a single thread, finished with a small knot of its own: a unique voice,
  kept.

  Nothing here touches the DOM. assets/loom.js draws this in the page and makes
  it respond; tools/site_loom.mjs writes the woven end state as static pictures
  for readers without JavaScript. Both draw with the same code, so the two
  pictures cannot drift apart.
*/

import { mayQuote } from "./quoting.js";
import { STRINGS } from "./strings.js";

/* Languages in the order the legend and every group list them. */
export const LANGS = ["id", "jv", "en"];
const NATIONAL = ["id", "en"];

/*
  The stage changes from three rows to two, and from two to one, at these
  widths, each with its own height. site.css repeats them in its container
  queries, so the stage keeps its size while the loom is drawn into it.
*/
export const FRAMES = [
  { min: 740, rows: 1, height: 420, tiers: 5 },
  { min: 400, rows: 2, height: 560, tiers: 2 },
  { min: 0, rows: 3, height: 600, tiers: 1 },
];

export const frameFor = (width) => FRAMES.find((f) => width >= f.min) || FRAMES[FRAMES.length - 1];

const PAD = { top: 8, bottom: 6, left: 30, right: 18 };
const ROW_GAP = 28;
const TIER = 25;
const TAG = { height: 19, pad: 7, font: 12.5, hang: 8 };
const GAP_GROUP = 1.1;
const GAP_SINGLE = 0.5;
const TURN = 6;

const list = (x) => (Array.isArray(x) ? x : []);
const str = (x) => (typeof x === "string" && x.trim() ? x.trim() : "");
const round = (x) => Math.round(x * 10) / 10;

/* "WikithonResponse:Sintetis_018" reads as "Sintetis_018". */
export const shortId = (id) => String(id).replace(/^[A-Za-z]+:/, "");

/*
  The language of a proposal as the engine reads it (docs/data-format.md): the
  first non-empty local language field, then Indonesian, then English.
*/
export function originalLanguage(text) {
  const filled = Object.keys(text || {}).filter((lang) => str(text[lang]));
  return filled.find((lang) => !NATIONAL.includes(lang)) || NATIONAL.find((lang) => filled.includes(lang)) || null;
}

/* About the first 160 characters of the author's words, cut between two words. */
export function excerpt(text, max = 160) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= max + 20) return { words: clean, cut: false };
  const head = clean.slice(0, max + 1);
  const space = head.lastIndexOf(" ");
  const words = (space > max * 0.6 ? head.slice(0, space) : clean.slice(0, max)).replace(/[\s,;:.]+$/, "");
  return { words, cut: true };
}

/*
  Whether the engine marked a group as sitting at the edge of its threshold
  (borderline, since schema 1.1), as the extension reads it: "split", "join",
  "both" or null. A hint about the grouping only.
*/
export function borderlineOf(group) {
  const mark = group && typeof group.borderline === "object" && group.borderline ? group.borderline : {};
  const kinds = ["split", "join"].filter((kind) => mark[kind] === true);
  return kinds.length > 1 ? "both" : kinds[0] || null;
}

/*
  A group label in the page's language where there is one, otherwise in the
  language it was written in; null when the group has none. Its keywords never
  stand in for one: the engine suggests a label only for a group of three or
  more whose members share words other than the question's own.
*/
export function labelOf(label, lang) {
  const text = label && typeof label.text === "object" && label.text ? label.text : {};
  for (const key of [lang, "id", "en", ...Object.keys(text)]) {
    if (str(text[key])) return { text: str(text[key]), lang: key };
  }
  return null;
}

/* What the page calls a group: its label, or without one the plain name the extension gives it, such as "Kelompok g3". */
export function nameOf(group, lang) {
  const found = labelOf(group && group.label, lang);
  if (found) return found;
  const words = STRINGS[lang] ? lang : "id";
  return { text: STRINGS[words].unnamed(str(group && group.id)), lang: words };
}

const langRank = (lang) => (LANGS.includes(lang) ? LANGS.indexOf(lang) : LANGS.length);
const byId = (a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
const byLanguage = (a, b) => langRank(a.lang) - langRank(b.lang) || byId(a, b);

/* Counts per language, in the legend's order: [["id", 39], ["jv", 20], ...]. */
function tally(threads) {
  const counts = new Map();
  for (const t of threads) counts.set(t.lang, (counts.get(t.lang) || 0) + 1);
  return [...counts].sort((a, b) => langRank(a[0]) - langRank(b[0]) || b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
}

/*
  The loom's content from a clusters document (schema/clusters.schema.json) and
  the proposals' own words ({ response_id: { lang, words, cut } }). Fields the
  loom does not know are ignored, and a missing one never stops it: without its
  words, a proposal is still drawn, from what the result itself says about it.
  The words come from the proposals' own data only, and only for a proposal
  that may be quoted (quoting.js); `quoted` says which.
*/
export function buildModel(doc, proposals, lang) {
  const book = proposals && typeof proposals === "object" ? proposals : {};
  const told = new Map();
  for (const g of list(doc && doc.groups)) {
    for (const r of list(g && g.representatives)) if (r && str(r.response_id)) told.set(r.response_id, r);
  }
  for (const u of list(doc && doc.unique)) if (u && str(u.response_id)) told.set(u.response_id, u);
  const flags = new Map();
  for (const f of list(doc && doc.flags)) if (f && str(f.response_id)) flags.set(f.response_id, f);

  const seen = new Set();
  const take = (id) => {
    if (!str(id) || seen.has(id)) return null;
    seen.add(id);
    const own = book[id] && typeof book[id] === "object" ? book[id] : {};
    const said = told.get(id) || {};
    const quoted = mayQuote(doc, id);
    const words = quoted && str(own.words) ? { words: str(own.words), cut: own.cut === true } : { words: "", cut: false };
    const flag = flags.get(id);
    return {
      id,
      short: shortId(id),
      lang: str(own.lang) || str(said.lang) || "und",
      quoted,
      words: words.words,
      cut: words.cut,
      flags: flag ? list(flag.reasons).filter(str) : [],
      duplicateOf: flag && str(flag.duplicate_of) ? shortId(flag.duplicate_of) : "",
    };
  };

  const units = [];
  list(doc && doc.groups)
    .map((g, order) => ({ g, order }))
    .filter(({ g }) => g && list(g.members).length)
    .sort((a, b) => b.g.members.length - a.g.members.length || a.order - b.order)
    .forEach(({ g }) => {
      const threads = list(g.members).map(take).filter(Boolean).sort(byLanguage);
      if (threads.length) {
        units.push({ kind: "group", id: str(g.id), label: labelOf(g.label, lang), name: nameOf(g, lang), borderline: borderlineOf(g), threads });
      }
    });
  const groups = units.slice();
  groups.forEach((g, i) => {
    g.n = i + 1;
    g.mix = tally(g.threads);
  });
  const singles = list(doc && doc.unique).map((u) => u && take(u.response_id)).filter(Boolean).sort(byId);
  for (const t of singles) units.push({ kind: "unique", threads: [t] });

  const threads = [];
  for (const unit of units) {
    for (const t of unit.threads) {
      t.i = threads.length;
      t.group = unit.kind === "group" ? unit : null;
      threads.push(t);
    }
  }
  const empty = [...flags.values()].filter((f) => list(f.reasons).includes("empty") && !seen.has(f.response_id)).length;
  const reported = doc && doc.summary && Number.isInteger(doc.summary.responses_total) ? doc.summary.responses_total : 0;
  return {
    units,
    groups,
    threads,
    counts: {
      total: Math.max(reported, threads.length + empty),
      woven: threads.length,
      empty,
      groups: groups.length,
      grouped: threads.length - singles.length,
      unique: singles.length,
      byLang: tally(threads),
      uniqueByLang: tally(singles),
    },
  };
}

/* Width of a line of the sans-serif face, a little generous, so tags never clip their text. */
const NARROW = new Set("ijlI.,:;'|!");
const SEMI = new Set("frt() -");
const WIDE = new Set("mwMW");
export function textWidth(text, size) {
  let em = 0;
  for (const ch of String(text)) {
    if (NARROW.has(ch)) em += 0.25;
    else if (SEMI.has(ch)) em += 0.32;
    else if (WIDE.has(ch)) em += 0.86;
    else if (ch >= "A" && ch <= "Z") em += 0.69;
    else em += 0.56;
  }
  return em * size * 1.06;
}

/* Split the units into rows, contiguous and as even as they can be. */
function partition(cells, n, rows) {
  const best = Array.from({ length: rows + 1 }, () => new Array(n + 1).fill(Infinity));
  const cut = Array.from({ length: rows + 1 }, () => new Array(n + 1).fill(0));
  best[0][0] = 0;
  for (let k = 1; k <= rows; k++) {
    for (let i = k; i <= n; i++) {
      for (let j = k - 1; j < i; j++) {
        const cost = Math.max(best[k - 1][j], cells(j, i));
        if (cost < best[k][i]) {
          best[k][i] = cost;
          cut[k][i] = j;
        }
      }
    }
  }
  const out = [];
  for (let k = rows, i = n; k >= 1; k--) {
    out.unshift([cut[k][i], i]);
    i = cut[k][i];
  }
  return out;
}

/* A thread from the beam down, pulled into its knot by k (0 straight, 1 tied). */
export function threadPath(t, k = 1) {
  const nx = t.x + (t.nx - t.x) * k;
  const a = (t.knotY - t.top) / 2;
  const b = (t.bottom - t.knotY) / 2;
  return `M${round(t.x)} ${round(t.top)}C${round(t.x)} ${round(t.top + a)} ${round(nx)} ${round(t.knotY - a)} ${round(nx)} ${round(t.knotY)}` +
    `C${round(nx)} ${round(t.knotY + b)} ${round(t.x)} ${round(t.bottom - b)} ${round(t.x)} ${round(t.bottom)}`;
}

/* Where a thread crosses height y in its end state, for pointing at threads. */
export function threadX(t, y) {
  if (t.nx === t.x || y <= t.top || y >= t.bottom) return t.x;
  const upper = y < t.knotY;
  const [y0, y1] = upper ? [t.top, t.knotY] : [t.knotY, t.bottom];
  const [x0, x1] = upper ? [t.x, t.nx] : [t.nx, t.x];
  /* Each half is a cubic curve whose height only grows along it, so search for the point. */
  let lo = 0;
  let hi = 1;
  for (let step = 0; step < 18; step++) {
    const s = (lo + hi) / 2;
    const height = y0 + (y1 - y0) * (1.5 * s - 1.5 * s * s + s * s * s);
    if (height < y) lo = s;
    else hi = s;
  }
  const s = (lo + hi) / 2;
  return x0 + (x1 - x0) * (3 * s * s - 2 * s * s * s);
}

/* A small seeded random source, so the page and the static pictures hang the same tags. */
function seeded(seed) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/*
  Tags hang under the loom where they fit, each with its group's name (its
  label, or its plain name until a curator names it) on a string from the
  group's fringe, never over another tag or across another string. Many
  orders are tried; the one that hangs the tags of borderline groups wins,
  since the legend shows their mark at every width, then the one that hangs
  the most labels, since a plain name says less, then the one that hangs the
  most tags, then the one that names the bigger groups, then the one with
  the shorter strings.
*/
function placeTags(row, tiers, bounds) {
  const groups = row.groups.map((g) => ({ ...g, w: Math.ceil(textWidth(g.group.name.text, TAG.font) + TAG.pad * 2) }));
  if (!groups.length || !tiers) return [];
  const random = seeded(groups.length * 7919 + Math.round(row.bottom));
  const orders = [
    groups.slice().sort((a, b) => b.threads.length - a.threads.length || a.x - b.x),
    groups.slice().sort((a, b) => b.x - a.x),
    groups.slice().sort((a, b) => a.x - b.x),
  ];
  for (let n = 0; n < 240; n++) {
    const order = groups.slice();
    for (let i = order.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [order[i], order[j]] = [order[j], order[i]];
    }
    orders.push(order);
  }
  /* Last, so the orders above keep their sides: borderline groups first, then labelled ones, then the bigger ones. */
  const first = (key) => (a, b) => Number(Boolean(b.group[key])) - Number(Boolean(a.group[key]));
  orders.push(groups.slice().sort((a, b) => first("borderline")(a, b) || first("label")(a, b) || b.threads.length - a.threads.length || a.x - b.x));
  const boxFor = (g, tier, side) => {
    const left = side > 0 ? g.x - TAG.hang : side < 0 ? g.x + TAG.hang - g.w : g.x - g.w / 2;
    return { x: left, y: row.tagTop + tier * TIER, w: g.w, h: TAG.height };
  };
  /* Compared in turn: borderline tags, labels, then tags, bigger groups and shorter strings together. */
  const scoreOf = (placed) => [
    placed.filter((p) => p.group.borderline).length,
    placed.filter((p) => p.group.label).length,
    placed.reduce((sum, p) => sum + 1000 + p.size * 10 - p.tier, 0),
  ];
  const beats = (a, b) => {
    const i = a.findIndex((x, k) => x !== b[k]);
    return i >= 0 && a[i] > b[i];
  };
  let best = { score: null, placed: [] };
  orders.forEach((order, n) => {
    const sides = n % 2 ? [-1, 1, 0] : [1, -1, 0];
    const placed = [];
    for (const g of order) {
      let spot = null;
      for (let tier = 0; tier < tiers && !spot; tier++) {
        for (const side of sides) {
          const box = boxFor(g, tier, side);
          if (box.x < bounds[0] || box.x + box.w > bounds[1]) continue;
          const clash = placed.some((p) =>
            (p.tier === tier && box.x < p.box.x + p.box.w + 6 && p.box.x < box.x + box.w + 6) ||
            (p.tier < tier && g.x > p.box.x - 3 && g.x < p.box.x + p.box.w + 3) ||
            (p.tier > tier && p.x > box.x - 3 && p.x < box.x + box.w + 3));
          if (!clash) {
            spot = { group: g.group, x: g.x, top: row.bottom + 3, tier, box, size: g.threads.length };
            break;
          }
        }
      }
      if (spot) placed.push(spot);
    }
    const score = scoreOf(placed);
    if (!best.score || beats(score, best.score)) best = { score, placed };
  });
  return best.placed.sort((a, b) => a.x - b.x);
}

/*
  Lay the loom out for a stage this wide: rows, threads, knots, the weft and
  the tags, in the stage's own pixels.
*/
export function layout(model, width) {
  const frame = frameFor(width);
  const units = model.units;
  const n = units.length;
  const rows = Math.max(1, Math.min(frame.rows, n));
  const gapBefore = (i) => (units[i].kind === "unique" && units[i - 1].kind === "unique" ? GAP_SINGLE : GAP_GROUP);
  const prefix = [0];
  const gaps = [0];
  for (let i = 0; i < n; i++) {
    prefix.push(prefix[i] + units[i].threads.length);
    gaps.push(gaps[i] + (i > 0 ? gapBefore(i) : 0));
  }
  const gapIn = (a, b) => gaps[b] - gaps[a + 1];
  const cells = (a, b) => prefix[b] - prefix[a] + gapIn(a, b);
  const spans = n ? partition(cells, n, rows) : [];
  const inner = width - PAD.left - PAD.right;
  const pitch = Math.min(16, ...spans.map(([a, b]) => inner / cells(a, b)));
  const neck = Math.min(2.3, Math.max(1.6, pitch * 0.24));
  const threadWidth = pitch < 9 ? 1.5 : 1.8;

  const rowH = (frame.height - PAD.top - PAD.bottom - ROW_GAP * (rows - 1)) / rows;
  const tagZone = frame.tiers ? 10 + frame.tiers * TIER : 0;
  const threadH = rowH - tagZone;

  const out = { width, height: frame.height, rows: [], threads: [], knots: [], tags: [], pitch, threadWidth };
  spans.forEach(([a, b], r) => {
    const top = PAD.top + r * (rowH + ROW_GAP);
    const row = {
      r,
      top,
      threadTop: top + 7,
      bottom: top + threadH,
      knotY: top + 7 + (threadH - 7) * 0.42,
      tagTop: top + threadH + 12,
      dir: r % 2 === 0 ? 1 : -1,
      groups: [],
      units: [],
    };
    const used = cells(a, b) * pitch;
    const spare = inner - used;
    const gapUnits = gapIn(a, b);
    const stretch = gapUnits > 0 ? spare / gapUnits : 0;
    let x = PAD.left + (gapUnits > 0 ? 0 : spare / 2) + pitch / 2;
    for (let i = a; i < b; i++) {
      if (i > a) x += pitch + gapBefore(i) * (pitch + stretch);
      const unit = units[i];
      const xs = unit.threads.map((t, j) => x + j * pitch);
      x = xs[xs.length - 1];
      const centre = (xs[0] + xs[xs.length - 1]) / 2;
      const m = unit.threads.length;
      unit.threads.forEach((t, j) => {
        const nx = unit.kind === "group" ? centre + (j - (m - 1) / 2) * neck : xs[j];
        out.threads[t.i] = { i: t.i, x: xs[j], nx, top: row.threadTop, bottom: row.bottom, knotY: row.knotY, row: r, lang: t.lang, single: unit.kind === "unique" };
      });
      row.units.push({ unit, x: centre, from: xs[0], to: xs[xs.length - 1] });
      if (unit.kind === "group") {
        const knot = { group: unit, x: centre, y: row.knotY, w: (m - 1) * neck + threadWidth + 6, h: Math.min(12, Math.max(8, pitch * 0.95)), row: r };
        out.knots.push(knot);
        row.groups.push({ group: unit, x: centre, threads: unit.threads });
      }
    }
    row.first = row.units.length ? row.units[0].from : PAD.left;
    row.last = row.units.length ? row.units[row.units.length - 1].to : width - PAD.right;
    out.rows.push(row);
  });

  /* The weft: from the spool along every row, turning at the edges like a weft at the selvedge. */
  const right = width - PAD.right + 8;
  const left = PAD.left - 12;
  const spool = { x: 13, y: out.rows.length ? out.rows[0].knotY : 0 };
  let d = "";
  let length = 0;
  const marks = [];
  out.rows.forEach((row, r) => {
    const y = row.knotY;
    const start = r === 0 ? spool.x + 4 : row.dir > 0 ? left + TURN : right - TURN;
    const last = r === out.rows.length - 1;
    const end = last ? (row.dir > 0 ? row.last + 12 : row.first - 12) : row.dir > 0 ? right - TURN : left + TURN;
    if (r === 0) d += `M${round(start)} ${round(y)}`;
    for (const u of row.units) marks.push({ at: length + Math.abs(u.x - start), unit: u.unit });
    d += `H${round(end)}`;
    length += Math.abs(end - start);
    if (!last) {
      const next = out.rows[r + 1].knotY;
      const edge = row.dir > 0 ? right : left;
      const sweep = row.dir > 0 ? 1 : 0;
      d += `A${TURN} ${TURN} 0 0 ${sweep} ${round(edge)} ${round(y + TURN)}V${round(next - TURN)}A${TURN} ${TURN} 0 0 ${sweep} ${round(edge - row.dir * TURN)} ${round(next)}`;
      length += Math.PI * TURN + (next - y - 2 * TURN);
    } else {
      d += `c${row.dir * 5} 0 ${row.dir * 8} 3 ${row.dir * 9} 9`;
      length += 11;
    }
  });
  out.weft = { d, length: round(length), marks, spool };
  out.over = out.threads.filter((t) => t.single && t.i % 2 === 0).map((t) => t.i);

  const bounds = [PAD.left - 4, width - PAD.right + 4];
  for (const row of out.rows) out.tags.push(...placeTags(row, frame.tiers, bounds));
  return out;
}

/* The loom as a tree of [tag, attributes, ...children], for toMarkup() or the page's own builder. */
export function drawLoom(geo, { end = true } = {}) {
  const k = end ? 1 : 0;
  const tw = geo.threadWidth;
  const beams = geo.rows.map((row) => ["path", { class: "beam", d: `M${round(PAD.left - 6)} ${round(row.top + 1)}H${round(geo.width - PAD.right + 6)}` }]);
  const warp = geo.threads.map((t) => ["path", {
    class: `thread thread--${t.lang}`,
    "data-t": t.i,
    d: threadPath(t, k),
    "stroke-width": t.lang === "en" ? round(tw + 0.7) : tw,
  }]);
  const over = geo.over.map((i) => {
    const t = geo.threads[i];
    return ["path", { class: "weft weft--over", "data-t": i, d: `M${round(t.x - 2.4)} ${round(t.knotY)}H${round(t.x + 2.4)}` }];
  });
  const stops = geo.threads.filter((t) => t.single).map((t) => ["circle", { class: `stop stop--${t.lang}`, "data-t": t.i, cx: round(t.x), cy: round(t.bottom + 2.6), r: 2.6 }]);
  const knots = geo.knots.map((kn) => {
    const x0 = kn.x - kn.w / 2;
    const y0 = kn.y - kn.h / 2;
    let wraps = "";
    for (let x = x0 + 1; x < x0 + kn.w - 2; x += 3.2) wraps += `M${round(x)} ${round(y0 + kn.h - 1.2)}l${round(2.6)} ${round(-(kn.h - 2.4))}`;
    return ["g", { class: "knot", "data-g": kn.group.n - 1 },
      ["rect", { x: round(x0), y: round(y0), width: round(kn.w), height: round(kn.h), rx: 2.5 }],
      ["path", { class: "knot__wrap", d: wraps }]];
  });
  const { x, y } = geo.weft.spool;
  const spool = ["g", { class: "spool" },
    ["rect", { class: "spool__core", x: x - 4, y: round(y - 7), width: 8, height: 14, rx: 1 }],
    ["path", { class: "spool__wrap", d: `M${x - 4} ${round(y - 3.5)}h8M${x - 4} ${round(y)}h8M${x - 4} ${round(y + 3.5)}h8` }],
    ["path", { class: "spool__rim", d: `M${x - 7} ${round(y - 8.5)}h14M${x - 7} ${round(y + 8.5)}h14` }]];
  /* A borderline group's tag is outlined in dashes, as the extension draws its mark: a hint about the grouping only. */
  const tags = geo.tags.map((tag) => ["g", { class: tag.group.borderline ? "tag tag--borderline" : "tag", "data-g": tag.group.n - 1 },
    ["path", { class: "tag__string", d: `M${round(tag.x)} ${round(tag.top)}V${round(tag.box.y)}` }],
    ["rect", { class: "tag__card", x: round(tag.box.x), y: round(tag.box.y), width: tag.box.w, height: tag.box.h, rx: 2 }],
    ["circle", { class: "tag__eyelet", cx: round(tag.x), cy: round(tag.box.y + 0.5), r: 2 }],
    ["text", { class: "tag__text", x: round(tag.box.x + TAG.pad), y: round(tag.box.y + 13.2), lang: tag.group.name.lang || null }, tag.group.name.text]]);
  return ["g", { class: "loom-weave" },
    ["g", { class: "beams" }, ...beams],
    ["path", { class: "weft", d: geo.weft.d, pathLength: geo.weft.length }],
    ["g", { class: "warp" }, ...warp],
    ["g", { class: "overs" }, ...over],
    ["g", { class: "stops" }, ...stops],
    ["g", { class: "knots" }, ...knots],
    spool,
    ["g", { class: "tags" }, ...tags]];
}

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const escape = (s) => String(s).replace(/[&<>"']/g, (c) => ESCAPES[c]);

/* A tree from drawLoom() as SVG markup, one element per line. */
export function toMarkup(node, depth = 0) {
  if (typeof node === "string") return escape(node);
  const [tag, attrs, ...kids] = node;
  const pad = "  ".repeat(depth);
  const attributes = Object.entries(attrs || {})
    .filter(([, v]) => v !== null && v !== undefined && v !== false)
    .map(([key, v]) => ` ${key}="${escape(v)}"`).join("");
  if (!kids.length) return `${pad}<${tag}${attributes}/>`;
  if (kids.every((kid) => typeof kid === "string")) return `${pad}<${tag}${attributes}>${kids.map(escape).join("")}</${tag}>`;
  return `${pad}<${tag}${attributes}>\n${kids.map((kid) => toMarkup(kid, depth + 1)).join("\n")}\n${pad}</${tag}>`;
}
