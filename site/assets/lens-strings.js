/*
  Every text of the language lens, in both languages. tools/site_lens.mjs
  reads it to write the lens into both pages, with every number taken from
  site/data/layout.json and the engine's synthetic result; assets/lens.js
  reads it for the switch, the hint and the cards. Numbers reach these
  functions as shares between 0 and 1, never typed here. A change here goes
  into both halves.
*/

const percents = {};
const percentOf = (locale, share) => {
  percents[locale] ||= new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 0 });
  return percents[locale].format(share);
};

/* A share after centring within this many points of chance reads as "about what chance gives". */
export const NEAR_CHANCE = 0.03;

/* "near", "above" or "below": how a share compares with what chance would give. */
export function against(share, chance) {
  if (Math.abs(share - chance) <= NEAR_CHANCE) return "near";
  return share > chance ? "above" : "below";
}

const id = {
  locale: "id-ID",
  words: ["nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan", "sepuluh", "sebelas", "dua belas"],
  count(n) {
    return this.words[n] || String(n);
  },
  /* A count that opens a sentence is written out, as EYD asks, or follows "Sebanyak" when it has no word here. */
  opening(n) {
    const word = this.words[n];
    return word ? `${word.charAt(0).toUpperCase()}${word.slice(1)}` : `Sebanyak ${n}`;
  },
  pct(share) {
    return percentOf(this.locale, share);
  },

  /* The section's id, which the navigation under the title links to. */
  anchor: "lensa",
  kicker: "Lensa bahasa",
  title: "Sebelum mengelompokkan, mesin memusatkan setiap bahasa",
  lede(s) {
    return `Mesin mengubah setiap usulan menjadi ${s.dim} angka: satu titik dalam ruang tempat teks yang bermakna sama saling berdekatan. ` +
      "Di ruang itu, teks yang sebahasa juga cenderung berdekatan, apa pun isinya. Karena itu, sebelum mengelompokkan, mesin mengurangi titik rata-rata setiap bahasa. " +
      "Di sini setiap usulan sintetis menjadi satu tanda pada gambar datar ruang itu, sebelum dan sesudah langkah tersebut.";
  },

  /* The two states */
  stateName: { before: "Sebelum pemusatan", after: "Sesudah pemusatan" },
  says(state, s) {
    const k = this.count(s.k);
    if (state === "before") return `Sebanyak ${this.pct(s.syn.vectors.before)} dari ${k} tetangga terdekat setiap usulan sebahasa dengannya.`;
    const how = { near: "hampir sama dengan peluang acak", above: "masih di atas peluang acak", below: "di bawah peluang acak" }[against(s.syn.vectors.after, s.syn.chance)];
    return `Sebanyak ${this.pct(s.syn.vectors.after)} dari ${k} tetangga terdekat setiap usulan sebahasa dengannya, ${how} (${this.pct(s.syn.chance)}).`;
  },
  /* What a screen reader hears when the switch moves the marks. */
  moved(state, says) {
    return state === "after"
      ? `Gambar kini menunjukkan usulan sesudah pemusatan, dan tanda-tandanya sudah berpindah. ${says}`
      : `Gambar kini kembali menunjukkan usulan sebelum pemusatan. ${says}`;
  },

  /* The numbers beside the picture */
  meterLead(s) {
    return `Dari ${this.count(s.k)} tetangga terdekat setiap usulan, yang sebahasa dengannya`;
  },
  chance(share) {
    return `Peluang acak: ${this.pct(share)}`;
  },
  reading(s) {
    const v = s.syn.vectors;
    const end = {
      near: "sesudah pemusatan, bahasa tidak lagi menentukan siapa bertetangga dengan siapa.",
      above: "sesudah pemusatan pun, bahasa masih ikut menentukan siapa bertetangga dengan siapa.",
      below: "sesudah pemusatan, usulan malah sedikit lebih sering bertetangga dengan bahasa lain.",
    }[against(v.after, s.syn.chance)];
    return `Menurut jarak yang dihitung mesin, sebelum pemusatan ${this.pct(v.before)} dari ${this.count(s.k)} tetangga terdekat setiap usulan ditulis dalam bahasa yang sama. ` +
      `Sesudahnya, ${this.pct(v.after)}. Bila tetangga dipilih secara acak, angkanya ${this.pct(s.syn.chance)}: ${end}`;
  },
  threads: "Benang merah mengikat usulan dalam setiap kelompok yang disarankan mesin. Mesin baru mengelompokkan sesudah langkah ini, jadi benang itu memperlihatkan di mana anggota setiap kelompok berada sebelumnya.",
  missing(s) {
    if (!s.syn.missing) return "";
    return `Gambar ini memuat ${s.syn.n} dari ${s.syn.woven} usulan berteks. ${this.opening(s.syn.missing)} lainnya terlalu pendek atau hanya berisi teks bawaan formulir, jadi mesin tidak menempatkannya.`;
  },
  caution(s) {
    const kept = s.syn.kept;
    return `Gambar datar dari ${s.dim} angka hanyalah perkiraan: gambar ini mempertahankan ${this.pct(kept.before)} dari ${this.count(s.k)} tetangga terdekat setiap usulan sebelum pemusatan, dan ${this.pct(kept.after)} sesudahnya. ` +
      "Tanda yang berdekatan umumnya juga dekat bagi mesin, tetapi jarak antargumpalan dan besar gumpalan tidak banyak berarti.";
  },
  nusaxCaution(s) {
    const kept = s.nusax.kept;
    return `Gambar ini juga hanya perkiraan: ia mempertahankan ${this.pct(kept.before)} dari ${this.count(s.k)} tetangga terdekat setiap teks sebelum pemusatan, dan ${this.pct(kept.after)} sesudahnya.`;
  },

  /* The legend */
  legendLead: "Satu tanda untuk setiap usulan, berwarna dan berbentuk menurut bahasa aslinya.",
  legendGroups: "Kelompok saran mesin, diikat benang merah",
  legendUnique: "Suara unik, tanda tanpa benang",

  /* The table */
  tableTitle: "Gambar ini sebagai tabel",
  tableCaption(s) {
    return `Bagian dari ${this.count(s.k)} tetangga terdekat setiap usulan yang sebahasa dengannya, sebelum dan sesudah pemusatan, dan menurut peluang acak`;
  },
  tableHead: ["Bahasa", "Sebelum", "Sesudah", "Acak"],
  langRow(name, n) {
    return `${name}: ${n} usulan`;
  },
  onPicture(n) {
    return `Semua ${n}, pada gambar`;
  },
  byEngine(n) {
    return `Semua ${n}, menurut jarak mesin`;
  },

  /* The live lens */
  switchLabel: "Pemusatan per bahasa",
  before: "Sebelum",
  after: "Sesudah",
  keys: "Usulan pada gambar",
  hint: "Arahkan kursor atau ketuk sebuah tanda untuk membaca usulannya dan menyalakan kelompoknya. Dengan keyboard, tekan Tab sampai ke gambar: tombol panah kiri dan kanan untuk berpindah usulan, atas dan bawah untuk berpindah kelompok, dan Enter untuk menahan satu usulan tetap menyala saat sakelar diubah.",
  kin(n) {
    return `${this.opening(n)} anggota lain kelompok ini ikut menyala.`;
  },

  /* NusaX */
  nusaxTitle(s) {
    return `NusaX: satu kalimat dalam ${this.count(s.nusax.languages)} bahasa`;
  },
  nusaxText(s) {
    const x = s.nusax;
    const local = x.languages - 2;
    return `NusaX memuat kalimat yang sama dalam bahasa Indonesia, Inggris, dan ${this.count(local)} bahasa daerah, diterjemahkan oleh penutur asli. ` +
      `Di sini ${x.sentences} kalimat dari bagian ujinya tampil dalam semua ${x.languages} bahasa itu, ${x.n} teks, masing-masing ditempatkan seolah-olah sebuah usulan. ` +
      `Terjemahan sudah berdekatan bahkan sebelum pemusatan: ${this.pct(x.sentence.vectors.before)} dari ${this.count(s.k)} tetangga terdekat setiap teks adalah versi lain dari kalimat yang sama, padahal peluang acak hanya ${this.pct(x.sentence.chance)}. ` +
      `Sesudah pemusatan, ${this.pct(x.sentence.vectors.after)}. Teks yang sebahasa justru jarang bertetangga: ${this.pct(x.language.vectors.before)} sebelum pemusatan, sedangkan peluang acak ${this.pct(x.language.chance)}.`;
  },
  nusaxEasy: "Setiap bahasa di sini memuat kalimat yang sama, jadi hanya sedikit yang perlu dibenahi pemusatan. Usulan sintetis di atas, yang ditulis terpisah dalam setiap bahasa, adalah kasus yang lebih sulit.",
  nusaxSays(state, s) {
    const share = s.nusax.sentence.vectors[state];
    return `Sebanyak ${this.pct(share)} dari ${this.count(s.k)} tetangga terdekat setiap teks adalah versi kalimat yang sama.`;
  },
  nusaxLegend(others) {
    return `Satu tanda untuk setiap teks. Indonesia, Jawa, dan Inggris memakai tanda yang sama dengan di atas; ${this.count(others.length)} bahasa lainnya berupa titik abu-abu: ${others.join(", ")}.`;
  },
  nusaxOthers(n) {
    const count = this.count(n);
    return `${count.charAt(0).toUpperCase()}${count.slice(1)} bahasa lainnya`;
  },
  nusaxTableCaption(s) {
    return `Bagian dari ${this.count(s.k)} tetangga terdekat setiap teks, sebelum dan sesudah pemusatan, dan menurut peluang acak`;
  },
  nusaxTableHead: ["Tetangga", "Sebelum", "Sesudah", "Acak"],
  nusaxRows: {
    sentenceEngine: "Versi kalimat yang sama, menurut jarak mesin",
    sentencePicture: "Versi kalimat yang sama, pada gambar",
    languageEngine: "Teks sebahasa, menurut jarak mesin",
    languagePicture: "Teks sebahasa, pada gambar",
  },
  credit: { before: "Kalimat dari ", source: "NusaX", middle: " (Winata dan rekan-rekan, 2023), dipakai dengan lisensi ", after: "." },
};

const en = {
  locale: "en-GB",
  words: ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"],
  count(n) {
    return this.words[n] || String(n);
  },
  pct(share) {
    return percentOf(this.locale, share);
  },

  anchor: "lens",
  kicker: "The language lens",
  title: "Before it groups anything, the engine centres each language",
  lede(s) {
    return `The engine turns each proposal into ${s.dim} numbers: a point in a space where texts that mean the same thing sit close together. ` +
      "Texts in one language also sit close together there, whatever they say. So before it groups anything, the engine subtracts each language's average point. " +
      "Here each synthetic proposal is a mark on a flat picture of that space, before and after that step.";
  },

  stateName: { before: "Before centring", after: "After centring" },
  says(state, s) {
    const k = this.count(s.k);
    if (state === "before") return `${this.pct(s.syn.vectors.before)} of each proposal's ${k} nearest neighbours share its language.`;
    const how = { near: "about what chance would give", above: "still more than chance would give", below: "less than chance would give" }[against(s.syn.vectors.after, s.syn.chance)];
    return `${this.pct(s.syn.vectors.after)} of each proposal's ${k} nearest neighbours share its language, ${how} (${this.pct(s.syn.chance)}).`;
  },
  moved(state, says) {
    return state === "after"
      ? `The picture now shows the proposals after centring, and the marks have moved. ${says}`
      : `The picture shows the proposals before centring again. ${says}`;
  },

  meterLead(s) {
    return `Of each proposal's ${this.count(s.k)} nearest neighbours, those in its own language`;
  },
  chance(share) {
    return `By chance: ${this.pct(share)}`;
  },
  reading(s) {
    const v = s.syn.vectors;
    const end = {
      near: "after centring, language no longer decides who sits next to whom.",
      above: "even after centring, language still has a say in who sits next to whom.",
      below: "after centring, proposals even sit next to other languages a little more often than that.",
    }[against(v.after, s.syn.chance)];
    return `By the engine's own distances, ${this.pct(v.before)} of each proposal's ${this.count(s.k)} nearest neighbours are in its own language before centring. ` +
      `After, ${this.pct(v.after)}. If neighbours were picked at random, it would be ${this.pct(s.syn.chance)}: ${end}`;
  },
  threads: "The red threads tie the proposals of each group the engine suggests. The engine groups only after this step, so the threads show where each group's members sat before it.",
  missing(s) {
    if (!s.syn.missing) return "";
    const rest = s.syn.missing === 1 ? "The other one is" : `The other ${s.syn.missing} are`;
    return `The picture holds ${s.syn.n} of the ${s.syn.woven} proposals with text. ${rest} too short or only form filler, so the engine does not place them.`;
  },
  caution(s) {
    const kept = s.syn.kept;
    return `A flat picture of ${s.dim} numbers is only an approximation: it keeps ${this.pct(kept.before)} of each proposal's ${this.count(s.k)} nearest neighbours before centring and ${this.pct(kept.after)} after. ` +
      "Marks that sit close are mostly close for the engine too, but gaps and the size of a cloud mean little.";
  },
  nusaxCaution(s) {
    const kept = s.nusax.kept;
    return `This picture is only an approximation too: it keeps ${this.pct(kept.before)} of each text's ${this.count(s.k)} nearest neighbours before centring and ${this.pct(kept.after)} after.`;
  },

  legendLead: "One mark for each proposal, dyed and shaped by the language it was written in.",
  legendGroups: "Groups the engine suggests, tied by a red thread",
  legendUnique: "Unique voices, marks with no thread",

  tableTitle: "The picture as a table",
  tableCaption(s) {
    return `Share of each proposal's ${this.count(s.k)} nearest neighbours in its own language, before and after centring, and by chance`;
  },
  tableHead: ["Language", "Before", "After", "Chance"],
  langRow(name, n) {
    return `${name}: ${n} proposals`;
  },
  onPicture(n) {
    return `All ${n}, on the picture`;
  },
  byEngine(n) {
    return `All ${n}, by the engine's distances`;
  },

  switchLabel: "Centring by language",
  before: "Before",
  after: "After",
  keys: "Proposals on the picture",
  hint: "Point at or tap a mark to read its proposal and light up its group. With a keyboard, Tab to the picture: the left and right arrows move between proposals, up and down between groups, and Enter keeps one lit while you flip the switch.",
  kin(n) {
    return n === 1 ? "The other member of its group is lit up." : `The other ${n} members of its group are lit up.`;
  },

  nusaxTitle(s) {
    return `NusaX: one sentence in ${this.count(s.nusax.languages)} languages`;
  },
  nusaxText(s) {
    const x = s.nusax;
    const local = x.languages - 2;
    return `NusaX gives the same sentences in Indonesian, English and ${this.count(local)} local languages, translated by native speakers. ` +
      `Here ${x.sentences} of its test sentences appear in all ${x.languages} languages, ${x.n} texts, each placed as if it were a proposal. ` +
      `Translations sit together even before centring: ${this.pct(x.sentence.vectors.before)} of each text's ${this.count(s.k)} nearest neighbours are versions of the same sentence, where chance would give ${this.pct(x.sentence.chance)}. ` +
      `After centring, ${this.pct(x.sentence.vectors.after)}. Texts in one language rarely sit together at all: ${this.pct(x.language.vectors.before)} before centring, where chance would give ${this.pct(x.language.chance)}.`;
  },
  nusaxEasy: "Every language here holds the same sentences, so centring has little to fix. The synthetic proposals above, written separately in each language, are the harder case.",
  nusaxSays(state, s) {
    const share = s.nusax.sentence.vectors[state];
    return `${this.pct(share)} of each text's ${this.count(s.k)} nearest neighbours are versions of the same sentence.`;
  },
  nusaxLegend(others) {
    return `One mark for each text. Indonesian, Javanese and English keep their marks from above; the other ${this.count(others.length)} languages are grey dots: ${others.join(", ")}.`;
  },
  nusaxOthers(n) {
    return `The other ${this.count(n)} languages`;
  },
  nusaxTableCaption(s) {
    return `Share of each text's ${this.count(s.k)} nearest neighbours, before and after centring, and by chance`;
  },
  nusaxTableHead: ["Neighbours", "Before", "After", "Chance"],
  nusaxRows: {
    sentenceEngine: "Versions of the same sentence, by the engine's distances",
    sentencePicture: "Versions of the same sentence, on the picture",
    languageEngine: "Texts in the same language, by the engine's distances",
    languagePicture: "Texts in the same language, on the picture",
  },
  credit: { before: "Sentences from ", source: "NusaX", middle: " (Winata and others, 2023), used under ", after: "." },
};

export const LENS = { id, en };
