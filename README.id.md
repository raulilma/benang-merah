# Benang Merah

**Membantu menemukan benang merah dari tulisan anak muda, lintas bahasa daerah di Indonesia, langsung di wiki yang sudah mereka pakai, bila wiki itu bisa menjalankannya.**

[![checks](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml/badge.svg)](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml)

[English](README.md)

> **Status: prototipe awal, dimulai Desember 2026.** Ini proyek open source independen, tidak berafiliasi dengan wiki, organisasi, atau penyandang dana mana pun yang disebut di sini, dan tidak didukung oleh mereka. Repositori ini tidak memuat usulan kebijakan asli dari anak muda: pengujian dan demo memakai dataset sintetis yang ditulis khusus untuk proyek ini, dan evaluasinya memakai korpus riset berlisensi terbuka.

**Untuk siapa.** Pertama, anak muda yang menulis usulan kebijakan untuk sebuah *Wikithon*: gagasan mereka patut diperhitungkan, apa pun bahasa yang mereka pakai. Dalam sebuah Wikithon, wiki komunitas mengajukan satu pertanyaan atau topik tentang isu publik, lalu anak muda menanggapinya secara tertulis. Berikutnya, staf, juri, dan sesama kontributor yang membaca usulan-usulan itu di wiki yang memakai MediaWiki, termasuk kurator yang meninjau kelompok. Wiki tuan rumah yang memutuskan siapa kuratornya dan, secara terpisah, siapa yang mengelola catatan persetujuan, yang menyebut sesuatu tentang penulisnya, jadi relawan muda bisa mengelompokkan usulan tanpa melihat catatan itu ([hak, dalam bahasa Inggris](mediawiki/README.md#rights)).

**Siapa yang bisa memakainya sekarang.** Tampilan alat ini dibuat untuk kurator, dan [panduan kurator](docs/curator-guide.id.md) menjelaskannya dengan kata-kata sederhana. Siapa pun bisa membaca hasilnya, tetapi sesama kontributor dan juri belum punya tampilan sendiri, dan di dalam alat ini penulis hanya bisa menjawab "ya" atau "tidak" untuk pemakaian usulannya. Tampilan untuk kontributor dan juri baru berupa [sketsa di situs demo](https://raulilma.github.io/benang-merah/#pertanyaan-desain) dan belum dibangun; keduanya menunggu rancang bersama dengan anak muda dan bisa berubah total atau dibuang. Rencana membangun apa yang diminta dalam sesi rancang bersama ada di [kuartal 3 peta jalan](docs/roadmap.id.md#kuartal-3-desember-2027-sampai-februari-2028-kontributor-dan-juri).

**Persetujuan dan perlindungan anak.**

- Secara bawaan, usulan hanya dipakai dengan "ya" dari penulisnya (*opt-in*), yang diberikan di wiki atau dicatat kurator. Penulis bisa menarik kembali "ya" itu kapan saja, dan "tidak" selalu menang.
- Secara bawaan, usulan juga menunggu catatan kurator: bahwa orang tua atau wali setuju, untuk penulis di bawah 18 tahun, atau bahwa penulisnya sudah berusia 18 tahun ke atas. `Special:BenangMerahConsent` mencantumkan usulan sebuah Wikithon yang tinggal menunggu catatan itu, jadi pengelola catatan persetujuan bisa mencatatnya untuk paling banyak 100 usulan sekaligus, misalnya untuk satu kelas yang formulirnya kembali bersamaan.
- Alat ini tidak pernah menebak suasana hati siapa pun dan tidak mendeteksi krisis: setiap usulan tetap perlu dibaca manusia.
- Apa yang diputuskan dan diatur tuan rumah serta tim wiki sebelum ada usulan asli tercantum di [docs/before-real-data.id.md](docs/before-real-data.id.md).

**Yang sudah jalan.** Di wiki, kurator mendapat satu halaman untuk setiap Wikithon yang mencantumkan setiap usulan yang boleh dipakai, mengutip usulan dengan kata-kata penulisnya sendiri, menunjukkan bahasa yang dipakai setiap usulan, dan menyimpan setiap usulan yang tidak masuk kelompok mana pun sebagai suara unik. Kurator mengelompokkan usulan secara manual, sebagai suntingan wiki yang punya riwayat dan bisa dibatalkan; saat mesin berjalan lagi, hasil kerja mereka tetap ada dan kecocokan baru datang sebagai saran; dan tidak ada yang dipakai tanpa persetujuan seperti yang dijelaskan di atas.

- Pada Wikithon sintetis, 86% pasangan yang disatukan mesin memang berbagi gagasan, tetapi mesin hanya menemukan 10% dari pasangan seperti itu (presisi pasangan 0,86, recall pasangan 0,10), jadi sebagian besar pengelompokan dikerjakan kurator ([evaluasi, dalam bahasa Inggris](docs/evaluation.md#choosing-the-grouping-rule)).
- Pada kumpulan itu, mesin menemukan 33 pasangan yang mirip, sementara kebetulan memberi sekitar 31, jadi wiki dan situs demo menulis di atas kelompoknya: "Usulan-usulan ini tidak lebih mirip daripada teks yang tidak berkaitan, yang hanya mirip secara kebetulan; anggap kelompok yang disarankan sebagai petunjuk lemah."
- Seberapa baik mesin ini mencocokkan kalimat yang sama di dua belas bahasa, dan berapa biayanya, ada di [ringkasan evaluasi](docs/evaluation.id.md), dengan rinciannya di [docs/evaluation.md](docs/evaluation.md) (bahasa Inggris). Terjemahan bahasa Bali dicocokkan dengan baik (top 1 0,939 di NusaX), meskipun tidak lebih baik daripada lewat ejaan saja (0,944); tingkatan bahasanya belum diuji, dan model lebih besar yang mencocokkannya lebih baik butuh memori lebih banyak. Kalimat bahasa Sasak berada di dekat terjemahan bahasa Indonesianya (top 1 0,988), tetapi pembanding yang hanya melihat ejaan pun sama baiknya, dan bahasa Makassar belum diukur ([temuan](docs/evaluation.md#loraxbench-sasak-and-four-languages-again)).
- [Ekstensi MediaWiki](mediawiki/) diuji di rilis dukungan jangka panjang 1.43 dan 1.47. Di 1.43 dengan Semantic MediaWiki, ekstensi ini berjalan sepenuhnya. Di 1.47, yang belum didukung Semantic MediaWiki, hasil tetap bisa ditinjau dan dikurasi kurator, tetapi usulan belum bisa diekspor, dikutip (`Special:BenangMerah` menautkan ke setiap usulan sebagai gantinya), atau dibaca rentang usianya, jadi Wikithon baru hanya bisa dikelompokkan di 1.43 sampai Semantic MediaWiki mendukung 1.47 ([versi yang diuji, dalam bahasa Inggris](mediawiki/README.md#tested-versions)).

![Hasil sintetis seperti yang dilihat kurator, dalam bahasa Indonesia: catatan tentang kebetulan, lalu kelompok terbesar dengan kendali untuk mengonfirmasi, menolak, atau memprioritaskannya, memberinya label, menambahkan catatan, menggabungkannya, atau memindahkan usulannya](docs/img/mediawiki-curate-id.png)

*`Special:BenangMerah` di wiki pengembangan, dengan Wikithon sintetis, diambil oleh CI pada 22 Desember 2026 ([tangkapan layar lainnya, dalam bahasa Inggris](mediawiki/README.md#screenshots)).*

**Yang belum.** Alat ini belum pernah dipakai di Wikithon sungguhan, dan belum ada ambang yang ditala pada usulan asli. Tanda yang diberikannya hanya dugaan yang harus dicek orang. Satu usulan paling banyak masuk satu kelompok, jadi usulan yang meminta beberapa hal hanya terhitung untuk salah satunya. Yang dihitung usulan, bukan orang: orang yang menulis beberapa usulan dengan satu gagasan terhitung sekali untuk setiap usulannya. Alat ini tidak pernah menerjemahkan.

**Coba dalam lima menit.** [Situs demo](https://raulilma.github.io/benang-merah/) menenun Wikithon sintetis, 72 usulan rekaan dalam bahasa Indonesia, Jawa, dan Inggris, menjadi tenunan: benang merah mengikat kelompok yang disarankan mesin, dan setiap usulan lain tetap tampil sebagai suara unik. Atau jalankan mesinnya pada Wikithon itu dengan [uv](https://docs.astral.sh/uv/); saat pertama dijalankan, mesin mengunduh model 135 MB:

```sh
git clone https://github.com/raulilma/benang-merah
cd benang-merah/engine && uv sync
uv run benang-merah group ../data/synthetic/responses.jsonl \
    --wikithon ../data/synthetic/wikithon.json \
    --dictionary ../data/synthetic/dictionary.tsv \
    -o synthetic.clusters.json
uv run benang-merah report synthetic.clusters.json > laporan.md
```

Bisa tidaknya sebuah wiki menjalankannya, dan apa yang dibutuhkan, ada di [daftar periksa](docs/compatibility.id.md) yang diisi bersama tuan rumah.

![Situs demo: apa yang dilakukan Benang Merah, apa yang sudah bisa dilakukan kurator di wiki, bahwa ini prototipe awal dengan data sintetis, pertanyaannya, catatan tentang kebetulan, dan tenunan usulan sebagai benang, dengan simpul merah untuk kelompoknya](docs/img/site-id.png)

## Kenapa

Usulan Wikithon ditulis dalam bahasa daerah seperti bahasa Bali, Banjar, Bugis, Jawa, atau Sasak, sering kali berdampingan dengan bahasa Indonesia dan Inggris, dan satu Wikithon bisa mendapat ratusan usulan. Membaca semuanya satu per satu butuh waktu lama, jadi biasanya dipilih sejumlah kecil usulan terbaik untuk dirangkum menjadi policy brief. Di sepanjang jalan itu, gagasan yang diangkat empat puluh anak muda dengan kata dan bahasa yang berbeda bisa terlihat lebih kecil daripada satu usulan pemenang yang ditulis dengan baik, dan usulan yang hanya ditulis dalam bahasa daerah dibaca lebih sedikit orang, sehingga lebih mudah terlewat. Benang Merah membantu pembaca melihat gagasan mana yang muncul berulang kali, berapa banyak usulan yang mengangkatnya, dalam bahasa apa saja, dan suara mana yang berdiri sendiri.

**Asumsi yang perlu diuji.** Gambaran ini belum mengutip sumber publik, jadi bahasa-bahasanya, ratusan usulan itu, pemilihan usulan untuk policy brief, dan apa yang hilang di sepanjang jalan sebaiknya dibaca sebagai asumsi, bukan fakta. Kuartal 1 [peta jalan](docs/roadmap.id.md#kuartal-1-juni-sampai-agustus-2027-memahami-dan-merancang-bersama) dimulai dengan memetakan alur yang sebenarnya bersama staf, fasilitator, dan juri, dan bagian ini akan diubah sesuai yang mereka sampaikan.

## Cara kerja

```mermaid
flowchart LR
    A["Usulan Wikithon<br/>(Semantic MediaWiki)"] -->|exportResponses.php| B["responses.jsonl"]
    B --> C["Mesin<br/>(Python, ONNX di CPU)"]
    C --> D["clusters.json"]
    D -->|importClusters.php| E["Halaman BenangMerah:<br/>(JSON, dengan riwayat)"]
    E --> F["Special:BenangMerah<br/>(tampilan kurator)"]
    E --> G["{{#benangmerah:}}<br/>(di halaman isu)"]
```

Mesin berjalan di server milik organisasi sendiri, tanpa GPU, dan tidak ada layanan AI pihak ketiga yang melihat usulan. Model multibahasa yang kecil menempatkan sebuah usulan di dekat terjemahannya walaupun bahasanya berbeda; mesin hanya mengelompokkan usulan yang jelas dekat maknanya, menyarankan label dari kata-kata penulis sendiri, dan menandai entri yang perlu dicek orang, misalnya yang tampak memuat data pribadi atau teks yang lebih panjang daripada 20.000 karakter yang dibacanya. Tidak ada yang dibuang, dan kata-kata yang ditandai disembunyikan dalam kutipan sampai ada orang yang membaca usulannya ([tanda, dalam bahasa Inggris](docs/data-format.md#flags)). Aksara Bali, Jawa, Lontara, dan Makasar dibaca dalam huruf Latin dengan aturan tetap, hanya untuk pencocokan dan pemeriksaan sebelum dikutip. Mengelompokkan 1.000 usulan pendek butuh 4,0 sampai 12,5 detik, bergantung pada CPU-nya, dengan dua *thread* dan memori puncak sekitar 600 MB, di komputer awan bersama milik GitHub dengan prosesor x86 ([pengukuran, dalam bahasa Inggris](engine/README.md#on-x86)).

Alat bantu baca tampil setelah kata-kata asli dan selalu diberi label. Di `Special:BenangMerah`, setiap pembaca mendapat versi penulis sendiri dalam bahasa Indonesia, bila ada. Kurator juga melihat, di bawah setiap usulan pada halaman usulan sebuah kelompok dan pada halaman suara unik, paling banyak tiga usulan dalam bahasa lain yang menurut mesin paling dekat dengannya, masing-masing dengan tautannya, untuk dibaca berdampingan ([caranya, dalam bahasa Inggris](mediawiki/README.md#4-review-the-groups)). Kotak bacaan pada halaman usulan menampilkan usulan itu kepada setiap pembaca, tetapi secara bawaan tidak aktif sampai panel anak muda memutuskan apakah kontributor menginginkannya ([kotak bacaan, dalam bahasa Inggris](mediawiki/README.md#wgbenangmerahreadingbox)). Glosa kamus hanya ada di laporan mesin dan di situs demo.

Tidak ada orang yang diberi skor, diperingkat, atau diprofilkan: rentang usia dan sekolah tidak pernah masuk ke hasil, dan label hanya memakai kata yang muncul di sedikitnya dua usulan dalam satu kelompok. Dari [prinsip-prinsipnya](docs/principles.id.md), hanya batas aman singkat yang tetap; selebihnya masih rancangan sampai wiki tuan rumah dan panel anak muda mengesahkannya. Alat-alat sejenis, dari Pol.is dan Decidim sampai U-Report dan MinT milik Wikimedia, serta metode seperti BERTopic dibandingkan di [docs/related-work.id.md](docs/related-work.id.md).

## Langkah berikutnya

Rencana dua belas bulan ke depan, yang dimulai dengan kontributor muda, staf, dan juri membentuk ulang prototipe ini, ada di [docs/roadmap.id.md](docs/roadmap.id.md). Siapa memutuskan apa, bagaimana panel anak muda bisa menahan sebuah perubahan, dan bagaimana keputusan dicatat ada di [GOVERNANCE.id.md](GOVERNANCE.id.md). Cara membantu, dengan atau tanpa GitHub, dan isi setiap folder ada di [CONTRIBUTING.id.md](CONTRIBUTING.id.md).

## Lisensi

Kode: [Apache License 2.0](LICENSE). Ekstensi MediaWiki: [GPL 2.0 atau lebih baru](LICENSES/GPL-2.0-or-later.txt). Dokumentasi dan dataset sintetis: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt). Data dari NusaX dan LoraxBench, serta hasil yang diturunkan darinya, memakai lisensi yang dijelaskan di [`NOTICE`](NOTICE). Sertakan berkas itu kalau Anda memakai ulang kodenya, seperti yang diminta Apache License, dan kutip proyek ini lewat [`CITATION.cff`](CITATION.cff).

## Ucapan terima kasih

Benang Merah dibangun di atas [MediaWiki](https://www.mediawiki.org/), [Semantic MediaWiki](https://www.semantic-mediawiki.org/), [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms), dan [ONNX Runtime](https://onnxruntime.ai/). Evaluasinya memakai NusaX ([Winata dkk., 2023](https://aclanthology.org/2023.eacl-main.57/)) karya Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya, dan rekan-rekan, yaitu kalimat yang sama dalam bahasa Indonesia, Inggris, dan sepuluh bahasa daerah, serta LoraxBench ([Aji dan Cohn, 2025](https://aclanthology.org/2025.emnlp-main.881/)) karya Alham Fikri Aji dan Trevor Cohn: 251 kalimat bahasa Indonesia dari IndoNLI ([Mahendra dkk., 2021](https://aclanthology.org/2021.emnlp-main.821/)) karya Rahmad Mahendra dan rekan-rekan, yang diterjemahkan oleh penutur asli ke 19 bahasa di Indonesia.

Dikelola oleh Raul Ilma Rajasa ([@raulilma](https://github.com/raulilma)).
