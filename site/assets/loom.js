/*
  The loom at the top of both pages.

  It reads the engine's result and the proposals' own words, draws the loom
  with weave.js for the width of its stage, weaves it once when it comes into
  view (unless the reader asks for less motion), and then answers the pointer,
  touch and the keyboard: a thread shows its author's words, or a note when
  they may not be quoted (quoting.js), and a knot leads to its group.
  Without this script, or if the data cannot be read, the page keeps its
  static picture and its text summary.

  Text from the data files is always inserted as text, never as HTML.
*/

import { buildModel, drawLoom, layout, threadPath, threadX } from "./weave.js";
import { STRINGS } from "./strings.js";
import { result } from "./result.js";

const LANG = document.documentElement.lang === "en" ? "en" : "id";
const S = STRINGS[LANG];
const SVG = "http://www.w3.org/2000/svg";
const ICONS = new URL("icons.svg", import.meta.url).href;
const KNOWN = ["id", "jv", "en"];
const lessMotion = matchMedia("(prefers-reduced-motion: reduce)");
/* How far, in px, a card opened from the keyboard keeps from the edge of the window, and how much of its thread stays in view when both do not fit. */
const EDGE = 8;
const PEEK = 24;
/* How long, in ms, the page must be still before a card opened by Tab is brought into view. */
const SETTLE = 100;

/*
  Run a function once the page has stopped scrolling for a moment: after the
  browser's own scroll to a focused element, which may be smooth, or soon if
  there is none.
*/
function afterScroll(fn) {
  let timer = 0;
  const wait = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      removeEventListener("scroll", wait);
      fn();
    }, SETTLE);
  };
  addEventListener("scroll", wait, { passive: true });
  wait();
}

/* Whether the focus came from the keyboard, as the browser decides for :focus-visible. */
function byKeyboard(node) {
  try {
    return node.matches(":focus-visible");
  } catch {
    return true;
  }
}

/* An element from a weave.js tree. */
function svg(node) {
  if (typeof node === "string") return document.createTextNode(node);
  const [tag, attrs, ...kids] = node;
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value !== null && value !== undefined && value !== false) el.setAttribute(key, String(value));
  }
  for (const kid of kids) el.append(svg(kid));
  return el;
}

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value !== null && value !== undefined && value !== false) el.setAttribute(key, String(value));
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) el.append(kid);
  return el;
}

function icon(name, extra) {
  return svg(["svg", { class: extra ? `icon ${extra}` : "icon", "aria-hidden": "true", focusable: "false" }, ["use", { href: `${ICONS}#${name}` }]]);
}

const known = (lang) => (KNOWN.includes(lang) ? lang : "und");
const easeOut = (t) => 1 - (1 - t) ** 3;
const easeInOut = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const clamp01 = (t) => Math.min(1, Math.max(0, t));

/* A group's name, its label or its plain name, in its own language, marked when that is not the page's. */
function nameText(group) {
  const { text, lang } = group.name;
  return lang && lang !== LANG ? h("span", { lang }, text) : text;
}

function weave(figure, model) {
  const stage = figure.querySelector("[data-loom-stage]");
  /* A knot leads to its group's line in the summary under the loom, which opens first. */
  const groupHref = (group) => `#grp-${group.id}`;
  const openGroups = () => {
    const list = document.querySelector("#loom-summary details");
    if (list) list.open = true;
  };
  const total = model.groups.length;
  const card = h("div", { class: "loom-card", id: "loom-card", role: "tooltip", hidden: "" });
  (figure.querySelector("figcaption") || figure).append(h("p", { class: "loom__hint", id: "loom-hint" }, S.hint));

  let geo = null;
  let art = null;
  let keys = null;
  let width = 0;
  let items = [];
  let current = 0;
  let active = -1;
  let pinned = false;
  let woven = lessMotion.matches;
  let motion = null;
  const el = { threads: [], stops: [], overs: [], knots: [], tags: [], weft: null, clip: null };

  /* The static picture was already showing (a slow start): no need to weave what is already there. */
  const fallback = stage.querySelector(".loom__static");
  if (fallback && getComputedStyle(fallback).opacity === "1") woven = true;

  function draw() {
    width = Math.round(stage.clientWidth);
    if (!width) return;
    if (motion) finish();
    geo = layout(model, width);
    art = svg(["svg", {
      class: "loom-art",
      viewBox: `0 0 ${geo.width} ${geo.height}`,
      role: "img",
      "aria-label": S.art(model.counts),
      "aria-describedby": "loom-received loom-grouped",
    }, drawLoom(geo, { end: true })]);
    el.threads = [];
    el.stops = [];
    el.overs = [];
    el.knots = [];
    el.tags = [];
    art.querySelectorAll(".thread").forEach((node) => { el.threads[+node.dataset.t] = node; });
    art.querySelectorAll(".stop").forEach((node) => { el.stops[+node.dataset.t] = node; });
    art.querySelectorAll(".weft--over").forEach((node) => { el.overs[+node.dataset.t] = node; });
    art.querySelectorAll(".knot").forEach((node) => { el.knots[+node.dataset.g] = node; });
    art.querySelectorAll(".tag").forEach((node) => { el.tags[+node.dataset.g] = node; });
    el.weft = art.querySelector(".weft:not(.weft--over)");
    keys = drawKeys();
    stage.replaceChildren(art, keys, card);
    hide();
    if (!woven) prepare();
  }

  /* Focusable stand-ins for every knot and thread, over the picture, with one tab stop between them. */
  function drawKeys() {
    const root = svg(["svg", {
      class: "loom-keys",
      viewBox: `0 0 ${geo.width} ${geo.height}`,
      role: "group",
      "aria-label": S.keys,
      "aria-describedby": "loom-hint",
    }]);
    items = [];
    model.units.forEach((unit, u) => {
      if (unit.kind === "group") {
        const knot = geo.knots.find((k) => k.group === unit);
        const node = svg(["a", {
          class: "loom-key loom-key--knot",
          href: groupHref(unit),
          tabindex: "-1",
          "aria-label": S.knotName(unit, total),
          "aria-describedby": "loom-card",
        }, ["rect", { x: knot.x - knot.w / 2 - 5, y: knot.y - knot.h / 2 - 6, width: knot.w + 10, height: knot.h + 12, rx: 4 }]]);
        items.push({ kind: "knot", unit: u, group: unit, knot, node });
        root.append(node);
      }
      for (const t of unit.threads) {
        const g = geo.threads[t.i];
        const node = svg(["g", {
          class: "loom-key",
          role: "button",
          tabindex: "-1",
          "aria-label": S.threadName(t, total),
          "aria-describedby": "loom-card",
        }, ["rect", { x: g.x - geo.pitch / 2 + 0.5, y: g.top - 4, width: Math.max(2, geo.pitch - 1), height: g.bottom - g.top + (g.single ? 14 : 8), rx: 2 }]]);
        items.push({ kind: "thread", unit: u, thread: t, at: g, node });
        root.append(node);
      }
    });
    current = Math.min(current, items.length - 1);
    if (items[current]) items[current].node.setAttribute("tabindex", "0");
    return root;
  }

  /* Pointing */

  function pick(x, y) {
    for (const tag of geo.tags) {
      const b = tag.box;
      if (x >= b.x - 2 && x <= b.x + b.w + 2 && y >= b.y - 2 && y <= b.y + b.h + 2) return items.findIndex((it) => it.kind === "knot" && it.group === tag.group);
    }
    for (const knot of geo.knots) {
      if (Math.abs(x - knot.x) <= knot.w / 2 + 6 && Math.abs(y - knot.y) <= knot.h / 2 + 8) return items.findIndex((it) => it.kind === "knot" && it.group === knot.group);
    }
    const row = geo.rows.find((r) => y >= r.top - 4 && y <= r.bottom + 12);
    if (!row) return -1;
    let best = -1;
    let gap = Infinity;
    items.forEach((it, i) => {
      if (it.kind !== "thread" || it.at.row !== row.r) return;
      const d = Math.abs(threadX(it.at, Math.min(Math.max(y, it.at.top), it.at.bottom)) - x);
      if (d < gap) {
        gap = d;
        best = i;
      }
    });
    return gap <= Math.max(geo.pitch, 10) ? best : -1;
  }

  const local = (event) => {
    const box = stage.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };

  stage.addEventListener("pointermove", (event) => {
    if (!geo || card.contains(event.target)) return;
    if (pinned && event.pointerType === "mouse") return;
    if (event.pointerType !== "mouse" && !event.buttons) return;
    const { x, y } = local(event);
    const i = pick(x, y);
    if (i >= 0) show(i, y);
    else if (!pinned) hide();
  });

  stage.addEventListener("pointerleave", (event) => {
    if (event.pointerType === "mouse" && !pinned) hide();
  });

  /* A knot, chosen by pointer or with Enter, opens the summary before the page moves to its group. */
  stage.addEventListener("click", (event) => {
    if (event.target.closest?.(".loom-key--knot")) openGroups();
  });

  /* A tag leads to its group, like its knot. */
  stage.addEventListener("click", (event) => {
    if (!geo || card.contains(event.target) || event.target.closest?.(".loom-key--knot")) return;
    const { x, y } = local(event);
    const i = pick(x, y);
    if (i >= 0 && items[i].kind === "knot") {
      openGroups();
      location.assign(groupHref(items[i].group));
    }
  });

  stage.addEventListener("pointerdown", (event) => {
    if (!geo || card.contains(event.target) || event.target.closest?.(".loom-key--knot")) return;
    const { x, y } = local(event);
    const i = pick(x, y);
    if (i >= 0 && items[i].kind === "thread") {
      pinned = !(pinned && active === i) || event.pointerType !== "mouse";
      show(i, y);
      if (!pinned) hide();
    } else if (i < 0) {
      pinned = false;
      hide();
    }
  });

  /* The keyboard */

  /* Whether the focus is moving along the loom by the arrow keys, Home or End: then the loom scrolls, not the browser. */
  let moving = false;

  function moveTo(i) {
    if (!items.length) return;
    const next = Math.max(0, Math.min(items.length - 1, i));
    items[current]?.node.setAttribute("tabindex", "-1");
    current = next;
    items[current].node.setAttribute("tabindex", "0");
    moving = true;
    items[current].node.focus({ preventScroll: true });
    moving = false;
  }

  const unitStart = (u) => items.findIndex((it) => it.unit === u);

  stage.addEventListener("keydown", (event) => {
    if (!keys || !keys.contains(event.target)) return;
    const unit = items[current]?.unit ?? 0;
    const lastUnit = items.length ? items[items.length - 1].unit : 0;
    const go = {
      ArrowRight: () => moveTo(current + 1),
      ArrowLeft: () => moveTo(current - 1),
      ArrowDown: () => moveTo(unit < lastUnit ? unitStart(unit + 1) : current),
      ArrowUp: () => moveTo(current === unitStart(unit) && unit > 0 ? unitStart(unit - 1) : unitStart(unit)),
      Home: () => moveTo(0),
      End: () => moveTo(items.length - 1),
    }[event.key];
    if (go) {
      event.preventDefault();
      go();
    } else if (event.key === "Escape") {
      pinned = false;
      hide();
    } else if ((event.key === "Enter" || event.key === " ") && items[current]?.kind === "thread") {
      event.preventDefault();
      pinned = !pinned;
      show(current);
    }
  });

  stage.addEventListener("focusin", (event) => {
    const i = items.findIndex((it) => it.node === event.target);
    if (i < 0) return;
    if (motion) finish();
    if (i !== current) {
      items[current]?.node.setAttribute("tabindex", "-1");
      current = i;
      items[current].node.setAttribute("tabindex", "0");
    }
    show(i);
    if (moving) keepInView(items[i]);
    else if (byKeyboard(event.target)) afterScroll(() => keepInView(items[i]));
  });

  stage.addEventListener("focusout", (event) => {
    if (!stage.contains(event.relatedTarget) && !pinned) hide();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !card.hidden) {
      pinned = false;
      hide();
    }
  });

  /* The card and the highlight */

  function lift(item) {
    art.classList.add("is-pointing");
    art.querySelectorAll(".is-on, .is-kin").forEach((node) => node.classList.remove("is-on", "is-kin"));
    const on = (node) => node?.classList.add("is-on");
    if (item.kind === "thread") {
      const t = item.thread;
      [el.threads[t.i], el.stops[t.i], el.overs[t.i]].forEach(on);
      if (t.group) {
        on(el.knots[t.group.n - 1]);
        on(el.tags[t.group.n - 1]);
        for (const kin of t.group.threads) if (kin !== t) el.threads[kin.i]?.classList.add("is-kin");
      }
    } else {
      on(el.knots[item.group.n - 1]);
      on(el.tags[item.group.n - 1]);
      for (const t of item.group.threads) on(el.threads[t.i]);
    }
  }

  function fill(item) {
    if (item.kind === "thread") {
      const t = item.thread;
      const lang = known(t.lang);
      /* A proposal that may not be quoted shows a note in place of its words, under its id. */
      const words = t.quoted && t.words
        ? h("blockquote", { class: "loom-card__words", lang: t.lang === "und" ? null : t.lang }, h("p", null, `“${t.words}${t.cut ? "…" : ""}”`))
        : h("p", { class: "loom-card__note" }, t.quoted ? S.noWords : S.notQuoted);
      const flags = t.flags.length
        ? h("p", { class: "loom-card__note" }, S.flagged(t.flags.map((r) => (S.reasons[r] ? S.reasons[r](t) : r))))
        : null;
      const foot = t.group
        ? h("p", { class: "loom-card__foot" }, icon("knot"), h("span", null, `${S.groupOf(t.group, total)}: `, nameText(t.group),
          t.group.borderline ? [" ", h("span", { class: "tag" }, S.borderline)] : null))
        : h("p", { class: "loom-card__foot" }, icon("single"), h("span", null, S.single));
      card.replaceChildren(...[
        h("p", { class: "loom-card__meta" }, h("span", { class: "tag" }, S.synthetic), h("span", null, t.short)),
        h("p", { class: "loom-card__lang" }, icon(`swatch-${lang}`, `icon--${lang}`), h("span", null, S.words(t.lang))),
        words, flags, foot].filter(Boolean));
    } else {
      const g = item.group;
      card.replaceChildren(...[
        h("p", { class: "loom-card__meta" }, icon("knot"), h("span", null, S.groupOf(g, total)), g.label ? h("span", { class: "tag" }, S.labelNote) : null),
        h("p", { class: "loom-card__label" }, nameText(g)),
        h("p", { class: "loom-card__note" }, S.groupSize(g)),
        // A group at the edge of the engine's threshold, in the extension's words: a hint about the grouping only.
        g.borderline ? h("p", { class: "loom-card__note" }, h("span", { class: "tag" }, S.borderline), " ", S.borderlineShort) : null,
        h("p", { class: "loom-card__foot" }, S.open)].filter(Boolean));
    }
  }

  function place(item, y) {
    const W = stage.clientWidth;
    const H = stage.clientHeight;
    const narrow = W < 740;
    card.style.width = narrow ? `${W}px` : "";
    const cw = card.offsetWidth;
    const ch = card.offsetHeight;
    const row = geo.rows[item.kind === "knot" ? item.knot.row : item.at.row];
    let left;
    let top;
    if (narrow) {
      left = 0;
      const below = row.bottom + 18;
      top = below + ch <= H ? below : Math.max(0, row.top - ch - 10);
    } else {
      const ay = y ?? row.knotY;
      const ax = item.kind === "knot" ? item.knot.x : threadX(item.at, Math.min(Math.max(ay, item.at.top), item.at.bottom));
      left = ax + 22 + cw <= W ? ax + 22 : Math.max(0, ax - 22 - cw);
      top = Math.min(Math.max(0, ay - ch / 2), Math.max(0, H - ch));
    }
    card.style.left = `${Math.round(left)}px`;
    card.style.top = `${Math.round(top)}px`;
  }

  function show(i, y) {
    const item = items[i];
    if (!item) return;
    if (motion) finish();
    if (active !== i) {
      active = i;
      lift(item);
      fill(item);
    }
    card.hidden = false;
    place(item, y);
  }

  /*
    A card opened from the keyboard stays on screen. The browser scrolls only
    the focused thread or knot into view, and on a narrow or zoomed screen the
    card opens under its row, so it could sit partly below the window. Scroll
    just enough to show the card with its thread or knot, or, if both do not
    fit, with the end of it next to the card. On a screen shorter than that,
    the end of the thread and the top of the card come first, so the focus
    still shows. A pointer never scrolls the page.
  */
  function keepInView(item) {
    if (card.hidden || items[active] !== item) return;
    const view = window.visualViewport;
    const top = (view ? view.offsetTop : 0) + EDGE;
    const bottom = (view ? view.offsetTop + view.height : window.innerHeight) - EDGE;
    const box = card.getBoundingClientRect();
    const key = item.node.getBoundingClientRect();
    const end = key.bottom <= box.top
      ? [Math.max(key.top, key.bottom - PEEK), key.bottom]
      : key.top >= box.bottom ? [key.top, Math.min(key.bottom, key.top + PEEK)] : [box.top, box.bottom];
    const whole = [Math.min(box.top, key.top), Math.max(box.bottom, key.bottom)];
    const near = [Math.min(box.top, end[0]), Math.max(box.bottom, end[1])];
    const fits = ([from, to]) => to - from <= bottom - top;
    const [from, to] = fits(whole) ? whole : near;
    const by = from < top || !fits([from, to]) ? from - top : Math.max(0, to - bottom);
    if (by) window.scrollTo({ top: window.scrollY + by });
  }

  function hide() {
    active = -1;
    card.hidden = true;
    art?.classList.remove("is-pointing");
    art?.querySelectorAll(".is-on, .is-kin").forEach((node) => node.classList.remove("is-on", "is-kin"));
  }

  /* Weaving, once: the warp drops from the beam, the weft crosses and ties each group as it passes, the tags hang last. */

  function prepare() {
    const defs = svg(["defs", null, ["clipPath", { id: "loom-warp" }, ["rect", { x: 0, y: 0, width: geo.width, height: 0 }]]]);
    art.prepend(defs);
    el.clip = defs.querySelector("rect");
    art.querySelector(".warp").setAttribute("clip-path", "url(#loom-warp)");
    art.querySelector(".stops").setAttribute("clip-path", "url(#loom-warp)");
    for (const t of geo.threads) if (!t.single) el.threads[t.i].setAttribute("d", threadPath(t, 0));
    el.weft.style.strokeDasharray = `${geo.weft.length} ${geo.weft.length}`;
    el.weft.style.strokeDashoffset = `${geo.weft.length}`;
    for (const node of [...el.knots, ...el.overs, ...el.tags]) if (node) node.style.opacity = "0";
    for (const node of el.stops) if (node) node.style.opacity = "0";
  }

  function finish() {
    if (motion) cancelAnimationFrame(motion.frame);
    motion = null;
    woven = true;
    removeEventListener("pointerdown", finish, true);
    removeEventListener("keydown", finish, true);
    if (!art) return;
    art.querySelector("defs")?.remove();
    art.querySelector(".warp")?.removeAttribute("clip-path");
    art.querySelector(".stops")?.removeAttribute("clip-path");
    for (const t of geo.threads) if (!t.single) el.threads[t.i].setAttribute("d", threadPath(t, 1));
    el.weft.style.strokeDasharray = "";
    el.weft.style.strokeDashoffset = "";
    for (const node of [...el.knots, ...el.overs, ...el.tags, ...el.stops]) {
      if (!node) continue;
      node.style.opacity = "";
      node.removeAttribute("transform");
    }
  }

  function play() {
    if (woven || motion || !art) return;
    const whole = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--dur-weave")) || 3200;
    const T = { warp: whole * 0.22, weftFrom: whole * 0.14, weft: whole * 0.64, tie: whole * 0.14, tags: whole * 0.16 };
    const L = geo.weft.length;
    const marks = geo.weft.marks;
    const knotOf = new Map(geo.knots.map((k) => [k.group, k]));
    const tied = new Map();
    const start = performance.now();
    motion = { frame: 0 };
    addEventListener("pointerdown", finish, true);
    addEventListener("keydown", finish, true);
    const step = (now) => {
      if (!motion) return;
      const t = now - start;
      el.clip.setAttribute("height", String(geo.height * easeOut(clamp01(t / T.warp))));
      const head = L * easeInOut(clamp01((t - T.weftFrom) / T.weft));
      el.weft.style.strokeDashoffset = `${L - head}`;
      for (const mark of marks) {
        if (mark.at > head) continue;
        if (!tied.has(mark.unit)) tied.set(mark.unit, now);
        const k = easeOut(clamp01((now - tied.get(mark.unit)) / T.tie));
        if (mark.unit.kind === "group") {
          for (const th of mark.unit.threads) el.threads[th.i].setAttribute("d", threadPath(geo.threads[th.i], k));
          const knot = knotOf.get(mark.unit);
          const node = el.knots[mark.unit.n - 1];
          const s = 0.4 + 0.6 * k;
          node.style.opacity = String(k);
          node.setAttribute("transform", `translate(${knot.x} ${knot.y}) scale(${s}) translate(${-knot.x} ${-knot.y})`);
        } else {
          const i = mark.unit.threads[0].i;
          if (el.stops[i]) el.stops[i].style.opacity = String(k);
          if (el.overs[i]) el.overs[i].style.opacity = String(k);
        }
      }
      const hang = clamp01((t - T.weftFrom - T.weft) / T.tags);
      el.tags.forEach((node, g) => {
        if (!node) return;
        const k = easeOut(clamp01(hang * 1.6 - (g % 7) * 0.08));
        node.style.opacity = String(k);
        node.setAttribute("transform", `translate(0 ${(-5 * (1 - k)).toFixed(2)})`);
      });
      if (t >= T.weftFrom + T.weft + T.tags + T.tie) finish();
      else motion.frame = requestAnimationFrame(step);
    };
    motion.frame = requestAnimationFrame(step);
  }

  draw();
  /* Weave as soon as any part of the stage is in view, so a first screen that shows only its top never ends on a bare beam. */
  if (!woven && "IntersectionObserver" in window) {
    const watch = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        watch.disconnect();
        play();
      }
    }, { threshold: 0 });
    watch.observe(stage);
  } else if (!woven) {
    play();
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && motion) finish();
  });

  let pending = 0;
  new ResizeObserver(() => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(() => {
      if (Math.round(stage.clientWidth) !== width) draw();
    });
  }).observe(stage);
}

/*
  An address of a group, #grp-g1 and so on, points into the summary under the
  loom, whose list is folded. Not every browser unfolds it for the address,
  so this does, and brings the group's line into view.
*/
function showGroupAsked() {
  if (!/^#grp-[\w-]+$/.test(location.hash)) return;
  const line = document.getElementById(location.hash.slice(1));
  const list = line?.closest("details");
  if (!list || list.open) return;
  list.open = true;
  line.scrollIntoView();
}

addEventListener("hashchange", showGroupAsked);
showGroupAsked();

async function start() {
  const figure = document.querySelector("[data-loom]");
  if (!figure) return;
  const stage = figure.querySelector("[data-loom-stage]");
  try {
    const [doc, book] = await result();
    const model = buildModel(doc, book && book.proposals, LANG);
    if (!model.threads.length) throw new Error("no proposals to weave");
    weave(figure, model);
  } catch (error) {
    stage?.classList.add("is-static");
    console.warn(`The loom keeps its static picture: ${error.message}`);
  }
}

start();
