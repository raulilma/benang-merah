# Berkontribusi ke Benang Merah

[English](CONTRIBUTING.md)

Terima kasih sudah mau membantu. Benang Merah masih kecil dan muda, jadi kontribusi yang paling berguna saat ini adalah pertanyaan, pembacaan yang teliti, dan masukan yang jujur, terutama dari orang yang menulis dalam bahasa daerah di Indonesia atau bekerja dengan bahasa-bahasa itu. Anda tidak perlu GitHub atau bahasa Inggris: lihat [Tanpa GitHub](#tanpa-github).

## Aturan dasar

1. **Jangan pernah menambahkan usulan kebijakan asli yang ditulis anak muda.** Tidak di issue, pengujian, fixture, tangkapan layar, atau contoh, dan juga tidak dalam bentuk parafrase. Pakai [`data/synthetic/`](data/synthetic/) atau tulis contoh baru yang jelas ditandai sintetis. Kalau Anda menemukan data pribadi asli di mana pun di repositori ini, laporkan secara privat (lihat [SECURITY.id.md](SECURITY.id.md), atau hubungi pengelola seperti dijelaskan di [Tanpa GitHub](#tanpa-github)), jangan lewat issue publik.
2. **Baca [prinsip](docs/principles.id.md) lebih dulu.** Batas amannya tetap. Selebihnya masih rancangan yang bisa diubah panel anak muda dan wiki tuan rumah, tetapi sampai mereka mengubahnya, perubahan yang memprofilkan orang, menyembunyikan usulan, mengirim teks ke layanan pihak ketiga, atau menyajikan teks buatan mesin sebagai kata-kata seseorang tidak akan digabungkan, seberguna apa pun kelihatannya. [GOVERNANCE.id.md](GOVERNANCE.id.md) menjelaskan siapa memutuskan apa.
3. **Bersikap baik.** Setiap orang yang ikut serta mengikuti [Kode Etik](CODE_OF_CONDUCT.id.md).

## Tanpa GitHub

Anda tidak perlu GitHub, atau bahasa Inggris, untuk membantu. Ahli bahasa dan orang-orang yang mengelola Wikithon tahu hal-hal yang tidak bisa dipelajari repositori ini dengan cara lain, dan sumbangan mereka dicatat atas nama mereka, sama seperti sumbangan kode.

Yang paling membantu:

- **Bahasa Anda.** Usulan sintetis yang ditulis seperti cara anak muda di daerah Anda menulis, rekaan dan bukan salinan dari Wikithon sungguhan; daftar pendek kata tugas sehari-hari yang sebaiknya dilewati mesin dalam bahasa Anda (mesin baru punya daftar untuk bahasa Indonesia, Jawa, dan Inggris, lihat [kata kunci dan label](engine/README.md#keywords-and-labels), bahasa Inggris); kata-kata dengan glosa bahasa Indonesia, seperti [daftar bahasa Jawa](data/synthetic/dictionary.tsv) di Wikithon sintetis.
- **Cara Wikithon sebenarnya berjalan.** Koreksi atas apa yang [diasumsikan README](README.id.md#kenapa): dalam bahasa apa saja usulan ditulis, berapa jumlahnya, dan bagaimana usulan dibaca lalu dirangkum menjadi policy brief.
- **Membaca.** Di mana label atau kata kunci sebuah kelompok tidak masuk akal dalam bahasa Anda, atau di mana dokumen berbahasa Indonesia kurang jelas atau terasa kaku.

Caranya:

1. Hubungi pengelola lewat kontak yang ada di [raulilma.com](https://raulilma.com), dalam bahasa Indonesia, Inggris, atau bahasa Anda sendiri. Pesan biasa atau dokumen sama-sama boleh, mana yang paling mudah bagi Anda.
2. Pengelola mengubah kiriman Anda menjadi pull request, memperlihatkan kepada Anda apa yang akan diterbitkan sebelum diterbitkan, dan meminta persetujuan Anda atas [lisensinya](#lisensi).
3. Nama Anda, atau nama yang Anda pilih, dicantumkan di pull request, di commit, dan di samping apa yang Anda buat, misalnya di README sebuah dataset atau daftar kata. Kalau Anda lebih suka tidak disebut namanya, katakan saja.

Untuk pekerjaan yang lebih besar yang diminta proyek ini dari Anda, misalnya satu set usulan sintetis dalam bahasa Anda, apa yang akan Anda kerjakan, bagaimana nama Anda dicantumkan, dan bayarannya, kalau ada, disepakati secara tertulis sebelum Anda mulai.

Kalau Anda belum berusia 18 tahun, bicarakan dulu dengan orang tua atau wali sebelum menulis, dan sertakan mereka dalam pesan Anda: pengelola akan membalas kepada Anda berdua. Berapa pun usia Anda, jangan pernah mengirim usulan asli, milik Anda sendiri maupun milik orang lain.

## Gaya penulisan

- Bahasa Inggris atau Indonesia yang sederhana dan hangat. Ejaan Inggris Britania untuk teks berbahasa Inggris (organisation, labelled).
- Tanpa tanda pisah em, tanda pisah en, atau tanda pisah lainnya, dan tanpa tanda hubung berspasi yang dipakai sebagai tanda pisah. Pakai koma, titik dua, tanda kurung, atau "sampai" untuk rentang. Tanda hubung di dalam kata majemuk atau kata ulang boleh.
- Kode bahasa mengikuti BCP 47: `id`, `en`, `jv`, `ban`, `bjn`, `bug`, `sas`, `mak`, dan seterusnya (lihat [docs/data-format.md](docs/data-format.md#language-codes), bahasa Inggris).

## Isi setiap folder

| Lokasi | Isi |
|---|---|
| [`engine/`](engine/) | Mesin pengelompokan dan alat baris perintah (Python, ONNX Runtime di CPU) |
| [`eval/`](eval/) | Evaluasi lintas bahasa dengan NusaX dan LoraxBench, dan waktu proses di CPU ([ringkasan temuan](docs/evaluation.id.md)) |
| [`mediawiki/`](mediawiki/) | Ekstensi MediaWiki dan wiki pengembangan |
| [`site/`](site/) | Situs demo publik |
| [`data/synthetic/`](data/synthetic/) | Wikithon sintetis untuk pengujian dan demo |
| [`schema/`](schema/) | JSON Schema untuk masukan dan hasil |
| [`docs/`](docs/) | [Format data](docs/data-format.md), [prinsip](docs/principles.id.md), [peta jalan](docs/roadmap.id.md), [catatan keputusan](docs/decisions/README.id.md), [evaluasi](docs/evaluation.id.md), [karya terkait](docs/related-work.id.md), [daftar periksa untuk wiki tuan rumah](docs/compatibility.id.md), [panduan menjalankan di wiki](docs/runbook.id.md), [panduan kurator](docs/curator-guide.id.md) |
| [`tools/`](tools/) | Pemeriksaan repositori, [pemeriksaan situs](tools/site-check/), dan skrip yang mengambil gambar situs demo di [README](README.id.md) |

## Pemeriksaan

Setiap bagian punya workflow sendiri, yang berjalan ketika sebuah pull request menyentuh bagian itu:

- `engine/`: lint, pemeriksaan tipe, dan pengujian di Python 3.11 dan 3.13;
- `eval/`: lint, pemeriksaan tipe, pengujian luring, dan checksum berkas NusaX;
- `mediawiki/`: pemeriksaan ekstensi di PHP 8.1 dan 8.3, lint skrip wiki pengembangan, dan di wiki pengembangan, smoke test serta pemeriksaan tampilan ekstensi di Vector 2022 dan MinervaNeue pada 320 px dan 1280 px, dengan axe-core untuk WCAG 2.2 A dan AA dan pengukuran kontras teksnya;
- `site/`: kedua halaman di peramban headless, dengan axe-core untuk WCAG 2.2 A dan AA, pengukuran kontras semua teks, dan tanpa galat di konsol, permintaan ke luar situs, atau gulir ke samping; [`site/README.md`](site/README.md#check-it) menjelaskan cara menjalankannya sendiri.

Workflow tersendiri, [`audit.yml`](.github/workflows/audit.yml), memeriksa setiap berkas lock terhadap daftar kerentanan publik (pip-audit untuk `engine/uv.lock` dan `eval/uv.lock`, `composer audit` untuk alat pengembangan ekstensi, `npm audit` untuk pemeriksaan situs) setiap kali berkas lock berubah dan setiap Senin.

Setiap pull request juga menjalankan empat pemeriksaan ini, jadi jalankan dulu di komputer Anda sebelum push:

```sh
python3 tools/check_text.py
python3 tools/check_links.py
uv run --no-project --with jsonschema --with rfc3339-validator python tools/validate_json.py
python3 tools/check_versions.py
```

Setiap bagian proyek punya pengujian dan petunjuknya sendiri (dalam bahasa Inggris):

- mesin: [`engine/README.md`](engine/README.md)
- evaluasi: [`eval/README.md`](eval/README.md), dengan temuannya di [`docs/evaluation.md`](docs/evaluation.md) (ringkasannya dalam bahasa Indonesia: [`docs/evaluation.id.md`](docs/evaluation.id.md))
- ekstensi MediaWiki dan wiki pengembangan: [`mediawiki/README.md`](mediawiki/README.md)
- situs demo: [`site/README.md`](site/README.md)

## Issue dan pull request

- Satu issue untuk satu perubahan. Jelaskan apa yang salah atau kurang, dan mengapa itu penting.
- Satu pull request untuk satu issue, dengan `Closes #N` di deskripsinya. Jelaskan apa yang berubah, bagaimana Anda mengujinya (perintah dan angka yang sungguhan), dan keterbatasannya.
- Begitu panel anak muda terbentuk, pull request yang mengubah prinsip atau apa yang dilihat kontributor menunggu tinjauan panel ([caranya](GOVERNANCE.id.md#cara-panel-menahan-perubahan)).
- Buat commit yang kecil dan bermakna.
- Angka di dokumentasi harus berasal dari sebuah run yang skrip dan keluarannya ada di repositori.

## Rilis

Satu rilis butuh satu pull request dan satu tag:

1. Di sebuah pull request, tulis versi baru di `engine/src/benang_merah/__init__.py`, `eval/pyproject.toml`, `mediawiki/BenangMerah/extension.json`, dan `CITATION.cff` (beserta `date-released`), lalu tambahkan catatannya ke [`CHANGELOG.md`](CHANGELOG.md) di bawah `## 1.2.3 (2026-12-31)`. `python3 tools/check_versions.py` memeriksa bahwa keempatnya sama, dan `python3 tools/build_release.py dist` membangun isi rilisnya.
2. Setelah digabungkan, beri tag `v1.2.3` pada commit merge itu lalu push tag-nya. [Workflow rilis](.github/workflows/release.yml) memeriksa bahwa versinya cocok dengan tag, membangun berkas di runner GitHub, membuat atestasinya, dan menyiapkan draf rilis berisi catatannya.
3. Baca drafnya, lalu terbitkan.

## Lisensi

Dengan berkontribusi, Anda setuju bahwa kontribusi Anda dirilis dengan lisensi bagian yang Anda ubah: Apache 2.0 untuk kode, GPL 2.0 atau lebih baru untuk `mediawiki/`, dan CC BY-SA 4.0 untuk dokumentasi dan data. Ini juga berlaku untuk kiriman tanpa GitHub, dan pengelola memastikannya dengan Anda sebelum menerbitkan apa pun.
