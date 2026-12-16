/*
  Every text of the two evidence sections of both pages, Evaluasi (The
  evaluation) and Lintas bahasa (Across languages), in both languages. tools/site_evidence.mjs reads it to write the charts, tables and
  notes into both pages; assets/across.js reads it for the live explorer. A
  change here goes into both halves.

  Numbers are only formatted here, never computed: a share to a tenth of a
  percent, a similarity to three decimals. Where a sentence depends on the
  numbers, the tool decides and passes the parts in.
*/

function formats(locale) {
  const tenthPercent = new Intl.NumberFormat(locale, { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const wholePercent = new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 0 });
  const similarity = new Intl.NumberFormat(locale, { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  const tenth = new Intl.NumberFormat(locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const hundredth = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const whole = new Intl.NumberFormat(locale);
  const list = new Intl.ListFormat(locale, { type: "conjunction" });
  return {
    /* A share of sentences, to a tenth of a percent. Short of all is never 100%. */
    share: (x) => (x >= 1 ? wholePercent.format(1) : tenthPercent.format(Math.min(Math.round(x * 1000) / 1000, 0.999))),
    percent: (x) => wholePercent.format(x),
    sim: (x) => similarity.format(x),
    tenth: (x) => tenth.format(x),
    hundredth: (x) => hundredth.format(x),
    num: (n) => whole.format(n),
    list: (items) => list.format(items),
  };
}

const idf = formats("id-ID");
const enf = formats("en-GB");
const ordinals = new Intl.PluralRules("en-GB", { type: "ordinal" });
const SUFFIX = { one: "st", two: "nd", few: "rd", other: "th" };

const id = {
  locale: "id-ID",
  ...idf,
  langs: {
    id: "Indonesia", ban: "Bali", bjn: "Banjar", bug: "Bugis", jv: "Jawa", mad: "Madura", ace: "Aceh",
    bbc: "Batak Toba", min: "Minangkabau", nij: "Ngaju", su: "Sunda", en: "Inggris", sas: "Sasak",
    mak: "Makassar", "jv-x-krama": "Jawa krama", "jv-x-ngoko": "Jawa ngoko",
  },
  lang(code) {
    return this.langs[code] || code;
  },
  /* "pertama", "ke-2", with a hyphen that keeps "ke" and the number on one line */
  rank: (n) => (n === 1 ? "pertama" : `ke\u2011${idf.num(n)}`),

  across: {
    controls: "Pilih kalimat NusaX",
    prev: "Sebelumnya",
    next: "Berikutnya",
    count: (i, n) => `${idf.num(i)} dari ${idf.num(n)}`,
    where: (sid) => `Kalimat NusaX nomor ${sid}`,
    original: "kalimat asli, bahasa Indonesia",
    tally: (k, n) => `Model menemukan kalimat aslinya lebih dulu untuk ${idf.num(k)} dari ${idf.num(n)} terjemahan.`,
    /* [["Aceh", 2], ["Bugis", 5]]: "Terputus: Aceh (kalimat aslinya di urutan ke-2) dan Bugis (ke-5)." */
    broken: (misses) => `Terputus: ${idf.list(misses.map(([name, rank], i) => (i ? `${name} (${id.rank(rank)})` : `${name} (kalimat aslinya di urutan ${id.rank(rank)})`)))}.`,
    /* Said when the reader steps to another sentence. */
    stepped: (sid, i, n, tally) => `Kalimat NusaX nomor ${sid}, ${idf.num(i)} dari ${idf.num(n)}. ${tally}`,
    keyOriginal: "Kalimat asli bahasa Indonesia, di tengah",
    keyHeld: "Tersambung: kalimat aslinya ditemukan lebih dulu",
    keyBroken: "Terputus: kalimat lain ditemukan lebih dulu; angkanya urutan kalimat asli",
    keyRings: (step) => `Makin dekat ke tengah, makin mirip menurut model; jarak antarlingkaran ${idf.tenth(step)}.`,
    hint: "Arahkan kursor atau ketuk sebuah titik untuk membaca terjemahannya. Dengan keyboard, tekan panah kiri dan kanan untuk berpindah kalimat; di gambar, tekan panah atas dan bawah untuk berpindah bahasa.",
    picture: (sid, n, tally) => `Kalimat NusaX nomor ${sid} di tengah, dengan ${idf.num(n)} terjemahannya di sekelilingnya menurut kemiripan. ${tally}`,
    keys: "Terjemahan di gambar",
    node: (name, held, sim, rank, n) => (held
      ? `${name}: tersambung, kemiripan ${idf.sim(sim)}`
      : `${name}: terputus, kalimat aslinya di urutan ${id.rank(rank)} dari ${idf.num(n)}, kemiripan ${idf.sim(sim)}`),
    cardLang: (name) => `Bahasa ${name}`,
    heldTag: "tersambung",
    brokenTag: "terputus",
    held: (n, sim) => `Kalimat aslinya paling mirip di antara ${idf.num(n)} kalimat bahasa Indonesia (kemiripan ${idf.sim(sim)}).`,
    missed: (rank, n, sim) => `Kalimat aslinya di urutan ${id.rank(rank)} dari ${idf.num(n)} (kemiripan ${idf.sim(sim)}).`,
    first: (sid, sim) => `Yang ditemukan lebih dulu, kalimat nomor ${sid} (kemiripan ${idf.sim(sim)}):`,
    tableSummary: (n) => `Kalimat ini dalam ${idf.num(n)} bahasa, sebagai tabel`,
    tableCaption: (sid) => `Kalimat NusaX nomor ${sid}, kalimat asli dan terjemahannya`,
    colLang: "Bahasa",
    colText: "Kalimat",
    colSim: "Kemiripan dengan kalimat asli",
    colRank: "Urutan kalimat asli",
    originalCell: "Kalimat asli yang dicari",
    rankCell: (rank, n) => `${rank === 1 ? "Pertama" : `Ke\u2011${idf.num(rank)}`} dari ${idf.num(n)}`,
    firstCell: (sid, sim) => `Yang pertama: kalimat nomor ${sid} (kemiripan ${idf.sim(sim)}),`,
    method: (model, n, count) => `Model ${model}, dengan vektor yang dipusatkan per bahasa seperti saat mesin mengelompokkan. Setiap terjemahan dicocokkan dengan ${idf.num(n)} kalimat bahasa Indonesia di bagian uji NusaX; ${idf.num(count)} kalimat di sini dipilih acak dari bagian itu.`,
    /* The links come in as nodes. */
    quoted: (dataset, licence, paper, source) => ["Kalimat dikutip tanpa diubah dari ", dataset, ", dengan lisensi ", licence, ": ", paper, ", ", source, "."],
    paper: "makalah",
    source: "sumber",
    noscript: (count, file) => [`Tanpa JavaScript, hanya kalimat pertama yang tampil di sini. Semua ${idf.num(count)} kalimat dan hasilnya ada di `, file, "."],
    file: "berkas data",
  },

  results: {
    keyModel: (model) => `Model yang dipakai mesin, ${model}`,
    keyBase: (name) => `Ejaan saja, garis dasar ${name}`,
    keyInterval: (confidence) => `Selang kepercayaan ${idf.percent(confidence)} model`,
    nusaxSub: (n) => `ulasan pendek, ${idf.num(n)} kalimat kandidat`,
    loraxSub: (n) => `kalimat Wikipedia dan berita, ${idf.num(n)} kalimat kandidat`,
    groups: { focus: "Bahasa fokus", others: "Bahasa lain di NusaX", missing: "Tidak ada di NusaX", again: "Juga ada di NusaX" },
    zoom: (low) => `Skala dimulai dari ${idf.percent(low)}, bukan ${idf.percent(0)}.`,
    caution: (base) => `Hati-hati: ejaan saja juga menemukan ${idf.share(base)}.`,
    notMeasured: (name, other) => (other
      ? `Belum diukur: kalimat yang diberi label ${name} sebagian besar berbahasa ${other}.`
      : `Belum diukur: kalimat yang diberi label ${name} tidak cocok dengan labelnya.`),
    both: "Rata-rata dua arah, dari bahasa itu ke bahasa Indonesia dan sebaliknya, dengan vektor yang dipusatkan per bahasa seperti saat mesin mengelompokkan.",
    spelling: (names) => `Pada bahasa ${idf.list(names)}, ejaan saja menemukan sama banyak atau lebih: terjemahannya berbagi banyak kata dengan kalimat bahasa Indonesia.`,
    leads: (names) => `Model paling unggul pada bahasa ${idf.list(names)}.`,
    band: (confidence) => `Pita di sekitar titik model menunjukkan selang kepercayaan ${idf.percent(confidence)}.`,
    noInterval: "Evaluasi belum memberi selang kepercayaan untuk NusaX, jadi tidak ada yang digambar.",
    notInNusax: (names) => `Bahasa ${idf.list(names)} tidak ada di NusaX: lihat grafik berikutnya.`,
    few: (n) => `Dengan hanya ${idf.num(n)} kalimat, angkanya belum pasti.`,
    full: `Selang kepercayaan ${idf.percent(1)} sampai ${idf.percent(1)} berarti tidak ada kalimat yang meleset, bukan berarti tidak akan pernah meleset.`,
    easy: "Kalimatnya panjang dan penuh nama serta angka yang dipertahankan terjemahan, jadi ejaan saja menemukan hampir semuanya.",
    higher: "Bahasa yang juga ada di NusaX mendapat angka lebih tinggi di sini daripada di NusaX.",
    unknown: (names) => `Jadi, kalimat bahasa ${idf.list(names)} memang berada dekat pasangan bahasa Indonesianya, tetapi cara usulan dalam bahasa ${idf.list(names)} dikelompokkan belum diketahui.`,
    paraphrase: "Tidak ada angka di sini yang menunjukkan seberapa baik usulan yang ditulis dengan kata berbeda dikelompokkan.",
    tableSummary: "Angka dalam tabel",
    tableCaption: (title, confidence) => `${title}: bagian kalimat yang pasangan benarnya ditemukan lebih dulu, per bahasa${confidence ? `, dengan selang kepercayaan ${idf.percent(confidence)}` : ""}`,
    colLang: "Bahasa",
    colModel: (model) => `Model ${model}`,
    colBase: (name) => `Ejaan saja, ${name}`,
    range: (low, high) => `(${idf.share(low)} sampai ${idf.share(high)})`,
    /* What a screen reader hears for a chart: its title, scale and every row. */
    spoken: (title, low, parts) => `Grafik ${title}, per bahasa${low ? `, dengan skala yang dimulai dari ${idf.percent(low)}` : ""}. ${parts.join(" ")}`,
    spokenGroup: (name, rows) => `${name}: ${rows.join("; ")}.`,
    spokenRow: (name, model, interval, base) => `${name}, model ${idf.share(model)}${interval ? ` (selang kepercayaan ${idf.share(interval[0])} sampai ${idf.share(interval[1])})` : ""}, ejaan saja ${idf.share(base)}`,
    /* The engine as shipped on the synthetic Wikithon: the numbers come from eval/results/rules.json. */
    synthetic: {
      title: "Wikithon sintetis",
      sub: (scored, ideas) => `${idf.num(scored)} dari usulannya, yang ditulis seputar ${idf.num(ideas)} gagasan`,
      lead: (ideas) => "Terjemahan adalah kasus yang mudah, sebab usulan yang berbagi gagasan biasanya ditulis dengan kata yang berbeda. " +
        `Usulan sintetis ditulis seperti itu, masing-masing untuk membawa satu dari ${idf.num(ideas)} gagasan, jadi usulan itu menunjukkan cara mesin mengelompokkan tulisan semacam itu, dengan pengaturan seperti saat dirilis.`,
      precision: (p) => ["Sebanyak ", ["b", { class: "ev-pairs__n" }, idf.percent(p)], " pasangan usulan yang disatukan mesin dalam satu kelompok memang ditulis untuk membawa gagasan yang sama (presisi pasangan)."],
      recall: (r) => ["Sebanyak ", ["b", { class: "ev-pairs__n" }, idf.percent(r)], " pasangan usulan yang ditulis untuk membawa gagasan yang sama berakhir di satu kelompok (recall pasangan)."],
      f1: (f1, low, high, confidence) => `F1 pasangan, yang menimbang keduanya, bernilai ${idf.hundredth(f1)} (selang kepercayaan ${idf.percent(confidence)}: ${idf.hundredth(low)} sampai ${idf.hundredth(high)}). ` +
        "Jadi, mesin menyarankan sedikit kelompok yang biasanya tepat, membiarkan setiap usulan lain tetap tampil sebagai suara unik, dan menyerahkan sebagian besar pengelompokan kepada kurator.",
      checks: (proposals, pairs, floor, close, chance) => `Mesin tetap bisa salah: ${idf.num(proposals)} usulan dengan topik yang tidak saling berkaitan masih membentuk ${idf.num(pairs)} pasangan. ` +
        `Selain itu, usulan yang berbagi gagasan dengan kata lain umumnya tidak lebih dekat daripada kalimat yang tidak berkaitan: Wikithon sintetis memuat ${idf.num(close)} pasangan dengan kemiripan paling sedikit ${idf.hundredth(floor)}, padahal kalimat yang berbeda sudah memberi ${idf.num(chance)} secara kebetulan.`,
      /* When the engine's own result says so above the loom. */
      noted: (link) => ["Karena itu, hasil mesin menyatakannya ", link, ": anggap kelompoknya sebagai petunjuk lemah."],
      notedLink: "di atas tenunan",
    },
    limitsLead: "Baca angka ini bersama batasannya:",
    derived: (dataset, licence) => ["Diturunkan dari ", dataset, ", dengan lisensi ", licence, ": "],
    indonesian: "Kalimat bahasa Indonesianya berasal dari IndoNLI:",
    paper: "Makalah",
    shared: (licence) => ["Semua angka ini dibagikan dengan lisensi ", licence, "."],
    /* The write-up is in English; its Indonesian summary sits next to it. */
    report: (link, summary) => ["Cara mengukur dan semua batasannya ada di ", link, " (bahasa Inggris). Temuan utamanya juga ada dalam ", summary, "."],
    reportLink: "laporan evaluasi",
    summaryLink: "ringkasan berbahasa Indonesia",
  },
};

const en = {
  locale: "en-GB",
  ...enf,
  langs: {
    id: "Indonesian", ban: "Balinese", bjn: "Banjar", bug: "Buginese", jv: "Javanese", mad: "Madurese", ace: "Acehnese",
    bbc: "Toba Batak", min: "Minangkabau", nij: "Ngaju", su: "Sundanese", en: "English", sas: "Sasak",
    mak: "Makassarese", "jv-x-krama": "Javanese, Krama", "jv-x-ngoko": "Javanese, Ngoko",
  },
  lang(code) {
    return this.langs[code] || code;
  },
  /* "1st", "2nd", "77th" */
  rank: (n) => `${enf.num(n)}${SUFFIX[ordinals.select(n)]}`,

  across: {
    controls: "Choose a NusaX sentence",
    prev: "Previous",
    next: "Next",
    count: (i, n) => `${enf.num(i)} of ${enf.num(n)}`,
    where: (sid) => `NusaX sentence number ${sid}`,
    original: "the original, in Indonesian",
    tally: (k, n) => `The model finds the original first for ${enf.num(k)} of ${enf.num(n)} translations.`,
    broken: (misses) => `Broken: ${enf.list(misses.map(([name, rank], i) => (i ? `${name} (${en.rank(rank)})` : `${name} (the original came ${en.rank(rank)})`)))}.`,
    stepped: (sid, i, n, tally) => `NusaX sentence number ${sid}, ${enf.num(i)} of ${enf.num(n)}. ${tally}`,
    keyOriginal: "The Indonesian original, at the centre",
    keyHeld: "Connected: the original is found first",
    keyBroken: "Broken: another sentence is found first; the number is where the original came",
    keyRings: (step) => `The closer to the centre, the more alike the model finds them; the rings are ${enf.tenth(step)} apart.`,
    hint: "Point at or tap a dot to read its translation. With a keyboard, the left and right arrows move between sentences; on the picture, up and down move between languages.",
    picture: (sid, n, tally) => `NusaX sentence number ${sid} at the centre, with its ${enf.num(n)} translations around it by similarity. ${tally}`,
    keys: "Translations on the picture",
    node: (name, held, sim, rank, n) => (held
      ? `${name}: connected, similarity ${enf.sim(sim)}`
      : `${name}: broken, the original comes ${en.rank(rank)} of ${enf.num(n)}, similarity ${enf.sim(sim)}`),
    cardLang: (name) => name,
    heldTag: "connected",
    brokenTag: "broken",
    held: (n, sim) => `Its original is the most alike of ${enf.num(n)} Indonesian sentences (similarity ${enf.sim(sim)}).`,
    missed: (rank, n, sim) => `Its original comes ${en.rank(rank)} of ${enf.num(n)} (similarity ${enf.sim(sim)}).`,
    first: (sid, sim) => `Found first, sentence number ${sid} (similarity ${enf.sim(sim)}):`,
    tableSummary: (n) => `This sentence in ${enf.num(n)} languages, as a table`,
    tableCaption: (sid) => `NusaX sentence number ${sid}, the original and its translations`,
    colLang: "Language",
    colText: "Sentence",
    colSim: "Similarity to the original",
    colRank: "Where the original came",
    originalCell: "The original being looked for",
    rankCell: (rank, n) => `${en.rank(rank)} of ${enf.num(n)}`,
    firstCell: (sid, sim) => `First: sentence number ${sid} (similarity ${enf.sim(sim)}),`,
    method: (model, n, count) => `Model ${model}, with vectors centred by language as the engine groups them. Each translation is matched against the ${enf.num(n)} Indonesian sentences of the NusaX test split; the ${enf.num(count)} sentences here were drawn from it at random.`,
    quoted: (dataset, licence, paper, source) => ["Sentences are quoted unchanged from ", dataset, ", under ", licence, ": ", paper, ", ", source, "."],
    paper: "paper",
    source: "source",
    noscript: (count, file) => [`Without JavaScript, only the first sentence shows here. All ${enf.num(count)} sentences and their results are in the `, file, "."],
    file: "data file",
  },

  results: {
    keyModel: (model) => `The engine's model, ${model}`,
    keyBase: (name) => `Spelling only, the ${name} baseline`,
    keyInterval: (confidence) => `The model's ${enf.percent(confidence)} interval`,
    nusaxSub: (n) => `short reviews, ${enf.num(n)} candidate sentences`,
    loraxSub: (n) => `Wikipedia and news sentences, ${enf.num(n)} candidate sentences`,
    groups: { focus: "Focus languages", others: "Other NusaX languages", missing: "Not in NusaX", again: "Also in NusaX" },
    zoom: (low) => `The scale starts at ${enf.percent(low)}, not ${enf.percent(0)}.`,
    caution: (base) => `Careful: spelling alone also finds ${enf.share(base)}.`,
    notMeasured: (name, other) => (other
      ? `Not measured: the sentences labelled ${name} are mostly ${other}.`
      : `Not measured: the sentences labelled ${name} do not match their label.`),
    both: "Both ways averaged, from the language to Indonesian and back, with vectors centred by language as the engine groups them.",
    spelling: (names) => `In ${enf.list(names)}, spelling alone finds as many or more: their translations share many words with the Indonesian sentences.`,
    leads: (names) => `The model leads most in ${enf.list(names)}.`,
    band: (confidence) => `The band around the model's dot is its ${enf.percent(confidence)} interval.`,
    noInterval: "The evaluation gives no interval for NusaX yet, so none is drawn.",
    notInNusax: (names) => `${enf.list(names)} ${names.length > 1 ? "are" : "is"} not in NusaX: see the next chart.`,
    few: (n) => `With only ${enf.num(n)} sentences, these shares are uncertain.`,
    full: `An interval of ${enf.percent(1)} to ${enf.percent(1)} means that no sentence was missed, not that none ever would be.`,
    easy: "The sentences are long and full of names and numbers that translations keep, so spelling alone finds nearly all of them.",
    higher: "The languages that are also in NusaX score higher here than on NusaX.",
    unknown: (names) => `So ${enf.list(names)} sentences land next to their Indonesian translations, but how proposals in ${names.length > 1 ? "these languages" : names[0]} group is still unknown.`,
    paraphrase: "None of these numbers shows how well proposals written in different words are grouped.",
    tableSummary: "The numbers as a table",
    tableCaption: (title, confidence) => `${title}: share of sentences whose right match comes first, by language${confidence ? `, with ${enf.percent(confidence)} intervals` : ""}`,
    colLang: "Language",
    colModel: (model) => `Model ${model}`,
    colBase: (name) => `Spelling only, ${name}`,
    range: (low, high) => `(${enf.share(low)} to ${enf.share(high)})`,
    spoken: (title, low, parts) => `${title} chart, by language${low ? `, on a scale that starts at ${enf.percent(low)}` : ""}. ${parts.join(" ")}`,
    spokenGroup: (name, rows) => `${name}: ${rows.join("; ")}.`,
    spokenRow: (name, model, interval, base) => `${name}, model ${enf.share(model)}${interval ? ` (interval ${enf.share(interval[0])} to ${enf.share(interval[1])})` : ""}, spelling only ${enf.share(base)}`,
    synthetic: {
      title: "The synthetic Wikithon",
      sub: (scored, ideas) => `${enf.num(scored)} of its proposals, written around ${enf.num(ideas)} ideas`,
      lead: (ideas) => "Translations are the easy case: proposals that share an idea are usually written in different words. " +
        `The synthetic proposals were written that way, each to carry one of ${enf.num(ideas)} ideas, so they show how the engine groups writing like that, set up as it ships.`,
      precision: (p) => [["b", { class: "ev-pairs__n" }, enf.percent(p)], " of the pairs of proposals the engine puts in one group were written to carry the same idea (pair precision)."],
      recall: (r) => [["b", { class: "ev-pairs__n" }, enf.percent(r)], " of the pairs of proposals written to carry the same idea end up in one group (pair recall)."],
      f1: (f1, low, high, confidence) => `Pair F1, which weighs both, is ${enf.hundredth(f1)} (${enf.percent(confidence)} interval ${enf.hundredth(low)} to ${enf.hundredth(high)}). ` +
        "So the engine suggests a few groups that are usually right, keeps every other proposal visible as a unique voice, and leaves most of the grouping to curators.",
      checks: (proposals, pairs, floor, close, chance) => `It still makes mistakes: ${enf.num(proposals)} proposals on unrelated topics form ${enf.num(pairs)} pairs. ` +
        `And proposals that share an idea in other words are mostly no closer than unrelated sentences: the synthetic Wikithon holds ${enf.num(close)} pairs with a similarity of at least ${enf.hundredth(floor)}, where different sentences would give ${enf.num(chance)} by chance.`,
      noted: (link) => ["The engine's result says as much ", link, ": read its groups as weak hints."],
      notedLink: "above the weave",
    },
    limitsLead: "Read these numbers with their limits:",
    derived: (dataset, licence) => ["Derived from ", dataset, ", under ", licence, ": "],
    indonesian: "Its Indonesian sentences come from IndoNLI:",
    paper: "Paper",
    shared: (licence) => ["All of these numbers are shared under ", licence, "."],
    report: (link) => ["How they were measured, and every limit, is in the ", link, "."],
    reportLink: "evaluation write-up",
  },
};

export const EVIDENCE = { id, en };
