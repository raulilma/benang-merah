/*
  Every text of How it works and the design questions on both pages, in both
  languages: how a proposal travels from the wiki and back, and the two
  design sketches for contributors and juries. tools/site_how.mjs reads it
  to write both sections between the how markers of both pages; no page
  script loads it. A change here goes into both halves.

  Inline marks: [text](url) is a link and `text` is code. A url that starts
  with repo: points into the repository on GitHub, and issue:N to an issue.
*/

const id = {
  how: {
    anchor: "cara-kerja",
    kicker: "Cara kerjanya",
    title: "Jalan sebuah usulan, dari wiki dan kembali ke wiki",
    lede: "Benang Merah tidak menambah tempat baru untuk menulis. Usulan ditulis di wiki komunitas, dikelompokkan di server milik organisasi sendiri, lalu kembali ke wiki sebagai halaman yang menunjuk ke usulan itu. Di sanalah orang memutuskan apa arti kelompok-kelompoknya. Setiap langkah di bawah menyebutkan kode yang menjalankannya.",
    legend(lang, pattern) {
      return `Benang ${pattern} di sepanjang jalan ini adalah satu usulan sintetis berbahasa ${lang}: usulan yang sama dengan yang tampil di sketsa untuk kontributor di bawah. Simpul merah menandai tempat mesin mengikatnya dengan usulan berbahasa lain yang membawa gagasan yang sama.`;
    },
    drawings: "Setiap langkah punya gambar di benang itu: halaman wiki tempat usulan berawal, ekspor yang meloloskannya sementara benang tanpa persetujuan penulisnya berhenti di bibirnya, simpul mesin, halaman hasil yang menunjuk ke usulan dengan tautan merah, simpul yang digabung dan label yang diganti namanya oleh kurator, lalu panel anak muda, digambar putus-putus karena belum terbentuk.",
    patterns: { id: "polos", jv: "putus-putus", en: "titik-titik", und: "bertitik rapat" },
    zones: {
      wiki: "Di wiki",
      server: "Di server milik organisasi sendiri",
      back: "Kembali di wiki",
      rules: "Sebelum perubahan masuk",
    },
    codeLead: "Kodenya",
    docsLead: "Dokumentasi",
    steps: [
      {
        zone: "wiki",
        title: "Ditulis di wiki",
        body: "Seorang anak muda menulis usulan lewat formulir Wikithon, dalam bahasa apa pun yang disediakan formulir itu, dan usulannya tersimpan sebagai halaman tersendiri. Formulir itu juga menanyakan apakah usulannya boleh dipakai. Yang dihitung hanya jawaban ya dari penulisnya sendiri, dalam suntingannya sendiri, atau yang ia berikan di luar wiki, misalnya di atas kertas, lalu dicatat kurator. Secara bawaan, penulis yang belum 18 tahun, atau yang tidak mengisi rentang usia, juga memerlukan catatan kurator bahwa orang tua atau wali setuju. Catatan itu melengkapi jawaban ya dari penulisnya, tidak pernah menggantikannya.",
        code: "Formulir dan templat milik wiki sendiri. Ekstensi membaca kolom-kolomnya lewat `$wgBenangMerahFieldMap`, jawaban ya lewat `$wgBenangMerahConsentCategory`, dan jawaban tidak lewat `$wgBenangMerahOptOutCategory`. `$wgBenangMerahConsentMode` bernilai `opt-in` dan `$wgBenangMerahGuardianRecord` bernilai `under18`, kecuali wiki mengaturnya lain.",
        docs: [
          ["Memetakan ke wiki (bahasa Inggris)", "repo:mediawiki/README.md#mapping-onto-a-semantic-mediawiki-and-page-forms-wiki"],
          ["catatan wali", "repo:docs/runbook.id.md#catatan-wali"],
        ],
      },
      {
        zone: "wiki",
        title: "Diekspor, hanya yang sudah setuju",
        body: "Sebuah skrip pemeliharaan menulis semua usulan satu Wikithon ke satu berkas. Halaman tanpa persetujuan yang sah, dan halaman dalam kategori pilihan keluar, dilewati sebelum datanya dibaca. Halaman yang masih menunggu catatan wali juga dilewati, jadi tidak ada satu pun yang masuk ke berkas itu. Rentang usia, sekolah, dan nama pengguna tetap tinggal di wiki, kecuali wiki sengaja memetakannya, dan bahkan saat itu mesin tidak membacanya.",
        note: "Sejak [#104](https://github.com/raulilma/benang-merah/pull/104), hanya usulan yang penulisnya menyatakan setuju yang dipakai ([keputusan 006](repo:docs/decisions/006-consent-by-default.id.md)). Mode pilihan keluar tetap ada sebagai pengaturan, untuk Wikithon yang semua penulisnya sudah dewasa.",
        code: "`exportResponses.php` menulis `responses.jsonl`.",
        docsLead: "Dokumentasi (bahasa Inggris)",
        docs: [
          ["Mengekspor usulan", "repo:mediawiki/README.md#1-export-the-responses"],
          ["format data", "repo:docs/data-format.md"],
        ],
      },
      {
        zone: "server",
        title: "Dikelompokkan di server milik organisasi sendiri",
        body: "Mesin membaca berkas itu di CPU biasa, tanpa GPU dan tanpa layanan AI dari luar. Model multibahasa yang kecil mengubah setiap usulan menjadi angka, setiap bahasa dipusatkan seperti tampak di lensa di atas, lalu mesin menyarankan kelompok, hanya untuk usulan yang maknanya cukup berdekatan. Usulan yang tidak masuk kelompok mana pun tetap tampil sebagai suara unik, dan entri yang perlu dilihat orang diberi tanda.",
        gate: {
          in: ["Masuk, sekali saja:", "modelnya. Model diunduh dari sumber publik, dikunci pada satu versi, dan diperiksa sebelum dipakai; setelah itu mesin bisa berjalan tanpa internet sama sekali."],
          out: ["Keluar ke layanan lain:", "tidak ada. Tidak ada usulan yang dikirim ke layanan luar, dan telemetri ONNX Runtime dimatikan sebelum runtime itu berjalan."],
        },
        code: "`benang-merah group` (Python, ONNX Runtime di CPU) menulis `clusters.json`.",
        docsLead: "Dokumentasi (bahasa Inggris)",
        docs: [
          ["Cara pengelompokan bekerja", "repo:engine/README.md#how-grouping-works"],
          ["berkas model", "repo:engine/README.md#model-files"],
        ],
      },
      {
        zone: "back",
        title: "Kembali ke wiki, sebagai penunjuk",
        body: "Skrip kedua menyimpan hasilnya sebagai halaman wiki. Halaman itu menyebutkan usulan di setiap kelompok tetapi tidak menyimpan kata-katanya: Special:BenangMerah membacanya dari halaman usulan itu sendiri setiap kali menampilkannya. Jadi, kalau penulisnya menyatakan tidak setuju, atau halamannya dihapus atau disembunyikan, tampilan berikutnya tidak lagi memuat kata-kata maupun namanya, dan tidak ada revisi hasil yang pernah menyimpan kata-katanya.",
        code: "`importClusters.php` menyimpan halaman `BenangMerah:<Wikithon>`, dan `Special:BenangMerah` menampilkannya.",
        docsLead: "Dokumentasi (bahasa Inggris)",
        docs: [
          ["Mengimpor hasil", "repo:mediawiki/README.md#3-import-the-result"],
          ["privasi", "repo:mediawiki/README.md#privacy"],
        ],
      },
      {
        zone: "back",
        title: "Kurator meninjau dan menata ulang kelompok",
        body: "Kurator adalah siapa pun yang diberi hak kurasi oleh wiki tuan rumah; wiki itu yang memutuskan siapa mereka dan, secara terpisah, siapa yang mengelola catatan persetujuan. Mereka mengonfirmasi atau menolak setiap kelompok, mengganti namanya, menggabungkannya ke kelompok lain atau memecahnya, memindahkan usulan antarkelompok, juga dari dan ke suara unik, menandai prioritas, dan menambahkan catatan. Semua itu suntingan wiki biasa, dengan nama kurator, ringkasan, dan waktu di riwayat halaman, dan semuanya bisa dibatalkan. Putaran pengelompokan berikutnya membawa serta kerja mereka. Kelompok prioritas bisa ditampilkan di halaman wiki mana pun.",
        shot: {
          /* The opening links here. */
          anchor: "tampilan-kurator",
          file: "mediawiki-curate-id.png",
          alt: "Hasil sintetis seperti yang dilihat kurator, dalam bahasa Indonesia: catatan tentang kebetulan, lalu kelompok terbesar dengan kendali untuk mengonfirmasi, menolak, atau memprioritaskannya, memberinya label, menambahkan catatan, menggabungkannya, atau memindahkan usulannya",
          caption: "`Special:BenangMerah` seperti yang dilihat kurator saat ini, dengan kendali kelompok terbesar terbuka. Gambar ini diambil secara otomatis saat pengujian di wiki pengembangan. Di sana hasil pengelompokan Wikithon sintetis sedikit berbeda, jadi angkanya tidak persis sama dengan angka di halaman ini ([semua tangkapan layar](repo:mediawiki/README.md#screenshots), bahasa Inggris).",
          open: "Buka gambar dalam ukuran penuh",
        },
        code: "Tindakan kurator di `Special:BenangMerah`, bagi pengguna dengan hak `benangmerah-curate`; `{{#benangmerah:}}` menampilkan prioritasnya.",
        docsLead: "Dokumentasi (bahasa Inggris)",
        docs: [
          ["Meninjau kelompok", "repo:mediawiki/README.md#4-review-the-groups"],
          ["riwayat kurasi", "repo:mediawiki/README.md#curation-history"],
          ["saat mesin berjalan lagi", "repo:mediawiki/README.md#when-the-engine-runs-again"],
        ],
      },
      {
        zone: "rules",
        title: "Panel anak muda bisa menahan perubahan",
        body: "Rencananya, panel berisi delapan sampai dua belas anak muda yang menulis di Wikithon dibentuk antara Juni dan Agustus 2027, setelah anggotanya bisa dibayar. Panel itu belum ada. Begitu terbentuk, perubahan pada prinsip atau pada apa yang dilihat kontributor menunggu panel, dan kalau panel menolak, perubahan itu tidak digabungkan. Sampai saat itu, setiap keputusan seperti itu dicatat sebagai terbuka untuk ditinjau panel.",
        code: "Bukan kode: halaman tata kelola dan catatan keputusan di `docs/decisions/`.",
        docs: [
          ["Cara panel menahan perubahan", "repo:GOVERNANCE.id.md#cara-panel-menahan-perubahan"],
          ["catatan keputusan", "repo:docs/decisions/README.id.md"],
        ],
      },
    ],
  },

  probes: {
    anchor: "pertanyaan-desain",
    kicker: "Pertanyaan desain",
    title: "Untuk kontributor dan juri, pertanyaan dulu, baru fitur",
    lede: [
      "Usulan di sebuah wiki punya tiga kelompok pembaca: sesama kontributor, staf, dan juri. Saat ini tampilan alat ini dibuat untuk kurator, yaitu orang yang dipilih wiki tuan rumah untuk meninjau kelompok. Siapa pun bisa membaca hasilnya, tetapi sesama kontributor dan juri belum punya tampilan sendiri, dan di dalam alat ini kontributor hanya bisa menjawab setuju atau tidak. Apa yang sebaiknya dilihat kontributor dan juri adalah pertanyaan untuk dijawab bersama anak muda, bukan fitur yang dirilis pengelola lebih dulu ([prinsip](repo:docs/principles.id.md#pertanyaan-untuk-dijawab-bersama-anak-muda)).",
      "Karena itu, dua tampilan di bawah ini berupa sketsa, digambar dari Wikithon sintetis. Keduanya belum dibangun, dan keduanya bisa berubah total atau dibuang. Sketsa ini dibuat sebelum ada percakapan dengan kontributor muda, untuk memulai percakapan itu.",
    ],
    stamp: "Sketsa, belum dibangun",
    sketchedButton: "Tombol dalam sketsa:",
    sketchedLink: "Tautan dalam sketsa:",
    labelNote: "label saran mesin",
    count(n, mix) {
      return `${n} usulan: ${mix}`;
    },
    askTitle: "Pertanyaan untuk anak muda, sebelum apa pun dibangun",
    unknownTitle: "Yang belum kami ketahui",
    contributor: {
      anchor: "sketsa-kontributor",
      title: "Untuk sesama kontributor",
      sub: "“Apakah usulanku ada di kelompok yang tepat?” dan “Ini prioritasku juga.”",
      caption: "Sketsa, belum dibangun. Halaman tempat seorang kontributor menemukan usulannya sendiri (di sini usulan sintetis), kelompok tempat mesin menaruhnya, pertanyaan apakah kelompok itu sudah tepat, dan gagasan lain dari Wikithon yang sama, masing-masing dengan cara untuk mengatakan “ini prioritasku juga”.",
      head: "Usulanmu",
      yourWords: (lang) => `Kata-katamu, bahasa ${lang}`,
      putIn: "Mesin menaruhnya di kelompok",
      ask: "Apakah usulanmu ada di kelompok yang tepat?",
      yes: "Ya",
      no: "Bukan, tempatnya di kelompok lain",
      others: "Gagasan lain di Wikithon ini",
      mine: "Ini prioritasku juga",
      questions: [
        "Maukah kamu melihat kelompok tempat usulanmu masuk? Kalau menurutmu tempatnya di kelompok lain, siapa yang sebaiknya menjawab, dan di mana semua orang bisa melihat jawabannya?",
        "Perlukah ada cara untuk mengatakan “ini prioritasku juga”? Sebaiknya terlihat semua orang, dirahasiakan, atau hanya dihitung, dan bagaimana supaya Wikithon tidak berubah jadi lomba popularitas?",
        "Bagaimana halaman ini sebaiknya menjelaskan bahwa kelompok itu saran mesin dan bisa diubah oleh orang, dengan kata-kata yang dipercaya anak berusia enam belas tahun?",
        "Apakah tidak apa-apa melihat usulan orang lain di samping usulanmu, termasuk yang ditulis dalam bahasa yang tidak kamu baca?",
      ],
      unknowns: [
        "Apakah kontributor memang ingin melihat kelompok buatan mesin, atau lebih memilih tidak.",
        "Apakah melihat kelompok mengubah apa yang ditulis orang di Wikithon berikutnya, ke arah yang lebih baik atau lebih buruk.",
        "Berapa banyak kontributor yang tidak setuju dengan kelompoknya, dan apakah kurator sanggup menjawab semuanya.",
        "Bagaimana hitungan “prioritasku juga” bisa tidak menguntungkan bahasa yang paling banyak dipakai, dan tidak membuat anggota kelompok kecil mudah dikenali.",
      ],
    },
    jury: {
      anchor: "sketsa-juri",
      title: "Untuk juri",
      sub: "Prioritas bersama, dengan bahasa asalnya, dan kata-kata penulis lebih dulu.",
      caption: "Sketsa, belum dibangun. Halaman untuk juri yang memuat gagasan yang dibawa oleh paling banyak usulan, masing-masing dengan bahasa usulan-usulannya dan satu usulan dalam kata-kata aslinya, lalu versi bahasa Indonesia dari penulisnya sendiri. Di sini tiga kelompok terbesar dari Wikithon sintetis menjadi contoh prioritas.",
      head: "Prioritas bersama",
      wikithon: "Wikithon sintetis:",
      standIn: "Dalam sketsa ini: tiga kelompok terbesar yang disarankan mesin. Belum ada yang menandainya sebagai prioritas.",
      words: (lang) => `Kata-kata penulis, bahasa ${lang}`,
      authorVersion: "Versi bahasa Indonesia dari penulisnya sendiri",
      dictionary: "Glosa per kata dari kamus komunitas, bukan kata-kata penulis",
      readAll: (n) => `Baca ${n} usulan di kelompok ini`,
      unique: (n) => `Ada juga ${n} suara unik di luar kelompok: gagasan yang hanya diangkat satu orang, atau yang tidak dicocokkan mesin dengan usulan lain.`,
      readUnique: "Baca semuanya",
      questions: [
        "Siapa yang menentukan apa yang menjadi prioritas: banyaknya orang yang mengangkat sebuah gagasan, kurator, atau kontributor yang berkata “ini prioritasku juga”?",
        "Bagaimana menampilkan usulan yang hanya ditulis dalam bahasa daerah kepada juri yang hanya membaca bahasa Indonesia, tanpa menghilangkan rasanya?",
        "Perlukah juri melihat dari bahasa apa saja sebuah gagasan datang? Apakah itu membantu mereka memperhatikan suara berbahasa daerah, atau malah mengadu bahasa yang satu dengan yang lain?",
        "Di mana sebaiknya suara unik ditempatkan, supaya gagasan yang diangkat satu orang tidak kalah oleh jumlah?",
      ],
      unknowns: [
        "Apakah juri bisa menangkap apa yang diminta sebuah usulan dari versi penulisnya sendiri dan glosa per kata, dalam bahasa yang tidak mereka baca. Peta jalan berencana memeriksanya dalam uji coba.",
        "Bagaimana juri membaca usulan saat ini. Jalur yang biasa dari Wikithon ke policy brief masih berupa dugaan, yang akan dipetakan bersama staf, fasilitator, dan juri.",
        "Apakah menampilkan besar kelompok membuat juri menganggap kelompok besar sebagai gagasan yang lebih baik. Besar kelompok hanya menunjukkan berapa banyak usulan yang disatukan, bukan mutu gagasannya, dan mesin hanya menyatukan sebagian kecil usulan yang berbagi gagasan.",
        "Seberapa sering penulis sungguhan menulis versi bahasa Indonesianya sendiri. Di wiki, secara bawaan, itulah satu-satunya alat bantu baca bagi pembaca saat ini; hanya kurator yang juga melihat usulan terdekat dalam bahasa lain, dan glosa per kata hanya ada di laporan mesin dan di situs demo.",
      ],
    },
    closing: "Dokumen prinsip menyerahkan pertanyaan seperti ini kepada panel anak muda, yang memutuskannya setelah membahasnya bersama kontributor, staf, dan juri. Panel itu belum ada, jadi belum ada yang diputuskan dari sketsa ini, dan [peta jalan](repo:docs/roadmap.id.md#kuartal-3-desember-2027-sampai-februari-2028-kontributor-dan-juri) baru menyebut tampilan seperti ini sebagai calon yang mungkin dibangun nanti.",
  },
};

const en = {
  how: {
    anchor: "how-it-works",
    kicker: "How it works",
    title: "A proposal's path, from the wiki and back",
    lede: "Benang Merah adds no new place to write. A proposal is written on the community's wiki, grouped on the organisation's own server, and comes back to the wiki as a page that points to it. That is where people decide what the groups mean. Each step below names the code that does it.",
    legend(lang, pattern) {
      return `The ${pattern} thread along this path is one synthetic proposal, written in ${lang}: the same one as in the sketch for contributors below. The red knot marks where the engine ties it to proposals in other languages that carry the same idea.`;
    },
    drawings: "Each step has a drawing on that thread: the wiki page the proposal starts from, the export that lets it through while a thread without its author's yes stops at the rim, the engine's knot, the result page that points to it with a red link, the curators' merged knot and renamed tag, and the youth panel, drawn dashed because it has not formed yet.",
    patterns: { id: "plain", jv: "dashed", en: "dotted", und: "finely dotted" },
    zones: {
      wiki: "On the wiki",
      server: "On the organisation's own server",
      back: "Back on the wiki",
      rules: "Before a change goes in",
    },
    codeLead: "The code",
    docsLead: "Docs",
    steps: [
      {
        zone: "wiki",
        title: "Written on the wiki",
        body: "A young person writes a proposal in the Wikithon's form, in any language the form offers, and it is saved as a page of its own. The form also asks whether the proposal may be used. Only the author's own yes counts, given in an edit of their own, or outside the wiki, such as on paper, and recorded by a curator. By default, a writer under 18, or one who gives no age band, also needs a curator's record that a parent or guardian agreed, in addition to their own yes, never instead of it.",
        code: "The wiki's own form and template. The extension reads their fields through `$wgBenangMerahFieldMap`, a yes through `$wgBenangMerahConsentCategory` and a no through `$wgBenangMerahOptOutCategory`. `$wgBenangMerahConsentMode` is `opt-in` and `$wgBenangMerahGuardianRecord` is `under18`, unless the wiki sets otherwise.",
        docs: [
          ["Mapping onto a wiki", "repo:mediawiki/README.md#mapping-onto-a-semantic-mediawiki-and-page-forms-wiki"],
          ["the guardian's record", "repo:docs/runbook.md#the-guardians-record"],
        ],
      },
      {
        zone: "wiki",
        title: "Exported, only with a yes",
        body: "A maintenance script writes the proposals of one Wikithon to a single file. It leaves out every page without a yes that counts, and every page in the opt-out category, before reading any of its data. It also leaves out every page still waiting for a guardian's record, so none of them is in the file. Age bands, schools and user names stay on the wiki unless the wiki maps them on purpose, and even then the engine does not read them.",
        note: "Since [#104](https://github.com/raulilma/benang-merah/pull/104), only proposals whose authors said yes are used ([decision 006](repo:docs/decisions/006-consent-by-default.md)). Opt-out mode stays as a setting, for Wikithons where every writer is an adult.",
        code: "`exportResponses.php` writes `responses.jsonl`.",
        docs: [
          ["Export the responses", "repo:mediawiki/README.md#1-export-the-responses"],
          ["the data format", "repo:docs/data-format.md"],
        ],
      },
      {
        zone: "server",
        title: "Grouped on the organisation's own server",
        body: "The engine reads that file on an ordinary CPU, with no GPU and no outside AI service. A small multilingual model turns each proposal into numbers, each language is centred as the lens above shows, and then the engine suggests groups, only for proposals that come close enough in meaning. Those that join no group stay visible as unique voices, and entries a person should look at are flagged.",
        gate: {
          in: ["In, once:", "the model. It comes from a public source, pinned to one version and checked before use; after that the engine can run with no network at all."],
          out: ["Out, to any other service:", "nothing. No proposal is sent to an outside service, and ONNX Runtime's telemetry is switched off before the runtime starts."],
        },
        code: "`benang-merah group` (Python, ONNX Runtime on the CPU) writes `clusters.json`.",
        docs: [
          ["How grouping works", "repo:engine/README.md#how-grouping-works"],
          ["model files", "repo:engine/README.md#model-files"],
        ],
      },
      {
        zone: "back",
        title: "Back on the wiki, as pointers",
        body: "A second script saves the result as a wiki page. The page names the proposals in each group but keeps none of their words: Special:BenangMerah reads them from each proposal's own page every time it shows them. So when an author says no, or a page is deleted or hidden, the next view shows neither its words nor its name, and no revision of the result ever held its words.",
        code: "`importClusters.php` saves the page `BenangMerah:<Wikithon>`, and `Special:BenangMerah` shows it.",
        docs: [
          ["Import the result", "repo:mediawiki/README.md#3-import-the-result"],
          ["privacy", "repo:mediawiki/README.md#privacy"],
        ],
      },
      {
        zone: "back",
        title: "Curators review and regroup",
        body: "Curators are whoever the host wiki gives the right to curate; it decides who they are and, separately, who keeps the consent records. They confirm or reject each group, rename it, merge it into another or split it, move proposals between groups and the unique voices, mark priorities and add notes. Each of these is an ordinary wiki edit, with their name, a summary and a time in the page history, and any of them can be undone. The next round of grouping carries their work over. The priority groups can be shown on any page of the wiki.",
        shot: {
          anchor: "curator-view",
          file: "mediawiki-curate-en.png",
          alt: "The synthetic result as a curator sees it, in English: the note on chance, then the largest group with the controls to confirm, reject or prioritise it, label it, add a note, merge it or move its proposals",
          caption: "`Special:BenangMerah` as a curator sees it today, with the controls of the largest group open. It was taken automatically during the project's tests on the development wiki. There the grouping of the synthetic Wikithon came out a little different, so its numbers are not quite the same as this page's ([all screenshots](repo:mediawiki/README.md#screenshots)).",
          open: "Open the picture at full size",
        },
        code: "The curator actions of `Special:BenangMerah`, for users with `benangmerah-curate`; `{{#benangmerah:}}` shows the priorities.",
        docs: [
          ["Review the groups", "repo:mediawiki/README.md#4-review-the-groups"],
          ["curation history", "repo:mediawiki/README.md#curation-history"],
          ["when the engine runs again", "repo:mediawiki/README.md#when-the-engine-runs-again"],
        ],
      },
      {
        zone: "rules",
        title: "The youth panel can block changes",
        body: "A panel of eight to twelve young people who write in Wikithons is meant to form between June and August 2027, once its members can be paid. It does not exist yet. When it does, changes to the principles or to what contributors see wait for it, and if the panel says no, the change is not merged. Until then, each such decision is recorded as open for its review.",
        code: "Not code: the governance page and the decision records in `docs/decisions/`.",
        docs: [
          ["How the panel can block a change", "repo:GOVERNANCE.md#how-it-can-block-a-change"],
          ["decision records", "repo:docs/decisions/README.md"],
        ],
      },
    ],
  },

  probes: {
    anchor: "design-questions",
    kicker: "Design questions",
    title: "For contributors and juries, questions come before features",
    lede: [
      "Proposals on a wiki have three groups of readers: fellow contributors, staff and juries. Today the tool's views are built for curators, the people the host wiki chooses to review groups. Anyone can read a result, but fellow contributors and juries have no view of their own, and in the tool a contributor can only say yes or no. What contributors and juries should see is for young people to work out, not for the maintainer to ship first ([principles](repo:docs/principles.md#questions-to-work-out-with-young-people)).",
      "So the two views below are sketches, drawn on the synthetic Wikithon. Neither is built, and either may change completely or be dropped. They were drawn before any conversation with young contributors, to start one.",
    ],
    stamp: "Sketch, not built",
    sketchedButton: "Sketched button:",
    sketchedLink: "Sketched link:",
    labelNote: "label suggested by the engine",
    count(n, mix) {
      return `${n} proposals: ${mix}`;
    },
    askTitle: "Questions for young people, before anything is built",
    unknownTitle: "What we do not know yet",
    contributor: {
      anchor: "contributor-sketch",
      title: "For fellow contributors",
      sub: "“Is my proposal in the right group?” and “This is my priority too.”",
      caption: "Sketch, not built. A page where a contributor finds their own proposal (here a synthetic one), the group the engine put it in, a question asking whether that group is right, and other ideas from the same Wikithon, each with a way to say “this is my priority too”.",
      head: "Your proposal",
      yourWords: (lang) => `Your words, in ${lang}`,
      putIn: "The engine put it in the group",
      ask: "Is your proposal in the right group?",
      yes: "Yes",
      no: "No, it belongs in another group",
      others: "Other ideas in this Wikithon",
      mine: "This is my priority too",
      questions: [
        "Do you want to see which group your proposal joined? If you think it belongs elsewhere, who should answer you, and where can everyone see the answer?",
        "Should there be a way to say “this is my priority too”? Should it be public, private or only counted, and how would it keep a Wikithon from turning into a popularity contest?",
        "How should this page say that a machine suggested the group and that a person can change it, in words a sixteen-year-old would trust?",
        "Is it all right to see other people's proposals next to yours, including ones written in languages you do not read?",
      ],
      unknowns: [
        "Whether contributors want to see the engine's groups at all, or would rather not.",
        "Whether seeing the groups changes what people write in the next Wikithon, for better or worse.",
        "How many contributors would disagree with their group, and whether curators could answer every one.",
        "How a count of “my priority too” could avoid favouring the languages most people write in, or making the members of a small group easy to identify.",
      ],
    },
    jury: {
      anchor: "jury-sketch",
      title: "For juries",
      sub: "Shared priorities, with the languages they came from, and the authors' own words first.",
      caption: "Sketch, not built. A page for a jury that lists the ideas shared by the most proposals, each with the languages its proposals were written in and one proposal in its original words, followed by its author's own Indonesian version. Here the three largest groups of the synthetic Wikithon stand in for priorities.",
      head: "Shared priorities",
      wikithon: "Synthetic Wikithon:",
      standIn: "In this sketch: the three largest groups the engine suggests. Nobody has marked them as priorities.",
      words: (lang) => `The author's words, in ${lang}`,
      authorVersion: "The author's own Indonesian version",
      dictionary: "Word by word glosses from a community dictionary, not the author's words",
      readAll: (n) => `Read all ${n} proposals`,
      unique: (n) => `Also ${n} unique voices, in no group: an idea only one person raised, or one the engine did not match with others.`,
      readUnique: "Read them all",
      questions: [
        "Who decides what counts as a priority: how many people raised an idea, the curators, or contributors who say “this is my priority too”?",
        "How should a proposal written only in a local language be shown to jurors who read only Indonesian, without flattening it?",
        "Should juries see which languages an idea came from? Would it help them notice a local language voice, or set languages against each other?",
        "Where should unique voices go, so that an idea one person raised is not outweighed by numbers?",
      ],
      unknowns: [
        "Whether jurors can tell what a proposal asks for from its author's own version and word by word glosses, in a language they do not read. The roadmap plans to check this in a pilot.",
        "How juries read proposals today. The usual path from a Wikithon to a policy brief is still an assumption, to be mapped with staff, facilitators and juries.",
        "Whether showing the size of a group leads juries to treat a large group as a better idea. Size only says how many proposals were put together, not how good the idea is, and the engine puts together only a few of the proposals that share an idea.",
        "How often real authors write their own Indonesian version. On the wiki, by default, it is the only reading aid readers get today; only curators also see the closest proposals in other languages, and word by word glosses are only in the engine's report and on the demo site.",
      ],
    },
    closing: "The principles leave questions like these to the youth panel, which decides them after working them through with contributors, staff and juries. The panel does not exist yet, so nothing in these sketches is decided, and the [roadmap](repo:docs/roadmap.md#quarter-3-december-2027-to-february-2028-contributors-and-juries) names views like these only as likely candidates for later.",
  },
};

export const HOW = { id, en };
