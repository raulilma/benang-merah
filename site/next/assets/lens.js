/*
  The language lens on the /next/ pages.

  tools/site_lens.mjs writes the lens as two static pictures, before and after
  the engine centres each language, with their text. This script turns them
  into one picture with a switch: every mark moves from one position to the
  other (at once, when the reader asks for less motion), so a reader can
  follow one proposal across the step. Pointing at a mark, tapping it or
  reaching it with the keyboard shows the start of its proposal with the
  Synthetic tag, and lights up the other members of its group, read from the
  engine's result by proposal id. Without this script, or if a file cannot be
  read, the page keeps both pictures and all their text.

  Text from the data files is always inserted as text, never as HTML.
*/

import { buildModel, excerpt } from "./weave.js";
import { STRINGS } from "./strings.js";
import { LENS } from "./lens-strings.js";

const LANG = document.documentElement.lang === "en" ? "en" : "id";
const S = STRINGS[LANG];
const T = LENS[LANG];
const SVG = "http://www.w3.org/2000/svg";
const CLUSTERS = new URL("../../data/synthetic.clusters.json", import.meta.url);
const PROPOSALS = new URL("../data/synthetic.proposals.json", import.meta.url);
const ICONS = new URL("icons.svg", import.meta.url).href;
const KNOWN = ["id", "jv", "en"];
const STATES = ["before", "after"];
/* How close, in pixels, the pointer must come to a mark for it to answer. */
const REACH = 22;
/* How long the move from one state to the other takes, unless the page's --dur-lens says otherwise. */
const MOVE = 1100;
/* How much of the start of a proposal the card shows. */
const WORDS = 110;
const lessMotion = matchMedia("(prefers-reduced-motion: reduce)");

const known = (lang) => (KNOWN.includes(lang) ? lang : "und");
const easeInOut = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const percent = (node, name) => parseFloat(node.getAttribute(name));
const fixed = (value) => `${value.toFixed(2)}%`;

function build(ns, tag, attrs, kids) {
  const el = ns ? document.createElementNS(ns, tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value !== null && value !== undefined && value !== false) el.setAttribute(key, String(value));
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) el.append(kid);
  return el;
}

const h = (tag, attrs, ...kids) => build(null, tag, attrs, kids);
const s = (tag, attrs, ...kids) => build(SVG, tag, attrs, kids);

const icon = (name) => s("svg", { class: "icon", "aria-hidden": "true", focusable: "false" }, s("use", { href: `${ICONS}#${name}` }));
const mark = (lang) => s("svg", { class: "lens-mark", "aria-hidden": "true", focusable: "false" },
  s("use", { href: `#lens-m-${known(lang)}`, class: `lens-pt lens-pt--${known(lang)}`, x: "50%", y: "50%" }));

async function load(url) {
  const response = await fetch(url, { credentials: "same-origin" });
  if (!response.ok) throw new Error(`${url.pathname}: HTTP ${response.status}`);
  return response.json();
}

/* A label in its own language, marked when that is not the page's. */
function labelText(label) {
  if (!label) return S.noLabel;
  return label.lang && label.lang !== LANG ? h("span", { lang: label.lang }, label.text) : label.text;
}

function lens(body) {
  const panel = Object.fromEntries(STATES.map((state) => [state, body.querySelector(`[data-lens-state="${state}"]`)]));
  if (!panel.before || !panel.after) return;
  const art = panel.before.querySelector(".lens-plot");
  const twin = panel.after.querySelector(".lens-plot");
  const stage = panel.before.querySelector("[data-lens-stage]");
  const name = panel.before.querySelector("[data-lens-name]");
  const says = panel.before.querySelector("[data-lens-says]");
  if (!art || !twin || !stage || !name || !says) return;

  /* Both pictures hold the same marks and threads in the same order: pair them, or stay static. */
  const after = new Map([...twin.querySelectorAll(".lens-pt")].map((node) => [node.dataset.id, node]));
  const points = [...art.querySelectorAll(".lens-pt")].map((node) => {
    const other = after.get(node.dataset.id);
    if (!other) return null;
    const lang = (node.getAttribute("class").match(/lens-pt--([a-z]+)/) || [])[1] || "und";
    return {
      node,
      id: node.dataset.id,
      lang,
      at: { before: [percent(node, "x"), percent(node, "y")], after: [percent(other, "x"), percent(other, "y")] },
      now: [percent(node, "x"), percent(node, "y")],
    };
  });
  const lines = [...art.querySelectorAll(".lens-tie line")];
  const otherLines = [...twin.querySelectorAll(".lens-tie line")];
  if (!points.length || points.includes(null) || after.size !== points.length || lines.length !== otherLines.length) return;
  const ENDS = ["x1", "y1", "x2", "y2"];
  const ties = lines.map((node, i) => ({
    node,
    at: { before: ENDS.map((end) => percent(node, end)), after: ENDS.map((end) => percent(otherLines[i], end)) },
  }));
  const text = Object.fromEntries(STATES.map((state) => [state, {
    name: panel[state].querySelector("[data-lens-name]").textContent,
    says: panel[state].querySelector("[data-lens-says]").textContent,
  }]));
  const rows = [...body.querySelectorAll("[data-lens-row]")];
  const layer = art.querySelector(".lens-pts");

  let state = "before";
  let mix = 0;
  let motion = null;
  let items = [];
  let current = 0;
  let active = -1;
  let pinned = false;
  let keys = null;
  let total = 0;
  const card = h("div", { class: "lens-card", id: "lens-card", role: "tooltip", hidden: "" });

  /* The switch, and the picture after centring folded into the one before it. */
  const button = h("button", { type: "button", class: "lens-switch", role: "switch", "aria-checked": "false" },
    h("span", { class: "lens-switch__label" }, T.switchLabel),
    h("span", { class: "lens-switch__ends", "aria-hidden": "true" },
      h("span", { class: "lens-switch__end lens-switch__end--before" }, T.before),
      h("span", { class: "lens-switch__track" }, h("span", { class: "lens-switch__thumb" })),
      h("span", { class: "lens-switch__end lens-switch__end--after" }, T.after)));
  panel.before.prepend(h("div", { class: "lens__controls" }, button));
  panel.after.hidden = true;
  body.classList.add("is-live");
  says.setAttribute("aria-live", "polite");
  rows.forEach((row) => row.classList.toggle("is-current", row.dataset.lensRow === state));

  /* Every mark and thread a share k of the way from before (0) to after (1). */
  function place(k) {
    mix = k;
    for (const p of points) {
      p.now = [0, 1].map((d) => p.at.before[d] + (p.at.after[d] - p.at.before[d]) * k);
      p.node.setAttribute("x", fixed(p.now[0]));
      p.node.setAttribute("y", fixed(p.now[1]));
      if (p.key) {
        p.key.firstChild.setAttribute("cx", fixed(p.now[0]));
        p.key.firstChild.setAttribute("cy", fixed(p.now[1]));
      }
    }
    for (const t of ties) {
      ENDS.forEach((end, d) => t.node.setAttribute(end, fixed(t.at.before[d] + (t.at.after[d] - t.at.before[d]) * k)));
    }
  }

  function go(next) {
    state = next;
    button.setAttribute("aria-checked", String(next === "after"));
    name.textContent = text[next].name;
    says.textContent = text[next].says;
    rows.forEach((row) => row.classList.toggle("is-current", row.dataset.lensRow === next));
    const goal = next === "after" ? 1 : 0;
    if (motion) cancelAnimationFrame(motion.frame);
    motion = null;
    if (lessMotion.matches || document.hidden || mix === goal) {
      place(goal);
      settle();
      return;
    }
    const whole = parseFloat(getComputedStyle(body).getPropertyValue("--dur-lens")) || MOVE;
    const from = mix;
    const length = whole * Math.abs(goal - from);
    const start = performance.now();
    card.hidden = true;
    motion = { frame: 0 };
    const step = (now) => {
      if (!motion) return;
      const t = Math.min(1, (now - start) / length);
      place(from + (goal - from) * easeInOut(t));
      if (t < 1) motion.frame = requestAnimationFrame(step);
      else {
        motion = null;
        settle();
      }
    };
    motion.frame = requestAnimationFrame(step);
  }

  button.addEventListener("click", () => go(state === "before" ? "after" : "before"));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && motion) go(state);
  });

  /* Once the marks rest, a lit proposal shows its card again where its mark now is. */
  function settle() {
    if (active >= 0) {
      card.hidden = false;
      placeCard(items[active]);
    }
  }

  /* Pointing */

  function pick(event, reach) {
    const box = art.getBoundingClientRect();
    let best = -1;
    let gap = reach;
    items.forEach((item, i) => {
      const x = box.left + (item.point.now[0] / 100) * box.width;
      const y = box.top + (item.point.now[1] / 100) * box.height;
      const d = Math.hypot(event.clientX - x, event.clientY - y);
      if (d < gap) {
        gap = d;
        best = i;
      }
    });
    return best;
  }

  stage.addEventListener("pointermove", (event) => {
    if (!items.length || card.contains(event.target) || event.pointerType !== "mouse" || pinned || motion) return;
    const i = pick(event, REACH);
    if (i >= 0) show(i);
    else hide();
  });

  stage.addEventListener("pointerleave", (event) => {
    if (event.pointerType === "mouse" && !pinned) hide();
  });

  stage.addEventListener("pointerdown", (event) => {
    if (!items.length || card.contains(event.target)) return;
    const i = pick(event, event.pointerType === "mouse" ? REACH : REACH * 1.4);
    if (i >= 0) {
      pin(pinned && active === i ? -1 : i);
    } else {
      pin(-1);
    }
  });

  /* The keyboard */

  function moveTo(i) {
    if (!items.length) return;
    const next = Math.max(0, Math.min(items.length - 1, i));
    items[current]?.node.setAttribute("tabindex", "-1");
    current = next;
    items[current].node.setAttribute("tabindex", "0");
    items[current].node.focus();
  }

  const unitStart = (u) => items.findIndex((item) => item.unit === u);

  stage.addEventListener("keydown", (event) => {
    if (!keys || !keys.contains(event.target)) return;
    const unit = items[current]?.unit ?? 0;
    const last = items.length ? items[items.length - 1].unit : 0;
    const move = {
      ArrowRight: () => moveTo(current + 1),
      ArrowLeft: () => moveTo(current - 1),
      ArrowDown: () => moveTo(unit < last ? unitStart(unit + 1) : current),
      ArrowUp: () => moveTo(current === unitStart(unit) && unit > 0 ? unitStart(unit - 1) : unitStart(unit)),
      Home: () => moveTo(0),
      End: () => moveTo(items.length - 1),
    }[event.key];
    if (move) {
      event.preventDefault();
      move();
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      pin(pinned && active === current ? -1 : current);
    }
  });

  stage.addEventListener("focusin", (event) => {
    const i = items.findIndex((item) => item.node === event.target);
    if (i < 0) return;
    if (i !== current) {
      items[current]?.node.setAttribute("tabindex", "-1");
      current = i;
      items[current].node.setAttribute("tabindex", "0");
    }
    if (pinned) pin(i);
    else show(i);
  });

  stage.addEventListener("focusout", (event) => {
    if (!stage.contains(event.relatedTarget) && !pinned) hide();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && active >= 0) pin(-1);
  });

  /* The card and the light */

  function pin(i) {
    pinned = i >= 0;
    items.forEach((item, k) => item.node.setAttribute("aria-pressed", String(k === i)));
    if (pinned) show(i);
    else hide();
  }

  function light(item) {
    art.classList.add("is-pointing");
    art.querySelectorAll(".is-on, .is-kin").forEach((node) => node.classList.remove("is-on", "is-kin"));
    keys.querySelectorAll(".is-on").forEach((node) => node.classList.remove("is-on"));
    item.node.classList.add("is-on");
    for (const kin of item.kin) {
      kin.node.classList.add("is-kin");
      layer.append(kin.node);
    }
    item.point.node.classList.add("is-on");
    layer.append(item.point.node);
    item.tie?.classList.add("is-on");
  }

  function fill(item) {
    const t = item.thread;
    const lang = item.point.lang;
    const cut = t.words ? excerpt(t.words, WORDS) : null;
    const words = cut
      ? h("blockquote", { class: "lens-card__words", lang: lang === "und" ? null : lang }, h("p", null, `“${cut.words}${cut.cut || t.cut ? "…" : ""}”`))
      : h("p", { class: "lens-card__note" }, S.noWords);
    const foot = t.group
      ? h("p", { class: "lens-card__foot" }, icon("knot"), h("span", null, `${S.groupOf(t.group, total)}: `, labelText(t.group.label), `. ${T.kin(item.kin.length)}`))
      : h("p", { class: "lens-card__foot" }, icon("single"), h("span", null, S.single));
    card.replaceChildren(
      h("p", { class: "lens-card__meta" }, h("span", { class: "tag" }, S.synthetic), h("span", null, t.short)),
      h("p", { class: "lens-card__lang" }, mark(lang), h("span", null, S.words(lang))),
      words,
      foot);
  }

  /*
    Beside the lit group on a wide picture, so the card covers neither the
    mark nor its red threads where there is room. On a narrow one, under the
    picture when the window has room for it there, otherwise across the top
    or the bottom of the picture, away from the group.
  */
  function placeCard(item) {
    const W = stage.clientWidth;
    const H = stage.clientHeight;
    const narrow = W < 520;
    card.style.width = narrow ? `${W}px` : "";
    const cw = card.offsetWidth;
    const ch = card.offsetHeight;
    const at = (p) => [(p.now[0] / 100) * W, (p.now[1] / 100) * H];
    const [x, y] = at(item.point);
    const lit = [item.point, ...item.kin].map(at);
    const xs = lit.map(([px]) => px);
    const ys = lit.map(([, py]) => py);
    const box = { left: Math.min(...xs) - 14, right: Math.max(...xs) + 14, top: Math.min(...ys) - 14, bottom: Math.max(...ys) + 14 };
    const clampX = (left) => Math.min(Math.max(0, left), Math.max(0, W - cw));
    const clampY = (top) => Math.min(Math.max(0, top), Math.max(0, H - ch));
    let left = 0;
    let top = 0;
    if (narrow) {
      const room = innerHeight - stage.getBoundingClientRect().bottom;
      const clearBelow = box.bottom <= H - ch;
      const clearAbove = box.top >= ch;
      top = room >= ch + 12 ? H + 6 : clearBelow ? H - ch : clearAbove ? 0 : y > H / 2 ? 0 : H - ch;
    } else {
      const options = [
        [box.right + 8, clampY(y - ch / 2)],
        [box.left - 8 - cw, clampY(y - ch / 2)],
        [clampX(x - cw / 2), box.bottom + 8],
        [clampX(x - cw / 2), box.top - 8 - ch],
        [x + 22, clampY(y - ch / 2)],
        [x - 22 - cw, clampY(y - ch / 2)],
      ];
      const fits = ([l, t]) => l >= 0 && l + cw <= W && t >= 0 && t + ch <= H;
      [left, top] = options.find(fits) || [clampX(x + 22), clampY(y - ch / 2)];
    }
    card.style.left = `${Math.round(left)}px`;
    card.style.top = `${Math.round(top)}px`;
  }

  function show(i) {
    const item = items[i];
    if (!item) return;
    if (active !== i) {
      active = i;
      light(item);
      fill(item);
    }
    if (motion) return;
    card.hidden = false;
    placeCard(item);
  }

  function hide() {
    active = -1;
    card.hidden = true;
    art.classList.remove("is-pointing");
    art.querySelectorAll(".is-on, .is-kin").forEach((node) => node.classList.remove("is-on", "is-kin"));
    keys?.querySelectorAll(".is-on").forEach((node) => node.classList.remove("is-on"));
  }

  new ResizeObserver(() => {
    if (active >= 0 && !card.hidden) placeCard(items[active]);
  }).observe(stage);

  /* With the engine's result: a focusable stand-in for every mark, in the loom's order, and the cards. */
  return function connect(model) {
    const byId = new Map(points.map((p) => [p.id, p]));
    const ties = new Map([...art.querySelectorAll(".lens-tie")].map((node) => [node.dataset.g, node]));
    total = model.groups.length;
    keys = s("svg", { class: "lens-keys", role: "group", "aria-label": T.keys, "aria-describedby": "lens-hint" });
    items = [];
    model.units.forEach((unit, u) => {
      for (const t of unit.threads) {
        const point = byId.get(t.id);
        if (!point) continue;
        const kin = t.group ? t.group.threads.filter((other) => other !== t).map((other) => byId.get(other.id)).filter(Boolean) : [];
        const node = s("g", {
          class: "lens-key",
          role: "button",
          tabindex: "-1",
          "aria-pressed": "false",
          "aria-label": S.threadName({ ...t, lang: point.lang }, total),
          "aria-describedby": "lens-card",
        }, s("circle", { cx: fixed(point.now[0]), cy: fixed(point.now[1]), r: 11 }));
        point.key = node;
        items.push({ unit: u, thread: t, point, kin, node, tie: t.group ? ties.get(t.group.id) : null });
        keys.append(node);
      }
    });
    if (!items.length) return;
    items[0].node.setAttribute("tabindex", "0");
    keys.addEventListener("click", (event) => {
      const i = items.findIndex((item) => item.node === event.target.closest?.(".lens-key"));
      if (i >= 0) pin(pinned && active === i ? -1 : i);
    });
    stage.append(keys, card);
    const caption = body.querySelector(".lens__legend");
    caption?.append(h("p", { class: "lens__hint", id: "lens-hint" }, T.hint));
  };
}

async function start() {
  const body = document.querySelector("[data-lens]");
  if (!body) return;
  const connect = lens(body);
  if (!connect) return;
  try {
    const [doc, book] = await Promise.all([load(CLUSTERS), load(PROPOSALS)]);
    connect(buildModel(doc, book && book.proposals, LANG));
  } catch (error) {
    console.warn(`The lens moves, but cannot show its proposals: ${error.message}`);
  }
}

start();
