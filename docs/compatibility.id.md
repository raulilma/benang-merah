# Daftar periksa untuk wiki tuan rumah

[English](compatibility.md)

Benang Merah dimaksudkan untuk berjalan di dalam wiki yang sudah dipakai sebuah komunitas, tetapi bisa tidaknya bergantung pada wiki itu: rilis MediaWiki-nya, ekstensinya, siapa yang bisa bekerja di servernya, dan di mana sebuah program Python kecil bisa dijalankan. Halaman ini untuk diisi bersama tuan rumah dalam sekali duduk. Tabelnya adalah daftar periksanya. Catatan di bawahnya menjelaskan, untuk setiap baris, kenapa itu penting, apa yang terjadi tanpanya, dan jalan keluarnya bila ada. Setiap fakta di sini berasal dari dokumen proyek sendiri, kebanyakan dari [README ekstensi](../mediawiki/README.md) dan [README mesin](../engine/README.md), yang ditautkan di tempat fakta itu dipakai. Keduanya, juga evaluasinya, berbahasa Inggris.

## Daftar periksa

| | Tanyakan kepada tuan rumah | Cocok tanpa perubahan | Jawaban |
|---|---|---|---|
| 1 | Rilis MediaWiki dan versi PHP mana yang dipakai wiki ini, dan apakah rilis itu masih mendapat perbaikan keamanan? | MediaWiki 1.43, PHP 8.1 atau yang lebih baru | |
| 2 | Apakah kolom-kolom usulan disimpan dengan Semantic MediaWiki, dengan Cargo, atau tanpa keduanya? | Semantic MediaWiki | |
| 3 | Bagaimana anak muda menulis usulannya: dengan Page Forms, formulir lain, atau lewat editor? | Cara apa pun yang membuat setiap usulan punya halaman sendiri | |
| 4 | Apakah suntingan ditinjau dulu sebelum dilihat pembaca, dengan FlaggedRevs atau Approved Revs? | Keduanya cocok: tanpa peninjauan, atau dengan salah satunya | |
| 5 | Siapa yang bisa memasang ekstensi dan menjalankan skrip pemeliharaan di server wiki? | Orang yang sudah ditunjuk, untuk setiap Wikithon | |
| 6 | Di mana mesinnya bisa berjalan: di server wiki, atau di komputer lain yang dikelola tuan rumah sendiri? | Komputer yang dikelola tuan rumah sendiri, dengan uv, dan Python 3.13, yang diunduh uv bila komputernya belum punya | |
| 7 | Berapa memori dan ruang disk yang masih kosong di sana? | Memori 1 GB selama mesin berjalan, dan ruang disk 0,6 GB (`e5-small-fp32`: memori lebih dari 1 GB, dan ruang disk 0,9 GB) | |
| 8 | Bisakah komputer itu tersambung ke internet sekali saja, atau salinan modelnya akan dibawa masuk? | Keduanya bisa | |
| 9 | Mode persetujuan mana yang cocok untuk Wikithon ini, dan siapa yang menulis teks persetujuannya? | *Opt-in*, dengan teks dari tuan rumah dan panel anak muda | |
| 10 | Berapa banyak usulan yang masuk dalam satu Wikithon? | Sampai 1.000 untuk mesin dan 3.000 untuk wiki, sejauh yang sudah diukur | |
| 11 | Apakah setiap penulis menulis dengan akunnya sendiri, sambil masuk log? | Ya | |

## Catatan

### 1. Rilis MediaWiki dan masa dukungannya

- **Kenapa penting.** Ekstensi ini membutuhkan MediaWiki 1.43 atau yang lebih baru dan PHP 8.1 atau yang lebih baru (8.3 di MediaWiki 1.47, yang memang membutuhkannya). CI menguji kedua rilis dukungan jangka panjang: 1.43, yang mendapat dukungan keamanan sampai Desember 2027, dan 1.47, yang dirilis 30 November 2026 ([versi yang diuji](../mediawiki/README.md#tested-versions)). Rilis yang tidak lagi mendapat perbaikan keamanan adalah risiko tersendiri di wiki tempat anak muda menulis.
- **Tanpanya.** MediaWiki tidak mau memuat ekstensi ini di rilis yang lebih lama daripada 1.43. Rilis di antara 1.43 dan 1.47 tidak diuji. Di 1.47 semuanya berjalan kecuali ekspor, dan `Special:BenangMerah` menautkan usulan alih-alih mengutipnya, karena Semantic MediaWiki belum mendukung 1.47 (catatan 2). Jadi, wiki yang ingin mendapat kelompok dari mesin tetap di 1.43 untuk sementara.
- **Jalan keluar.** Naik versi ke 1.43, direncanakan bersama tim wiki dan dicoba di salinan staging lebih dulu, seperti yang direncanakan [peta jalan](roadmap.id.md#risiko). Kenaikan versi itu juga mengembalikan wiki ke masa dukungan keamanan.

### 2. Semantic MediaWiki atau Cargo

- **Kenapa penting.** `exportResponses.php` mencari usulan-usulan sebuah Wikithon dengan kueri Semantic MediaWiki dan membaca setiap kolomnya dari sebuah properti ([pemetaan](../mediawiki/README.md#mapping-onto-a-semantic-mediawiki-and-page-forms-wiki)). `Special:BenangMerah` membaca kata-kata yang dikutipnya dengan cara yang sama, setiap kali halaman itu dibuka. Keduanya diuji dengan Semantic MediaWiki 7.4.1 di MediaWiki 1.43.
- **Tanpanya.** Ekspor berhenti dengan pesan bahwa Semantic MediaWiki dibutuhkan, dan tidak menulis apa pun, jadi mesin tidak punya apa-apa untuk dikelompokkan. `Special:BenangMerah` menautkan setiap usulan alih-alih mengutipnya. Hasil tetap bisa diimpor dan dikurasi, dan persetujuan serta `{{#benangmerah:}}` tetap berjalan. Rentang usia tidak bisa dibaca, jadi secara bawaan setiap usulan memerlukan catatan kurator bahwa orang tua atau wali setuju ([catatan wali](runbook.id.md#catatan-wali)). Benang Merah tidak membaca tabel Cargo, jadi wiki yang hanya memakai Cargo sama posisinya dengan wiki yang tidak memakai keduanya.
- **Jalan keluar.** Pasang Semantic MediaWiki di 1.43 dan simpan setiap kolom usulan sebagai properti, seperti dijelaskan di bagian pemetaan: templat yang sudah ada tetap memakai kolomnya dan mendapat panggilan `#set`, seperti templat wiki pengembangan. Belum ada ekspor tanpa Semantic MediaWiki. Berkas yang ditulis dengan cara lain harus mengikuti [format data](data-format.md) (bahasa Inggris) dan harus menyisihkan sendiri setiap usulan yang persetujuannya tidak dihitung (catatan 9), hal yang sekarang dikerjakan `exportResponses.php`.

### 3. Page Forms

- **Kenapa penting.** Formulir adalah cara termudah bagi anak muda untuk mengisi setiap kolom usulan, termasuk jawaban atas pertanyaan persetujuan (catatan 9). Wiki pengembangan memakai Page Forms 6.0.11 untuk menulis usulan.
- **Tanpanya.** Tidak ada bagian Benang Merah yang membutuhkan Page Forms. Ekspor membaca properti halaman usulan, bagaimanapun properti itu disimpan. Halaman usulan adalah halaman di ruang nama yang disebut di `$wgBenangMerahProposalNamespaces`, secara bawaan ruang nama utama; usulan yang disimpan di tempat lain, misalnya di halaman pengguna, tidak dibaca ([konfigurasi](../mediawiki/README.md#wgbenangmerahproposalnamespaces)).
- **Jalan keluar.** Penulis mengisi kolom-kolom templat usulan lewat editor, termasuk jawaban persetujuannya.

### 4. FlaggedRevs atau Approved Revs

- **Kenapa penting.** Wiki tempat orang di bawah 18 tahun menulis bisa saja meninjau suntingan sebelum pembaca melihatnya. Kalau begitu, kata-kata yang dikelompokkan dan dikutip Benang Merah semestinya yang sudah ditinjau.
- **Tanpanya.** Tidak ada yang berubah: Benang Merah tidak membutuhkan keduanya. Kalau salah satunya terpasang, usulan di halaman yang ditinjaunya dibaca dari revisi yang diterima peninjau, baik kata-katanya maupun persetujuannya. Selama ada suntingan yang menunggu tinjauan, usulan itu tetap diekspor dan dikutip dengan kata-kata yang sudah diterima, dan laporan ekspor menghitung berapa banyak yang begitu; begitu peninjau menerima suntingan itu, ekspor langsung memakai kata-kata barunya, dan tampilan mengutipnya setelah putaran berikutnya memeriksanya, sambil menautkan usulan itu sampai saat itu. Usulan yang belum pernah diterima peninjau tidak ikut diekspor tetapi dihitung, dan tampil sebagai ditarik di `Special:BenangMerah`; suntingan yang menjawab "tidak" langsung berlaku, tanpa menunggu peninjau ([privasi](../mediawiki/README.md#privacy)). CI memeriksanya dengan Approved Revs 2.4.2; FlaggedRevs diperiksa [secara manual](../mediawiki/README.md#reviewed-revisions-with-flaggedrevs).
- **Jalan keluar.** Tidak perlu. Benang Merah membaca revisi yang diterima itu sendiri, jadi tidak ada yang perlu dibangun ulang setelah peninjau menerima sebuah suntingan.

### 5. Memasang ekstensi dan menjalankan skrip pemeliharaan

- **Kenapa penting.** Memasang ekstensi berarti menaruh foldernya di `extensions/` dan menambah satu baris di `LocalSettings.php`, lalu menjalankan `update.php`, yang membuat ketiga tabelnya, dan `recordConsentAnswers.php` sekali ([pemasangan](../mediawiki/README.md#install)). Setiap Wikithon lalu membutuhkan dua skrip pemeliharaan yang dijalankan di server wiki: `exportResponses.php` sebelum pengelompokan dan `importClusters.php` sesudahnya ([cara memakai](../mediawiki/README.md#using-it)). Satu perintah, `round.sh`, menjalankan keduanya dengan mesin di antaranya, dengan tangan atau setiap malam, dan [panduan menjalankannya](runbook.id.md) menuntun tim wiki langkah demi langkah. Bila usulan disimpan di ruang nama sendiri, `rebuildData` dari Semantic MediaWiki juga dijalankan sekali. Hasil memakai nomor ruang nama 2440 dan 2441, dan wiki yang sudah memakai nomor itu memilih nomor lain ([ruang nama](../mediawiki/README.md#namespace)).
- **Tanpanya.** Ekstensi tidak bisa dipasang, dan tidak ada usulan yang bisa diekspor. Kurator tidak pernah perlu menyentuh server: pekerjaan mereka ada di `Special:BenangMerah`.
- **Jalan keluar.** Tidak ada di Benang Merah. Wiki yang layanan hostingnya tidak mengizinkan komunitas menambah ekstensi atau menjalankan skrip harus memintanya kepada pengelola hosting itu.

### 6. Tempat mesin berjalan

- **Kenapa penting.** Mesin Benang Merah adalah program Python, dipasang dengan uv, yang hanya berjalan saat sebuah Wikithon dikelompokkan: membaca `responses.jsonl`, menulis `clusters.json`, lalu berhenti ([pemasangan](../engine/README.md#install)). Berkas ekspor memuat kata-kata setiap usulan di dalamnya, dan [prinsip-prinsip](principles.id.md#4-tetap-di-rumah-sendiri) proyek ini menjaga pemrosesan tetap di server milik organisasi sendiri, tanpa layanan AI pihak ketiga. Dengan model bawaan, setiap komputer memberi hasil yang persis sama, bita demi bita, setiap kali dijalankan, tetapi jenis CPU lain bisa menempatkan usulan yang berada di dekat ambang secara berbeda: 7 dari 67 usulan sintetis, dan sampai 483 dari 992 di satu set uji yang padat ([hasil di CPU lain](../engine/README.md#results-on-other-cpus)). Jadi, sebaiknya tetap memakai satu komputer.
- **Tanpanya.** Paket hosting yang menjalankan PHP tetapi tidak menjalankan Python bisa menampung wikinya, bukan mesinnya.
- **Jalan keluar.** Jalankan mesin di komputer lain yang dikelola tuan rumah sendiri. Hanya `responses.jsonl` dan pertanyaannya, `wikithon.json`, yang dibawa ke sana, dan `clusters.json` dibawa kembali. Pindahkan berkas ekspor dengan cara tuan rumah memindahkan berkas pribadi lainnya, dan hapus setelah mesin selesai. `round.sh` membutuhkan mesin di server wiki, jadi dengan cara ini ketiga langkahnya dijalankan dengan tangan. Tuan rumah yang tidak bisa tetap memakai satu komputer, atau ingin siapa pun bisa memeriksa hasilnya di komputer sendiri, bisa memilih berkas presisi penuh dari model yang sama: `--model e5-small-fp32`, atau `MODEL=e5-small-fp32` di pengaturan `round.sh`. Berkas itu memberi kelompok yang sama di keempat jenis CPU yang diukur, dengan unduhan 487 MB alih-alih 135 MB, memori puncak 956 sampai 983 MB alih-alih 534 sampai 617 MB di Linux, dan waktu sekitar dua kali lipat ([kelompok yang sama di CPU mana pun](../engine/README.md#the-same-groups-on-any-cpu)). Pilihlah sebelum putaran pertama: berganti berkas mengubah kelompoknya sekali.

### 7. Memori dan ruang disk

- **Kenapa penting.** Dengan model bawaan, satu kali jalan penuh memakai memori puncak 534 sampai 826 MB di setiap komputer yang diukur: paling banyak 617 MB di Linux, dan lebih banyak di macOS, yang menghitung memori dengan cara lain. Anggaran evaluasi untuk server kecil adalah kurang dari 1 GB ([server terkecil](#server-terkecil-untuk-mesin)). Berkas presisi penuh dari catatan 6 mencapai puncak 956 sampai 983 MB di Linux, terlalu dekat dengan 1 GB untuk muat dalam anggaran itu. Memori itu hanya dibutuhkan selama mesin berjalan, yang berlangsung beberapa detik. Di disk, model bawaan memakan 135 MB, atau 487 MB untuk `e5-small-fp32`. Lingkungan Python yang dipasang menurut panduan menjalankannya, tanpa alat pengembangan mesin, memakan 289 MB di Linux x86_64 dan 281 MB di arm64, Python yang diunduh uv bila server belum punya 3.13 memakan 105 MB atau 88 MB lagi, uv 39 MB atau 33 MB, dan kodenya 28 MB: totalnya sekitar 0,6 GB dengan model bawaan ([server terkecil](#server-terkecil-untuk-mesin) menjelaskan cara mengukurnya). Selama pemasangan, cache uv di folder pribadi akun yang memasangnya menyimpan paket yang sama. Bila cache itu ada di disk yang sama dengan `/opt/benang-merah`, uv menautkan berkasnya, sehingga hanya bertambah sekitar 5 MB; bila di disk lain, uv menyalinnya, sehingga bertambah kira-kira sebesar lingkungan itu sampai `uv cache clean` dijalankan.
- **Tanpanya.** Yang lebih kecil daripada itu belum pernah diukur.
- **Jalan keluar.** Jalankan mesin di komputer lain yang dikelola tuan rumah sendiri (catatan 6).

### 8. Internet sekali, atau salinan luring

- **Kenapa penting.** Saat pertama dijalankan, mesin mengunduh model bawaan, 135 MB (`e5-small-fp32`: 487 MB), dari Hugging Face. Modelnya dikunci pada satu commit dan dicocokkan dengan SHA-256-nya ([berkas model](../engine/README.md#model-files)). `uv sync` juga mengunduh paket-paket Python mesin sekali. Di luar unduhan itu, mesin tidak memakai jaringan dan tidak mengirim telemetri, termasuk telemetri ONNX Runtime sendiri, yang dimatikannya. Ekstensi tidak memuat apa pun dari luar wiki.
- **Tanpanya.** Mesin yang tidak bisa mendapatkan modelnya berhenti dengan kode keluar 3 dan satu baris yang menjelaskan apa yang salah dan apa yang perlu dilakukan.
- **Jalan keluar.** Unduh modelnya di komputer lain dengan `uv run benang-merah models --fetch e5-small` (atau `e5-small-fp32`), salin folder modelnya (hasil unduhan disimpan sebagai `Xenova--multilingual-e5-small` di dalam folder cache-nya), arahkan `BENANG_MERAH_CACHE` ke folder yang memuatnya, dan pasang `BENANG_MERAH_OFFLINE=1` supaya mesin tidak pernah mencoba memakai jaringan. Berkas yang disalin dicocokkan dengan SHA-256-nya saat pertama kali dipakai. `HF_ENDPOINT` mengambil unduhan dari mirror sebagai gantinya. Dengan `round.sh`, `--fetch-model` mengunduh modelnya lebih dulu, dan `OFFLINE=yes` menjaga setiap putaran tidak memakai jaringan ([panduan](runbook.id.md#6-unduh-modelnya-sekali)). Repositori ini belum punya cara memasang paket Python tanpa internet.

### 9. Mode persetujuan dan teks persetujuan

- **Kenapa penting.** Benang Merah hanya memakai usulan yang punya persetujuan ([privasi](../mediawiki/README.md#privacy)). Dalam mode *opt-in*, yang menjadi bawaan, persetujuan berarti "ya" dari penulisnya sendiri, yang ia simpan dalam suntingannya sendiri, atau yang ia berikan di luar wiki, misalnya di atas kertas, lalu dicatat kurator di `Special:BenangMerahConsent`. Secara bawaan, penulis yang belum 18 tahun, atau yang tidak mengisi rentang usia, juga memerlukan catatan kurator bahwa orang tua atau wali setuju, yang melengkapi "ya" dari dirinya sendiri dan tidak pernah menggantikannya ([catatan wali](runbook.id.md#catatan-wali)). Jawaban "tidak" selalu menang. Mode *opt-out* hanya untuk Wikithon yang semua penulisnya dewasa dan sudah tahu sebelum menulis bahwa kata-kata mereka dikelompokkan dan dikutip kecuali mereka menyatakan tidak ([mode persetujuan](../mediawiki/README.md#wgbenangmerahconsentmode)). Teks persetujuan ditulis oleh tuan rumah dan panel anak muda, dalam bahasa Indonesia dan bahasa daerah ([prinsip 7](principles.id.md#7-persetujuan-dan-hak-untuk-tidak-diikutkan)). Kalimat di wiki pengembangan hanyalah pengganti sementara, yang ditandai sebagai rancangan.
- **Tanpanya.** Tanpa pertanyaan persetujuan, tidak ada penulis yang bisa menyatakan "ya", jadi mode *opt-in* hanya memakai usulan yang persetujuannya dicatat kurator. Kategori persetujuan atau kategori pilihan keluar yang belum punya halaman, atau mode yang tidak dikenal ekstensi, menghentikan ekspor dan membuat semua usulan tidak ditampilkan di `Special:BenangMerah`, dengan pesan galat yang menyebut pengaturannya.
- **Jalan keluar.** Untuk usulan yang ditulis sebelum pertanyaan itu ada, penulisnya menambahkan "ya" dalam suntingannya sendiri, atau kurator mencatat persetujuan yang diberikan di luar wiki. Halaman yang diketikkan orang lain, misalnya guru, juga membutuhkan catatan kurator, karena penulisnya adalah akun yang membuat halaman itu (catatan 11). Lindungi templatnya, supaya hanya pengurus yang bisa mengubah jawaban mana yang menambahkan kategori mana.

### 10. Banyaknya usulan

- **Kenapa penting.** Satu hasil adalah satu halaman wiki, sekitar 460 sampai 840 bita per usulan, dan MediaWiki membatasi ukuran halaman dengan `$wgMaxArticleSize`, bawaannya 2 MiB: cukup untuk kira-kira 2.500 sampai 4.600 usulan ([mengimpor hasil](../mediawiki/README.md#3-import-the-result)). Ekspor membaca paling banyak `$smwgQMaxLimit` usulan dalam sekali jalan, bawaannya 10.000. Tampilan wiki sudah diukur sampai 3.000 usulan dan menampilkan daftar panjang 50 butir per halaman, termasuk daftar usulan bertanda dan tabel kelompok di halaman hasil sejak [#137](https://github.com/raulilma/benang-merah/pull/137), dan sejak [#217](https://github.com/raulilma/benang-merah/pull/217), daftar hasil memuat lebih sedikit hasil per halaman bila hasilnya besar ([diukur pada skala besar](../mediawiki/README.md#measured-at-scale)). Mesin sudah diukur sampai 1.000 usulan.
- **Tanpanya.** Hasil yang melewati batas ditolak, bahkan dengan `--force`, dan tidak ada yang disimpan; skripnya menyebut berapa besar hasil itu dan berapa batasnya. Bila usulannya lebih banyak daripada `$smwgQMaxLimit`, ekspor memberi tahu.
- **Jalan keluar.** Naikkan `$wgMaxArticleSize`, yang berlaku untuk setiap halaman wiki, atau `$smwgQMaxLimit`.

### 11. Akun penulis sendiri

- **Kenapa penting.** Dalam mode *opt-in*, "ya" dari penulis hanya dihitung bila disimpan oleh akun yang membuat halaman usulannya ([privasi](../mediawiki/README.md#privacy)). "Ya" yang disimpan tanpa masuk log tidak dihitung, karena alamat IP yang dipakai bersama di sebuah sekolah tidak menunjukkan siapa yang menulis, begitu pula "ya" yang disimpan dengan akun sementara, yang melekat pada peramban yang bisa dipakai bersama oleh satu kelas. Untuk halaman yang diketikkan orang lain bagi seorang penulis, misalnya oleh guru, penulisnya adalah orang yang mengetikkannya. Jadi, jawaban baris ini menentukan seberapa banyak persetujuan yang dicatat kurator dengan tangan.
- **Tanpanya.** Usulan yang "ya"-nya tidak dihitung baru dipakai setelah kurator mencatat di `Special:BenangMerahConsent`, dengan alasan, bahwa penulisnya memberi persetujuan di luar wiki, misalnya di atas kertas. Sampai saat itu, usulan tersebut tidak ikut diekspor dan tidak muncul di tampilan mana pun.
- **Jalan keluar.** Kumpulkan "ya" setiap penulis dengan cara yang dimungkinkan proses tuan rumah sendiri, misalnya di atas kertas, lalu minta kurator mencatatnya: formulir itu menerima sampai 100 halaman sekaligus, satu per baris, seperti untuk satu kelas yang formulirnya kembali bersamaan. Catatan ini melengkapi catatan bahwa orang tua atau wali setuju, atau bahwa penulisnya berusia 18 tahun ke atas, yang secara bawaan juga dibutuhkan setiap usulan, di formulir yang sama ([catatan wali](runbook.id.md#catatan-wali)). Akun termasuk [keputusan tuan rumah dan panel anak muda](before-real-data.id.md#keputusan-tuan-rumah-dan-panel-anak-muda) sebelum usulan asli.

## Server terkecil untuk mesin

Mesin ini belum pernah dijalankan di server kecil khusus. Berikut pengukuran yang sudah diterbitkan untuk menakar server seperti itu:

| | Yang dibutuhkan | Yang diukur |
|---|---|---|
| Prosesor | Dua *thread* CPU, tanpa GPU | Setiap pengukuran memakai 2 *thread*: di Apple M3 Pro (arm64), di runner x86_64 GitHub dengan CPU AMD EPYC dan Intel Xeon, dan di runner Apple M1 dan Linux arm64 GitHub ([kecepatan dan memori](../engine/README.md#speed-and-memory), [di x86](../engine/README.md#on-x86), [kelompok yang sama di CPU mana pun](../engine/README.md#the-same-groups-on-any-cpu)) |
| Memori | Memori kosong 1 GB selama mesin berjalan | Dengan model bawaan, puncak 534 sampai 617 MB di Linux dan 626 sampai 826 MB di macOS untuk satu kali jalan penuh, dengan 72 atau 1.000 usulan. [Evaluasi](evaluation.md#choosing-the-default-model) menetapkan kurang dari 1 GB sebagai anggaran untuk server dengan 2 vCPU |
| Disk | Sekitar 0,6 GB: 135 MB untuk model bawaan, 281 sampai 289 MB untuk lingkungan Python, sampai 105 MB untuk Python milik uv, sampai 39 MB untuk uv, dan 28 MB untuk kodenya | Ukuran unduhan model ([model embedding](../engine/README.md#embedding-models)). Sisanya diukur pada 22 Desember 2026, di runner GitHub ubuntu-24.04 (x86_64) dan ubuntu-24.04-arm (arm64), dengan cara pemasangan di [panduan menjalankannya](runbook.id.md#3-pasang-mesinnya), `uv sync --locked --no-dev --python 3.13`, memakai uv 0.14.0, Python 3.13.18, dan berkas lock versi 0.2.0. Tanpa `--no-dev`, lingkungan itu juga memuat alat pengembangan mesin, yang menambah 95 sampai 109 MB ([engine-size.yml](../.github/workflows/engine-size.yml), yang mengukur ulang setiap kali berkas lock itu berubah) |
| Perangkat lunak | uv, dan Python 3.13, yang diunduh uv bila server belum punya | [Pemasangan](../engine/README.md#install), dan [langkah 3 pemasangan](runbook.id.md#3-pasang-mesinnya) di panduan menjalankannya |
| Waktu | Hitungan detik | Dengan model bawaan, 1.000 usulan dalam 4,0 sampai 12,5 detik di runner x86, 12,6 sampai 12,8 detik di runner Arm, dan 7,6 sampai 13,0 detik di Apple silicon; 72 usulan sintetis dalam 0,9 sampai 2,5 detik |

Jadi, pengukuran ini mengarah ke server dengan 2 vCPU dan memori kosong 1 GB untuk mesin, atau lebih dari itu untuk `e5-small-fp32` (catatan 6), yang mencapai puncak sampai 983 MB di Linux. Yang belum tercakup:

- **Server kecil khusus.** Mac itu dipakai bersamaan untuk pekerjaan lain, dan runner cloud bersama bukan server kecil, jadi anggap angka waktunya sebagai perkiraan kasar.
- **Lebih dari 1.000 usulan.** Belum ada masukan yang lebih besar yang diukur, dan 1.000 usulan itu disusun ulang dari kalimat-kalimat usulan sintetis.
- **Usulan panjang.** Memori bertambah seiring panjang teks. Evaluasi mengukurnya untuk modelnya saja: 100 paragraf yang masing-masing sekitar 360 token, satu per satu, mencapai puncak 681 MB ([biaya](evaluation.md#cost)).

Uji yang sebenarnya adalah saat mesin pertama kali dijalankan di komputer tuan rumah sendiri, dan `generator.settings.machine` dalam hasilnya mencatat CPU yang dipakai. Di server wiki, ekstensi ini tidak menambah layanan sendiri, tetapi menambah tiga tabel basis data kecil: `benangmerah_answer` mencatat jawaban setiap revisi halaman usulan saat disimpan, `benangmerah_screening` menyimpan alasan tanda dari mesin untuk kurator, dan `benangmerah_reading` memberi tahu kotak bacaan hasil mana yang menyebut sebuah usulan, dan memberi tahu tampilan hasil mana yang perlu dihitung ulang saat halaman sebuah usulan berubah. Melepas ekstensinya ikut menghapus ketiganya, bersama semua yang disimpannya ([menghapus semuanya](runbook.id.md#menghapus-semuanya)).

## Membaca jawabannya

- Baris 1, 2, dan 5 menentukan apakah wiki bisa menjalankan ekstensinya, dan baris 6, 7, dan 8 apakah tuan rumah bisa menjalankan mesinnya di komputer miliknya sendiri.
- Baris 9 dan 11 diselesaikan sebelum usulan asli mana pun diekspor, karena baris 11 menentukan seberapa banyak persetujuan yang dicatat kurator dengan tangan. Uji coba pertama di Wikithon sungguhan menunggu sampai tuan rumah menyetujuinya dan panel anak muda meninjau teks persetujuan dan pilihan keluar ([tata kelola](../GOVERNANCE.id.md#yang-berlaku-sekarang-selama-panel-belum-ada)).
- Setelah semua baris cocok, [Sebelum usulan asli](before-real-data.id.md) adalah daftar periksa sebelum putaran pertama dengan usulan asli: keputusan tuan rumah dan panel anak muda, pengaturan yang aman, apa yang perlu dilindungi, dan cara menjalankan putaran.
- Baris yang belum cocok, dan tidak punya jalan keluar yang bisa diterima tuan rumah, layak dijadikan issue di repositori ini.

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
