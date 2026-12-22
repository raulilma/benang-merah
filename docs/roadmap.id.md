# Peta jalan

[English](roadmap.md)

Ini usulan, bukan janji yang dibuat atas nama siapa pun. Benang Merah dimulai oleh satu orang, sebelum ada percakapan dengan anak-anak muda yang tulisannya hendak dilayani alat ini. Tugas pertama peta jalan ini adalah mengubah keadaan itu: membawa alat ini ke hadapan kontributor, staf, dan juri, lalu membiarkan mereka membentuk ulang atau menyingkirkan sebagiannya.

## Posisi sekarang (Desember 2026)

Dibangun secara terbuka, tanpa satu pun usulan kebijakan asli dari Wikithon:

- mesin yang menyarankan kelompok usulan lintas bahasa di CPU, sedikit tetapi kebanyakan tepat pada data sintetis (presisi pasangan 0,86, recall pasangan 0,10), menjaga suara unik, dan menandai entri yang perlu dicek;
- evaluasi dengan korpus paralel berlisensi terbuka yang mencakup bahasa Indonesia, Inggris, dan sepuluh bahasa daerah, serta dengan korpus kedua untuk bahasa Sasak;
- ekstensi MediaWiki tempat kurasi berlangsung sebagai suntingan wiki biasa;
- demo publik, [prinsip](principles.id.md) yang mengatur pekerjaan ini (batas aman singkat yang tetap, dan rancangan untuk selebihnya), serta [catatan](decisions/README.id.md) keputusan yang sudah diambil sejauh ini.

Yang belum ada: pemakaian di Wikithon sungguhan, suara anak muda dalam menentukan arah, pengukuran untuk bahasa Makassar, dan ambang pengelompokan yang ditala pada usulan yang menyuarakan gagasan yang sama dalam kata-kata berbeda. Pasangan terjemahan tidak bisa mengukur hal itu, seperti dijelaskan di [evaluasi](evaluation.id.md). Bahasa Sasak dan Makassar tidak ada di NusaX. Bahasa Sasak diukur di [LoraxBench](evaluation.md#loraxbench-sasak-and-four-languages-again) sebagai gantinya: pada 250 kalimat Wikipedia dan berita yang diterjemahkan, `e5-small` menempatkan kalimat bahasa Indonesia yang benar di urutan pertama untuk 0,988 di antaranya (selang kepercayaan 95% 0,974 sampai 0,998), tetapi pembanding yang hanya melihat ejaan pun sama baiknya (0,994, 0,984 sampai 1,000), jadi cara usulan berbahasa Sasak terkelompok masih belum diketahui. Kalimat yang diberi label bahasa Makassar di LoraxBench sebagian besar berbahasa Bugis.

## Seperti apa "selesai" setelah dua belas bulan

"Selesai" diukur dari masalah yang dijelaskan di [README](../README.id.md#kenapa), bukan dari banyaknya fitur. Ada empat tanda, masing-masing dengan cara memeriksanya:

1. **Pembaca memahami usulan yang ditulis dalam bahasa yang tidak mereka baca.** Cara memeriksa: staf dan juri yang tidak bisa membaca bahasa sebuah usulan menyebutkan dengan kata-kata sendiri apa yang diminta usulan itu, lalu seorang penutur bahasa itu menilai apakah mereka menangkapnya dengan benar; uji coba membandingkan hasilnya dengan dan tanpa alat bantu baca.
2. **Kontributor bisa melihat di mana usulannya ditempatkan, dan menyatakan tidak setuju.** Cara memeriksa: kontributor bisa menemukan kelompok tempat usulannya masuk, dan kalau ia menyatakan usulannya semestinya ada di kelompok lain, kurator menjawab, dan jawaban atau perubahannya tercatat di riwayat halaman.
3. **Juri menemukan prioritas bersama yang terlewat oleh proses biasa.** Cara memeriksa: laporan uji coba mencantumkan gagasan yang diangkat banyak kontributor tetapi tidak masuk daftar pendek yang biasa, dan juri menyebutkan mana di antaranya yang mengubah policy brief.
4. **Keputusan panel benar-benar terwujud.** Cara memeriksa: setiap keputusan panel anak muda punya [catatan](decisions/README.id.md), dan setiap catatan yang meminta perubahan menautkan ke pull request yang sudah digabungkan, atau menjelaskan mengapa belum terwujud.

Supaya tanda-tanda itu bisa diperiksa:

- di setidaknya satu wiki komunitas, kurator memakai Benang Merah untuk Wikithon sungguhan, dengan persetujuan kontributor yang usulannya dipakai, dan persetujuan orang tua atau wali bagi yang belum 18 tahun, yang bisa ditarik kembali oleh masing-masing dari mereka;
- kontributor muda ikut memutuskan cara kerja bagian-bagian penting (cara menamai kelompok, apa yang dilihat kontributor, cara meminta persetujuan), dan panel anak muda meninjau perubahan;
- evaluasi mencakup bahasa yang benar-benar dipakai untuk menulis di wiki itu, memakai set uji yang ditulis dan diperiksa penuturnya serta diterbitkan dengan lisensi terbuka;
- tim wiki sendiri bisa memasang, menjalankan, dan memperbarui alat ini tanpa pengelola.

## Siapa yang memutuskan

- **Wiki tuan rumah dan komunitasnya** memutuskan apakah, di mana, dan bagaimana alat ini dipasang di platform mereka.
- **Panel anak muda** berisi delapan sampai dua belas kontributor dari berbagai daerah dan bahasa, dibayar untuk waktunya, dan bertemu setiap bulan. Panel ini memutuskan pertanyaan-pertanyaan di akhir dokumen prinsip, mengesahkan atau mengubah rancangan prinsip bersama wiki tuan rumah, dan bisa menahan perubahan pada prinsip atau pada apa yang dilihat kontributor. Keputusannya ditulis sebagai [catatan keputusan](decisions/README.id.md).
- **Kurator dan juri** memutuskan gagasan mana yang penting. Kurator adalah siapa pun yang diberi wiki tuan rumah hak untuk meninjau kelompok; wiki itu yang memutuskan siapa mereka, dan siapa di antara mereka yang juga mengelola catatan persetujuan. Alat ini hanya memperlihatkan bentuk dari apa yang ditulis.

[GOVERNANCE.id.md](../GOVERNANCE.id.md) menjelaskan cara kerjanya: bagaimana panel dipilih, dibayar, dan dijaga keamanannya, bagaimana panel menahan perubahan, dan apa yang berlaku selama panel belum ada.

## Rencana per kuartal

Kalau terwujud, masa fellowship akan berjalan dari Juni 2027 sampai Mei 2028. Setiap kuartal punya hasil kerja dan tanda yang menunjukkan berhasil atau tidaknya.

### Sebelum Juni 2027: tunjukkan, lalu dengarkan

- Membagikan prototipe kepada komunitas wiki dan beberapa kontributor muda, kalau mereka bersedia, dan mencatat tanggapan mereka, termasuk "ini tidak berguna".
- Menguji lebih banyak model, dan menguji apakah glosa kamus membantu di bahasa tempat model lemah.
- Merencanakan bersama penutur cara membuat set uji kecil untuk bahasa yang tidak ada di NusaX.

**Tanda:** masukan tertulis dari orang yang mengelola atau menulis di Wikithon, dan setidaknya satu perubahan rencana karenanya.

### Kuartal 1 (Juni sampai Agustus 2027): memahami dan merancang bersama

- Memetakan alur dari pertanyaan Wikithon sampai policy brief bersama staf, fasilitator, dan juri: di mana membaca memakan waktu, di mana gagasan hilang.
- Mengadakan sesi rancang bersama dengan kontributor muda di setidaknya tiga wilayah bahasa, daring dan tatap muka.
- Membentuk panel anak muda. Menyepakati kalimat persetujuan dan pilihan keluar bersama mereka.
- Memulai set uji buatan penutur untuk setidaknya dua bahasa yang tidak ada di NusaX, seperti bahasa Sasak dan Makassar.
- Menulis bersama penutur satu set kecil usulan yang menyuarakan gagasan yang sama dalam kata-kata dan bahasa berbeda (ditulis khusus untuk itu, tidak diambil dari Wikithon sungguhan), lalu memakainya untuk menetapkan ambang pengelompokan setiap model.

**Hasil:** design brief yang disepakati panel anak muda; teks persetujuan dan pilihan keluar; rencana set uji bersama penutur. **Tanda:** berapa kontributor yang terlibat, dari berapa daerah dan bahasa, dan keputusan apa saja yang mereka ambil.

### Kuartal 2 (September sampai November 2027): uji coba pertama

- Memasang di salinan staging wiki, lalu di wiki yang berjalan untuk satu Wikithon, dengan pemberitahuan persetujuan.
- Kurator memakai `Special:BenangMerah` berdampingan dengan proses biasa mereka.
- Mempresentasikan uji coba di MozFest Oktober 2027, sebaiknya bersama anggota panel anak muda.

**Hasil:** laporan uji coba yang mencakup waktu membaca, prioritas bersama yang terlewat oleh proses biasa, seberapa jauh kurator memercayai pengelompokan, berapa orang yang setuju, berapa yang menolak atau menarik diri, dan alasannya; set uji buatan penutur versi pertama untuk setidaknya dua bahasa. **Tanda:** kurator memilih tetap memakainya untuk Wikithon berikutnya.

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

## Kalau rancang bersama mengubah arah

Kuartal 1 bisa mengubah rencana ini, dan memang sebaiknya begitu kalau kontributor muda menunjuk ke arah lain. Kalau itu terjadi, pekerjaan yang sudah direncanakan dipangkas dengan urutan berikut, kecuali panel anak muda dan wiki tuan rumah memilih urutan lain:

1. Pekerjaan mesin dan tampilan yang tidak diminta dalam sesi rancang bersama, misalnya menguji lebih banyak model, penyetelan lebih lanjut, atau salah satu tampilan kuartal 3.
2. Pemolesan untuk orang di luar komunitas: pendaftaran di mediawiki.org, dan menyebut sebuah rilis sebagai versi 1.0.
3. Uji coba kedua di wilayah bahasa lain, supaya uji coba pertama dikerjakan dengan baik.

Yang tidak pernah dikorbankan: batas aman, bayaran panel anak muda, pekerjaan persetujuan dan pilihan keluar, dan serah terima kepada komunitas.

## Risiko

| Risiko | Yang dilakukan rencana ini |
|---|---|
| Komunitas menginginkan hal lain | Prototipe adalah alat penjajak. Kuartal 1 bisa mengubah arah, dan [apa yang dipangkas lebih dulu](#kalau-rancang-bersama-mengubah-arah) sudah ditulis. Hanya batas aman dalam prinsip yang tetap; selebihnya rancangan untuk panel anak muda dan wiki tuan rumah. |
| Model lemah di sebagian bahasa | Glosa kamus, set uji buatan penutur, dan keputusan akhir di tangan manusia. Hasil yang lemah diterbitkan, tidak disembunyikan. |
| Usulan memperlihatkan kesusahan atau data pribadi | Prinsip: tanpa profil, persetujuan sebagai bawaan, pemrosesan lokal, dan prosedur perlindungan yang disepakati sebelum topik sensitif. |
| Biaya menjalankan | Hanya CPU, model kecil, [biaya diukur](../engine/README.md#speed-and-memory). |
| Wiki tuan rumah memakai MediaWiki versi lama | Ekstensi ini membutuhkan MediaWiki 1.43 LTS atau yang lebih baru, dan CI mengujinya di kedua rilis dukungan jangka panjang, 1.43 dan 1.47 (rilis November 2026). Di 1.43 dengan Semantic MediaWiki, ekstensi ini berjalan sepenuhnya. Di 1.47, yang belum didukung Semantic MediaWiki, hasil tetap bisa ditinjau dan dikurasi kurator, tetapi tiga hal menunggu Semantic MediaWiki: mengekspor usulan, mengutipnya (`Special:BenangMerah` menautkan ke setiap usulan sebagai gantinya), dan membaca rentang usia dari halaman. Tanpa ekspor, mesin tidak punya apa-apa untuk dikelompokkan, jadi untuk sementara Wikithon baru hanya bisa dikelompokkan di 1.43. Wiki Wikithon yang memakai Semantic MediaWiki bisa tetap di 1.43, yang mendapat dukungan keamanan sampai Desember 2027, lalu pindah ke 1.47 begitu Semantic MediaWiki mendukungnya. Kalau perlu naik versi, itu direncanakan bersama tim wiki sebelum uji coba dan dicoba di salinan staging lebih dulu; kenaikan versi itu juga mengembalikan wiki ke masa dukungan keamanan. |
| Semua bergantung pada satu orang | Kuartal terakhir adalah serah terima, dengan pengelola dari komunitas dan panduan tertulis. |

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
