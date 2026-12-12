/*
  The live explorer of the Lintas bahasa (Across languages) section.

  assets/evidence.js loads it when the reader comes near the section. It reads
  the NusaX sentences from data/explorer.json and draws one sentence at a
  time: the Indonesian original at the centre and its translations around it,
  each in its own direction and closer the more alike the model finds it to
  the original. A red thread ties a translation to its original when the model
  finds the original first among every Indonesian sentence, and breaks when it
  finds another sentence first. Buttons and the arrow keys step through the
  sentences; pointing at a dot, tapping it or reaching it with the keyboard
  shows its words. The sentence, its result and its table follow, built with
  the same code that tools/site_evidence.mjs used to write the first one into
  the page (evidence-view.js).

  Without this script, or if the data cannot be read, the section keeps the
  first sentence as a table.

  Text from the data files is always inserted as text, never as HTML.
*/

import { EVIDENCE } from "./evidence-strings.js";
import {
  acrossCaption, acrossOriginal, acrossResult, acrossRows, acrossTally, acrossWhere, results, textOf, toDOM, translations,
} from "./evidence-view.js";

const LANG = document.documentElement.lang === "en" ? "en" : "id";
const S = EVIDENCE[LANG];
const T = S.across;
const DATA = new URL("../data/explorer.json", import.meta.url);
const lessMotion = matchMedia("(prefers-reduced-motion: reduce)");
/* The widest picture, how long a step moves the dots, and the radius of a dot, in px. */
const WIDEST = 480;
const MOVE = 380;
const DOT = 5;

async function load(url) {
  const response = await fetch(url, { credentials: "same-origin" });
  if (!response.ok) throw new Error(`${url.pathname}: HTTP ${response.status}`);
  return response.json();
}

const easeOut = (t) => 1 - (1 - t) ** 3;
const round = (v) => Math.round(v * 10) / 10;

function chevron(back) {
  return ["svg", { class: "icon", viewBox: "0 0 20 20", "aria-hidden": "true", focusable: "false" },
    ["path", { d: back ? "M12.5 4.5 7 10l5.5 5.5" : "M7.5 4.5 13 10l-5.5 5.5" }]];
}

/* The similarity at the centre and at the rim: the same for every sentence, so a step compares. */
function domainOf(data) {
  const sims = data.entries.flatMap((e) => Object.values(e.to_id || {}).map((r) => r.similarity)).filter(Number.isFinite);
  const hi = Math.min(1, Math.ceil(Math.max(...sims) * 10) / 10);
  const lo = Math.floor(Math.min(...sims) * 10) / 10;
  return { hi, lo: lo < hi ? lo : hi - 0.1 };
}

/* The marks of the key, drawn like the picture's. */
const KEY_MARKS = {
  original: [["circle", { class: "across-centre", cx: 13, cy: 7, r: 5 }]],
  held: [["line", { class: "across-thread", x1: 2, y1: 7, x2: 17, y2: 7 }], ["circle", { class: "across-dot", cx: 20, cy: 7, r: 4 }]],
  broken: [["line", { class: "across-thread", x1: 2, y1: 7, x2: 7, y2: 7 }], ["line", { class: "across-thread", x1: 11, y1: 7, x2: 14, y2: 7 }],
    ["circle", { class: "across-dot is-broken", cx: 20, cy: 7, r: 4 }]],
  rings: [["circle", { class: "across-ring", cx: 13, cy: 7, r: 3 }], ["circle", { class: "across-ring", cx: 13, cy: 7, r: 6.5 }]],
};
const keyMark = (kind) => ["svg", { width: 26, height: 14, viewBox: "0 0 26 14", "aria-hidden": "true", focusable: "false" }, KEY_MARKS[kind]];

export async function explore(root) {
  let data;
  try {
    data = await load(DATA);
    if (!Array.isArray(data.entries) || !data.entries.length || !translations(data).length) throw new Error("no sentences to show");
  } catch (error) {
    root.dataset.lazy = "failed";
    console.warn(`The explorer keeps its first sentence as a table: ${error.message}`);
    return;
  }
  build(root, data);
  root.dataset.lazy = "ready";
}

function build(root, data) {
  const codes = translations(data);
  const count = data.entries.length;
  const n = data.candidates_per_language;
  const domain = domainOf(data);
  const part = (name) => root.querySelector(`[data-across-${name}]`);
  const where = part("where");
  const original = part("original");
  const result = part("result");
  const caption = part("caption");
  const rows = part("rows");
  const table = part("table");

  const controls = toDOM(["div", { class: "across__controls", role: "group", "aria-label": T.controls },
    ["button", { type: "button", class: "button", "data-across-prev": true }, chevron(true), T.prev],
    ["button", { type: "button", class: "button", "data-across-next": true }, T.next, chevron(false)],
    ["p", { class: "across__count" }, T.count(1, count)]]);
  const [prev, next, counter] = controls.children;
  const stage = toDOM(["div", { class: "across__stage" }]);
  const card = toDOM(["div", { class: "across-card", id: "across-card" }]);
  const ringsNote = toDOM(["span", {}, ""]);
  const key = toDOM(["ul", { class: "across__key" },
    ["li", {}, keyMark("original"), T.keyOriginal],
    ["li", {}, keyMark("held"), T.keyHeld],
    ["li", {}, keyMark("broken"), T.keyBroken]]);
  key.append(toDOM(["li", {}, keyMark("rings")]));
  key.lastElementChild.append(ringsNote);
  const side = toDOM(["div", { class: "across__side" }]);
  side.append(card, key);
  const body = toDOM(["div", { class: "across__body" }]);
  body.append(stage, side);
  const hint = toDOM(["p", { class: "across__hint", id: "across-hint" }, T.hint]);
  const live = toDOM(["p", { class: "ev-hidden", "aria-live": "polite" }]);
  for (const room of root.querySelectorAll(".across__room")) room.remove();
  where.before(controls);
  result.after(body, hint);
  root.append(live);
  if (table) table.open = false;

  let index = 0;
  let selected = null;
  let chosen = null;
  let geo = null;
  let art = null;
  let keys = null;
  let width = 0;
  let motion = 0;
  const nodes = new Map();
  const keyOf = new Map();
  let radii = new Map();

  const present = () => results(data, index);
  const resultOf = (code) => present().find((r) => r.code === code);

  /*
    The circle has one slot more than there are translations, each language
    in its own from the top, clockwise. The slot nearest the right of the
    centre holds the scale, so the values of the rings read along a line of
    their own and never sit among the dots, their threads or their labels.
  */
  function geometry(size) {
    const c = size / 2;
    const rim = c - DOT - 6;
    const inner = 16;
    const radius = (sim) => inner + ((domain.hi - Math.min(Math.max(sim, domain.lo), domain.hi)) / (domain.hi - domain.lo)) * (rim - inner);
    const slots = codes.length + 1;
    const scaleSlot = Math.round(slots / 4);
    const slotAngle = (k) => -Math.PI / 2 + (k * 2 * Math.PI) / slots;
    const angle = (i) => slotAngle(i < scaleSlot ? i : i + 1);
    const step = (rim - inner) / ((domain.hi - domain.lo) / 0.1) >= 16 ? 0.1 : 0.2;
    return {
      size, c, rim, inner, radius, angle, step, scaleAngle: slotAngle(scaleSlot),
      at: (i, r) => [c + r * Math.cos(angle(i)), c + r * Math.sin(angle(i))],
    };
  }

  /* The picture's frame: the rings with their values, a node for each translation, and the keys over them. */
  function draw() {
    width = Math.round(stage.clientWidth);
    if (!width) return;
    cancelAnimationFrame(motion);
    geo = geometry(Math.min(width, WIDEST));
    const { size, c, step } = geo;
    const marks = [];
    const ringLabels = [];
    const labelAngle = geo.scaleAngle;
    /* Rings on round values of similarity, from the rim inwards; the centre itself is the original. */
    for (let k = Math.ceil(domain.lo / step - 1e-9); k * step < domain.hi - 1e-9; k += 1) {
      const value = Math.round(k * step * 10) / 10 + 0; /* + 0 turns -0 into 0 */
      const r = geo.radius(value);
      marks.push(["circle", { class: "across-ring", cx: c, cy: c, r: round(r) }]);
      if (Math.round(value * 10) % 2 === 0) {
        ringLabels.push(["text", { class: "across-ring__label", x: round(c + r * Math.cos(labelAngle)), y: round(c + r * Math.sin(labelAngle)), "text-anchor": "middle", "dominant-baseline": "central" }, S.tenth(value)]);
      }
    }
    const nodeTrees = codes.map((code) => ["g", { class: "across-node", "data-code": code },
      ["line", { class: "across-thread" }], ["line", { class: "across-thread" }],
      ["circle", { class: "across-halo", r: DOT + 4 }],
      ["circle", { class: "across-dot", r: DOT }],
      ["text", { class: "across-label" }, S.lang(code), ["tspan", { class: "across-label__rank" }, ""]]]);
    art = toDOM(["svg", { class: "across-art", viewBox: `0 0 ${size} ${size}`, width: size, height: size, role: "img" },
      marks, ringLabels, ["circle", { class: "across-centre", cx: c, cy: c, r: 6 }], nodeTrees]);
    keys = toDOM(["svg", { class: "across-keys", viewBox: `0 0 ${size} ${size}`, width: size, height: size, role: "group", "aria-label": T.keys, "aria-describedby": "across-hint" },
      codes.map((code) => ["g", { class: "across-key", role: "button", tabindex: "-1", "data-code": code, "aria-describedby": "across-card" }, ["circle", { r: 13 }]])]);
    nodes.clear();
    keyOf.clear();
    for (const node of art.querySelectorAll(".across-node")) nodes.set(node.dataset.code, node);
    for (const k of keys.querySelectorAll(".across-key")) keyOf.set(k.dataset.code, k);
    const hadFocus = stage.contains(document.activeElement);
    stage.replaceChildren(art, keys);
    ringsNote.textContent = T.keyRings(step);
    radii = new Map();
    show(false);
    if (hadFocus && selected) keyOf.get(selected)?.focus();
  }

  /* Where each node sits for radius r, threads included. */
  function place(code, r, held) {
    const i = codes.indexOf(code);
    const node = nodes.get(code);
    const key = keyOf.get(code);
    const [x, y] = geo.at(i, r);
    const [one, two] = node.querySelectorAll(".across-thread");
    const from = 9;
    const to = Math.max(from, r - DOT - 3);
    const length = to - from;
    const pieces = held ? [[from, to], null] : [[from, from + 0.42 * length], [to - 0.22 * length, to]];
    for (const [line, piece] of [[one, pieces[0]], [two, pieces[1]]]) {
      if (!piece || piece[1] - piece[0] < 1) {
        line.setAttribute("visibility", "hidden");
        continue;
      }
      const [x1, y1] = geo.at(i, piece[0]);
      const [x2, y2] = geo.at(i, piece[1]);
      line.removeAttribute("visibility");
      line.setAttribute("x1", round(x1));
      line.setAttribute("y1", round(y1));
      line.setAttribute("x2", round(x2));
      line.setAttribute("y2", round(y2));
    }
    for (const circle of node.querySelectorAll("circle")) {
      circle.setAttribute("cx", round(x));
      circle.setAttribute("cy", round(y));
    }
    const hit = key.querySelector("circle");
    hit.setAttribute("cx", round(x));
    hit.setAttribute("cy", round(y));
  }

  /*
    Labels where they fit: outward first, then round the dot, clear of the
    dots, the centre, the ring values, the threads and each other. Each spot is judged where
    the label would really sit, pushed inside the picture. Covering a dot, a
    ring value or another label counts far worse than crossing a thread, which
    the label's paper edge keeps readable, and a label keeps 1.5 px clear of
    the others, so no two ever touch. Each is measured bold, as it is when
    chosen, so choosing one never makes it cover anything.
  */
  function label() {
    const marks = [[geo.c - 10.5, geo.c - 10.5, geo.c + 10.5, geo.c + 10.5]];
    const values = [];
    for (const text of art.querySelectorAll(".across-ring__label")) {
      const b = text.getBBox();
      values.push([b.x - 2, b.y - 2, b.x + b.width + 2, b.y + b.height + 2]);
    }
    const shown = present();
    for (const r of shown) {
      const [x, y] = geo.at(codes.indexOf(r.code), radii.get(r.code));
      marks.push([x - DOT - 3.5, y - DOT - 3.5, x + DOT + 3.5, y + DOT + 3.5]);
    }
    /* The threads too, as small boxes along each line from the centre to its dot. */
    const threads = [];
    for (const r of shown) {
      const i = codes.indexOf(r.code);
      for (let d = 9; d <= radii.get(r.code) - DOT - 3; d += 4) {
        const [x, y] = geo.at(i, d);
        threads.push([x - 1.5, y - 1.5, x + 1.5, y + 1.5]);
      }
    }
    const overlap = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
    const cover = (box, boxes) => boxes.reduce((sum, t) => sum + overlap(box, t), 0);
    const clear = (box) => [box[0] - 1.5, box[1] - 1.5, box[2] + 1.5, box[3] + 1.5];
    const clashOf = (box, texts) => (cover(box, marks) + cover(box, values) + cover(clear(box), texts)) * 100 + cover(box, threads) * 20;
    /* The best place for one label among the others' places. */
    const spot = ({ x, y, out, w, h }, texts) => {
      const gap = DOT + 5;
      const judge = ([x0, y0]) => {
        const left = Math.min(Math.max(x0, 0), geo.size - w);
        const top = Math.min(Math.max(y0, 0), geo.size - h);
        const box = [left, top, left + w, top + h];
        const outward = (left + w / 2 - x) * out[0] + (top + h / 2 - y) * out[1];
        /* How far the label ends up from its own dot: the nearer, the plainer whose name it is. */
        const far = Math.hypot(Math.max(left - x, 0, x - left - w), Math.max(top - y, 0, y - top - h));
        return { box, clash: clashOf(box, texts), outward, far };
      };
      const byFit = (a, b) => a.clash - b.clash || b.outward - a.outward;
      const best = [
        [x + gap, y - h / 2], [x - gap - w, y - h / 2], [x - w / 2, y - gap - h], [x - w / 2, y + gap],
        [x + DOT, y - DOT - h], [x + DOT, y + DOT], [x - DOT - w, y - DOT - h], [x - DOT - w, y + DOT],
      ].map(judge).sort(byFit)[0];
      if (best.clash === 0) return best;
      /*
        Nothing fits close by: the same eight places a step further from the
        dot each time; beside the dot, above it and below it, sliding a
        little further each time; and further out along its own spoke, where
        the rings leave room when the dots crowd the centre. The nearest
        place that covers least wins.
      */
      const more = [];
      for (const k of [0.5, 1, 1.5, 2, 2.5, 3, 4]) {
        const e = k * h;
        more.push([x + gap + e, y - h / 2], [x - gap - w - e, y - h / 2], [x - w / 2, y - gap - h - e], [x - w / 2, y + gap + e]);
        more.push([x + DOT + e, y - DOT - h - e], [x + DOT + e, y + DOT + e], [x - DOT - w - e, y - DOT - h - e], [x - DOT - w - e, y + DOT + e]);
        more.push([x + gap, y - h / 2 - e], [x + gap, y - h / 2 + e], [x - gap - w, y - h / 2 - e], [x - gap - w, y - h / 2 + e]);
        more.push([x - w / 2 - e, y - gap - h], [x - w / 2 + e, y - gap - h], [x - w / 2 - e, y + gap], [x - w / 2 + e, y + gap]);
        more.push([x - w / 2 - (k * w) / 2, y - gap - h], [x - w / 2 + (k * w) / 2, y - gap - h], [x - w / 2 - (k * w) / 2, y + gap], [x - w / 2 + (k * w) / 2, y + gap]);
        const cx = x + out[0] * (gap + w / 2 + e);
        const cy = y + out[1] * (gap + h / 2 + e);
        more.push([cx - w / 2, cy - h / 2]);
      }
      const next = more.map(judge).sort((a, b) => a.clash - b.clash || a.far - b.far)[0];
      return next.clash < best.clash ? next : best;
    };
    const items = [...shown].sort((a, b) => radii.get(a.code) - radii.get(b.code)).map((r) => {
      const i = codes.indexOf(r.code);
      const text = nodes.get(r.code).querySelector(".across-label");
      text.setAttribute("x", 0);
      text.setAttribute("y", 0);
      text.style.fontWeight = "700";
      const b = text.getBBox();
      text.style.fontWeight = "";
      const [x, y] = geo.at(i, radii.get(r.code));
      return { text, b, x, y, out: [Math.cos(geo.angle(i)), Math.sin(geo.angle(i))], w: Math.min(b.width, geo.size), h: b.height };
    });
    /*
      Each label in turn, from the dot nearest the centre outwards. A label
      goes further from its dot before it crosses a thread, since the gap in
      a broken thread is part of what the picture shows.
    */
    const placed = [];
    for (const { text, b, ...item } of items) {
      const { box } = spot(item, placed);
      text.setAttribute("x", round(box[0] - b.x));
      text.setAttribute("y", round(box[1] - b.y));
      placed.push(box);
    }
  }

  /* The sentence: its words, result and table, then the picture, moving the dots unless the reader asks for less motion. */
  function show(animate) {
    const entry = data.entries[index];
    const shown = present();
    const tally = acrossTally(S, data, index);
    where.replaceChildren(toDOM(acrossWhere(S, data, index)));
    original.replaceChildren(toDOM(acrossOriginal(data, index)));
    result.replaceChildren(toDOM(acrossResult(S, data, index)));
    caption.textContent = acrossCaption(S, data, index);
    rows.replaceChildren(toDOM(acrossRows(S, data, index)));
    counter.textContent = T.count(index + 1, count);
    if (!geo) return;

    art.setAttribute("aria-label", T.picture(entry.id, shown.length, tally));
    const target = new Map(shown.map((r) => [r.code, geo.radius(r.similarity)]));
    for (const code of codes) {
      const r = resultOf(code);
      const node = nodes.get(code);
      const k = keyOf.get(code);
      node.style.display = r ? "" : "none";
      k.style.display = r ? "" : "none";
      if (!r) continue;
      node.querySelector(".across-dot").classList.toggle("is-broken", !r.held);
      node.querySelector(".across-label__rank").textContent = r.held ? "" : ` (${S.rank(r.rank)})`;
      k.classList.toggle("is-broken", !r.held);
      k.setAttribute("aria-label", T.node(S.lang(code), r.held, r.similarity, r.rank, n));
    }
    const keep = chosen && target.has(chosen) ? chosen : (shown.find((r) => !r.held) || shown[0]).code;
    select(keep, { user: false });

    cancelAnimationFrame(motion);
    const from = radii;
    const moving = animate && !lessMotion.matches && from.size;
    if (!moving) {
      radii = target;
      for (const r of shown) place(r.code, target.get(r.code), r.held);
      label();
      return;
    }
    art.classList.add("is-moving");
    const start = performance.now();
    const frame = (now) => {
      const k = easeOut(Math.min(1, (now - start) / MOVE));
      radii = new Map(shown.map((r) => {
        const a = from.has(r.code) ? from.get(r.code) : target.get(r.code);
        return [r.code, a + (target.get(r.code) - a) * k];
      }));
      for (const r of shown) place(r.code, radii.get(r.code), r.held);
      if (k < 1) {
        motion = requestAnimationFrame(frame);
      } else {
        art.classList.remove("is-moving");
        label();
      }
    };
    motion = requestAnimationFrame(frame);
  }

  /* One translation in the card, its dot ringed, its key the one tab stop of the picture. */
  function select(code, { focus = false, user = true } = {}) {
    const r = resultOf(code);
    if (!r) return;
    selected = code;
    if (user) chosen = code;
    for (const [c, node] of nodes) node.classList.toggle("is-on", c === code);
    for (const [c, k] of keyOf) k.setAttribute("tabindex", c === code ? "0" : "-1");
    const entry = data.entries[index];
    card.replaceChildren(toDOM([
      ["p", { class: "across-card__meta" },
        ["span", { class: "across-card__lang" }, T.cardLang(S.lang(code))],
        ["span", { class: "tag" }, r.held ? T.heldTag : T.brokenTag]],
      ["blockquote", { lang: code }, ["p", {}, textOf(data, entry.id, code)]],
      ["p", {}, r.held ? T.held(n, r.similarity) : T.missed(r.rank, n, r.similarity)],
      r.held ? null : [
        ["p", { class: "across-card__first" }, T.first(r.nearest, r.nearest_similarity)],
        ["blockquote", { lang: "id" }, ["p", {}, textOf(data, r.nearest, "id")]]],
    ]));
    if (focus) keyOf.get(code)?.focus();
  }

  function stepBy(delta) {
    index = (index + delta + count) % count;
    show(true);
    live.textContent = T.stepped(data.entries[index].id, index + 1, count, acrossTally(S, data, index));
  }

  prev.addEventListener("click", () => stepBy(-1));
  next.addEventListener("click", () => stepBy(1));
  controls.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      stepBy(event.key === "ArrowLeft" ? -1 : 1);
    }
  });

  stage.addEventListener("keydown", (event) => {
    const k = event.target.closest?.(".across-key");
    if (!k) return;
    const shown = codes.filter((code) => resultOf(code));
    const i = shown.indexOf(selected);
    const go = {
      ArrowDown: () => select(shown[(i + 1) % shown.length], { focus: true }),
      ArrowUp: () => select(shown[(i - 1 + shown.length) % shown.length], { focus: true }),
      Home: () => select(shown[0], { focus: true }),
      End: () => select(shown[shown.length - 1], { focus: true }),
      ArrowRight: () => stepBy(1),
      ArrowLeft: () => stepBy(-1),
      Enter: () => select(k.dataset.code),
      " ": () => select(k.dataset.code),
    }[event.key];
    if (go) {
      event.preventDefault();
      go();
    }
  });

  stage.addEventListener("focusin", (event) => {
    const k = event.target.closest?.(".across-key");
    if (k && k.dataset.code !== selected) select(k.dataset.code);
  });

  /* The dot nearest the pointer, within reach. */
  function nearest(event) {
    if (!geo) return null;
    const box = stage.getBoundingClientRect();
    const scale = geo.size / box.width;
    const px = (event.clientX - box.left) * scale;
    const py = (event.clientY - box.top) * scale;
    let best = null;
    let gap = 22;
    for (const r of present()) {
      const [x, y] = geo.at(codes.indexOf(r.code), radii.get(r.code));
      const d = Math.hypot(x - px, y - py);
      if (d < gap) {
        gap = d;
        best = r.code;
      }
    }
    return best;
  }

  stage.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse") return;
    const code = nearest(event);
    if (code && code !== selected) select(code);
  });
  stage.addEventListener("pointerdown", (event) => {
    const code = nearest(event);
    if (code) select(code);
  });

  draw();
  let pending = 0;
  new ResizeObserver(() => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(() => {
      if (Math.round(stage.clientWidth) !== width) draw();
    });
  }).observe(stage);
}
