/*
  The engine's synthetic result and the first words of each proposal, read
  once for every part of a /next/ page that shows them (the loom and the
  language lens), so the page asks for each file only once.

  result() resolves to [the clusters document, the proposals file]. The
  proposals file only adds the authors' first words, so if it cannot be read
  the second item is an empty object; if the result itself cannot be read,
  the promise rejects and each part keeps its static picture.
*/

const CLUSTERS = new URL("../../data/synthetic.clusters.json", import.meta.url);
const PROPOSALS = new URL("../data/synthetic.proposals.json", import.meta.url);

async function load(url) {
  const response = await fetch(url, { credentials: "same-origin" });
  if (!response.ok) throw new Error(`${url.pathname}: HTTP ${response.status}`);
  return response.json();
}

let both = null;

export function result() {
  both ||= Promise.all([load(CLUSTERS), load(PROPOSALS).catch(() => ({}))]);
  return both;
}
