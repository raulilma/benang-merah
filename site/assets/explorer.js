/*
  The cross-language explorer, read from explorer.json as written by the
  evaluation (eval/README.md, "Files for the demo site").

  For one NusaX sentence it shows every language version, whether the model
  finds the right Indonesian translation first among all Indonesian test
  sentences, and the three closest texts in other languages.
*/

import { h, num, fixed, threshold as formatThreshold, isNumber, langName, announce, truncate, message } from "./lib.js";
import { T } from "./strings.js";

export function createExplorer(data, root) {
  const entries = data.entries || [];
  const sentences = data.sentences || {};
  if (!entries.length) {
    message(root, T.loadError("explorer.json"));
    return;
  }
  const languages = (data.languages || []).map((l) => l.code);
  const focus = new Set((data.languages || []).filter((l) => l.focus).map((l) => l.code));
  const candidates = data.candidates_per_language;
  const threshold = isNumber(data.translation_threshold) ? data.translation_threshold : data.threshold;
  const textOf = (id, lang) => (sentences[id] || {})[lang] || "";
  let index = 0;

  const select = h("select", { id: "explorer-sentence" },
    entries.map((entry, i) => h("option", { value: String(i) }, `${num(i + 1)}. ${truncate(textOf(entry.id, "id"), 64)}`)));
  select.addEventListener("change", () => go(Number(select.value)));
  const prev = h("button", { type: "button", onclick: () => go(index - 1) }, T.prev);
  const next = h("button", { type: "button", onclick: () => go(index + 1) }, T.next);
  const output = h("div", { class: "explorer" });

  const notes = [];
  if (data.model && data.model.name && isNumber(candidates)) notes.push(h("p", null, T.explorerModel(data.model.name, candidates)));
  if (isNumber(threshold)) notes.push(h("p", null, T.explorerThreshold(formatThreshold(threshold))));
  const a = data.attribution;
  if (a) {
    notes.push(h("p", null, T.quoted(a.dataset, a.licence), " ",
      a.paper ? h("a", { href: a.paper }, T.paper) : null,
      a.paper && a.source ? ", " : null,
      a.source ? h("a", { href: a.commit ? `${a.source}/tree/${a.commit}` : a.source }, T.source) : null,
      a.licence_url ? [", ", h("a", { href: a.licence_url }, a.licence)] : null, "."));
  }

  root.replaceChildren(
    h("div", { class: "controls" },
      h("label", { class: "control control--grow", for: "explorer-sentence" }, T.sentence, select),
      h("div", { class: "stepper" }, prev, next)),
    output,
    notes.length ? h("div", { class: "small soft explorer-note" }, notes) : null);

  function go(i) {
    index = (i + entries.length) % entries.length;
    select.value = String(index);
    const tally = draw();
    announce(`${T.sentence} ${num(index + 1)}. ${tally}`);
  }

  function neighbourList(entry, lang) {
    const list = (entry.neighbours || {})[lang] || [];
    if (!list.length) return null;
    return h("details", { class: "neighbours" },
      h("summary", null, T.neighbours),
      h("ol", null, list.map((n) => {
        const same = n.id === entry.id;
        return h("li", { class: same ? "is-same" : null },
          h("p", { class: "excerpt__meta" },
            h("span", { class: "excerpt__lang" }, langName(n.lang)),
            h("span", null, `${fixed(n.similarity, 3)} · ${same ? T.sameSentence : T.otherSentence}`)),
          h("p", { class: "neighbour__text", lang: n.lang }, textOf(n.id, n.lang)));
      })));
  }

  function draw() {
    const entry = entries[index];
    const lanes = h("ol", { class: "lanes" });
    let connected = 0;
    let counted = 0;
    for (const code of languages) {
      if (code === "id") continue;
      const text = textOf(entry.id, code);
      if (!text) continue;
      const result = (entry.to_id || {})[code];
      const parts = [
        h("p", { class: "excerpt__meta" },
          h("span", { class: "excerpt__lang" }, langName(code)),
          focus.has(code) ? h("span", { class: "tag" }, T.focusTag) : null),
        h("p", { class: "excerpt__text", lang: code }, text),
      ];
      let miss = false;
      if (result && isNumber(result.rank)) {
        counted += 1;
        if (result.rank === 1) {
          connected += 1;
          parts.push(h("p", { class: "verdict" }, h("strong", null, T.hit(candidates, fixed(result.similarity, 3)))));
        } else {
          miss = true;
          parts.push(h("div", { class: "verdict" },
            h("p", null, h("strong", null, T.miss(result.rank, candidates, fixed(result.similarity, 3)))),
            result.nearest ? h("p", { class: "near" }, T.nearest(fixed(result.nearest_similarity, 3)), " ",
              h("q", { lang: "id" }, textOf(result.nearest, "id"))) : null));
        }
      }
      parts.push(neighbourList(entry, code));
      lanes.append(h("li", { class: miss ? "is-miss" : "is-hit" }, parts));
    }
    const tally = counted ? T.tally(connected, counted) : "";
    output.replaceChildren(
      h("div", { class: "anchor" },
        h("p", { class: "excerpt__meta" }, h("span", { class: "excerpt__lang" }, T.anchor(String(entry.id))), h("span", { class: "tag" }, T.nusax)),
        h("p", { class: "excerpt__text", lang: "id" }, textOf(entry.id, "id")),
        tally ? h("p", { class: "tally" }, tally) : null,
        neighbourList(entry, "id")),
      lanes);
    return tally;
  }

  draw();
}
