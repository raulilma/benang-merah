# Sebelum usulan asli

[English](before-real-data.md)

Daftar periksa untuk tuan rumah dan tim wiki, sebelum usulan asli dari anak muda diproses Benang Merah. Rinciannya ada di [README ekstensi](../mediawiki/README.md) (berbahasa Inggris) dan [panduan menjalankan](runbook.id.md). Uji coba pertama di Wikithon sungguhan menunggu sampai tuan rumah setuju dan panel anak muda meninjau teks persetujuan dan pilihan keluar ([tata kelola](../GOVERNANCE.id.md#yang-berlaku-sekarang-selama-panel-belum-ada)).

## Keputusan tuan rumah dan panel anak muda

Benang Merah tidak menulis satu pun di antaranya; halaman ini hanya menyebutkannya.

- [ ] **Teks persetujuan:** pertanyaan di formulir, cara menarik kembali "ya", dan keterangan di halaman Wikithon, dalam bahasa Indonesia dan bahasa daerah ([prinsip 7](principles.id.md#7-persetujuan-dan-hak-untuk-tidak-diikutkan)). Kalimat di wiki pengembangan hanya pengganti sementara.
- [ ] **Persetujuan wali:** apa yang ditanyakan kepada orang tua atau wali, bagaimana caranya, dan di mana formulir yang ditandatangani disimpan, di luar wiki ([catatan wali](runbook.id.md#catatan-wali)).
- [ ] **Rentang usia:** rentang usia di sebuah halaman bersifat publik, di teks, riwayat, kueri Semantic MediaWiki, dan API. Untuk Wikithon apa pun yang terbuka bagi pelajar sekolah, jangan taruh di halaman, dan ambil usia setiap penulis dari pendaftaran tuan rumah sendiri. Bila rentang usia tetap ada, formulir hanya menanyakan "di bawah 18" atau "18 ke atas" ([jauhkan usia dari wiki](runbook.id.md#catatan-wali)).
- [ ] **Akun:** penulis perlu akun sendiri, karena "ya" yang disimpan tanpa masuk log, dengan akun sementara, atau di halaman yang dibuat orang lain tidak dihitung; kurator yang harus mencatatnya.
- [ ] **Kurator:** siapa yang mengelompokkan usulan, dengan `benangmerah-curate`, dan siapa yang mengelola catatan persetujuan, dengan `benangmerah-consent`. Hak kedua memperlihatkan alasan sebuah usulan tidak dikutip dan log persetujuan, jadi berikan hanya kepada beberapa orang yang disebut namanya. Tuan rumah yang memutuskan siapa memegang hak yang mana: relawan muda bisa mengelompokkan tanpa melihat keduanya. Secara bawaan, kurator Benang Merah dan pengurus memegang kedua hak itu; `$wgGroupPermissions['sysop']['benangmerah-curate'] = false;` mencabut keduanya dari pengurus ([hak](../mediawiki/README.md#rights)).
- [ ] **Kepedulian:** kepada siapa kurator melapor bila sebuah usulan mengkhawatirkan, dan siapa yang mengelola daftar needs_care komunitas ([prinsip 8](principles.id.md#8-peduli-saat-seseorang-sedang-tidak-baik-baik-saja)).

## Pengaturan

Di `LocalSettings.php` ([konfigurasi](../mediawiki/README.md#configuration)):

- [ ] **`$wgBenangMerahConsentMode = 'opt-in';`** (bawaan), karena usulan hanya dipakai dengan "ya" dari penulisnya, yang diberikan di wiki atau dicatat kurator. `'opt-out'` untuk orang dewasa yang sudah tahu sebelum menulis.
- [ ] **`$wgBenangMerahGuardianRecord = 'under18';`** (bawaan), atau `'all'`, karena penulis di bawah 18 tahun juga memerlukan persetujuan orang tua atau wali menurut UU Pelindungan Data Pribadi. `'none'` hanya untuk orang dewasa, atau bila tuan rumah sudah memegang persetujuan setiap wali sejak awal ([cara memilih](runbook.id.md#catatan-wali)).
- [ ] **`$wgBenangMerahAgeBandProperty`** tetap tidak diisi (bawaan), supaya rentang usia tidak perlu ada di wiki: setiap usulan lalu menunggu catatan kurator bahwa wali setuju, atau bahwa penulisnya sudah berusia 18 tahun ke atas, dari pendaftaran tuan rumah. Sebutkan properti hanya bila rentang usia tetap ada di halaman.
- [ ] **`$wgBenangMerahReadingBox = false;`** (bawaan) sampai panel anak muda memutuskan apakah penulis mau melihat usulan orang lain di halamannya ([kotak bacaan](../mediawiki/README.md#wgbenangmerahreadingbox)).
- [ ] **`$wgBenangMerahSubobjects = false;`** (bawaan), karena persetujuan dan penulis diputuskan per halaman, jadi setiap usulan perlu halamannya sendiri.
- [ ] **`$wgBenangMerahProposalNamespaces`** hanya menyebut ruang nama usulan, supaya halaman pengguna tetap di luar, dan **`meta`** di `$wgBenangMerahFieldMap` tetap kosong (bawaan), supaya rentang usia atau sekolah tidak diekspor.
- [ ] **Revisi yang ditinjau:** bila FlaggedRevs atau Approved Revs berjalan, biarkan ekstensi itu meninjau ruang nama usulan, supaya hanya kata-kata dan "ya" yang diterima peninjau yang dipakai; "tidak" langsung berlaku ([privasi](../mediawiki/README.md#privacy)).

## Perlindungan

- [ ] **Lindungi templat usulan, templat yang dipakainya, dan formulirnya** untuk pengurus saja, karena semuanya menentukan jawaban setiap penyimpanan baru; jawaban lama sudah tercatat.
- [ ] **Nama halaman yang netral**, misalnya nomor, karena hasil dan riwayatnya menyebut usulan menurut nama halamannya, juga setelah usulan ditarik. Di Page Forms: `{{{info|page name=WikithonResponse:<unique number;start=1>}}}`, ditautkan dengan `#formlink`, karena `#forminput` meminta nama halaman ([Page Forms](https://www.mediawiki.org/wiki/Extension:Page_Forms/Linking_to_forms#The_one-step_process)).
- [ ] **Siapa yang membaca hasil:** secara bawaan, semua pembaca wiki. Hasil tidak mengutip usulan, tetapi menyebut halaman usulan, memuat kata kunci setiap kelompok, yaitu kata yang dipakai sedikitnya dua usulannya, serta menampilkan label dan catatan kurator, jadi catatan tidak memuat nama, kontak, atau usia. Riwayatnya menyimpan semua itu, juga setelah usulan ditarik. Membatasinya butuh ekstensi seperti Lockdown, yang menurut MediaWiki tidak bisa diandalkan untuk itu ([alasannya](https://www.mediawiki.org/wiki/Security_issues_with_authorization_extensions)). Benang Merah mengikutinya, dan `{{#benangmerah:}}` menampilkan tautan, bukan kelompok, bila pembaca yang tidak masuk log tidak boleh membaca hasilnya ([sematan](../mediawiki/README.md#5-show-the-priorities)).

## Operasional

- [ ] **Satu putaran setiap malam** selama usulan masih bisa berubah, dengan `OFFLINE=yes` dan `TIME_LIMIT` (bawaan `1h` per langkah), karena usulan yang disunting hanya ditautkan sampai putaran berikutnya memeriksanya, dan langkah yang macet dihentikan ([selama Wikithon](runbook.id.md#selama-wikithon)).
- [ ] **Surel cron dan jurnal hanya untuk administrator** (`MAILTO=`, grup `adm` dan `systemd-journal`), karena yang dicetak putaran bisa menyebut halaman usulan ([cron](runbook.id.md#atau-dengan-cron)).
- [ ] **Log dan cadangan hanya untuk administrator**, karena `round.log` bisa menyebut halaman, dan cadangan basis data memuat setiap usulan, log persetujuan, dan alasan tanda. Sertakan juga ketiga tabel ekstensi: `benangmerah_answer` tidak bisa dibuat ulang setelah templat berubah.
- [ ] **Ketahui apa yang dicatat hasil**, untuk siapa pun yang boleh membacanya: versi, model, dan pengaturan mesin, serta, memang sengaja, nama dan fitur prosesor server ([prinsip 6](principles.id.md#6-terbuka-untuk-diperiksa)); halaman, revisi, bahasa, dan tanda setiap usulan, dengan `read_first` sebagai ganti alasan tanda. Tidak pernah kata-kata, usia, atau sekolah.
- [ ] **Melupakan penulis yang memintanya:** catat penarikannya di `Special:BenangMerahConsent`, supaya usulan itu hilang dari tampilan dan ekspor berikutnya; setelah putaran berikutnya, sembunyikan teks revisi-revisi lama halaman hasil ([caranya](../mediawiki/README.md#results-saved-by-earlier-versions)). Log persetujuan tetap menyimpan catatannya.
- [ ] **Saat uji coba selesai, hapus semuanya sesuai urutan di panduan** ([menghapus semuanya](runbook.id.md#menghapus-semuanya)). Kalau ekstensinya hanya dikeluarkan dari `LocalSettings.php`, ketiga tabelnya tetap ada, begitu juga halaman hasil dengan setiap revisinya dan log persetujuan, yang lalu ditampilkan MediaWiki kepada semua orang. `removeData.php` menghapus hasil untuk selamanya dan, sesuai keputusan tuan rumah, juga log persetujuannya; tabelnya dihapus sesudahnya.

## Yang tidak bisa dilakukan alat ini

- **Memeriksa rentang usia.** Bila wiki membaca rentang usia dari halamannya, penulis di bawah 18 tahun yang mengisi rentang usia dewasa di setiap revisi dipakai tanpa catatan wali; biarkan `$wgBenangMerahAgeBandProperty` tidak diisi bila itu penting. Orang lain tidak bisa menghapus kewajiban catatan itu dengan menyunting halaman atau templat: hanya rentang usia dari penulisnya yang dihitung, dan rentang usia di bawah 18, atau kosong, di revisi mana pun membuat usulan tetap menunggu.
- **Memastikan wali setuju, atau siapa di balik sebuah akun.** Alat ini percaya pada catatan kurator dan pada akun yang membuat halaman.
- **Menemukan semua data pribadi.** Alat ini menemukan beberapa pola, misalnya nomor telepon, alamat dengan `Jl.` atau `RT`, dan tautan, ditambah kata-kata di daftar needs_care; nama atau cerita yang menunjuk seseorang tetap dikutip ([pemeriksaan](../engine/README.md#screening)). Alat ini tidak mendeteksi krisis: setiap usulan tetap perlu dibaca manusia.
- **Menyembunyikan atau menghapus halaman usulan**, atau isi cadangan lama.
- **Mengelompokkan dengan baik sendirian.** Mesin menyarankan sedikit kelompok, memberi tahu bila usulan-usulan tampak tidak lebih mirip daripada kebetulan, dan menyerahkan sebagian besar pengelompokan kepada kurator ([evaluasi](evaluation.md#choosing-the-grouping-rule), berbahasa Inggris).

## Yang sudah diperiksa

Tinjauan keamanan dan privasi yang dijalankan pengelola pada Desember 2026, bukan audit pihak luar, mendapati hal-hal ini aman: tampilan memperlakukan usulan dan hasil sebagai teks biasa, tidak pernah sebagai HTML; setiap perubahan butuh hak kurator dan token suntingan; halaman hasil tidak mengutip usulan; kutipan dibaca di setiap tampilan, hanya selama persetujuannya berlaku dan pembaca boleh membaca halamannya; revisi yang disembunyikan tidak pernah dibaca; log persetujuan hanya untuk mereka yang mengelola catatan persetujuan, dan "tidak" selalu menang; berkas putaran hanya bisa dibaca penggunanya dan dihapus di akhir putaran; model dikunci dengan checksum, tanpa telemetri. Sebagian besar perubahan yang dimintanya kini ada di kode, misalnya kutipan yang terikat pada revisi yang diperiksa, pemeriksaan dalam waktu linear dengan batas 20.000 karakter, batas waktu, jawaban yang dicatat per revisi, catatan wali, dan alasan tanda yang hanya untuk mereka yang mengelola catatan persetujuan. Sisanya ada di halaman ini.

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
