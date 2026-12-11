/*
  The synthetic Wikithon as grouped by the engine, and the curator simulation.

  Both views read one clusters document (schema/clusters.schema.json) and share
  one state: a list of revisions, like the history of the wiki page that holds
  the result. Each curator action adds a revision; restoring an old one adds a
  new revision too, as on a wiki. Nothing leaves the browser and nothing is
  stored: a reload starts again from the engine's result.
*/

import { LANG, h, num, fixed, threshold, isNumber, bar, langName, shortId, announce, truncate, dateFormat, timeFormat } from "./lib.js";
import { T } from "./strings.js";

/* Flags that hide words in quotes until a person has read the proposal. */
const SCREENING = ["personal_data", "link", "needs_care", "unscreened_script"];

function syntheticTag() {
  return h("span", { class: "tag tag--synthetic" }, T.synthetic);
}

/* The author's words first, in their language; a reading aid after, with its label. */
function excerptView(excerpt) {
  const parts = [
    h("p", { class: "excerpt__meta" },
      h("span", { class: "excerpt__lang" }, T.authorWords(langName(excerpt.lang))),
      syntheticTag(),
      h("span", { class: "excerpt__id" }, shortId(excerpt.response_id))),
    h("blockquote", { class: "excerpt__text", lang: excerpt.lang }, h("p", null, excerpt.text)),
  ];
  if (excerpt.gloss && excerpt.gloss.text) {
    const glossLang = langName(excerpt.gloss.lang);
    const label = excerpt.gloss.source === "dictionary" ? T.glossDictionary(glossLang) : T.glossAuthor(glossLang);
    parts.push(h("div", { class: "gloss" },
      h("p", { class: "gloss__label" }, label),
      h("p", { class: "gloss__text", lang: excerpt.gloss.lang }, excerpt.gloss.text)));
  }
  /* Where the engine hid words or cut the quote short; the page has the full text. */
  const notes = ["masked", "truncated"].filter((key) => excerpt[key] === true).map((key) => T[key]);
  if (notes.length) parts.push(h("p", { class: "excerpt__note" }, notes.join(" ")));
  return parts;
}

/* A label in the page's language where there is one, otherwise in the language it was written in. */
function labelOf(label) {
  const text = (label && label.text) || {};
  for (const key of [LANG, "id", "en"]) {
    if (text[key]) return { text: text[key], lang: key };
  }
  const first = Object.keys(text)[0];
  return first ? { text: text[first], lang: first } : { text: "", lang: LANG };
}

function sortedCounts(counts) {
  return Object.entries(counts || {}).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

function languageChips(counts) {
  return h("ul", { class: "chips" },
    sortedCounts(counts).map(([code, n]) => h("li", { class: "chip" }, langName(code), " ", h("b", null, num(n)))));
}

/* The part of each group that curators change: label and curation. */
function cloneLayer(groups) {
  return groups.map((g) => ({
    id: g.id,
    label: { text: Object.assign({}, g.label.text), source: g.label.source },
    curation: Object.assign({ status: "auto", priority: false }, g.curation),
  }));
}

export function createWikithon(doc, wikithonRoot, curatorRoot) {
  const byId = new Map(doc.groups.map((g) => [g.id, g]));
  const memberOf = new Map();
  for (const g of doc.groups) for (const m of g.members) memberOf.set(m, g.id);
  const uniqueIds = new Set(doc.unique.map((u) => u.response_id));
  const pageTitle = `BenangMerah:${String(doc.wikithon.id).replace(/^Wikithon:/, "")}`;
  const openGroups = new Set(doc.groups.length ? [doc.groups[0].id] : []);

  const state = { revisions: [], selected: null, editing: null, error: "" };

  function resetState() {
    state.revisions = [{
      n: 0,
      user: T.engineUser,
      time: new Date(),
      summary: T.edits.import(doc.generator.version),
      changes: [],
      layer: cloneLayer(doc.groups),
    }];
    state.selected = doc.groups.length ? doc.groups[0].id : null;
    state.editing = null;
    state.error = "";
  }

  const layer = () => state.revisions[state.revisions.length - 1].layer;
  const layerGroup = (id) => layer().find((g) => g.id === id);

  /* What a wiki diff of the JSON page would show. */
  function diffLayers(before, after) {
    const out = [];
    const show = (v) => (v === undefined ? "(none)" : JSON.stringify(v));
    for (const b of before) {
      const a = after.find((x) => x.id === b.id);
      const keys = new Set([...Object.keys(b.label.text), ...Object.keys(a.label.text)]);
      for (const k of keys) {
        if (b.label.text[k] !== a.label.text[k]) out.push(`${b.id}.label.text.${k}: ${show(b.label.text[k])} → ${show(a.label.text[k])}`);
      }
      if (b.label.source !== a.label.source) out.push(`${b.id}.label.source: ${show(b.label.source)} → ${show(a.label.source)}`);
      for (const k of ["status", "priority", "merged_into"]) {
        if (b.curation[k] !== a.curation[k]) out.push(`${b.id}.curation.${k}: ${show(b.curation[k])} → ${show(a.curation[k])}`);
      }
    }
    return out;
  }

  function commit(summary, mutate) {
    const before = layer();
    const after = cloneLayer(before);
    mutate(after);
    const changes = diffLayers(before, after);
    if (!changes.length) return;
    const n = state.revisions.length;
    state.revisions.push({ n, user: T.curatorUser, time: new Date(), summary, changes, layer: after });
    render();
    announce(T.saved(n, summary));
  }

  /* Actions. Each one becomes a revision, like an edit on the wiki. */

  function rename(id, text) {
    const old = labelOf(layerGroup(id).label).text;
    commit(old ? T.edits.rename(id, old, text) : T.edits.name(id, text), (groups) => {
      const target = groups.find((x) => x.id === id);
      target.label.text[LANG] = text;
      target.label.source = "curator";
    });
  }

  function toggleConfirm(id) {
    const confirmed = layerGroup(id).curation.status === "confirmed";
    commit(confirmed ? T.edits.unconfirm(id) : T.edits.confirm(id), (groups) => {
      groups.find((x) => x.id === id).curation.status = confirmed ? "auto" : "confirmed";
    });
  }

  function togglePriority(id) {
    const priority = Boolean(layerGroup(id).curation.priority);
    commit(priority ? T.edits.unpriority(id) : T.edits.priority(id), (groups) => {
      groups.find((x) => x.id === id).curation.priority = !priority;
    });
  }

  function merge(id, into) {
    commit(T.edits.merge(id, into), (groups) => {
      for (const g of groups) {
        if (g.id === id || g.curation.merged_into === id) {
          g.curation.status = "merged";
          g.curation.merged_into = into;
        }
      }
    });
  }

  function unmerge(id) {
    commit(T.edits.unmerge(id), (groups) => {
      const g = groups.find((x) => x.id === id);
      g.curation.status = "auto";
      delete g.curation.merged_into;
    });
  }

  function restore(n) {
    const source = state.revisions[n];
    commit(T.edits.restore(n), (groups) => {
      groups.splice(0, groups.length, ...cloneLayer(source.layer));
    });
  }

  /* The grouped Wikithon: parts that never change */

  const groupsHost = h("div", { class: "block" });

  function thresholdNote(settings) {
    const t = settings.threshold;
    if (!t || !isNumber(t.value)) return null;
    const lines = [];
    if (t.mode === "auto") {
      lines.push(T.thresholdAuto(threshold(t.value)));
      if (isNumber(t.prior)) lines.push(t.prior_source === "registry" ? T.priorRegistry(threshold(t.prior)) : T.priorQuantile(threshold(t.prior)));
      if (isNumber(t.floor) && isNumber(t.prior) && t.prior < t.floor) lines.push(T.floorRaised(threshold(t.floor)));
      if (Array.isArray(t.searched) && t.searched.length === 2) lines.push(T.searched(threshold(t.searched[0]), threshold(t.searched[1])));
      if (Array.isArray(t.stable) && t.stable.length === 2) lines.push(T.stable(threshold(t.stable[0]), threshold(t.stable[1])));
    } else {
      lines.push(T.thresholdFixed(threshold(t.value)));
    }
    if (settings.centre && settings.centre.applied) lines.push(T.centredNote);
    return h("p", null, lines.join(" "));
  }

  function renderWikithon() {
    const summary = doc.summary;
    const q = doc.wikithon.question || {};
    const main = q[LANG] ? LANG : Object.keys(q)[0];
    const others = Object.keys(q).filter((k) => k !== main);

    const question = h("figure", { class: "question" },
      h("figcaption", { class: "label" }, T.question, " ", syntheticTag()),
      h("blockquote", { class: "asked", lang: main }, h("p", null, q[main])),
      others.length ? h("div", { class: "also" },
        h("p", { class: "also__label" }, T.alsoAsked),
        h("ul", null, others.map((k) => h("li", null, h("span", { class: "lang-name" }, langName(k)), " ", h("span", { lang: k }, q[k]))))) : null);

    const figures = h("ul", { class: "figures", "aria-label": T.figures },
      [
        [summary.responses_total, T.figTotal],
        [doc.groups.length, T.figGroups],
        [summary.responses_grouped, T.figGrouped],
        [summary.responses_unique, T.figUnique],
        [summary.responses_flagged, T.figFlagged],
      ].map(([value, what]) => h("li", null, h("span", { class: "value" }, num(value)), " ", h("span", { class: "what" }, what))));

    const langs = sortedCounts(summary.languages);
    const most = Math.max(1, ...langs.map((x) => x[1]));
    const meters = h("div", { class: "block" },
      h("h3", null, T.langsTitle),
      h("ul", { class: "meters" },
        langs.map(([code, n]) => h("li", null,
          h("span", null, langName(code)), bar(n / most, "bar"), h("span", { class: "n" }, num(n))))),
      h("p", { class: "small soft run" }, T.langsNote));

    const gen = doc.generator || {};
    const settings = gen.settings || {};
    const run = h("div", { class: "small run" },
      h("p", null, T.runLine(gen.version, dateFormat.format(new Date(doc.generated_at)), gen.embedding)),
      thresholdNote(settings),
      Object.keys(settings).length ? h("details", null,
        h("summary", null, T.settings),
        h("dl", null, Object.entries(settings).map(([k, v]) => [
          h("dt", null, k),
          h("dd", null, typeof v === "string" ? v : JSON.stringify(v, null, 1).replace(/\n\s*/g, " ")),
        ]))) : null);

    wikithonRoot.replaceChildren(question, figures, h("div", { class: "pair pair--even" }, meters, h("div", { class: "block" }, run)), groupsHost, uniqueBlock(), flagsBlock());
  }

  /* The grouped Wikithon: the list of groups, which follows the curator's edits */

  function renderGroups() {
    const current = layer();
    const active = current.filter((g) => g.curation.status !== "merged");
    const absorbedBy = (id) => current.filter((x) => x.curation.merged_into === id);
    const sizeOf = (lg) => byId.get(lg.id).size + absorbedBy(lg.id).reduce((n, x) => n + byId.get(x.id).size, 0);
    const most = Math.max(1, ...active.map(sizeOf));

    const list = h("ol", { class: "groups" });
    for (const lg of active) {
      const g = byId.get(lg.id);
      const absorbed = absorbedBy(lg.id);
      const size = sizeOf(lg);
      const label = labelOf(lg.label);
      const langs = Object.assign({}, g.languages);
      for (const x of absorbed) {
        for (const [code, n] of Object.entries(byId.get(x.id).languages || {})) langs[code] = (langs[code] || 0) + n;
      }
      const badges = [];
      if (lg.curation.status === "confirmed") badges.push(h("span", { class: "tag" }, T.confirmed));
      if (lg.curation.priority) badges.push(h("span", { class: "tag tag--thread" }, T.priority));

      const details = h("details", {
        class: "group__body",
        open: openGroups.has(lg.id),
        ontoggle: (event) => {
          if (event.target.open) openGroups.add(lg.id);
          else openGroups.delete(lg.id);
        },
      },
        h("summary", null,
          h("span", { class: "group__head" },
            h("span", { class: "group__id" }, lg.id),
            label.text
              ? h("span", { class: "group__label", lang: label.lang }, label.text)
              : h("span", { class: "group__label group__label--none" }, T.labelNone),
            h("span", { class: "group__source" },
              lg.label.source === "curator" ? T.labelCurator : label.text ? T.labelAuto : T.labelNoneSource),
            badges.length ? h("span", { class: "badges" }, badges) : null),
          h("span", { class: "group__size" },
            bar(size / most, "group__bar"),
            h("span", { class: "group__n" }, T.answers(size)))),
        h("div", { class: "group__detail" },
          languageChips(langs),
          g.keywords && g.keywords.length ? h("p", { class: "keywords" },
            h("span", { class: "k-label" }, `${T.keywords}:`), " ",
            h("span", { class: "k-list" }, g.keywords.join(" · "))) : null,
          absorbed.length ? h("p", { class: "merged-note" }, T.mergedIn(absorbed.map((x) => x.id).join(", "), size - g.size)) : null,
          isNumber(g.cohesion) ? h("p", { class: "small soft" }, T.cohesion(fixed(g.cohesion, 2))) : null,
          h("p", { class: "subhead" }, T.representatives),
          h("ol", { class: "thread" }, g.representatives.map((r) => h("li", null, excerptView(r)))),
          h("details", { class: "members" },
            h("summary", null, T.members(num(g.size))),
            h("ul", null, g.members.map((m) => h("li", null, shortId(m)))))));

      list.append(h("li", { class: lg.curation.priority ? "group is-priority" : "group", id: `grp-${lg.id}` }, details));
    }
    groupsHost.replaceChildren(
      h("h3", null, T.groupsTitle(num(active.length))),
      h("p", { class: "small soft run" }, T.groupsIntro),
      list);
  }

  function uniqueBlock() {
    const block = h("div", { class: "block" },
      h("h3", null, T.uniqueTitle(num(doc.unique.length))),
      h("p", { class: "small soft run" }, T.uniqueIntro));
    if (!doc.unique.length) block.append(h("p", { class: "small" }, T.uniqueNone));
    else block.append(h("ul", { class: "loose" }, doc.unique.map((u) => h("li", null, excerptView(u)))));
    return block;
  }

  function flagsBlock() {
    const block = h("div", { class: "block" },
      h("h3", null, T.flagsTitle(num(doc.flags.length))),
      h("p", { class: "small soft run" }, T.flagsIntro));
    if (!doc.flags.length) {
      block.append(h("p", { class: "small" }, T.flagsNone));
      return block;
    }
    const used = new Set(doc.flags.flatMap((f) => f.reasons));
    block.append(h("ul", { class: "legend-list" },
      Object.keys(T.reasons).filter((r) => used.has(r)).map((r) => h("li", null, h("b", null, T.reasons[r][0]), `: ${T.reasons[r][1]}.`))));
    if (!SCREENING.some((r) => used.has(r))) block.append(h("p", { class: "small soft run" }, T.screenedNone));
    block.append(h("ul", { class: "flags" },
      doc.flags.map((f) => {
        let where = T.whereNone;
        if (memberOf.has(f.response_id)) where = T.whereGroup(memberOf.get(f.response_id));
        else if (uniqueIds.has(f.response_id)) where = T.whereUnique;
        return h("li", null,
          h("div", null, h("span", { class: "excerpt__id" }, shortId(f.response_id)), " ", syntheticTag()),
          h("div", null,
            h("ul", { class: "reasons" }, f.reasons.map((r) => h("li", { class: "chip" }, (T.reasons[r] || [r])[0]))),
            h("p", { class: "detail" }, f.duplicate_of ? `${T.duplicateOf(shortId(f.duplicate_of))} ` : "", where),
            f.detail ? h("p", { class: "detail" }, `${T.engineNote} `, h("span", { lang: "en" }, f.detail)) : null));
      })));
    return block;
  }

  /* The curator simulation */

  function renderCurator() {
    const active = document.activeElement;
    const activeKey = active && curatorRoot.contains(active) ? active.getAttribute("data-key") : null;

    const current = layer();
    const open = current.filter((g) => g.curation.status !== "merged");
    const rows = h("ul", { class: "rows" });

    for (const lg of current) {
      const g = byId.get(lg.id);
      const label = labelOf(lg.label);
      const merged = lg.curation.status === "merged";
      const meta = [lg.id, T.answers(g.size), merged ? T.mergedInto(lg.curation.merged_into) : T.status[lg.curation.status]];
      if (!merged && lg.curation.priority) meta.push(T.priority.toLowerCase());

      const selected = !merged && state.selected === lg.id;
      const actionsId = `actions-${lg.id}`;
      const row = h("li", { class: merged ? "row--merged" : selected ? "is-selected" : null },
        h("div", { class: "row__top" },
          h("div", { class: "row__text" },
            label.text
              ? h("span", { class: "row__label", lang: label.lang }, label.text)
              : h("span", { class: "row__label row__label--none" }, T.labelNone),
            h("span", { class: "row__meta" }, meta.join(" · "))),
          merged
            ? h("button", { type: "button", "data-key": `${lg.id}:unmerge`, onclick: () => unmerge(lg.id) }, T.unmerge)
            : h("button", {
              type: "button",
              class: "row__toggle",
              "aria-expanded": String(selected),
              "aria-controls": selected ? actionsId : null,
              "aria-label": T.curateOf(lg.id),
              "data-key": `${lg.id}:select`,
              onclick: () => {
                state.selected = selected ? null : lg.id;
                state.editing = null;
                state.error = "";
                render();
              },
            }, T.curate)));

      if (selected && state.editing === lg.id) {
        row.append(h("div", { id: actionsId }, renameForm(lg, label)));
      } else if (selected) {
        const targets = open.filter((x) => x.id !== lg.id);
        const selectId = `merge-${lg.id}`;
        const select = h("select", { id: selectId, "data-key": `${lg.id}:target` },
          h("option", { value: "" }, T.mergeChoose),
          targets.map((t) => {
            const name = labelOf(t.label).text;
            return h("option", { value: t.id }, name ? `${t.id}: ${truncate(name, 28)}` : t.id);
          }));
        row.append(h("div", { class: "row__actions", id: actionsId },
          h("button", { type: "button", "data-key": `${lg.id}:rename`, onclick: () => { state.editing = lg.id; state.error = ""; render(); } }, T.rename),
          h("button", { type: "button", "aria-pressed": String(lg.curation.status === "confirmed"), "data-key": `${lg.id}:confirm`, onclick: () => toggleConfirm(lg.id) }, T.confirm),
          h("button", { type: "button", "aria-pressed": String(Boolean(lg.curation.priority)), "data-key": `${lg.id}:priority`, onclick: () => togglePriority(lg.id) }, T.markPriority),
          h("span", { class: "merge" },
            h("label", { class: "visually-hidden", for: selectId }, T.mergeInto(lg.id)),
            select,
            h("button", {
              type: "button",
              "data-key": `${lg.id}:merge`,
              disabled: targets.length === 0,
              onclick: () => {
                if (!select.value) {
                  select.focus();
                  return;
                }
                merge(lg.id, select.value);
              },
            }, T.merge))));
      }
      rows.append(row);
    }

    const history = h("ol", { class: "history", reversed: true });
    const revisions = state.revisions;
    for (let i = revisions.length - 1; i >= 0; i -= 1) {
      const rev = revisions[i];
      const isCurrent = i === revisions.length - 1;
      history.append(h("li", null,
        h("p", { class: "rev" },
          h("b", null, `r${rev.n}`),
          h("span", null, rev.user),
          h("time", { datetime: rev.time.toISOString() }, timeFormat.format(rev.time)),
          isCurrent ? h("span", { class: "current" }, T.current) : null),
        h("p", { class: "summary" }, rev.summary),
        rev.changes.length ? h("p", { class: "change" }, rev.changes.slice(0, 4).join("\n")) : null,
        isCurrent ? null : h("button", { type: "button", "data-key": `rev:${rev.n}`, "aria-label": T.restoreOf(rev.n), onclick: () => restore(rev.n) }, T.restore)));
    }

    curatorRoot.replaceChildren(h("div", { class: "curator" },
      h("section", { class: "panel", "aria-labelledby": "cur-groups" },
        h("div", { class: "panel__head" },
          h("div", null,
            h("h3", { id: "cur-groups" }, T.groupsPanel),
            h("p", { class: "note" }, T.groupsPanelNote)),
          h("span", { class: "tag tag--thread" }, T.simulation)),
        rows),
      h("section", { class: "panel panel--history", "aria-labelledby": "cur-history" },
        h("div", { class: "panel__head" },
          h("div", null,
            h("h3", { id: "cur-history" }, T.historyPanel),
            h("p", { class: "page" }, pageTitle))),
        history,
        h("div", { class: "panel__foot" },
          h("p", null, T.historyNote),
          h("p", { class: "block" },
            h("button", {
              type: "button",
              "data-key": "reset",
              disabled: revisions.length === 1,
              onclick: () => {
                resetState();
                render();
                announce(T.resetDone);
                focusKey(`${doc.groups[0].id}:rename`);
              },
            }, T.reset))))));

    if (state.editing) {
      const input = curatorRoot.querySelector(`#rename-${state.editing}`);
      if (input) {
        input.focus();
        if (!state.error) input.select();
      }
    } else if (activeKey) {
      const again = curatorRoot.querySelector(`[data-key="${activeKey}"]`);
      if (again && !again.disabled) again.focus();
      else {
        const id = activeKey.split(":")[0];
        const fallback = curatorRoot.querySelector(`[data-key="${id}:unmerge"], [data-key="${id}:rename"], [data-key="${id}:select"]`) || curatorRoot.querySelector("[data-key]");
        if (fallback) fallback.focus();
      }
    }
  }

  function renameForm(lg, label) {
    const inputId = `rename-${lg.id}`;
    const errorId = `rename-error-${lg.id}`;
    const input = h("input", {
      id: inputId,
      type: "text",
      value: label.text,
      lang: LANG,
      maxlength: "120",
      autocomplete: "off",
      "aria-describedby": state.error ? errorId : null,
      "aria-invalid": state.error ? "true" : null,
      onkeydown: (event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          closeRename(lg.id);
        }
      },
    });
    return h("form", {
      class: "rename",
      novalidate: true,
      onsubmit: (event) => {
        event.preventDefault();
        const text = input.value.replace(/\s+/g, " ").trim();
        if (!text) {
          state.error = T.emptyLabel;
          render();
          announce(T.emptyLabel);
          return;
        }
        state.editing = null;
        state.error = "";
        if (text === label.text) render();
        else rename(lg.id, text);
        focusKey(`${lg.id}:rename`);
      },
    },
    h("label", { for: inputId }, T.renameLabel(lg.id)),
    input,
    state.error ? h("p", { id: errorId, class: "small error" }, state.error) : null,
    h("span", { class: "buttons" },
      h("button", { type: "submit" }, T.save),
      h("button", { type: "button", onclick: () => closeRename(lg.id) }, T.cancel)));
  }

  function closeRename(id) {
    state.editing = null;
    state.error = "";
    render();
    focusKey(`${id}:rename`);
  }

  function focusKey(key) {
    const el = curatorRoot.querySelector(`[data-key="${key}"]`);
    if (el) el.focus();
  }

  function render() {
    renderGroups();
    renderCurator();
  }

  resetState();
  renderWikithon();
  render();
}
