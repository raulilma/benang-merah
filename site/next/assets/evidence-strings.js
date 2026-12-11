/*
  Every text of the two evidence sections of the /next/ pages, Lintas bahasa
  (Across languages) and Seberapa baik hasilnya (How well it works), in both
  languages. tools/site_evidence.mjs reads it to write the charts, tables and
  notes into both pages; assets/across.js reads it for the live explorer. A
  change here goes into both halves.

  Numbers are only formatted here, never computed: a share to a tenth of a
  percent, a similarity to three decimals.
*/

function formats(locale) {
  const tenthPercent = new Intl.NumberFormat(locale, { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const wholePercent = new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 0 });
  const similarity = new Intl.NumberFormat(locale, { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  const tenth = new Intl.NumberFormat(locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const whole = new Intl.NumberFormat(locale);
  const list = new Intl.ListFormat(locale, { type: "conjunction" });
  return {
    /* A share of sentences, to a tenth of a percent. Short of all is never 100%. */
    share: (x) => (x >= 1 ? wholePercent.format(1) : tenthPercent.format(Math.min(Math.round(x * 1000) / 1000, 0.999))),
    percent: (x) => wholePercent.format(x),
    sim: (x) => similarity.format(x),
    tenth: (x) => tenth.format(x),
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
  /* "pertama", "ke-2" */
  rank: (n) => (n === 1 ? "pertama" : `ke-${idf.num(n)}`),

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
    keyOriginal: "Kalimat asli bahasa Indonesia, di tengah",
    keyHeld: "Tersambung: kalimat aslinya ditemukan lebih dulu",
    keyBroken: "Terputus: kalimat lain ditemukan lebih dulu; angkanya urutan kalimat asli",
    keyRings: (step) => `Makin dekat ke tengah, makin mirip menurut model; jarak antarlingkaran ${idf.tenth(step)}.`,
    hint: "Arahkan kursor atau ketuk sebuah titik untuk membaca terjemahannya. Dengan keyboard, panah kiri dan kanan berpindah kalimat; di gambar, panah atas dan bawah berpindah bahasa.",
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
    rankCell: (rank, n) => `${rank === 1 ? "Pertama" : `Ke-${idf.num(rank)}`} dari ${idf.num(n)}`,
    firstCell: (sid, sim) => `Yang pertama: kalimat nomor ${sid} (kemiripan ${idf.sim(sim)}),`,
    method: (model, n, count) => `Model ${model}, dengan vektor yang dipusatkan per bahasa seperti saat mesin mengelompokkan. Setiap terjemahan dicocokkan dengan ${idf.num(n)} kalimat bahasa Indonesia di bagian uji NusaX; ${idf.num(count)} kalimat di sini dipilih acak dari bagian itu.`,
    quoted: (dataset, licence) => `Kalimat dikutip tanpa diubah dari ${dataset}, dengan lisensi ${licence}:`,
    paper: "makalah",
    source: "sumber",
    noscript: (count) => `Tanpa JavaScript, hanya kalimat pertama yang tampil di sini. Semua ${idf.num(count)} kalimat dan hasilnya ada di berkas data`,
  },

  results: {
    keyModel: (model) => `Model yang dipakai mesin, ${model}`,
    keyInterval: (confidence) => `dengan interval ${idf.percent(confidence)}`,
    keyBase: (name) => `Ejaan saja, garis dasar ${name}`,
    nusaxSub: (n) => `ulasan pendek, ${idf.num(n)} kalimat kandidat`,
    loraxSub: (n) => `kalimat Wikipedia dan berita, ${idf.num(n)} kalimat kandidat`,
    focus: "Bahasa fokus",
    others: "Bahasa lain di NusaX",
    missing: "Tidak ada di NusaX",
    again: "Juga ada di NusaX",
    zoom: (low) => `Skala mulai dari ${idf.percent(low)}`,
    sasak: (asMany) => `Hati-hati: ejaan saja menemukan ${asMany ? "sama banyak, bahkan sedikit lebih" : "hampir sama banyak"}. Kalimat Sasak berada dekat pasangan bahasa Indonesianya, tetapi cara usulan berbahasa Sasak dikelompokkan belum diketahui.`,
    makassar: "Belum diukur: kalimat yang diberi label Makassar di LoraxBench sebagian besar berbahasa Bugis.",
    nusaxCaption: (spelling, leads) => "Rata-rata dua arah, dari bahasa itu ke bahasa Indonesia dan sebaliknya, dengan vektor yang dipusatkan per bahasa seperti saat mesin mengelompokkan. " +
      `Pada bahasa ${idf.list(spelling)}, ejaan saja menemukan sama banyak atau lebih: terjemahannya berbagi banyak kata dengan kalimat bahasa Indonesia. ` +
      `Model unggul paling jauh pada bahasa ${idf.list(leads)}. Evaluasi belum memberi interval untuk NusaX, jadi tidak ada yang digambar. NusaX tidak memuat bahasa Sasak dan Makassar.`,
    loraxCaption: (n, confidence) => `Rata-rata dua arah, dengan vektor yang dipusatkan per bahasa. Garis yang menembus titik adalah interval ${idf.percent(confidence)}: dengan hanya ${idf.num(n)} kalimat, angkanya tidak pasti, dan interval 100% sampai 100% berarti tidak ada kalimat yang meleset, bukan berarti tidak akan pernah meleset. ` +
      "Kalimatnya panjang dan penuh nama serta angka yang dipertahankan terjemahan, jadi ejaan saja menemukan hampir semuanya, dan bahasa yang sama mendapat angka lebih tinggi daripada di NusaX. Angka ini tidak menunjukkan seberapa baik usulan yang ditulis sendiri-sendiri dikelompokkan.",
    tableSummary: "Angka dalam tabel",
    nusaxTable: "NusaX: bagian kalimat yang pasangan benarnya ditemukan lebih dulu, per bahasa",
    loraxTable: (confidence) => `LoraxBench: bagian kalimat yang pasangan benarnya ditemukan lebih dulu, per bahasa, dengan interval ${idf.percent(confidence)}`,
    colLang: "Bahasa",
    colModel: (model) => `Model ${model}`,
    colBase: (name) => `Ejaan saja, ${name}`,
    range: (low, high) => `${idf.share(low)} sampai ${idf.share(high)}`,
    spokenRow: (name, model, base) => `${name}: model ${idf.share(model)}, ejaan saja ${idf.share(base)}`,
    spokenInterval: (low, high) => `interval ${idf.share(low)} sampai ${idf.share(high)}`,
    spokenNusax: (rows) => `Grafik NusaX, per bahasa. ${rows.join("; ")}.`,
    spokenLorax: (low, rows) => `Grafik LoraxBench, per bahasa, dengan skala mulai dari ${idf.percent(low)}. ${rows.join("; ")}.`,
    spokenNone: (name) => `${name}: belum diukur`,
    /* The links come in as nodes. */
    sources: (nusax, lorax, licence, report) => ["Angka NusaX diturunkan dari ", nusax, ", angka LoraxBench dari ", lorax,
      " dan kalimat bahasa Indonesianya dari IndoNLI; semuanya dibagikan dengan lisensi ", licence, ". Cara mengukur dan semua batasannya ada di ", report, "."],
    report: "laporan evaluasi",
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
    quoted: (dataset, licence) => `Sentences are quoted unchanged from ${dataset}, under ${licence}:`,
    paper: "paper",
    source: "source",
    noscript: (count) => `Without JavaScript, only the first sentence shows here. All ${enf.num(count)} sentences and their results are in the data file`,
  },

  results: {
    keyModel: (model) => `The engine's model, ${model}`,
    keyInterval: (confidence) => `with its ${enf.percent(confidence)} interval`,
    keyBase: (name) => `Spelling only, the ${name} baseline`,
    nusaxSub: (n) => `short reviews, ${enf.num(n)} candidate sentences`,
    loraxSub: (n) => `Wikipedia and news sentences, ${enf.num(n)} candidate sentences`,
    focus: "Focus languages",
    others: "Other NusaX languages",
    missing: "Not in NusaX",
    again: "Also in NusaX",
    zoom: (low) => `The scale starts at ${enf.percent(low)}`,
    sasak: (asMany) => `Careful: spelling alone finds ${asMany ? "as many, even a few more" : "nearly as many"}. Sasak sentences land next to their Indonesian counterparts, but how proposals in Sasak group is still unknown.`,
    makassar: "Not measured: the LoraxBench sentences labelled Makassarese are mostly Buginese.",
    nusaxCaption: (spelling, leads) => "Both ways averaged, from the language to Indonesian and back, with vectors centred by language as the engine groups them. " +
      `In ${enf.list(spelling)}, spelling alone finds as many or more: their translations share many words with the Indonesian sentences. ` +
      `The model leads most in ${enf.list(leads)}. The evaluation gives no interval for NusaX yet, so none is drawn. NusaX has no Sasak and no Makassarese.`,
    loraxCaption: (n, confidence) => `Both ways averaged, with vectors centred by language. The line through each dot is its ${enf.percent(confidence)} interval: with only ${enf.num(n)} sentences these shares are uncertain, and an interval of 100% to 100% means that no sentence was missed, not that none ever would be. ` +
      "The sentences are long and full of names and numbers that translations keep, so spelling alone finds nearly all of them, and the same languages score higher than on NusaX. These numbers do not show how well proposals written independently are grouped.",
    tableSummary: "The numbers as a table",
    nusaxTable: "NusaX: share of sentences whose right match comes first, by language",
    loraxTable: (confidence) => `LoraxBench: share of sentences whose right match comes first, by language, with ${enf.percent(confidence)} intervals`,
    colLang: "Language",
    colModel: (model) => `Model ${model}`,
    colBase: (name) => `Spelling only, ${name}`,
    range: (low, high) => `${enf.share(low)} to ${enf.share(high)}`,
    spokenRow: (name, model, base) => `${name}: model ${enf.share(model)}, spelling only ${enf.share(base)}`,
    spokenInterval: (low, high) => `interval ${enf.share(low)} to ${enf.share(high)}`,
    spokenNusax: (rows) => `NusaX chart, by language. ${rows.join("; ")}.`,
    spokenLorax: (low, rows) => `LoraxBench chart, by language, on a scale that starts at ${enf.percent(low)}. ${rows.join("; ")}.`,
    spokenNone: (name) => `${name}: not measured`,
    sources: (nusax, lorax, licence, report) => ["The NusaX numbers are derived from ", nusax, ", the LoraxBench numbers from ", lorax,
      " and its Indonesian sentences from IndoNLI; all of them are shared under ", licence, ". How they were measured, and every limit, is in the ", report, "."],
    report: "evaluation write-up",
  },
};

export const EVIDENCE = { id, en };
