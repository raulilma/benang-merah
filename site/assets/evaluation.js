/*
  Evaluation results, read from evaluation.json: a copy of eval/results/summary.json
  as written by the evaluation (eval/README.md, "Files for the demo site").

  Numbers are shown as they are in the file, without arithmetic. Vectors
  centred by language are what the engine groups, so those numbers lead; the
  raw ones are shown next to them where the difference matters. Every chart
  has a table with the same numbers.
*/

import { LANG, LOCALE, REPO, h, s, num, pct, pctFine, fixed, threshold, isNumber, langName, tableScroll, responsive, dateFormat, message } from "./lib.js";
import { T } from "./strings.js";

const get = (obj, ...path) => path.reduce((x, key) => (x === null || x === undefined ? undefined : x[key]), obj);

function cell(value, format) {
  return h("td", { class: "num" }, isNumber(value) ? format(value) : "");
}

function block(title, ...kids) {
  return h("div", { class: "block" }, h("h3", null, title), kids);
}

function note(...kids) {
  return h("p", { class: "small soft run" }, kids);
}

function table(caption, head, rows, className) {
  return tableScroll(h("table", { class: className || null },
    h("caption", { class: "visually-hidden" }, caption),
    h("thead", null, head),
    h("tbody", null, rows)), caption);
}

function chartWithTable(title, legend, box, caption, tableNode) {
  return h("div", { class: "block" },
    h("figure", { class: "chart" },
      h("h3", null, title),
      h("ul", { class: "legend" }, legend),
      box,
      h("figcaption", null, caption)),
    h("details", { class: "table-toggle" }, h("summary", null, T.showTable), tableNode));
}

const swatch = (kind, text) => h("li", null, h("span", { class: `swatch${kind ? ` swatch--${kind}` : ""}`, "aria-hidden": "true" }), text);

export function createEvaluation(data, root) {
  const models = data.models || [];
  const rec = data.recommended || {};
  const chosen = models.find((m) => m.name === rec.model);
  if (!chosen) {
    message(root, T.loadError("evaluation.json"));
    return;
  }
  const budget = rec.budget || {};
  const baselines = models.filter((m) => m.baseline);
  const others = models.filter((m) => m !== chosen && !m.baseline);
  const ordered = [chosen, ...others, ...baselines];
  const languages = (data.languages || []).filter((l) => l.code !== "id");
  const parts = [];
  const mb = (x) => T.megabytes(x);

  /* The recommended model in a few numbers */
  const threads = String(budget.threads || 2);
  parts.push(h("p", { class: "eval-model" }, `${T.defaultModel}: `, h("strong", { class: "nowrap" }, chosen.name),
    rec.engine_default === chosen.name ? [" ", h("span", { class: "tag" }, T.engineDefault)] : null));
  const figures = [
    [get(chosen, "retrieval", "centred", "focus", "top1"), T.focusTop1, pct,
      isNumber(get(chosen, "retrieval", "raw", "focus", "top1")) ? T.rawFigure(pct(get(chosen, "retrieval", "raw", "focus", "top1"))) : null],
    [get(chosen, "retrieval", "centred", "focus", "top5"), T.focusTop5, pct],
    [get(chosen, "encode_1000_seconds", threads), T.encode(threads, budget.encode_1000_seconds), (x) => fixed(x, 1)],
    [chosen.peak_memory_mb, T.peakMemory(isNumber(budget.peak_memory_mb) ? mb(budget.peak_memory_mb) : null), mb],
    [chosen.download_mb, T.download, mb],
  ].filter(([value]) => isNumber(value));
  parts.push(h("ul", { class: "figures figures--eval", "aria-label": `${T.defaultModel}: ${chosen.name}` },
    figures.map(([value, what, format, aside]) => h("li", null, h("span", { class: "value" }, format(value)), " ", h("span", { class: "what" }, what),
      aside ? [" ", h("span", { class: "what what--aside" }, aside)] : null))));

  /* Why this model: the rule, the result, and how the others fared */
  const why = [h("div", { class: "prose" }, h("p", null, T.rule(
    isNumber(budget.peak_memory_mb) ? mb(budget.peak_memory_mb) : "",
    isNumber(budget.encode_1000_seconds) ? num(budget.encode_1000_seconds) : "",
    threads)))];
  if (rec.reason) why.push(note(`${T.reason} `, h("span", { lang: "en" }, rec.reason)));
  const challengers = models.filter((m) => m.checks);
  if (challengers.length) {
    const verdict = (v) => h("td", { class: v === true ? "yes" : v === false ? "no" : "unknown" }, v === true ? T.yes : v === false ? T.no : T.notMeasured);
    why.push(table(T.checksTitle(chosen.name),
      h("tr", null,
        h("th", { scope: "col" }, T.colModel),
        h("th", { scope: "col" }, T.colFits(threads)),
        h("th", { scope: "col" }, T.colRetrieves(chosen.name)),
        h("th", { scope: "col" }, T.colGroups(chosen.name))),
      challengers.map((m) => h("tr", null,
        h("th", { scope: "row" }, m.name),
        verdict(m.checks.fits_2_vcpus),
        verdict(m.checks.retrieves_better_than_default),
        verdict(m.checks.groups_synthetic_at_least_as_well))),
      "checks"));
  }
  parts.push(block(T.whyTitle, why));

  /* Chart: right translation ranked first, by language, one dot per model */
  const rows = languages.map((l) => ({
    name: langName(l.code),
    focus: l.focus,
    values: ordered.map((m) => ({ model: m, value: get(m, "retrieval_by_language", l.code, "centred", "mean", "top1") })),
  }));
  const chartBox = h("div", { class: "chart-box" });
  const spoken = `${T.chartTitle}. ${chosen.name}: ${rows
    .filter((r) => isNumber(r.values[0].value))
    .map((r) => `${r.name} ${pct(r.values[0].value)}`)
    .join(", ")}.`;
  parts.push(chartWithTable(T.chartTitle,
    [
      swatch("focus", `${chosen.name} (${T.recommended})`),
      others.length ? swatch("", `${T.otherModels}: ${others.map((m) => m.name).join(", ")}`) : null,
      baselines.length ? swatch("hollow", `${baselines.map((m) => m.name).join(", ")} (${T.baseline})`) : null,
    ],
    chartBox, T.chartNote,
    table(T.chartTitle,
      h("tr", null, h("th", { scope: "col" }, T.language), ordered.map((m) => h("th", { scope: "col", class: "num" }, m.name))),
      rows.map((r) => h("tr", null, h("th", { scope: "row" }, r.name), r.values.map((v) => cell(v.value, pct)))))));
  responsive(chartBox, (width) => chartBox.replaceChildren(dotPlot(rows, width, spoken)));

  /* LoraxBench: Sasak, and four NusaX languages again, on the same sentences, with intervals.
     A set whose label the data check contradicts comes last, named as labelled, and a note says why. */
  const lorax = data.loraxbench;
  if (lorax && Array.isArray(lorax.languages) && chosen.loraxbench) {
    const doubted = lorax.languages.filter((l) => l.matches_label === false);
    const shown = [...lorax.languages.filter((l) => l.matches_label !== false), ...doubted];
    const rival = ordered.filter((m) => m !== chosen && m.loraxbench);
    const kids = [note(T.loraxNote(lorax.sentences, chosen.name))];
    kids.push(table(T.loraxTitle,
      h("tr", null,
        h("th", { scope: "col" }, T.language),
        h("th", { scope: "col", class: "num" }, chosen.name),
        h("th", { scope: "col", class: "num" }, T.colInterval),
        rival.map((m) => h("th", { scope: "col", class: "num" }, m.name))),
      shown.map((l) => {
        const mine = get(chosen, "loraxbench", l.code) || {};
        const [low, high] = Array.isArray(mine.interval) ? mine.interval : [];
        return h("tr", null,
          h("th", { scope: "row" }, doubted.includes(l) ? T.asLabelled(langName(l.code)) : langName(l.code)),
          cell(mine.top1, pctFine),
          h("td", { class: "num" }, isNumber(low) && isNumber(high) ? T.range(pctFine(low), pctFine(high)) : ""),
          rival.map((m) => cell(get(m, "loraxbench", l.code, "top1"), pctFine)));
      }),
      "models"));
    const spelling = baselines.filter((b) => b.loraxbench).map((b) => b.name);
    if (spelling.length) kids.push(note(T.loraxHonest(spelling.join(", "))));
    for (const l of doubted) {
      const found = get(lorax, "checks", "function_words", l.code, "sentences_with") || {};
      const same = (get(lorax, "checks", "identical") || []).find((pair) => pair.languages.includes(l.code));
      if (isNumber(found.bug)) kids.push(note(T.loraxMakassar(lorax.sentences, found.bug, found.mak, same ? same.sentences : 0)));
    }
    const machine = lorax.machine || {};
    if (machine.cpu && lorax.measured_at) kids.push(note(T.loraxMachine(machine.cpu, dateFormat.format(new Date(lorax.measured_at)))));
    parts.push(block(T.loraxTitle, kids));
  }

  /* Table: the models side by side */
  const threadCols = Object.keys(chosen.encode_1000_seconds || {}).sort((a, b) => Number(a) - Number(b));
  const focusTop1 = (m) => get(m, "retrieval", "centred", "focus", "top1");
  const focusTop1Raw = (m) => get(m, "retrieval", "raw", "focus", "top1");
  parts.push(block(T.modelsTitle,
    note(T.modelsNote),
    table(T.modelsTitle,
      h("tr", null,
        h("th", { scope: "col" }, T.colModel),
        h("th", { scope: "col", class: "num" }, T.colFocus1),
        h("th", { scope: "col", class: "num" }, T.colFocus1Raw),
        h("th", { scope: "col", class: "num" }, T.colFocus5),
        h("th", { scope: "col", class: "num" }, T.colAll1),
        threadCols.map((t) => h("th", { scope: "col", class: "num" }, T.colSpeed(t))),
        h("th", { scope: "col", class: "num" }, T.colMemory),
        h("th", { scope: "col", class: "num" }, T.colDownload),
        h("th", { scope: "col" }, T.colLicence)),
      ordered.map((m) => {
        const over = isNumber(budget.peak_memory_mb) && isNumber(m.peak_memory_mb) && m.peak_memory_mb >= budget.peak_memory_mb;
        return h("tr", { class: m === chosen ? "is-default" : null },
          h("th", { scope: "row" }, h("span", { class: "nowrap" }, m.name),
            m === chosen ? [" ", h("span", { class: "tag tag--thread" }, T.recommended)] : null,
            m.baseline ? [" ", h("span", { class: "tag" }, T.baseline)] : null),
          cell(focusTop1(m), pct),
          cell(focusTop1Raw(m), pct),
          cell(get(m, "retrieval", "centred", "focus", "top5"), pct),
          cell(get(m, "retrieval", "centred", "all", "top1"), pct),
          threadCols.map((t) => cell(get(m, "encode_1000_seconds", t), (x) => fixed(x, 1))),
          h("td", { class: "num" }, isNumber(m.peak_memory_mb) ? mb(m.peak_memory_mb) : "",
            over ? [h("br"), h("span", { class: "over" }, T.overBudget)] : null),
          cell(m.download_mb, mb),
          h("td", { class: "nowrap" }, m.licence || ""));
      }),
      "models"),
    baselines.map((b) => note(T.baselineNote(b.name), " ", T.baselineWhy(b.name),
      isNumber(focusTop1Raw(b)) && isNumber(focusTop1Raw(chosen)) && focusTop1Raw(chosen) < focusTop1Raw(b)
        ? [" ", T.rawBelowBaseline(chosen.name, pct(focusTop1Raw(chosen)), b.name, pct(focusTop1Raw(b)))] : null))));

  /* Chart: grouping NusaX translations, without and with centring */
  const groupRows = ordered
    .map((m) => ({ model: m, raw: get(m, "grouping", "raw", "auto", "ari"), centred: get(m, "grouping", "centred", "auto", "ari"), fixed: get(m, "grouping", "centred", "fixed", "ari") }))
    .filter((r) => isNumber(r.raw) && isNumber(r.centred));
  if (groupRows.length) {
    const box = h("div", { class: "chart-box" });
    parts.push(chartWithTable(T.groupingTitle,
      [swatch("hollow", T.variantRaw), swatch("ink", T.variantCentred)],
      box, T.groupingNote,
      table(T.groupingTitle,
        h("tr", null,
          h("th", { scope: "col" }, T.colModel),
          h("th", { scope: "col", class: "num" }, T.colRawAuto),
          h("th", { scope: "col", class: "num" }, T.colCentredAuto),
          h("th", { scope: "col", class: "num" }, T.colCentredFixed)),
        groupRows.map((r) => h("tr", { class: r.model === chosen ? "is-default" : null },
          h("th", { scope: "row" }, h("span", { class: "nowrap" }, r.model.name)),
          cell(r.raw, (x) => fixed(x, 2)),
          cell(r.centred, (x) => fixed(x, 2)),
          cell(r.fixed, (x) => fixed(x, 2)))),
        "models")));
    responsive(box, (width) => box.replaceChildren(dumbbell(groupRows.map((r) => ({ name: r.model.name, focus: r.model === chosen, from: r.raw, to: r.centred })), width)));
  }

  /* The stress test: centring when language and content go together */
  const stress = chosen.stress;
  if (stress && stress.control && stress.confounded) {
    parts.push(block(T.stressTitle,
      note(T.stressNote(chosen.name)),
      table(T.stressTitle,
        h("tr", null,
          h("th", { scope: "col" }, T.colSample),
          h("th", { scope: "col", class: "num" }, T.colAriRaw),
          h("th", { scope: "col", class: "num" }, T.colAriCentred),
          h("th", { scope: "col", class: "num" }, T.colAucRaw),
          h("th", { scope: "col", class: "num" }, T.colAucCentred)),
        ["control", "confounded"].map((kind) => h("tr", null,
          h("th", { scope: "row" }, T.sample[kind]),
          cell(get(stress, kind, "raw", "ari"), (x) => fixed(x, 2)),
          cell(get(stress, kind, "centred", "ari"), (x) => fixed(x, 2)),
          cell(get(stress, kind, "raw", "auc"), (x) => fixed(x, 2)),
          cell(get(stress, kind, "centred", "auc"), (x) => fixed(x, 2)))),
        "narrow models")));
  }

  /* The translation threshold, and why the engine does not group at it */
  const translation = isNumber(rec.translation_threshold) ? rec.translation_threshold : get(chosen, "translation_threshold", "centred");
  const smoke = ordered.filter((m) => m.synthetic);
  if (isNumber(translation) || smoke.length) {
    const kids = [];
    if (isNumber(translation)) {
      kids.push(h("div", { class: "prose" },
        h("p", null, T.thresholdText(threshold(translation), chosen.name)),
        h("p", null, T.thresholdHonest)));
    }
    if (smoke.length) {
      kids.push(note(T.smokeNote));
      kids.push(table(T.smokeTitle,
        h("tr", null,
          h("th", { scope: "col" }, T.colModel),
          h("th", { scope: "col" }, T.colStart),
          h("th", { scope: "col", class: "num" }, T.colThreshold),
          h("th", { scope: "col", class: "num" }, T.colGroupsN),
          h("th", { scope: "col", class: "num" }, T.colUniqueN),
          h("th", { scope: "col", class: "num" }, "ARI"),
          h("th", { scope: "col", class: "num" }, T.colPairRecall),
          h("th", { scope: "col", class: "num" }, T.colPairPrecision)),
        smoke.flatMap((m) => ["data_driven", "translation_threshold"].filter((start) => m.synthetic[start]).map((start) => {
          const r = m.synthetic[start];
          return h("tr", { class: m === chosen ? "is-default" : null },
            h("th", { scope: "row" }, m.name),
            h("td", null, T.start[start]),
            cell(r.threshold, threshold),
            cell(r.groups, num),
            cell(r.unique, num),
            cell(r.ari, (x) => fixed(x, 2)),
            cell(r.pair_recall, (x) => fixed(x, 2)),
            cell(r.pair_precision, (x) => fixed(x, 2)));
        })),
        "models"));
    }
    parts.push(block(T.thresholdTitle, kids));
  }

  /* With and without dictionary glosses */
  const dictRows = ordered.filter((m) => isNumber(get(m, "dictionary", "centred", "retrieval_top1_focus_off")));
  if (dictRows.length) {
    parts.push(block(T.dictTitle,
      note(T.dictNote),
      table(T.dictTitle,
        h("tr", null,
          h("th", { scope: "col" }, T.colModel),
          h("th", { scope: "col", class: "num" }, T.colRetrievalOff),
          h("th", { scope: "col", class: "num" }, T.colRetrievalOn),
          h("th", { scope: "col", class: "num" }, T.colAriOff),
          h("th", { scope: "col", class: "num" }, T.colAriOn),
          h("th", { scope: "col", class: "num" }, T.colAriOnAgain)),
        dictRows.map((m) => {
          const d = m.dictionary.centred;
          return h("tr", { class: m === chosen ? "is-default" : null },
            h("th", { scope: "row" }, h("span", { class: "nowrap" }, m.name)),
            cell(d.retrieval_top1_focus_off, pct),
            cell(d.retrieval_top1_focus_on, pct),
            cell(d.grouping_ari_off, (x) => fixed(x, 2)),
            cell(d.grouping_ari_on, (x) => fixed(x, 2)),
            cell(d.grouping_ari_on_recalibrated, (x) => fixed(x, 2)));
        }),
        "models")));
  }

  /* Longer paragraphs, by batch size */
  const paragraphs = Object.entries(chosen.paragraphs_by_batch_size || {}).sort((a, b) => Number(b[0]) - Number(a[0]));
  if (paragraphs.length) {
    const first = paragraphs[0][1];
    parts.push(block(T.costTitle,
      note(T.costNote(first.texts, fixed(first.mean_tokens, 0), chosen.name)),
      table(T.costTitle,
        h("tr", null,
          h("th", { scope: "col" }, T.colBatch),
          h("th", { scope: "col", class: "num" }, T.colSeconds),
          h("th", { scope: "col", class: "num" }, T.colMemory)),
        paragraphs.map(([size, run]) => h("tr", null,
          h("th", { scope: "row" }, num(Number(size))),
          cell(run.encode_seconds, (x) => fixed(x, 1)),
          h("td", { class: "num" }, isNumber(run.peak_memory_mb) ? mb(run.peak_memory_mb) : "",
            isNumber(budget.peak_memory_mb) && run.peak_memory_mb >= budget.peak_memory_mb ? [h("br"), h("span", { class: "over" }, T.overBudget)] : null))),
        "narrow")));
  }

  /* Limits, as the evaluation states them */
  if (Array.isArray(data.limits) && data.limits.length) {
    parts.push(block(T.limitsTitle, h("ul", { class: "eval-limits" }, data.limits.map((l) => h("li", null, l[LANG] || l.en || "")))));
  }

  /* Where and when, and where the numbers come from */
  const machine = data.machine || {};
  const source = [];
  if (machine.cpu && data.measured_at) {
    source.push(h("p", null, T.machine(machine.cpu, machine.logical_cpus,
      isNumber(machine.memory_bytes) ? T.gigabytes(machine.memory_bytes / 2 ** 30) : "",
      machine.system || "", dateFormat.format(new Date(data.measured_at)))));
  }
  source.push(h("p", null, T.sourcesText, " ",
    h("a", { href: `${REPO}/tree/main/eval/results` }, T.evalResults), ", ",
    h("a", { href: data.details || `${REPO}/blob/main/docs/evaluation.md` }, T.evalDoc), "."));
  for (const a of [data.attribution, lorax && lorax.attribution]) {
    if (!a) continue;
    source.push(h("p", null, T.derived(a.dataset, a.licence), " ",
      a.paper ? [h("a", { href: a.paper }, T.paper), ". "] : null,
      a.citation ? h("span", { lang: "en" }, a.citation) : null,
      a.indonesian_sentences ? [" ", T.loraxIndonesian, " ", h("span", { lang: "en" }, a.indonesian_sentences)] : null));
  }
  parts.push(block(T.sources, h("div", { class: "small run" }, source)));

  root.replaceChildren(...parts);
}

/* Charts: drawn at the box's real width so text in them stays readable. */


function frame(width, count) {
  const labelWidth = width < 480 ? 84 : 118;
  const rowHeight = 32;
  const top = 8;
  const plotWidth = Math.max(60, width - labelWidth - 54);
  const height = top + count * rowHeight + 24;
  return { labelWidth, rowHeight, top, plotWidth, height, x: (v) => labelWidth + Math.max(0, Math.min(1, v)) * plotWidth };
}

function axis(svg, f, count, format) {
  const grid = s("g", { class: "grid" });
  const ticks = s("g", { class: "tick" });
  const values = f.plotWidth < 220 ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1];
  for (const t of values) {
    grid.append(s("line", { x1: f.x(t), x2: f.x(t), y1: f.top - 4, y2: f.top + count * f.rowHeight }));
    ticks.append(s("text", { x: f.x(t), y: f.height - 6, "text-anchor": t === 0 ? "start" : t === 1 ? "end" : "middle" }, format(t)));
  }
  svg.append(grid, ticks);
}

function dotPlot(rows, width, label) {
  const f = frame(width, rows.length);
  const svg = s("svg", { width, height: f.height, viewBox: `0 0 ${width} ${f.height}`, role: "img", "aria-label": label });
  axis(svg, f, rows.length, pct);
  rows.forEach((row, i) => {
    const cy = f.top + i * f.rowHeight + f.rowHeight / 2;
    const g = s("g", { "aria-hidden": "true" });
    g.append(s("text", { class: row.focus ? "row-name is-focus" : "row-name", x: 0, y: cy + 4 }, row.name));
    g.append(s("line", { class: "baseline", x1: f.labelWidth, x2: f.labelWidth + f.plotWidth, y1: cy, y2: cy }));
    const [mine, ...rest] = row.values;
    for (const v of rest) {
      if (isNumber(v.value)) g.append(s("circle", { class: v.model.baseline ? "dot dot--hollow" : "dot", cx: f.x(v.value), cy, r: 4.5 }));
    }
    if (isNumber(mine.value)) {
      g.append(s("circle", { class: "dot dot--focus", cx: f.x(mine.value), cy, r: 6 }));
      g.append(s("text", { class: "value", x: width - 2, y: cy + 4, "text-anchor": "end" }, pct(mine.value)));
    }
    svg.append(g);
  });
  return svg;
}

function dumbbell(rows, width) {
  const f = frame(width, rows.length);
  const svg = s("svg", { width, height: f.height, viewBox: `0 0 ${width} ${f.height}`, "aria-hidden": "true" });
  axis(svg, f, rows.length, (t) => fixed(t, 2));
  rows.forEach((row, i) => {
    const cy = f.top + i * f.rowHeight + f.rowHeight / 2;
    svg.append(s("text", { class: row.focus ? "row-name is-focus" : "row-name", x: 0, y: cy + 4 }, row.name));
    svg.append(s("line", { class: "link", x1: f.x(row.from), x2: f.x(row.to), y1: cy, y2: cy }));
    svg.append(s("circle", { class: "dot dot--hollow", cx: f.x(row.from), cy, r: 4.5 }));
    svg.append(s("circle", { class: row.focus ? "dot dot--focus" : "dot dot--ink", cx: f.x(row.to), cy, r: 5 }));
    svg.append(s("text", { class: "value", x: width - 2, y: cy + 4, "text-anchor": "end" }, fixed(row.to, 2)));
  });
  return svg;
}
