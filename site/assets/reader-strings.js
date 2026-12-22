/*
  Every text of the proposal reader, in both languages. tools/site_reader.mjs
  reads it to write the reader into both pages, with every number and every
  proposal's words taken from the data files. The live reader
  (assets/reader.js) only shows what the tool wrote, so it needs none of
  these. A change here goes into both halves.
*/

const decimals = {};
const decimalOf = (locale, x) => {
  decimals[locale] ||= new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return decimals[locale].format(x);
};
const lists = {};
const listOf = (locale, items) => {
  lists[locale] ||= new Intl.ListFormat(locale, { type: "conjunction" });
  return lists[locale].format(items);
};

const id = {
  locale: "id-ID",
  /* Each proposal's link: #usulan-Sintetis_018 */
  prefix: "usulan-",
  /* "bahasa Jawa", or the name alone where it already says what it is */
  language(name, code) {
    return code === "und" ? name : `bahasa ${name}`;
  },
  similarity(x) {
    return decimalOf(this.locale, x);
  },
  list(items) {
    return listOf(this.locale, items);
  },

  /* The section's id, which the navigation under the title links to. */
  anchor: "pembaca",
  kicker: "Pembaca usulan",
  title: "Membaca usulan dalam bahasa yang tidak Anda kuasai",
  lede: "Usulan tampil satu per satu, dengan kata-kata penulisnya lebih dulu, dalam bahasa aslinya. " +
    "Sesudahnya, kalau ada: versi yang ditulis penulisnya sendiri dalam bahasa lain, lalu glosa kamus untuk kata yang mungkin asing. " +
    "Mesin tidak menerjemahkan apa pun. Sebagai gantinya, ia menunjukkan usulan dalam bahasa lain yang paling dekat dengan usulan ini, " +
    "masing-masing dengan kata-kata penulisnya sendiri. Pilih salah satunya untuk membacanya.",
  /* Where each reading aid appears today: the wiki shows fewer than this reader. */
  whereLead: "Di wiki saat ini:",
  where: "Special:BenangMerah menampilkan versi penulis sendiri dalam bahasa Indonesia kepada setiap pembaca, bila ada, " +
    "dan usulan terdekat dalam bahasa lain hanya kepada kurator, di bawah setiap usulan sebuah kelompok atau suara unik. " +
    "Kotak bacaan pada halaman usulan menampilkannya kepada setiap pembaca, tetapi secara bawaan tidak aktif " +
    "sampai panel anak muda memutuskan apakah kontributor menginginkannya " +
    "([kotak bacaan, dalam bahasa Inggris](repo:mediawiki/README.md#wgbenangmerahreadingbox)). " +
    "Glosa kamus hanya ada di laporan mesin dan di situs ini.",
  floorLead: "Seberapa dekat:",
  floor(floor) {
    return `mesin hanya mencantumkan usulan dalam bahasa lain bila kemiripan keduanya paling sedikit ${this.similarity(floor)}, ` +
      "angka yang dalam pengujiannya hanya dicapai satu dari seratus pasang kalimat berbeda dalam bahasa berbeda. " +
      "Jadi, usulan yang tercantum layak dibaca berdampingan dengan usulan ini, tetapi bukan bukti bahwa keduanya mengatakan hal yang sama.";
  },
  noNeighbours: "Hasil mesin ini tidak mencantumkan usulan terdekat dalam bahasa lain, jadi pembaca hanya menunjukkan usulannya.",

  /* One proposal */
  heading: (short) => `Usulan ${short}`,
  position: (n, total) => `${n} dari ${total}`,
  writtenIn(language) {
    return `Ditulis dalam ${language}`;
  },
  authorVersion(language) {
    return `Versi penulis sendiri, dalam ${language}`;
  },
  glossTitle: "Glosa kamus",
  glossNote(language) {
    return `Alat bantu baca, bukan terjemahan: arti dalam ${language} untuk setiap kata yang dikenal daftar kata kecil buatan demo ini, sesuai urutannya.`;
  },
  noAid: {
    unquoted: "Tidak ada alat bantu baca: penulis tidak menulis versi lain, dan mesin hanya memberi glosa pada usulan yang dikutip hasilnya.",
    unknown: "Tidak ada alat bantu baca: penulis tidak menulis versi lain, dan daftar kata tidak mengenal satu pun katanya.",
    none: "Tidak ada alat bantu baca: penulis tidak menulis versi lain, dan mesin dijalankan tanpa daftar kata.",
  },
  shortened: "Dipendekkan di sini; usulan lengkapnya lebih panjang.",
  screened: "Tidak dikutip di sini: usulan ini perlu dibaca orang lebih dulu, misalnya karena mesin menemukan sesuatu yang tampak seperti data pribadi atau tautan di dalamnya.",
  flagged(reasons) {
    return `Ditandai untuk dicek: ${reasons}.`;
  },
  reasons: {
    empty: "kosong",
    placeholder: "teks bawaan formulir",
    too_short: "sangat pendek",
    duplicate: "hampir sama dengan ",
    duplicateUnknown: "hampir sama dengan usulan lain",
    field_mismatch: "bahasanya tidak cocok dengan kolomnya",
    personal_data: "ada yang tampak seperti data pribadi",
    link: "ada tautan",
    needs_care: "ada kata dari daftar needs_care milik komunitas",
    unscreened_script: "aksaranya tidak bisa diperiksa kata demi kata",
    too_long: "terlalu panjang untuk diperiksa utuh",
    unreadable_script: "aksaranya tidak bisa dibaca model",
  },

  /* Its closest proposals in other languages */
  nearTitle: "Usulan terdekat dalam bahasa lain",
  rank: ["Paling dekat", "Terdekat kedua", "Terdekat ketiga"],
  nearHow(rank, language, similarity) {
    return `${rank}, ditulis dalam ${language} (kemiripan ${similarity})`;
  },
  readThis: (short) => `Baca usulan ${short}`,
  nearNone: "Tidak ada usulan dalam bahasa lain yang cukup dekat dengan usulan ini. Mesin memilih tidak mencantumkan apa pun daripada menunjukkan usulan yang bisa menyesatkan.",
  notCompared(reasons) {
    return reasons
      ? `Mesin tidak membandingkan usulan ini dengan yang lain karena ${reasons}, jadi tidak ada usulan terdekat yang dicantumkan.`
      : "Mesin tidak membandingkan usulan ini dengan yang lain, jadi tidak ada usulan terdekat yang dicantumkan.";
  },
  why: {
    empty: "usulannya kosong",
    too_short: "usulannya terlalu pendek untuk membawa gagasan sendiri",
    placeholder: "teksnya hanya isian bawaan formulir",
    unreadable_script: "aksaranya tidak bisa dibaca model",
  },

  /* Moving on */
  previous: (short) => `Sebelumnya: ${short}`,
  next: (short) => `Berikutnya: ${short}`,

  /* Every proposal */
  allTitle: (n) => `Semua usulan sintetis (${n})`,
  allLead(c) {
    const empty = c.empty ? `; ${c.empty} lainnya kosong, jadi tidak ada yang bisa dibaca` : "";
    return `Sebanyak ${c.read} dari ${c.total} usulan sintetis berisi teks, masing-masing dengan tautannya sendiri${empty}.`;
  },
  hint: "Di daftar ini, tekan tombol panah atas dan bawah untuk berpindah dari usulan ke usulan, Home dan End untuk menuju ujung daftar, dan Enter untuk membuka usulan itu.",
  indexName: "Daftar usulan",
  notQuoted: "tidak dikutip di sini",
};

const en = {
  locale: "en-GB",
  prefix: "proposal-",
  language(name) {
    return name;
  },
  similarity(x) {
    return decimalOf(this.locale, x);
  },
  list(items) {
    return listOf(this.locale, items);
  },

  anchor: "reader",
  kicker: "The proposal reader",
  title: "Reading a proposal in a language you do not read",
  lede: "Proposals come one at a time, with their author's words first, in the language they were written in. " +
    "After them, where there are any: the author's own version in another language, then dictionary glosses for words a reader may not know. " +
    "The engine translates nothing. Instead, it points to the proposals in other languages that come closest to this one, " +
    "each in its author's own words. Choose one to read it.",
  whereLead: "In the wiki today:",
  where: "Special:BenangMerah shows every reader the author's own version in Indonesian, when there is one, " +
    "and only curators the closest proposals in other languages, under each proposal of a group or of the unique voices. " +
    "The reading box on proposal pages shows them to every reader, but it is off by default " +
    "until the youth panel decides whether contributors want it " +
    "([reading box](repo:mediawiki/README.md#wgbenangmerahreadingbox)). " +
    "Dictionary glosses are only in the engine's report and on this site.",
  floorLead: "How close:",
  floor(floor) {
    return `the engine lists a proposal in another language only when the two have a similarity of at least ${this.similarity(floor)}, ` +
      "which only one pair in a hundred of different sentences in different languages reaches in its tests. " +
      "So a proposal listed here is worth reading next to this one, but it is not proof that both say the same thing.";
  },
  noNeighbours: "This result of the engine lists no closest proposals in other languages, so the reader shows the proposals alone.",

  heading: (short) => `Proposal ${short}`,
  position: (n, total) => `${n} of ${total}`,
  writtenIn(language) {
    return `Written in ${language}`;
  },
  authorVersion(language) {
    return `The author's own version, in ${language}`;
  },
  glossTitle: "Dictionary glosses",
  glossNote(language) {
    return `A reading aid, not a translation: the ${language} meaning of each word that the small word list made for this demo knows, in order.`;
  },
  noAid: {
    unquoted: "No reading aid: the author wrote no other version, and the engine glosses only the proposals its result quotes.",
    unknown: "No reading aid: the author wrote no other version, and the word list knows none of its words.",
    none: "No reading aid: the author wrote no other version, and the engine ran without a word list.",
  },
  shortened: "Shortened here; the whole proposal is longer.",
  screened: "Not quoted here: a person should read this proposal first, for example because the engine found what looks like personal data or a link in it.",
  flagged(reasons) {
    return `Flagged for a look: ${reasons}.`;
  },
  reasons: {
    empty: "empty",
    placeholder: "form placeholder text",
    too_short: "very short",
    duplicate: "nearly the same as ",
    duplicateUnknown: "nearly the same as another proposal",
    field_mismatch: "its language does not match its field",
    personal_data: "something looks like personal data",
    link: "it has a link",
    needs_care: "a word from the community's needs_care list",
    unscreened_script: "a script screening cannot check word by word",
    too_long: "too long to check in full",
    unreadable_script: "a script the model cannot read",
  },

  nearTitle: "Closest proposals in other languages",
  rank: ["Closest", "Second closest", "Third closest"],
  nearHow(rank, language, similarity) {
    return `${rank}, written in ${language} (similarity ${similarity})`;
  },
  readThis: (short) => `Read proposal ${short}`,
  nearNone: "No proposal in another language comes close enough to this one. The engine lists none rather than one that could mislead.",
  notCompared(reasons) {
    return reasons
      ? `The engine did not compare this proposal with the others, because ${reasons}, so it lists none close to it.`
      : "The engine did not compare this proposal with the others, so it lists none close to it.";
  },
  why: {
    empty: "it is empty",
    too_short: "it is too short to carry an idea on its own",
    placeholder: "its text is only form filler",
    unreadable_script: "it is in a script the model cannot read",
  },

  previous: (short) => `Previous: ${short}`,
  next: (short) => `Next: ${short}`,

  allTitle: (n) => `Every synthetic proposal (${n})`,
  allLead(c) {
    const empty = c.empty ? `; the other ${c.empty} are empty, with nothing to read` : "";
    return `${c.read} of the ${c.total} synthetic proposals have text, each with a link of its own${empty}.`;
  },
  hint: "In this list, the up and down arrows move between proposals, Home and End go to either end, and Enter opens the proposal.",
  indexName: "List of proposals",
  notQuoted: "not quoted here",
};

export const READER = { id, en };
