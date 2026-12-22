# Benang Merah

**Membantu menemukan benang merah dari tulisan anak muda, lintas bahasa daerah di Indonesia, langsung di wiki yang sudah mereka pakai, bila wiki itu bisa menjalankannya.**

[![checks](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml/badge.svg)](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml)

[English](README.md)

> **Status: prototipe awal, dimulai Desember 2026.** Ini proyek open source independen, tidak berafiliasi dengan wiki, organisasi, atau penyandang dana mana pun yang disebut di sini, dan tidak didukung oleh mereka. Repositori ini tidak memuat usulan kebijakan asli dari anak muda: pengujian dan demo memakai dataset sintetis yang ditulis khusus untuk proyek ini, dan evaluasinya memakai korpus riset berlisensi terbuka.

**Untuk siapa.** Pertama, anak muda yang menulis usulan kebijakan untuk sebuah *Wikithon*: gagasan mereka patut diperhitungkan, apa pun bahasa yang mereka pakai. Dalam sebuah Wikithon, wiki komunitas mengajukan satu pertanyaan atau topik tentang isu publik, lalu anak muda menanggapinya secara tertulis. Berikutnya, staf, juri, dan sesama kontributor yang membaca usulan-usulan itu, di wiki komunitas yang memakai MediaWiki. Di antara mereka ada kurator, yaitu staf dan juri yang dipercaya wiki itu untuk meninjau kelompok.

**Siapa yang bisa memakainya sekarang.** Tampilan alat ini dibuat untuk kurator. Siapa pun bisa membaca hasilnya, tetapi sesama kontributor dan juri belum punya tampilan sendiri, dan di dalam alat ini penulis hanya bisa menjawab "ya" atau "tidak" untuk pemakaian usulannya. Tampilan untuk kontributor dan juri baru berupa [sketsa di situs demo](https://raulilma.github.io/benang-merah/#pertanyaan-desain) dan belum dibangun; keduanya menunggu rancang bersama dengan anak muda dan bisa berubah total atau dibuang. Rencana membangun apa yang diminta dalam sesi rancang bersama ada di [kuartal 3 peta jalan](docs/roadmap.id.md#kuartal-3-desember-2027-sampai-februari-2028-kontributor-dan-juri).

**Persetujuan dan perlindungan anak.**

- Secara bawaan, usulan hanya dipakai dengan "ya" dari penulisnya (*opt-in*), yang diberikan di wiki atau dicatat kurator. Penulis bisa menarik kembali "ya" itu kapan saja, dan "tidak" selalu menang.
- Secara bawaan, usulan juga menunggu catatan kurator: bahwa orang tua atau wali setuju, untuk penulis di bawah 18 tahun, atau bahwa penulisnya sudah berusia 18 tahun ke atas.
- Alat ini tidak pernah menebak suasana hati siapa pun dan tidak mendeteksi krisis: setiap usulan tetap perlu dibaca manusia.
- Apa yang diputuskan dan diatur tuan rumah serta tim wiki sebelum ada usulan asli tercantum di [docs/before-real-data.id.md](docs/before-real-data.id.md).

**Yang sudah jalan.**

- Di CPU biasa, mesin menyarankan sedikit kelompok dan menyimpan setiap usulan lain sebagai suara unik.
- Pada Wikithon sintetis, 86% pasangan yang disatukan mesin memang berbagi gagasan, tetapi mesin hanya menemukan 10% dari pasangan seperti itu, jadi sebagian besar pengelompokan dikerjakan kurator ([evaluasi, dalam bahasa Inggris](docs/evaluation.md#choosing-the-grouping-rule)).
- Seberapa baik mesin ini mencocokkan kalimat yang sama di dua belas bahasa, juga dalam bahasa Sasak, dan berapa biayanya, ada di [ringkasan evaluasi](docs/evaluation.id.md), dengan rinciannya di [docs/evaluation.md](docs/evaluation.md) (bahasa Inggris).
- [Ekstensi MediaWiki](mediawiki/) menyimpan hasilnya di wiki; di sana kurator mengonfirmasi, menolak, mengganti nama, menggabungkan, dan memecah kelompok serta memindahkan usulan, masing-masing sebagai suntingan biasa.
- Ekstensi ini diuji di rilis dukungan jangka panjang 1.43 dan 1.47. Di 1.43 dengan Semantic MediaWiki, ekstensi ini berjalan sepenuhnya. Di 1.47, yang belum didukung Semantic MediaWiki, hasil tetap bisa ditinjau dan dikurasi kurator, tetapi tiga hal menunggu Semantic MediaWiki: mengekspor usulan, mengutipnya (`Special:BenangMerah` menautkan ke setiap usulan sebagai gantinya), dan membaca rentang usia dari halaman. Tanpa ekspor, mesin tidak punya apa-apa untuk dikelompokkan, jadi Wikithon baru hanya bisa dikelompokkan di 1.43 sampai Semantic MediaWiki mendukung 1.47 ([versi yang diuji, dalam bahasa Inggris](mediawiki/README.md#tested-versions)).

![Kelompok-kelompok dalam hasil sintetis seperti yang dilihat kurator, dalam bahasa Indonesia: catatan bahwa usulannya tidak lebih mirip daripada kebetulan, dengan angka-angkanya terbuka, lalu kelompok terbesar dengan kendali kurator terbuka, untuk mengonfirmasi, menolak, atau menandainya sebagai prioritas, kolom untuk labelnya dalam bahasa Inggris dan Indonesia dan untuk catatan, serta tautan untuk menggabungkannya ke kelompok lain dan untuk memindahkan usulannya atau membuat kelompok baru dari sebagian usulannya](docs/img/mediawiki-curate-id.png)

*`Special:BenangMerah` di wiki pengembangan, dengan Wikithon sintetis, diambil oleh CI pada 12 Desember 2026 ([tangkapan layar lainnya, dalam bahasa Inggris](mediawiki/README.md#screenshots)).*

**Yang belum.** Alat ini belum pernah dipakai di Wikithon sungguhan, dan belum ada ambang yang ditala pada usulan asli. Tanda yang diberikannya hanya dugaan yang harus dicek orang. Satu usulan paling banyak masuk satu kelompok, jadi usulan yang meminta beberapa hal hanya terhitung untuk salah satunya. Yang dihitung usulan, bukan orang: orang yang menulis beberapa usulan dengan satu gagasan terhitung sekali untuk setiap usulannya. Alat ini tidak pernah menerjemahkan.

**Coba dalam lima menit.** [Situs demo](https://raulilma.github.io/benang-merah/) menenun Wikithon sintetis, 72 usulan rekaan dalam bahasa Indonesia, Jawa, dan Inggris, menjadi tenunan: setiap usulan satu benang, benang merah mengikat kelompok yang disarankan mesin, dan setiap usulan lain tetap tampil sebagai suara unik. Situs itu juga menunjukkan seberapa sering kelompok itu tepat dan berapa banyak gagasan bersama yang terlewat, dan memungkinkan Anda membaca sebuah usulan di samping usulan terdekat dalam bahasa lain.

Atau jalankan mesinnya pada Wikithon sintetis dengan [uv](https://docs.astral.sh/uv/); saat pertama dijalankan, mesin mengunduh model 135 MB:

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

![Situs demo: apa yang dilakukan Benang Merah, catatan bahwa ini prototipe awal dengan data sintetis, bagian-bagian halamannya, pertanyaan Wikithon sintetis, catatan mesin bahwa usulannya tidak lebih mirip daripada kebetulan, dan tenunan, tempat setiap usulan menjadi benang yang diwarnai menurut bahasanya, simpul merah mengikat kelompok yang disarankan mesin, dan suara unik tetap menjadi benang tunggal](docs/img/site-id.png)

## Kenapa

Beberapa wiki komunitas di Indonesia mengadakan *Wikithon*: satu pertanyaan atau topik tentang isu publik diajukan, lalu anak muda menanggapinya dengan usulan kebijakan tertulis dalam bahasa daerah seperti bahasa Bali, Banjar, Bugis, Jawa, atau Sasak, sering kali berdampingan dengan bahasa Indonesia dan Inggris. Satu Wikithon bisa mendapat ratusan usulan.

Membaca semuanya satu per satu butuh waktu lama, jadi biasanya dipilih sejumlah kecil usulan terbaik, lalu poin pentingnya dirangkum menjadi policy brief. Cara ini berhasil, tetapi ada dua hal yang hilang di sepanjang jalan:

1. **Kepedulian bersama.** Gagasan yang diangkat empat puluh anak muda dengan kata dan bahasa yang berbeda bisa terlihat lebih kecil daripada satu usulan pemenang yang ditulis dengan baik.
2. **Suara berbahasa daerah.** Usulan yang hanya ditulis dalam bahasa daerah dibaca lebih sedikit orang daripada usulan berbahasa Indonesia, sehingga lebih mudah terlewat.

**Asumsi yang perlu diuji.** Gambaran ini belum mengutip sumber publik, jadi bagian-bagian berikut sebaiknya dibaca sebagai asumsi, bukan fakta: dalam bahasa apa saja usulan ditulis, bahwa satu Wikithon bisa mendapat ratusan usulan, bahwa biasanya dipilih sejumlah kecil usulan untuk dirangkum menjadi policy brief, dan bahwa kepedulian bersama dan suara berbahasa daerah hilang di sepanjang jalan itu. Kuartal 1 [peta jalan](docs/roadmap.id.md#kuartal-1-juni-sampai-agustus-2027-memahami-dan-merancang-bersama) dimulai dengan memetakan alur yang sebenarnya bersama staf, fasilitator, dan juri, dan bagian ini akan diubah sesuai yang mereka sampaikan.

Benang Merah membantu orang yang membaca usulan-usulan ini (sesama kontributor, staf, dan juri) melihat gambaran utuhnya: gagasan mana yang muncul berulang kali, berapa banyak usulan yang mengangkatnya, dalam bahasa apa saja, dan suara mana yang berdiri sendiri.

## Yang dilakukan

- **Menyarankan kelompok usulan, lintas bahasa.** Model multibahasa yang kecil, berjalan di server CPU biasa, menempatkan sebuah usulan dan terjemahannya secara berdekatan walaupun bahasanya berbeda. Usulan yang gagasannya sama tetapi ditulis dengan kata berbeda lebih sulit: pada Wikithon sintetis, mesin hanya mengikat sedikit pasangan, dan sebagian besar pasangan yang diikatnya memang bergagasan sama (presisi pasangan 0,86, recall pasangan 0,10), jadi sebagian besar pengelompokan dikerjakan kurator ([evaluasi, dalam bahasa Inggris](docs/evaluation.md#choosing-the-grouping-rule)). Usulan beraksara Bali, Jawa, Lontara, atau Makasar dibaca dalam huruf Latin dengan aturan tetap, hanya untuk pencocokan dan pemeriksaan sebelum dikutip.
- **Menjaga setiap suara.** Usulan yang tidak masuk kelompok mana pun ditampilkan sebagai suara unik. Tidak ada yang dibuang.
- **Kata-kata asli lebih dulu.** Alat bantu baca, entah teks penulis sendiri dalam bahasa lain atau glosa per kata dari kamus komunitas, selalu diberi label dan tidak pernah disajikan sebagai kata-kata penulis. Di wiki, saat ini `Special:BenangMerah` hanya menampilkan versi penulis sendiri dalam bahasa Indonesia, bila ada; glosa kamus hanya ada di laporan mesin dan di situs demo. Situs demo juga menampilkan sebuah usulan di samping usulan terdekat dalam bahasa lain; di wiki, usulan terdekat itu hanya muncul dalam kotak bacaan pada halaman usulan, yang secara bawaan tidak aktif sampai panel anak muda memutuskan apakah kontributor menginginkannya ([kotak bacaan, dalam bahasa Inggris](mediawiki/README.md#wgbenangmerahreadingbox)).
- **Menandai entri yang perlu dicek manusia.** Usulan kosong, terlalu pendek, judul templat, usulan yang hampir sama, dan teks yang masuk ke kolom bahasa yang salah diberi tanda, bukan dihapus. Begitu juga usulan yang memuat sesuatu yang tampak seperti data pribadi, tautan, atau kata dari daftar needs_care milik komunitas; kata-kata itu disembunyikan dalam kutipan sampai ada orang yang membaca usulannya. Usulan dengan aksara yang tidak bisa diperiksa mesin kata demi kata juga ditandai, tetap dikelompokkan, tetapi tidak dikutip; usulan dengan aksara yang tidak bisa dibaca model ditandai dan ditampilkan sebagai suara unik. Usulan yang lebih panjang daripada 20.000 karakter hanya dibaca sampai batas itu, ditandai, dikelompokkan berdasarkan bagian yang terbaca, dan tidak dikutip.
- **Keputusan tetap di tangan manusia, di dalam wiki.** Kurator mengonfirmasi atau menolak kelompok, mengganti namanya, menggabungkan atau memecahnya, memindahkan usulan antarkelompok, juga dari dan ke suara unik, menandai prioritas, dan menambahkan catatan. Setiap tindakan adalah suntingan wiki biasa, jadi punya riwayat dan bisa dibatalkan, dan impor berikutnya mempertahankannya.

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

1. Skrip pemeliharaan membaca usulan untuk satu Wikithon lewat Semantic MediaWiki dan menuliskannya sebagai JSON Lines ([format](docs/data-format.md)). Di wiki, setiap halaman respons memuat satu usulan.
2. Mesin mengubah setiap usulan menjadi vektor dengan model multibahasa terkuantisasi, hanya mengelompokkan usulan yang jelas dekat maknanya dan membiarkan sisanya sebagai suara unik, memilih usulan yang mewakili tiap kelompok, menyarankan label dari kata-kata penulis sendiri, dan menandai entri yang perlu dicek.
3. Hasilnya disimpan di wiki sebagai halaman JSON, sehingga setiap perubahan punya riwayat.
4. Kurator meninjau kelompok di `Special:BenangMerah`. Kelompok prioritas bisa disematkan di halaman yang memantau isu tersebut.

Perbandingan dengan alat-alat sejenis, dari Pol.is dan Decidim sampai U-Report dan MinT milik Wikimedia, juga dengan metode seperti BERTopic, ada di [docs/related-work.id.md](docs/related-work.id.md).

## Prinsip

- **Lokal dan privat.** Pemrosesan berjalan di server milik organisasi sendiri. Tidak ada layanan AI pihak ketiga yang melihat usulan.
- **Kata-kata asli lebih dulu.** Terjemahan dan glosa adalah alat bantu baca, selalu diberi label.
- **Manusia yang memutuskan.** Alat ini menyarankan, kurator yang memutuskan. Setiap tindakan bisa dibatalkan.
- **Gagasan, bukan orang.** Alat ini mengelompokkan gagasan. Alat ini tidak memberi skor, memeringkat, atau memprofilkan siapa pun. Rentang usia dan sekolah tidak pernah masuk ke hasil. Kata kunci dan label hanya memakai kata yang muncul di sedikitnya dua usulan dalam satu kelompok, dan tidak memakai kata yang ditulis seperti nama orang.
- **Kecil dan murah.** Tanpa GPU. Mengelompokkan 1.000 usulan pendek butuh 4,0 sampai 12,5 detik, dengan memori puncak sekitar 600 MB ([pengukuran, dalam bahasa Inggris](engine/README.md#on-x86)). Pengukuran itu dilakukan di komputer awan bersama milik GitHub dengan prosesor x86, jenis yang umum di server, dan lamanya bergantung pada CPU yang didapat. Mesin memakai dua *thread*, artinya mengerjakan dua hal sekaligus.

Teks lengkapnya ada di [docs/principles.id.md](docs/principles.id.md). Hanya batas aman singkat di bagian atasnya yang tetap; selebihnya masih rancangan sampai wiki tuan rumah dan panel anak muda mengesahkannya.

## Isi repositori

| Lokasi | Isi |
|---|---|
| [`engine/`](engine/) | Mesin pengelompokan dan alat baris perintah (Python, ONNX Runtime di CPU) |
| [`eval/`](eval/) | Evaluasi lintas bahasa dengan NusaX dan LoraxBench, dan waktu proses di CPU ([ringkasan temuan](docs/evaluation.id.md)) |
| [`mediawiki/`](mediawiki/) | Ekstensi MediaWiki dan wiki pengembangan |
| [`site/`](site/) | Situs demo publik |
| [`data/synthetic/`](data/synthetic/) | Wikithon sintetis untuk pengujian dan demo |
| [`schema/`](schema/) | JSON Schema untuk masukan dan hasil |
| [`docs/`](docs/) | [Format data](docs/data-format.md), [prinsip](docs/principles.id.md), [peta jalan](docs/roadmap.id.md), [catatan keputusan](docs/decisions/README.id.md), [evaluasi](docs/evaluation.id.md), [karya terkait](docs/related-work.id.md), [daftar periksa untuk wiki tuan rumah](docs/compatibility.id.md), [panduan menjalankan di wiki](docs/runbook.id.md) |
| [`tools/`](tools/) | Pemeriksaan repositori, [pemeriksaan situs](tools/site-check/), dan skrip yang mengambil gambar demo di atas |

## Data

- **Tidak ada usulan asli di sini.** Tulisan anak muda tidak diterbitkan ulang di repositori ini, di pengujian, maupun di demo.
- **Wikithon sintetis.** Pengujian dan demo memakai usulan rekaan yang ditandai sintetis di setiap berkas.
- **NusaX** ([Winata dkk., 2023](https://aclanthology.org/2023.eacl-main.57/)) menyediakan kalimat yang sama dalam bahasa Indonesia, Inggris, dan sepuluh bahasa daerah. Korpus ini dipakai untuk mengukur apakah kalimat yang sama, ditulis dalam bahasa berbeda, berada berdekatan, dan seberapa sering terjemahan dari satu kalimat masuk ke satu kelompok ([ringkasan temuan](docs/evaluation.id.md)).
- **LoraxBench** ([Aji dan Cohn, 2025](https://aclanthology.org/2025.emnlp-main.881/)) menyediakan 251 kalimat bahasa Indonesia dari Wikipedia, berita, dan artikel web, yang berasal dari IndoNLI ([Mahendra dkk., 2021](https://aclanthology.org/2021.emnlp-main.821/)), diterjemahkan oleh penutur asli ke 19 bahasa di Indonesia. Korpus ini dipakai untuk mengukur bahasa Sasak, yang tidak ada di NusaX, dan empat bahasa NusaX sekali lagi: kalimat bahasa Sasak berada di dekat terjemahan bahasa Indonesianya (top 1 `e5-small` 0,988, selang kepercayaan 95% 0,974 sampai 0,998), tetapi pembanding yang hanya melihat ejaan pun sama baiknya. Kalimat yang diberi label bahasa Makassar di sana sebagian besar berbahasa Bugis, jadi bahasa Makassar belum diukur ([temuan](docs/evaluation.md#loraxbench-sasak-and-four-languages-again)).

## Langkah berikutnya

Rencana dua belas bulan ke depan ada di [docs/roadmap.id.md](docs/roadmap.id.md). Langkah pertamanya adalah membawa prototipe ini ke hadapan kontributor muda, staf, dan juri, lalu membiarkan mereka membentuknya ulang. Siapa memutuskan apa, bagaimana panel anak muda bisa menahan sebuah perubahan, dan bagaimana keputusan dicatat ada di [GOVERNANCE.id.md](GOVERNANCE.id.md).

## Lisensi

- Kode: [Apache License 2.0](LICENSE).
- Ekstensi MediaWiki di `mediawiki/`: [GPL 2.0 atau lebih baru](LICENSES/GPL-2.0-or-later.txt), seperti MediaWiki sendiri.
- Dokumentasi dan dataset sintetis: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).
- Data turunan NusaX mengikuti lisensi NusaX, dengan atribusi.
- Kalau Anda memakai ulang atau mengadaptasi kodenya, sertakan berkas [`NOTICE`](NOTICE) seperti yang diminta Apache License, dan kutip proyek ini lewat [`CITATION.cff`](CITATION.cff) (di GitHub muncul sebagai "Cite this repository").
- Berkas LoraxBench di `eval/data/loraxbench/` tetap berlisensi CC BY 4.0; hasil yang diturunkan darinya, dan dari kalimat IndoNLI di dalamnya, dibagikan dengan CC BY-SA 4.0, dengan atribusi.

## Ucapan terima kasih

Benang Merah dibangun di atas [MediaWiki](https://www.mediawiki.org/), [Semantic MediaWiki](https://www.semantic-mediawiki.org/), [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms), [ONNX Runtime](https://onnxruntime.ai/), korpus NusaX karya Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya, dan rekan-rekan, serta LoraxBench karya Alham Fikri Aji dan Trevor Cohn, yang dibangun di atas IndoNLI karya Rahmad Mahendra dan rekan-rekan.

Dikelola oleh Raul Ilma Rajasa ([@raulilma](https://github.com/raulilma)).
