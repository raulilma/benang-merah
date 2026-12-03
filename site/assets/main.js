/*
  Benang Merah demo site.

  The prose of each page is plain HTML in its own language and reads without
  this script. The script builds only the views that come from data, from JSON
  files on this same site: the synthetic Wikithon as grouped by the engine, the
  curator simulation, the cross-language explorer and the evaluation. Nothing
  is sent anywhere and nothing is stored in the browser.
*/

import { LANG, loadJSON, message } from "./lib.js";
import { T } from "./strings.js";
import { createWikithon } from "./wikithon.js";
import { createExplorer } from "./explorer.js";
import { createEvaluation } from "./evaluation.js";

/* Section anchors differ per language; the language switch keeps the reader's place. */
const SECTIONS = [
  ["tentang", "about"],
  ["wikithon", "wikithon"],
  ["kurator", "curator"],
  ["lintas-bahasa", "explorer"],
  ["evaluasi", "evaluation"],
  ["cara-kerja", "how-it-works"],
  ["prinsip", "principles"],
  ["batasan", "limitations"],
];

function setupLanguageSwitch() {
  const link = document.querySelector("[data-switch]");
  if (!link) return;
  const from = LANG === "id" ? 0 : 1;
  const base = link.getAttribute("href").split("#")[0];
  link.addEventListener("click", () => {
    let current = null;
    const line = window.innerHeight * 0.35;
    for (const pair of SECTIONS) {
      const section = document.getElementById(pair[from]);
      if (section && section.getBoundingClientRect().top <= line) current = pair[1 - from];
    }
    link.setAttribute("href", current ? `${base}#${current}` : base);
  });
}

function mount(file, roots, build) {
  if (roots.some((root) => !root)) return;
  for (const root of roots) message(root, T.loading);
  loadJSON(file)
    .then((data) => build(data, ...roots))
    .catch((error) => {
      console.error(error);
      for (const root of roots) message(root, T.loadError(file));
    });
}

const view = (name) => document.querySelector(`[data-view="${name}"]`);

setupLanguageSwitch();
mount("synthetic.clusters.json", [view("wikithon"), view("curator")], createWikithon);
mount("explorer.json", [view("explorer")], createExplorer);
mount("evaluation.json", [view("evaluation")], createEvaluation);
