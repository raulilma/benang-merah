# Benang Merah

**Menemukan benang merah dari tulisan anak muda, lintas bahasa daerah di Indonesia, langsung di wiki yang sudah mereka pakai.**

[![checks](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml/badge.svg)](https://github.com/raulilma/benang-merah/actions/workflows/checks.yml)

[English](README.md)

> **Status: prototipe awal, dimulai Desember 2026.** Ini proyek open source independen, tidak berafiliasi dengan dan tidak didukung oleh wiki, organisasi, atau penyandang dana mana pun yang disebut di sini. Repositori ini tidak memuat jawaban asli dari anak muda: pengujian dan demo memakai dataset sintetis yang ditulis khusus untuk proyek ini, dan evaluasinya memakai korpus riset berlisensi terbuka.

## Kenapa

Beberapa wiki komunitas di Indonesia mengadakan *Wikithon*: satu pertanyaan tentang isu publik diajukan, lalu anak muda menjawabnya secara tertulis dalam bahasa daerah seperti bahasa Bali, Banjar, Bugis, Jawa, atau Sasak, sering kali berdampingan dengan bahasa Indonesia dan Inggris. Satu pertanyaan bisa mendapat ratusan jawaban.

Membaca semuanya satu per satu butuh waktu lama, jadi biasanya dipilih sejumlah kecil jawaban terbaik, lalu poin pentingnya dirangkum menjadi policy brief. Cara ini berjalan, tetapi ada dua hal yang mudah hilang:

1. **Kepedulian bersama.** Gagasan yang diangkat empat puluh anak muda dengan kata dan bahasa yang berbeda bisa terlihat lebih kecil daripada satu jawaban pemenang yang ditulis dengan baik.
2. **Suara berbahasa daerah.** Jawaban yang hanya ditulis dalam bahasa daerah dibaca lebih sedikit orang daripada jawaban berbahasa Indonesia, sehingga lebih mudah terlewat.

Benang Merah membantu orang yang membaca jawaban-jawaban ini melihat gambaran utuhnya: gagasan mana yang muncul berulang kali, berapa banyak orang yang mengangkatnya, dalam bahasa apa saja, dan suara mana yang berdiri sendiri.

## Yang dilakukan

- **Mengelompokkan jawaban berdasarkan gagasan, lintas bahasa.** Model multibahasa yang kecil, berjalan di server CPU biasa, menempatkan jawaban yang bermakna sama secara berdekatan walaupun ditulis dalam bahasa berbeda.
- **Menjaga setiap suara.** Jawaban yang tidak masuk kelompok mana pun ditampilkan sebagai suara unik. Tidak ada yang dibuang.
- **Kata-kata asli lebih dulu.** Alat bantu baca, entah teks penulis sendiri dalam bahasa lain atau glosa per kata dari kamus komunitas, selalu diberi label dan tidak pernah disajikan sebagai kata-kata penulis.
- **Menandai entri yang perlu dicek manusia.** Jawaban kosong, terlalu pendek, judul templat, duplikat, dan teks yang masuk ke kolom bahasa yang salah diberi tanda, bukan dihapus.
- **Keputusan tetap di tangan manusia, di dalam wiki.** Kurator mengganti nama kelompok, mengonfirmasi atau menggabungkan kelompok, menandai prioritas, dan menambah catatan. Setiap tindakan adalah suntingan wiki biasa, jadi punya riwayat dan bisa dibatalkan.

## Cara kerja

```mermaid
flowchart LR
    A["Jawaban Wikithon<br/>(Semantic MediaWiki)"] -->|exportResponses.php| B["responses.jsonl"]
    B --> C["Mesin<br/>(Python, ONNX di CPU)"]
    C --> D["clusters.json"]
    D -->|importClusters.php| E["Halaman BenangMerah:<br/>(JSON, dengan riwayat)"]
    E --> F["Special:BenangMerah<br/>(tampilan kurator)"]
    E --> G["{{#benangmerah:}}<br/>(di halaman isu)"]
```

1. Skrip pemeliharaan membaca jawaban untuk satu Wikithon lewat Semantic MediaWiki dan menuliskannya sebagai JSON Lines ([format](docs/data-format.md)).
2. Mesin mengubah setiap jawaban menjadi vektor dengan model multibahasa terkuantisasi, mengelompokkan jawaban berdasarkan makna, memilih jawaban yang mewakili tiap kelompok, mengusulkan label dari kata-kata penulis sendiri, dan menandai entri yang perlu dicek.
3. Hasilnya disimpan di wiki sebagai halaman JSON, sehingga setiap perubahan punya riwayat.
4. Kurator meninjau kelompok di `Special:BenangMerah`. Kelompok prioritas bisa disematkan di halaman yang memantau isu tersebut.

Perbandingan dengan Pol.is, Talk to the City, sensemaking tools dari Jigsaw, dan Decidim ada di [docs/related-work.md](docs/related-work.md) (bahasa Inggris).

## Prinsip

- **Lokal dan privat.** Pemrosesan berjalan di server milik organisasi sendiri. Tidak ada layanan AI pihak ketiga yang melihat jawaban.
- **Kata-kata asli lebih dulu.** Terjemahan dan glosa adalah alat bantu baca, selalu diberi label.
- **Manusia yang memutuskan.** Alat ini mengusulkan, kurator yang memutuskan. Setiap tindakan bisa dibatalkan.
- **Gagasan, bukan orang.** Alat ini mengelompokkan gagasan. Alat ini tidak memberi skor, memeringkat, atau memprofilkan siapa pun. Rentang usia dan sekolah tidak pernah masuk ke hasil.
- **Kecil dan murah.** Berjalan di droplet CPU dengan memori beberapa GB. Tanpa GPU.

Teks lengkapnya ada di [docs/principles.id.md](docs/principles.id.md).

## Isi repositori

| Lokasi | Isi | Pelacakan |
|---|---|---|
| [`schema/`](schema/) | JSON Schema untuk masukan dan hasil | |
| `engine/` | Mesin pengelompokan dan alat baris perintah (Python) | [#1](https://github.com/raulilma/benang-merah/issues/1) |
| [`eval/`](eval/) | Evaluasi lintas bahasa dengan NusaX, waktu proses di CPU ([temuan, dalam bahasa Inggris](docs/evaluation.md)) | [#2](https://github.com/raulilma/benang-merah/issues/2) |
| `mediawiki/` | Ekstensi MediaWiki dan wiki pengembangan | [#3](https://github.com/raulilma/benang-merah/issues/3) |
| `site/` | Situs demo publik | [#4](https://github.com/raulilma/benang-merah/issues/4) |
| `data/synthetic/` | Wikithon sintetis untuk pengujian dan demo | [#5](https://github.com/raulilma/benang-merah/issues/5) |
| `docs/` | Format data, prinsip, peta jalan, evaluasi | [#6](https://github.com/raulilma/benang-merah/issues/6), [#7](https://github.com/raulilma/benang-merah/issues/7) |

## Data

- **Tidak ada jawaban asli di sini.** Tulisan anak muda tidak diterbitkan ulang di repositori ini, di pengujian, maupun di demo.
- **Wikithon sintetis.** Pengujian dan demo memakai jawaban rekaan yang ditandai sintetis di setiap berkas.
- **NusaX** ([Winata dkk., 2023](https://aclanthology.org/2023.eacl-main.57/)) menyediakan kalimat yang sama dalam bahasa Indonesia, Inggris, dan sepuluh bahasa daerah. Korpus ini dipakai untuk mengukur apakah gagasan yang sama, ditulis dalam bahasa berbeda, masuk ke kelompok yang sama.

## Langkah berikutnya

Rencana dua belas bulan ke depan, termasuk siapa yang memutuskan apa, ada di [docs/roadmap.id.md](docs/roadmap.id.md). Langkah pertamanya adalah membawa prototipe ini ke hadapan kontributor muda, fasilitator, dan juri, lalu membiarkan mereka membentuknya ulang.

## Lisensi

- Kode: [Apache License 2.0](LICENSE).
- Ekstensi MediaWiki di `mediawiki/`: [GPL 2.0 atau lebih baru](LICENSES/GPL-2.0-or-later.txt), seperti MediaWiki sendiri.
- Dokumentasi dan dataset sintetis: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).
- Data turunan NusaX mengikuti lisensi NusaX, dengan atribusi.

## Ucapan terima kasih

Benang Merah dibangun di atas [MediaWiki](https://www.mediawiki.org/), [Semantic MediaWiki](https://www.semantic-mediawiki.org/), [Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms), [ONNX Runtime](https://onnxruntime.ai/), serta korpus NusaX karya Genta Indra Winata, Alham Fikri Aji, Samuel Cahyawijaya, dan rekan-rekan.

Dikelola oleh Raul Ilma Rajasa ([@raulilma](https://github.com/raulilma)).
