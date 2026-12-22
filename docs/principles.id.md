# Prinsip menangani tulisan anak muda

[English](principles.md)

Usulan kebijakan yang diolah Benang Merah ditulis oleh orang berusia sekitar 16 sampai 21 tahun (asumsi yang perlu dicek bersama wiki tuan rumah), dan banyak di antaranya belum genap 18 tahun. Mereka menulis supaya didengar oleh para pengambil keputusan, bukan untuk dijadikan bahan mentah. Prinsip-prinsip ini berlaku sebelum data asli mana pun disentuh. Setiap prinsip menyebutkan apa yang dilakukan kode untuk menjaganya, supaya bisa diperiksa, bukan sekadar dipercaya.

## Batas aman yang tetap

Enam hal ini berlaku apa pun yang berubah. Panel anak muda dan wiki tuan rumah bisa menambahnya atau memperketatnya; perubahan yang melonggarkan salah satunya tidak akan digabungkan, siapa pun yang memintanya ([tata kelola](../GOVERNANCE.id.md)).

1. **Persetujuan.** Tidak ada tulisan asli anak muda yang dipakai tanpa persetujuan mereka, atau tanpa persetujuan orang tua atau wali bila mereka belum 18 tahun (prinsip 7).
2. **Tidak ada yang dibuang.** Setiap usulan yang dibaca mesin dihitung dan dicantumkan tepat satu kali, dan tanda tidak pernah membuangnya (prinsip 2).
3. **Gagasan, bukan orang.** Tidak ada yang diberi skor, diperingkat, atau diprofilkan (prinsip 3).
4. **Tetap di rumah sendiri.** Usulan diproses di server milik komunitas sendiri dan tidak pernah dikirim ke layanan pihak ketiga (prinsip 4).
5. **Penunjuk, bukan salinan.** Halaman hasil menunjuk ke usulan, bukan menyalin kata-katanya (prinsip 10).
6. **Dibaca sebelum dikutip.** Apa pun yang tampak seperti data pribadi, tautan, atau kata dari daftar needs_care yang dikelola komunitas diberi tanda untuk dibaca manusia dan tidak ikut dikutip; tanda itu bukan skor dan bukan deteksi krisis (prinsip 8).

## Selebihnya masih rancangan

Sepuluh prinsip di bawah ini, beserta daftar sesudahnya, ditulis pengelola seorang diri, sebelum ada percakapan dengan kontributor muda. Semuanya masih rancangan sampai panel anak muda dan wiki tuan rumah mengesahkannya, prinsip demi prinsip, atau mengubahnya. Sampai saat itu, kode tetap mengikutinya seperti tertulis, dan setiap perubahan padanya dicatat sebagai keputusan yang terbuka untuk ditinjau panel ([catatan keputusan](decisions/README.id.md)).

## 1. Kata-kata mereka, makna mereka

Kata-kata penulis selalu tampil lebih dulu. Alat bantu baca, entah teks penulis sendiri dalam bahasa lain atau glosa per kata dari kamus komunitas, ditampilkan setelah teks asli dan diberi label asal-usulnya. Terjemahan mesin tidak dipakai, dan tidak ada hasil buatan alat ini yang disajikan sebagai ucapan seorang anak muda. Usulan yang ditulis dengan aksara daerah dibaca dalam huruf Latin dengan aturan tetap, hanya supaya model bisa mencocokkannya dan tanda-tanda di prinsip 8 bisa memeriksanya; yang dilihat orang tetap aksara penulisnya sendiri. Label kelompok menyebutkan apakah label itu disarankan mesin atau ditulis kurator.

*Di dalam kode:* dalam hasil dari mesin, setiap kutipan memuat teks penulis dalam bahasa aslinya; glosa punya `source` bernilai `author` atau `dictionary`; label punya `source` bernilai `auto` atau `curator` ([format data](data-format.md)). `matching_text` di mesin hanya mengubah apa yang dibaca model, tidak pernah mengubah kutipan. Di wiki, hasil hanya menyimpan penunjuk ke setiap kutipan, dan `Special:BenangMerah` membaca kata-kata aslinya, lalu versi bahasa Indonesia dari penulisnya sendiri, dari halaman usulan itu setiap kali menampilkannya.

## 2. Setiap suara berarti, termasuk yang berbeda

Pengelompokan berguna karena memperlihatkan apa yang dirasakan banyak orang. Pengelompokan berbahaya kalau membuat satu usulan yang berbeda menjadi hilang. Usulan yang tidak masuk kelompok mana pun ditampilkan sebagai suara unik, dengan perhatian yang sama seperti kelompok. Tanda hanyalah saran untuk dicek manusia; tidak ada usulan yang dibuang karena tanda itu. Usulan bertanda tetap dihitung dan dicantumkan, dan halamannya di wiki tetap memuat setiap kata, meskipun sebagian kata disembunyikan dalam kutipan (prinsip 8). Usulan yang ditulis dengan aksara yang tidak bisa dibaca model ditandai `unreadable_script` dan ditampilkan sebagai suara unik untuk dibaca orang, bukan dimasukkan ke kelompok secara kebetulan. Besarnya kelompok menunjukkan berapa banyak usulan yang mengangkat suatu gagasan, bukan apakah gagasan itu benar.

*Di dalam kode:* setiap usulan harus menjadi anggota satu kelompok, suara unik, atau ditandai kosong, tepat satu kali; `tools/validate_json.py` memeriksanya di setiap pull request.

## 3. Gagasan, bukan orang

Benang Merah mengelompokkan gagasan. Alat ini tidak memberi skor, memeringkat, atau memprofilkan siapa pun. Alat ini tidak menebak suasana hati, kondisi mental, identitas, suku, agama, atau pandangan politik seseorang. Konteks seperti rentang usia atau sekolah tidak pernah masuk ke hasil; jumlah hanya disajikan per bahasa. Sebuah kata baru menjadi kata kunci, atau bagian dari label yang disarankan mesin, kalau dipakai sedikitnya dua usulan dalam kelompok itu, dan kata yang ditulis seperti nama orang tidak dipakai, sehingga label tidak pernah mengulang kata-kata satu usulan saja atau menyebut nama teman sekelas. Mesin tidak pernah diberi tahu siapa menulis apa, jadi kata yang dipakai satu penulis di dua usulan tetap bisa terhitung; cara menghitung penulis seperti itu diputuskan lewat rancang bersama ([#232](https://github.com/raulilma/benang-merah/issues/232)). Kelompok berisi dua usulan tidak mendapat label dari kata-katanya sampai kurator memberinya nama.

*Di dalam kode:* kolom opsional `meta` pada masukan tidak pernah disalin ke keluaran mana pun, dan ada pengujian yang memastikannya. Pengujian juga memastikan setiap kata kunci dipakai dua anggota kelompoknya.

## 4. Tetap di rumah sendiri

Pemrosesan berjalan di server milik organisasi sendiri. Usulan tidak dikirim ke layanan AI pihak ketiga. Model diunduh sekali dari sumber publik dengan versi yang dikunci, lalu dijalankan tanpa internet di CPU biasa. Tidak ada telemetri, dan situs demo tidak memakai analitik atau pelacak.

*Di dalam kode:* backend embedding memakai ONNX Runtime secara lokal, dengan telemetrinya dimatikan sebelum runtime berjalan; registri model mengunci setiap model pada revisi tertentu.

## 5. Manusia yang memutuskan, dan bisa membatalkan

Alat ini menyarankan; manusia yang memutuskan. Kurator mengganti nama kelompok, mengonfirmasi atau menolaknya, menggabungkan atau memecahnya, memindahkan usulan antarkelompok, juga dari dan ke suara unik, menandai prioritas, dan menambahkan catatan. Setiap tindakan itu adalah suntingan wiki biasa, lengkap dengan nama kurator, ringkasan, dan waktu di riwayat halaman, dan bisa dikembalikan seperti suntingan lain. Hasil baru dari mesin membawa serta tindakan itu, tidak memulai dari awal. Hak kurasi diberikan kepada kelompok pengguna tertentu, tidak kepada semua orang.

*Di dalam kode:* hasil disimpan di halaman wiki; tindakan kurator melewati proses suntingan normal dengan token CSRF dan ringkasan suntingan; hak `benangmerah-curate` mengatur siapa yang boleh melakukannya.

## 6. Terbuka untuk diperiksa

Kodenya open source. Setiap hasil mencatat versi mesin, model embedding, dan pengaturan yang menghasilkannya, sehingga siapa pun bisa menjalankannya ulang. Hasil yang dibuat di CPU berbeda masih bisa sedikit berbeda di dekat ambang, jadi setiap hasil juga mencatat CPU yang dipakai untuk membuatnya dan menandai kelompok yang berada di tepi; [dokumentasi mesin](../engine/README.md#results-on-other-cpus) menunjukkan seberapa sering. Evaluasinya diterbitkan lengkap dengan metode, angka, dan keterbatasannya, termasuk di bagian mana alat ini lemah.

## 7. Persetujuan dan hak untuk tidak diikutkan

Usulan Wikithon terbit di wiki publik, tetapi mengelompokkannya dengan perangkat lunak adalah penggunaan baru yang belum tentu dibayangkan para kontributor. Karena itu, secara bawaan Benang Merah hanya memakai usulan yang penulisnya sudah menyatakan "ya". Wiki yang memakainya sebaiknya:

- menyebutkan di halaman dan formulir Wikithon bahwa usulan dapat dikelompokkan oleh alat open source yang berjalan di server wiki itu sendiri, dan menautkan dokumen ini;
- menanyakan kepada setiap kontributor, di formulir, apakah usulannya boleh dikelompokkan dan dikutip, dengan kalimat yang ditulis oleh tuan rumah dan panel anak muda, dalam bahasa Indonesia dan bahasa daerah;
- mengizinkan kontributor mana pun menarik kembali "ya"-nya, atau menyatakan tidak, kapan saja dan tanpa perlu memberi alasan;
- mengikuti proses persetujuannya sendiri untuk kontributor di bawah 18 tahun, dengan melibatkan orang tua atau wali bila diwajibkan hukum. Undang-Undang Pelindungan Data Pribadi (UU Nomor 27 Tahun 2022) menggolongkan data anak sebagai data pribadi yang bersifat spesifik dan mewajibkan persetujuan orang tua atau wali untuk memprosesnya.

Hanya Wikithon yang semua penulisnya sudah dewasa yang boleh memakai cara sebaliknya, yaitu memakai semua usulan kecuali yang menyatakan tidak, dan itu pun hanya bila para penulisnya sudah tahu sebelum mereka menulis.

*Di dalam kode:* ekstensi berjalan dalam mode *opt-in*, kecuali wiki memasang mode *opt-out* untuk Wikithon yang semua penulisnya dewasa. Usulan hanya diekspor dan dikutip bila penulisnya sendiri yang menyimpan "ya" itu dalam suntingannya, atau bila kurator mencatat persetujuan yang diberikan penulisnya di luar wiki, beserta alasannya, di log yang hanya bisa dibaca pemegang hak `benangmerah-consent`, hak yang diberikan tuan rumah terpisah dari hak untuk mengelompokkan. Secara bawaan, usulan yang penulisnya belum 18 tahun, atau tidak mengisi rentang usia, juga memerlukan catatan kurator bahwa orang tua atau wali setuju; wiki hanya mencatat bahwa mereka setuju, sedangkan apa yang ditanyakan kepada mereka ditulis oleh tuan rumah. "Ya" yang ditambahkan orang lain ke halaman milik orang lain tidak dihitung. Pernyataan "tidak" selalu menang, begitu pula catatan kurator bahwa persetujuan sudah ditarik. Sejak tampilan dan ekspor berikutnya, `Special:BenangMerah` tidak lagi mengutip, menautkan, atau menyebut usulan yang tidak diikutkan, juga dalam hasil yang dibuat sebelumnya, dan tidak ada halaman hasil yang menyimpan salinan kata-katanya. Skrip ekspor melaporkan berapa banyak halaman respons (halaman wiki yang masing-masing memuat satu usulan) yang tidak diikutkan, beserta alasannya. Hanya dengan `--verbose` skrip itu juga mencantumkan judul halamannya, di konsol operator dan tidak pernah di berkas hasil ekspor. Pengaturan persetujuan yang menyebut kategori yang tidak ada di wiki akan menghentikan ekspor dan membuat semua usulan tidak ditampilkan, alih-alih diam-diam memakai semuanya.

## 8. Peduli saat seseorang sedang tidak baik-baik saja

Sebagian usulan memperlihatkan bahwa penulisnya sedang kesulitan, terutama kalau Wikithon itu membahas kesejahteraan. Benang Merah bukan pendeteksi krisis dan tidak boleh dipakai sebagai pendeteksi krisis: deteksi risiko otomatis akan melewatkan sebagian orang dan salah melabeli yang lain. Yang bisa dilakukan alat ini adalah memastikan setiap usulan dibaca oleh manusia, dan tidak ada kata-kata seseorang yang dikutip sebelum dibaca oleh manusia.

Lima tanda membantu untuk itu. `personal_data` menandai sesuatu yang tampak seperti nomor telepon, alamat surel, akun media sosial, nomor identitas yang panjang, atau alamat rumah. `link` menandai alamat situs web dan tautan pendek. `needs_care` menandai kata dan frasa dari daftar yang dikelola komunitas, misalnya makian, ancaman, dan kata-kata tentang menyakiti diri. `unscreened_script` menandai teks dalam aksara yang tidak bisa diperiksa mesin kata demi kata, dan `too_long` teks yang melewati 20.000 karakter yang dibaca mesin. Tanda-tanda ini tidak menilai atau memberi skor siapa pun: tanda ini menjaga agar kata-kata tidak dikutip sebelum ada manusia yang membacanya. Usulan bertanda tetap dihitung dan dicantumkan, dan halamannya tetap memuat setiap kata. Dalam kutipan dari mesin, kata yang cocok disembunyikan (dan kalau kecocokan itu hanya muncul dalam bacaan Latin dari aksara daerah, atau aksaranya tidak bisa diperiksa kata demi kata, semua kata usulan itu disembunyikan), `Special:BenangMerah` sama sekali tidak mengutip usulan seperti itu tetapi menautkan ke halamannya, dan usulan bertanda tidak pernah dipilih mewakili kelompok selama masih ada anggota tanpa tanda yang bisa mewakilinya.

Daftar yang ikut terpasang bersama mesin itu pendek dan sederhana, dan memang hanya titik awal yang perlu diganti: setiap komunitas menulis daftarnya sendiri, dalam bahasa yang dipakai kontributornya, dan menyepakati siapa yang mengelolanya. Kata yang ada di daftar tidak membuktikan apa pun. "Anjing" bisa saja tentang hewan, dan usulan yang menyebut soal menyakiti diri bisa jadi sedang meminta layanan konseling yang lebih baik. Daftar juga melewatkan setiap kata yang tidak ada di dalamnya, satu alasan lagi mengapa setiap usulan perlu dibaca.

Wiki yang mengadakan Wikithon dengan topik sensitif sebaiknya menyepakati sebelum mulai: kepada siapa kurator melapor kalau ada usulan yang mengkhawatirkan, dan bagaimana orang itu menindaklanjutinya.

*Di dalam kode:* `screen.py` memuat pola-polanya dan membaca daftar itu; `benang-merah group --needs-care BERKAS` memakai daftar komunitas sebagai pengganti daftar awal, dan hasilnya mencatat jumlah entri daftar itu beserta checksum-nya.

## 9. Kecil dan terjangkau

Mesinnya berjalan di server CPU kecil dengan memori beberapa gigabita, memakai model berukuran ratusan megabita. Sebuah komunitas semestinya bisa menjalankannya, dan terus menjalankannya, tanpa GPU, akun cloud, atau vendor.

## 10. Apa yang disimpan

Mesin membaca satu berkas ekspor dan menulis satu berkas hasil. Mesin tidak menyimpan salinan usulan dan tidak mencatat isi teksnya di log. Wiki tetap menyimpan riwayat suntingan halaman hasil seperti biasa, dan memang itu tujuannya: keputusan tentang gagasan siapa yang dikelompokkan bersama, dan alasannya, tetap terlihat.

Riwayat itu menyimpan penunjuk ke usulan, bukan teksnya. Halaman hasil menyebut usulan mana yang dikutip, dan kata-katanya dibaca dari halaman usulan itu sendiri setiap kali ditampilkan. Jadi usulan yang memilih keluar, atau yang halamannya dihapus atau disembunyikan, langsung hilang dari semua tampilan, dan tidak ada revisi hasil yang menyimpan teksnya. Yang diambil hasil dari teks itu hanya kata kunci setiap kelompok, dan label yang disarankan mesin dari kata kunci itu: kata yang dipakai sedikitnya dua usulan dalam kelompok itu (prinsip 3). Begitu sebagian usulan itu tidak boleh lagi ditampilkan, tampilan hanya memuat label dari mesin selama masih ada sedikitnya tiga usulan lain yang boleh ditampilkan, dan kata kuncinya selama masih ada sedikitnya dua; riwayat tetap menyimpan keduanya. Halaman hasil yang disimpan oleh versi ekstensi sebelumnya masih memuat kata-kata di riwayatnya sampai pengurus menyembunyikan revisi-revisi itu; [README ekstensi](../mediawiki/README.md#results-saved-by-earlier-versions) menjelaskan caranya.

## Yang tidak akan dilakukan Benang Merah

- Tidak memutuskan gagasan mana yang terbaik. Itu tugas juri dan komunitas.
- Tidak menerjemahkan usulan dengan mesin lalu menyajikannya sebagai kata-kata penulis.
- Tidak memeringkat, memberi skor, atau memprofilkan kontributor.
- Tidak mengirim usulan keluar dari server organisasi.
- Tidak menghapus atau menyembunyikan usulan.

## Pertanyaan untuk dijawab bersama anak muda

Prinsip ini adalah titik awal. Ada pertanyaan yang tidak semestinya diputuskan pengelola sendirian. Panel anak muda yang memutuskannya, setelah membahasnya bersama kontributor, staf, dan juri, dan jawabannya ditulis sebagai [catatan keputusan](decisions/README.id.md):

- Bagaimana kelompok sebaiknya diberi nama, dan siapa yang berhak menamainya?
- Kata apa saja yang layak masuk daftar needs_care, dan siapa yang mengelolanya?
- Perlukah kontributor melihat kelompok tempat usulannya masuk, dan bisa menyatakan tidak setuju?
- Bagaimana menampilkan usulan yang hanya ditulis dalam bahasa daerah kepada pembaca yang hanya membaca bahasa Indonesia, tanpa menghilangkan rasanya?
- Kalimat seperti apa yang membuat pertanyaan persetujuan, dan cara menarik kembali "ya", jelas bagi anak berusia enam belas tahun, dan apa yang perlu ditanyakan kepada orang tua atau wali?
- Kapan sebuah kelompok terlalu kecil untuk ditampilkan tanpa membuat anggotanya mudah dikenali?

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
