# Peta jalan

[English](roadmap.md)

Ini usulan, bukan janji yang dibuat atas nama siapa pun. Benang Merah dimulai oleh satu orang, sebelum ada percakapan dengan anak-anak muda yang tulisannya hendak dilayani alat ini. Tugas pertama peta jalan ini adalah mengubah keadaan itu: membawa alat ini ke hadapan kontributor, staf, dan juri, lalu membiarkan mereka membentuk ulang atau menyingkirkan sebagiannya.

## Posisi sekarang (Desember 2026)

Dibangun secara terbuka, tanpa satu pun usulan kebijakan asli dari Wikithon:

- mesin yang mengelompokkan usulan berdasarkan gagasan lintas bahasa di CPU, menjaga suara unik, dan menandai entri yang perlu dicek;
- evaluasi dengan korpus paralel berlisensi terbuka yang mencakup bahasa Indonesia, Inggris, dan sepuluh bahasa daerah, serta dengan korpus kedua untuk bahasa Sasak;
- ekstensi MediaWiki tempat kurasi berlangsung sebagai suntingan wiki biasa;
- demo publik dan [prinsip](principles.id.md) yang mengatur pekerjaan ini.

Yang belum ada: pemakaian di Wikithon sungguhan, suara anak muda dalam menentukan arah, pengukuran untuk bahasa Makassar, dan ambang pengelompokan yang ditala pada usulan yang menyuarakan gagasan sama dengan kata-kata berbeda. Pasangan terjemahan tidak bisa mengukur hal itu, seperti dijelaskan di [evaluasi](evaluation.md). Bahasa Sasak dan Makassar tidak ada di NusaX. Bahasa Sasak diukur di [LoraxBench](evaluation.md#loraxbench-sasak-and-four-languages-again) sebagai gantinya: pada 250 kalimat Wikipedia dan berita yang diterjemahkan, `e5-small` menempatkan kalimat bahasa Indonesia yang benar di urutan pertama untuk 0,988 di antaranya (selang kepercayaan 95% 0,974 sampai 0,998), tetapi pembanding yang hanya melihat ejaan pun sama baiknya (0,994, 0,984 sampai 1,000), jadi cara usulan berbahasa Sasak terkelompok masih belum diketahui. Kalimat yang diberi label bahasa Makassar di LoraxBench sebagian besar berbahasa Bugis.

## Seperti apa "selesai" setelah dua belas bulan

1. Di setidaknya satu wiki komunitas, kurator memakai Benang Merah untuk Wikithon sungguhan, kontributor mendapat informasi dan bisa memilih keluar, dan prioritas bersama yang dimunculkannya dikutip dalam sebuah policy brief.
2. Kontributor muda ikut memutuskan cara kerja bagian-bagian penting (cara menamai kelompok, apa yang dilihat kontributor, kalimat pilihan keluar), dan ada panel anak muda yang meninjau setiap perubahan.
3. Evaluasi mencakup bahasa yang benar-benar dipakai menulis di wiki itu, memakai set uji yang ditulis dan diperiksa penuturnya, dan diterbitkan dengan lisensi terbuka.
4. Tim wiki sendiri bisa memasang, menjalankan, dan memperbarui alat ini tanpa pengelola.

## Siapa yang memutuskan

- **Wiki tuan rumah dan komunitasnya** memutuskan apakah, di mana, dan bagaimana alat ini dipasang di platform mereka.
- **Panel anak muda** berisi delapan sampai dua belas kontributor dari berbagai daerah dan bahasa, dibayar untuk waktunya, bertemu setiap bulan. Panel ini memutuskan pertanyaan-pertanyaan di akhir dokumen prinsip, dan bisa menolak fitur yang merugikan kontributor. Keputusannya dicatat di repositori.
- **Kurator dan juri** memutuskan gagasan mana yang penting. Alat ini hanya memperlihatkan bentuk dari apa yang ditulis.

## Rencana per kuartal

Masa fellowship berjalan dari Juni 2027 sampai Mei 2028. Setiap kuartal punya hasil kerja dan tanda yang menunjukkan berhasil atau tidaknya.

### Sebelum Juni 2027: tunjukkan, lalu dengarkan

- Membagikan prototipe kepada komunitas wiki dan beberapa kontributor muda, kalau mereka bersedia, dan mencatat tanggapan mereka, termasuk "ini tidak berguna".
- Menguji lebih banyak model, dan menguji apakah glosa kamus membantu di bahasa yang lemah bagi model.
- Merencanakan bersama penutur cara membuat set uji kecil untuk bahasa yang tidak ada di NusaX.

**Tanda:** masukan tertulis dari orang yang mengelola atau menulis di Wikithon, dan setidaknya satu perubahan rencana karenanya.

### Kuartal 1 (Juni sampai Agustus 2027): memahami dan merancang bersama

- Memetakan alur dari pertanyaan Wikithon sampai policy brief bersama staf, fasilitator, dan juri: di mana membaca memakan waktu, di mana gagasan hilang.
- Mengadakan sesi rancang bersama dengan kontributor muda di setidaknya tiga wilayah bahasa, daring dan tatap muka.
- Membentuk panel anak muda. Menyepakati kalimat persetujuan dan pilihan keluar bersama mereka.
- Memulai set uji buatan penutur untuk setidaknya dua bahasa yang tidak ada di NusaX, seperti bahasa Sasak dan Makassar.
- Menulis bersama penutur satu set kecil usulan yang menyuarakan gagasan sama dengan kata-kata dan bahasa berbeda (ditulis khusus untuk itu, tidak diambil dari Wikithon sungguhan), lalu memakainya untuk menetapkan ambang pengelompokan setiap model.

**Hasil:** design brief yang disepakati panel anak muda; teks persetujuan dan pilihan keluar; rencana set uji bersama penutur. **Tanda:** berapa kontributor yang terlibat, dari berapa daerah dan bahasa, dan keputusan apa saja yang mereka ambil.

### Kuartal 2 (September sampai November 2027): uji coba pertama

- Memasang di salinan staging wiki, lalu di wiki yang berjalan untuk satu Wikithon, dengan pemberitahuan persetujuan.
- Kurator memakai `Special:BenangMerah` berdampingan dengan proses biasa mereka.
- Mempresentasikan uji coba di MozFest Oktober 2027, sebaiknya bersama anggota panel anak muda.

**Hasil:** laporan uji coba yang mencakup waktu membaca, prioritas bersama yang terlewat oleh proses biasa, seberapa jauh kurator memercayai pengelompokan, berapa orang yang memilih keluar dan alasannya; set uji buatan penutur versi pertama untuk setidaknya dua bahasa. **Tanda:** kurator memilih tetap memakainya untuk Wikithon berikutnya.

### Kuartal 3 (Desember 2027 sampai Februari 2028): kontributor dan juri

- Membangun apa yang diminta dalam sesi rancang bersama. Kemungkinannya: tampilan tempat kontributor menemukan usulan serupa dalam bahasa lain, tampilan untuk juri, dan alat bantu baca dari kamus komunitas milik wiki itu sendiri.
- Uji coba kedua di wilayah bahasa lain.

**Hasil:** versi 1.0, dokumentasi berbahasa Indonesia, tinjauan aksesibilitas independen. **Tanda:** kontributor memakai tampilan kontributor tanpa diminta, dan kurator di wilayah kedua sampai pada penilaian yang sama dengan wilayah pertama.

### Kuartal 4 (Maret sampai Mei 2028): serah terima

- Tim wiki menjalankan satu siklus Wikithon penuh dengan alat ini, sementara pengelola hanya mengamati.
- Dua pengelola dari komunitas dilatih; panduan pemeliharaan mencakup pembaruan, model, dan biaya.
- Ekstensi didaftarkan di mediawiki.org, dengan antarmuka yang diterjemahkan lewat jalur MediaWiki yang biasa.
- Set uji buatan penutur diterbitkan dengan lisensi terbuka, supaya proyek lain bisa mengukur alatnya untuk bahasa-bahasa ini.

**Hasil:** panduan pemeliharaan, laporan akhir, presentasi publik. **Tanda:** satu siklus penuh selesai tanpa pengelola, dan biaya bulanan terukur.

## Risiko

| Risiko | Yang dilakukan rencana ini |
|---|---|
| Komunitas menginginkan hal lain | Prototipe adalah alat penjajak. Kuartal 1 bisa mengubah arah; hanya prinsip yang tetap. |
| Model lemah di sebagian bahasa | Glosa kamus, set uji buatan penutur, dan keputusan akhir di tangan manusia. Hasil yang lemah diterbitkan, tidak disembunyikan. |
| Usulan memperlihatkan kesusahan atau data pribadi | Prinsip: tanpa profil, bisa memilih keluar, pemrosesan lokal, dan prosedur perlindungan yang disepakati sebelum topik sensitif. |
| Biaya menjalankan | Hanya CPU, model kecil, [biaya diukur](../engine/README.md#speed-and-memory). |
| Wiki tuan rumah memakai MediaWiki versi lama | Ekstensi ini membutuhkan MediaWiki 1.43 LTS atau yang lebih baru, dan CI mengujinya di kedua rilis dukungan jangka panjang, 1.43 dan 1.47 (rilis November 2026). Semuanya berjalan di keduanya, kecuali ekspor usulan di 1.47: ekspor membaca usulan lewat Semantic MediaWiki, yang belum mendukung 1.47. Wiki Wikithon yang memakai Semantic MediaWiki bisa tetap di 1.43, yang mendapat dukungan keamanan sampai Desember 2027, lalu pindah ke 1.47 begitu Semantic MediaWiki mendukungnya. Kalau perlu naik versi, itu direncanakan bersama tim wiki sebelum uji coba dan dicoba di salinan staging lebih dulu; kenaikan versi itu juga mengembalikan wiki ke masa dukungan keamanan. |
| Semua bergantung pada satu orang | Kuartal terakhir adalah serah terima, dengan pengelola dari komunitas dan panduan tertulis. |

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
