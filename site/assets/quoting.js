/*
  Whether a proposal's words may be quoted: one rule for every part of the
  pages that shows them, the loom and the language lens in the page
  and the proposal reader that tools/site_reader.mjs writes, as on the wiki.

  A proposal may be quoted when the engine's result places it, in a group or
  among the unique voices, and keeps nothing back: no flag that waits for a
  person to read the proposal first (what looks like personal data, a link,
  a word from the community's needs_care list, script that screening
  cannot read word by word, or a text too long to screen in full), and no
  masked quote (docs/data-format.md#flags).
  Otherwise none of its words are shown, not even masked: a short note and its
  id stand in. A proposal that is empty, or that the result does not place,
  has nothing to quote either.
*/

/* Flags that keep a proposal's words from being quoted until a person has read it. */
export const SCREENING = ["personal_data", "link", "needs_care", "unscreened_script", "too_long"];

const list = (x) => (Array.isArray(x) ? x : []);
const worked = new WeakMap();

/* The ids of the proposals a result lets be quoted. */
function quotable(doc) {
  const ids = new Set();
  for (const g of list(doc.groups)) for (const id of list(g && g.members)) ids.add(id);
  for (const u of list(doc.unique)) if (u) ids.add(u.response_id);
  for (const f of list(doc.flags)) {
    if (f && list(f.reasons).some((reason) => SCREENING.includes(reason))) ids.delete(f.response_id);
  }
  const quotes = [...list(doc.groups).flatMap((g) => list(g && g.representatives)), ...list(doc.unique)];
  for (const q of quotes) if (q && q.masked === true) ids.delete(q.response_id);
  return ids;
}

/* Whether the result `doc` lets the proposal with this response id be quoted. Worked out once for each result. */
export function mayQuote(doc, id) {
  if (!doc || typeof doc !== "object") return false;
  if (!worked.has(doc)) worked.set(doc, quotable(doc));
  return worked.get(doc).has(id);
}
