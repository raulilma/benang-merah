/*
  Every text the loom shows, in both languages. The page reads it to label the
  loom and its cards; tools/site_loom.mjs reads it to write the legend, the
  summary and the description of the static pictures into both pages. A change
  here goes into both halves.
*/

const lists = {};
const listOf = (locale, items) => {
  lists[locale] ||= new Intl.ListFormat(locale, { type: "conjunction" });
  return lists[locale].format(items);
};
const numbers = {};
const numberOf = (locale, n) => {
  numbers[locale] ||= new Intl.NumberFormat(locale);
  return numbers[locale].format(n);
};
const percents = {};
const percentOf = (locale, x) => {
  percents[locale] ||= new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 0 });
  return percents[locale].format(x);
};

const id = {
  locale: "id-ID",
  langs: {
    id: "Indonesia", jv: "Jawa", en: "Inggris", su: "Sunda", ban: "Bali", bjn: "Banjar", bug: "Bugis",
    mad: "Madura", mak: "Makassar", sas: "Sasak", ace: "Aceh", min: "Minangkabau", bbc: "Batak Toba",
    nij: "Ngaju", und: "bahasa yang tidak diketahui",
  },
  synthetic: "Sintetis",
  num(n) {
    return numberOf(this.locale, n);
  },
  langName(code) {
    return this.langs[code] || code;
  },
  /* "39 berbahasa Indonesia, 20 berbahasa Jawa, dan 11 berbahasa Inggris" */
  byLang(entries) {
    return listOf(this.locale, entries.map(([code, n]) => `${this.num(n)} berbahasa ${this.langName(code)}`));
  },
  /* "3 Indonesia, 2 Jawa" */
  mix(entries) {
    return entries.map(([code, n]) => `${this.num(n)} ${this.langName(code)}`).join(", ");
  },
  art(c) {
    const lone = c.unique ? ` Sebanyak ${this.num(c.unique)} usulan lain tetap menjadi benang tunggal: suara unik.` : "";
    return `Tenunan ${this.num(c.woven)} usulan sintetis, satu benang untuk setiap usulan: ${this.byLang(c.byLang)}. ` +
      `Benang merah mengikat ${this.num(c.grouped)} usulan menjadi ${this.num(c.groups)} kelompok.${lone}`;
  },
  question: "Sebuah Wikithon sintetis bertanya:",
  legendLead: "Satu benang untuk setiap usulan, berwarna dan berpola menurut bahasa aslinya.",
  legendKnot: "Kelompok saran mesin, diikat simpul merah",
  legendSingle: "Suara unik, benang tunggal yang tetap tampil",
  legendBorderline: "Kelompok di ambang batas, labelnya bergaris putus-putus",
  /* Under the legend: languages the evaluation focuses on that no synthetic proposal is written in, and why, in three parts: the middle one links to the roadmap. */
  notWoven(codes) {
    const them = codes.length > 1 ? "bahasa-bahasa itu" : "bahasa itu";
    return [`Bahasa ${listOf(this.locale, codes.map((code) => this.langName(code)))} belum punya usulan di sini: usulan sintetis dalam ${them} perlu ditulis oleh penuturnya, dan `,
      "peta jalan", " merencanakannya pada Juni sampai Agustus 2027."];
  },
  roadmap: "https://github.com/raulilma/benang-merah/blob/main/docs/roadmap.id.md#kuartal-1-juni-sampai-agustus-2027-memahami-dan-merancang-bersama",
  notWovenMore(codes) {
    return codes.length > 1 ? "Bagian evaluasi sudah mengukur bahasa-bahasa itu." : "Bagian evaluasi sudah mengukur bahasa itu.";
  },
  received(c) {
    const rest = c.empty ? `; ${this.num(c.empty)} lainnya kosong dan ditandai.` : ".";
    return `Wikithon sintetis ini menerima ${this.num(c.total)} usulan. Sebanyak ${this.num(c.woven)} berisi teks dan ditenun di sini: ${this.byLang(c.byLang)}${rest}`;
  },
  grouped(c) {
    const lone = c.unique
      ? ` Sisanya, ${this.num(c.unique)} usulan, tidak masuk kelompok mana pun dan tetap tampil sebagai suara unik.`
      : " Tidak ada usulan yang tersisa sebagai suara unik.";
    return `Mesin menyarankan ${this.num(c.groups)} kelompok yang mengikat ${this.num(c.grouped)} usulan.${lone}`;
  },
  /* How the groups compare with the idea each synthetic proposal was written to carry, from the evaluation. */
  quality(q) {
    return `Kelompoknya sedikit, dan kebanyakan tepat: ${percentOf(this.locale, q.precision)} pasangan usulan yang disatukan mesin memang ditulis untuk membawa gagasan yang sama. ` +
      `Namun, mesin hanya menyatukan ${percentOf(this.locale, q.recall)} dari semua pasangan seperti itu, jadi sebagian besar pengelompokan diserahkan kepada kurator.`;
  },
  qualityMore: "Cara mengukurnya ada di bagian evaluasi.",
  /* The engine's note when the proposals look no more alike than chance, above the loom. */
  chance: "Usulan-usulan ini tidak lebih mirip daripada teks yang tidak berkaitan, yang hanya mirip secara kebetulan; anggap kelompok yang disarankan sebagai petunjuk lemah.",
  /* Right after it: how the groups can be mostly right, as the opening says, and still weak hints. */
  chanceAndQuality(k, q) {
    return `Kelompok yang kebanyakan tepat tetap bisa menjadi petunjuk lemah: ${percentOf(this.locale, q.precision)} pasangan yang disatukan mesin memang berbagi gagasan, ` +
      `tetapi mesin hanya menemukan ${percentOf(this.locale, q.recall)} dari pasangan seperti itu, dan kumpulan sekecil ini memuat pasangan yang mirip kira-kira sebanyak yang muncul secara kebetulan (${this.num(k.close)} berbanding sekitar ${this.num(k.about)}).`;
  },
  chanceMore: "Cara mesin membandingkannya dengan kebetulan",
  chanceNumbers(k) {
    return `Sebanyak ${this.num(k.close)} dari ${this.num(k.pairs)} pasangan usulan yang dibandingkan mesin punya kemiripan paling sedikit ${this.num(k.floor)}, ` +
      `sementara kalimat yang berbeda sudah memberi sekitar ${this.num(k.about)} pasangan seperti itu secara kebetulan. ` +
      `Peluang kebetulan saja memberi sebanyak itu atau lebih adalah ${percentOf(this.locale, k.p)}; mesin baru menganggap usulan lebih mirip daripada kebetulan bila peluang itu di bawah ${percentOf(this.locale, k.alpha)}.`;
  },
  chanceLink: "Cara pemeriksaan ini diukur ada di bagian evaluasi.",
  groupsTitle: (c) => `${c.groups} kelompok yang disarankan mesin, dari yang terbesar`,
  groupSize(g) {
    return `${this.num(g.threads.length)} usulan (${this.mix(g.mix)})`;
  },
  uniqueLine(c) {
    return `Suara unik: ${this.num(c.unique)} usulan (${this.mix(c.uniqueByLang)}).`;
  },
  readGroup: "Baca usulannya:",
  /* A group with no label, by the plain name the extension gives it until a curator names it: "Kelompok g3". */
  unnamed: (group) => `Kelompok ${group}`,
  /* The extension's words for a group at the edge of the engine's threshold:
     a hint about the grouping only. */
  borderline: "Di ambang batas",
  borderlineTerm: "Di ambang batas:",
  borderlineWhat: {
    split: "Jika mesin mengelompokkan sedikit lebih ketat, kelompok ini akan terpecah. Komputer lain, atau beberapa usulan tambahan, bisa membentuknya secara berbeda. Baca lagi usulan-usulannya untuk melihat apakah semuanya berbagi satu gagasan.",
    join: "Jika mesin mengelompokkan sedikit lebih longgar, lebih banyak usulan akan masuk ke kelompok ini, dari kelompok lain atau dari suara unik. Komputer lain, atau beberapa usulan tambahan, bisa membentuknya secara berbeda. Telusuri suara unik dan kelompok lain untuk mencari usulan yang cocok di sini.",
    both: "Jika mesin mengelompokkan sedikit lebih ketat, kelompok ini akan terpecah; jika sedikit lebih longgar, lebih banyak usulan akan masuk ke kelompok ini, dari kelompok lain atau dari suara unik. Komputer lain, atau beberapa usulan tambahan, bisa membentuknya secara berbeda. Baca lagi usulan-usulannya untuk melihat apakah semuanya berbagi satu gagasan, lalu telusuri suara unik dan kelompok lain untuk mencari usulan yang cocok di sini.",
  },
  borderlineHint: "Tanda ini hanya petunjuk tentang pengelompokan, bukan tentang usulan atau orang yang menulisnya. Tanda ini tidak mengubah kelompok, urutannya dalam daftar, atau statusnya; hanya kurator yang bisa.",
  borderlineShort: "Komputer lain, atau beberapa usulan tambahan, bisa membentuk kelompok ini secara berbeda.",

  /* The live loom */
  keys: "Benang dan simpul pada tenunan",
  hint: "Arahkan kursor atau ketuk sebuah benang untuk membaca usulannya. Dengan keyboard, tekan tombol panah kiri dan kanan untuk berpindah benang, atas dan bawah untuk berpindah kelompok, dan Enter pada simpul untuk membuka kelompoknya.",
  threadName(t, total) {
    const where = t.group ? `kelompok ${this.num(t.group.n)} dari ${this.num(total)}` : "suara unik";
    return `${t.short}, bahasa ${this.langName(t.lang)}, ${where}`;
  },
  knotName(g, total) {
    return `Kelompok ${this.num(g.n)} dari ${this.num(total)}: ${g.name.text}. Berisi ${this.num(g.threads.length)} usulan.`;
  },
  words(code) {
    return `Kata-kata penulis, bahasa ${this.langName(code)}`;
  },
  noWords: "Kata-kata penulis tidak ada di data halaman ini.",
  notQuoted: "Tidak dikutip di sini: usulan ini perlu dibaca orang lebih dulu.",
  groupOf(g, total) {
    return `Kelompok ${this.num(g.n)} dari ${this.num(total)}`;
  },
  labelNote: "label saran mesin",
  single: "Suara unik: tidak masuk kelompok mana pun, tetap tampil.",
  open: "Pilih simpul ini untuk membaca kelompoknya di bawah.",
  flagged(reasons) {
    return `Ditandai untuk dicek: ${listOf(this.locale, reasons)}.`;
  },
  reasons: {
    empty: () => "kosong",
    placeholder: () => "teks bawaan formulir",
    too_short: () => "sangat pendek",
    duplicate: (t) => (t.duplicateOf ? `hampir sama dengan ${t.duplicateOf}` : "hampir sama dengan usulan lain"),
    field_mismatch: () => "bahasanya tidak cocok dengan kolomnya",
    personal_data: () => "ada yang tampak seperti data pribadi",
    link: () => "ada tautan",
    needs_care: () => "ada kata dari daftar needs_care milik komunitas",
    unscreened_script: () => "aksaranya tidak bisa diperiksa kata demi kata",
    too_long: () => "terlalu panjang untuk diperiksa utuh",
    unreadable_script: () => "aksaranya tidak bisa dibaca model",
  },
};

const en = {
  locale: "en-GB",
  langs: {
    id: "Indonesian", jv: "Javanese", en: "English", su: "Sundanese", ban: "Balinese", bjn: "Banjar",
    bug: "Buginese", mad: "Madurese", mak: "Makassarese", sas: "Sasak", ace: "Acehnese", min: "Minangkabau",
    bbc: "Toba Batak", nij: "Ngaju", und: "an unknown language",
  },
  synthetic: "Synthetic",
  num(n) {
    return numberOf(this.locale, n);
  },
  langName(code) {
    return this.langs[code] || code;
  },
  /* "39 in Indonesian, 20 in Javanese and 11 in English" */
  byLang(entries) {
    return listOf(this.locale, entries.map(([code, n]) => `${this.num(n)} in ${this.langName(code)}`));
  },
  /* "3 Indonesian, 2 Javanese" */
  mix(entries) {
    return entries.map(([code, n]) => `${this.num(n)} ${this.langName(code)}`).join(", ");
  },
  art(c) {
    const lone = c.unique ? ` The other ${this.num(c.unique)} stay single threads: unique voices.` : "";
    return `A weave of ${this.num(c.woven)} synthetic proposals, one thread for each: ${this.byLang(c.byLang)}. ` +
      `The red thread ties ${this.num(c.grouped)} proposals into ${this.num(c.groups)} groups.${lone}`;
  },
  question: "A synthetic Wikithon asked:",
  legendLead: "One thread for each proposal, dyed and patterned by the language it was written in.",
  legendKnot: "Groups the engine suggests, tied by a red knot",
  legendSingle: "Unique voices, single threads that stay",
  legendBorderline: "Borderline groups, their tags outlined in dashes",
  notWoven(codes) {
    const have = codes.length > 1 ? "have" : "has";
    const them = codes.length > 1 ? "them" : "it";
    return [`${listOf(this.locale, codes.map((code) => this.langName(code)))} ${have} no proposals here yet: speakers have to write synthetic proposals in ${them}, which `,
      "the roadmap", " plans for June to August 2027."];
  },
  roadmap: "https://github.com/raulilma/benang-merah/blob/main/docs/roadmap.md#quarter-1-june-to-august-2027-understand-and-co-design",
  notWovenMore(codes) {
    return codes.length > 1 ? "The evaluation already measures these languages." : "The evaluation already measures this language.";
  },
  received(c) {
    const rest = c.empty ? `; the other ${this.num(c.empty)} are empty and flagged.` : ".";
    return `This synthetic Wikithon received ${this.num(c.total)} proposals. The ${this.num(c.woven)} with text are woven here: ${this.byLang(c.byLang)}${rest}`;
  },
  grouped(c) {
    const lone = c.unique
      ? ` The other ${this.num(c.unique)} join no group and stay visible as unique voices.`
      : " No proposal is left as a unique voice.";
    return `The engine suggests ${this.num(c.groups)} groups that tie ${this.num(c.grouped)} proposals together.${lone}`;
  },
  quality(q) {
    return `Few groups, and mostly right ones: ${percentOf(this.locale, q.precision)} of the pairs of proposals the engine puts together were written to carry the same idea. ` +
      `But it puts together only ${percentOf(this.locale, q.recall)} of all such pairs, so most of the grouping is left to curators.`;
  },
  qualityMore: "How this was measured is in the evaluation.",
  chance: "These proposals are not more alike than unrelated texts would be by chance; read the suggested groups as weak hints.",
  chanceAndQuality(k, q) {
    return `The groups can be mostly right and still weak hints: ${percentOf(this.locale, q.precision)} of the pairs the engine puts together share an idea, ` +
      `but it finds only ${percentOf(this.locale, q.recall)} of such pairs, and a set this small holds about as many close pairs as chance would give (${this.num(k.close)} against about ${this.num(k.about)}).`;
  },
  chanceMore: "How the engine compared them with chance",
  chanceNumbers(k) {
    return `${this.num(k.close)} of the ${this.num(k.pairs)} pairs of proposals the engine compared have a similarity of at least ${this.num(k.floor)}, ` +
      `where different sentences would give about ${this.num(k.about)} such pairs by chance. ` +
      `Chance alone gives as many or more ${percentOf(this.locale, k.p)} of the time; the engine counts proposals as more alike than chance only below ${percentOf(this.locale, k.alpha)}.`;
  },
  chanceLink: "How this check was measured is in the evaluation.",
  groupsTitle: (c) => `The ${c.groups} groups the engine suggests, largest first`,
  groupSize(g) {
    return `${this.num(g.threads.length)} proposals (${this.mix(g.mix)})`;
  },
  uniqueLine(c) {
    return `Unique voices: ${this.num(c.unique)} proposals (${this.mix(c.uniqueByLang)}).`;
  },
  readGroup: "Read its proposals:",
  /* A group with no label, by the plain name the extension gives it until a curator names it: "Group g3". */
  unnamed: (group) => `Group ${group}`,
  /* The extension's words for a group at the edge of the engine's threshold:
     a hint about the grouping only. */
  borderline: "Borderline",
  borderlineTerm: "Borderline:",
  borderlineWhat: {
    split: "If the engine grouped a little more strictly, this group would split. Another computer, or a few more proposals, may draw it differently. Read its proposals again to see whether they share one idea.",
    join: "If the engine grouped a little less strictly, more proposals would join this group, from another group or from the unique voices. Another computer, or a few more proposals, may draw it differently. Look through the unique voices and the other groups for proposals that belong here.",
    both: "If the engine grouped a little more strictly, this group would split; a little less strictly, and more proposals would join it, from another group or from the unique voices. Another computer, or a few more proposals, may draw it differently. Read its proposals again to see whether they share one idea, and look through the unique voices and the other groups for proposals that belong here.",
  },
  borderlineHint: "The mark is a hint about the grouping, not about the proposals or the people who wrote them. It does not change the group, its place in the list or its status; only a curator does.",
  borderlineShort: "Another computer, or a few more proposals, may draw this group differently.",

  keys: "Threads and knots of the loom",
  hint: "Point at or tap a thread to read its proposal. With a keyboard, the left and right arrows move between threads, up and down between groups, and Enter on a knot opens its group.",
  threadName(t, total) {
    const where = t.group ? `group ${this.num(t.group.n)} of ${this.num(total)}` : "unique voice";
    return `${t.short}, ${this.langName(t.lang)}, ${where}`;
  },
  knotName(g, total) {
    return `Group ${this.num(g.n)} of ${this.num(total)}: ${g.name.text}. ${this.num(g.threads.length)} proposals.`;
  },
  words(code) {
    return `The author's words, in ${this.langName(code)}`;
  },
  noWords: "The author's words are not in this page's data.",
  notQuoted: "Not quoted here: a person should read this proposal first.",
  groupOf(g, total) {
    return `Group ${this.num(g.n)} of ${this.num(total)}`;
  },
  labelNote: "label suggested by the engine",
  single: "A unique voice: in no group, kept on the loom.",
  open: "Choose this knot to read its group below.",
  flagged(reasons) {
    return `Flagged for a look: ${listOf(this.locale, reasons)}.`;
  },
  reasons: {
    empty: () => "empty",
    placeholder: () => "form placeholder text",
    too_short: () => "very short",
    duplicate: (t) => (t.duplicateOf ? `nearly the same as ${t.duplicateOf}` : "nearly the same as another proposal"),
    field_mismatch: () => "its language does not match its field",
    personal_data: () => "something looks like personal data",
    link: () => "it has a link",
    needs_care: () => "a word from the community's needs_care list",
    unscreened_script: () => "a script screening cannot check word by word",
    too_long: () => "too long to check in full",
    unreadable_script: () => "a script the model cannot read",
  },
};

export const STRINGS = { id, en };
