# Panduan kurator

[English](curator-guide.md)

Panduan ini untuk Anda kalau sebuah wiki yang menjalankan Benang Merah menjadikan Anda kurator. Isinya, dengan kata-kata sederhana: cara membaca hasil pengelompokan, apa gunanya setiap tombol, apa yang perlu dilakukan setelah mesin berjalan lagi, dan, kalau Anda juga mengelola catatan persetujuan, cara mencatatnya. Tombol dan pesan ditulis di sini persis seperti yang ditampilkan wiki dalam bahasa Indonesia; [panduan berbahasa Inggris](curator-guide.md) menuliskannya seperti yang ditampilkan wiki dalam bahasa Inggris. Tautan **Bantuan** di bagian atas `Special:BenangMerah` dan `Special:BenangMerahConsent` membuka panduan ini kalau wiki ditampilkan dalam bahasa Indonesia atau dalam bahasa seperti bahasa Jawa, Bali, atau Banjar, dan panduan berbahasa Inggris kalau tidak.

Gambar-gambarnya berasal dari wiki uji proyek ini, diambil oleh pengujian otomatisnya pada 22 Desember 2026. Gambar itu menampilkan Wikithon sintetis: 72 usulan rekaan untuk pengujian, bukan tulisan sungguhan.

## Apa yang dikerjakan kurator

Dalam sebuah Wikithon, wiki mengajukan pertanyaan kepada anak muda, dan setiap jawaban adalah sebuah usulan: halaman tersendiri di wiki, dalam bahasa yang dipilih penulisnya. Benang Merah membaca usulan yang boleh dipakai dan menyarankan kelompok usulan yang tampaknya bergagasan sama, dalam bahasa apa pun usulan itu ditulis. Sarannya sering belum lengkap: pada data uji sintetis, kelompok yang disarankannya kebanyakan tepat, tetapi sebagian besar usulan yang bergagasan sama dibiarkannya terpisah ([evaluasi](evaluation.id.md)). Jadi Andalah yang membaca usulan dan membetulkan kelompoknya.

Wiki tuan rumah yang memutuskan siapa mengerjakan apa, dengan dua hak:

- **Hak kurasi** (`benangmerah-curate`) membuat Anda bisa melakukan semua yang dijelaskan panduan ini di `Special:BenangMerah`, kecuali melihat usulan yang ditandai dan catatan persetujuan.
- **Hak mengelola catatan persetujuan** (`benangmerah-consent`) membuat Anda bisa mencatat persetujuan di `Special:BenangMerahConsent`, membaca log persetujuan, dan melihat usulan mana yang ditandai beserta alasannya. Tuan rumah bisa memberikannya kepada Anda, bisa juga tidak; Anda bisa memegang satu hak tanpa yang lain. Catatan ini menyebut sesuatu tentang penulisnya, misalnya bahwa seorang penulis belum berusia 18 tahun, jadi simpan apa yang Anda lihat di sana untuk diri Anda sendiri dan untuk proses tuan rumah.

Setiap perubahan yang Anda buat adalah suntingan biasa pada halaman hasil: riwayat halaman menunjukkan nama Anda, ringkasan singkat, dan waktunya. Siapa pun yang memegang hak kurasi bisa membatalkannya. Anda tidak bisa merusak apa pun untuk selamanya.

Benang Merah tidak pernah memberi skor, memeringkat, atau menilai orang. Alat ini tidak menebak suasana hati siapa pun dan tidak mendeteksi krisis: setiap usulan tetap dibaca manusia. Kalau ada usulan yang membuat Anda khawatir, sampaikan kepada tim tuan rumah.

## Mencari hasil

![Daftar di Special:BenangMerah: tabel Wikithon yang sudah punya hasil pengelompokan, dengan jumlah usulan, kelompok, suara unik, usulan yang ditandai, dan kelompok prioritas masing-masing, serta siapa yang terakhir mengubahnya](img/mediawiki-list-id.png)

`Special:BenangMerah` mencantumkan "Wikithon yang sudah punya hasil pengelompokan". Untuk setiap Wikithon, tabelnya memberi jumlah usulan, kelompok, suara unik, dan usulan yang ditandai, berapa kelompok yang menjadi prioritas, dan perubahan terakhirnya. Pilih sebuah Wikithon untuk membuka hasilnya.

## Membaca hasil

![Hasil sintetis seperti yang dilihat pembaca: ringkasan, tabel bahasa, catatan tentang kebetulan, lalu kelompok-kelompok pertama dengan keterangan, kata kunci, dan kutipannya](img/mediawiki-result-id.png)

Dari bagian atas sebuah hasil:

- **Ringkasan.** Berapa usulan dalam hasil itu, berapa kelompok, berapa usulan yang masuk kelompok, berapa suara unik, dan berapa yang ditandai, lalu tabel "Bahasa yang dipakai dalam usulan". "Halaman hasil:" menautkan ke halaman yang menyimpan hasil itu dan ke riwayatnya.
- **Catatan tentang kebetulan.** Kalau usulan-usulannya tidak tampak lebih mirip daripada teks yang tidak berkaitan, sebuah catatan di atas kelompok berbunyi: "Usulan-usulan ini tidak lebih mirip daripada teks yang tidak berkaitan, yang hanya mirip secara kebetulan; anggap kelompok yang disarankan sebagai petunjuk lemah." Buka "Cara mesin membandingkannya dengan kebetulan" untuk melihat tiga angka: berapa pasangan usulan yang kemiripannya mencapai batas bawah mesin, kira-kira berapa pasangan seperti itu yang sudah diberikan kalimat yang berbeda secara kebetulan, dan seberapa sering kebetulan saja memberi pasangan sebanyak itu atau lebih. Kalau dua angka pertama berdekatan, kelompoknya hanya petunjuk lemah: baca setiap usulan, termasuk suara unik, sebelum memercayai sebuah kelompok.
- **Kelompok.** "Setiap kelompok memuat usulan yang tampaknya bergagasan sama, dalam bahasa apa pun usulan itu ditulis." Setiap kelompok punya judul, yaitu labelnya, atau nama biasa seperti "Kelompok g12" kalau belum berlabel: mesin tidak menyarankan label untuk kelompok berisi dua usulan, atau untuk kelompok yang usulannya tidak berbagi kata kunci selain kata-kata dari pertanyaannya, dan Anda bisa memberinya label. Di bawah judul ada keterangan kelompok:
  - jumlah usulannya, misalnya "5 usulan";
  - id-nya, misalnya "kelompok g3", yang tidak berubah walaupun labelnya berubah;
  - siapa yang memberi labelnya, "label yang disarankan mesin" atau "label dari kurator", hanya kalau kelompok itu punya label;
  - "kepaduan" dan sebuah angka dari 0 sampai 1: seberapa dekat usulan-usulannya, rata-rata, dengan titik tengah kelompok. Makin tinggi, makin dekat.

  Penanda di samping judul menunjukkan statusnya, "Belum ditinjau", "Dikonfirmasi", "Ditolak", atau "Digabungkan", dengan "Prioritas" untuk kelompok prioritas dan "Di ambang batas" untuk kelompok yang bertanda demikian. Penanda kecil menyebut berapa usulannya dalam setiap bahasa, misalnya "Bahasa Jawa: 2". Lalu ada "Kata kunci:", kata yang sama-sama dipakai sedikitnya dua usulannya, dan "Dengan kata-kata mereka sendiri": beberapa usulan yang dikutip dengan kata-kata dan bahasa penulisnya sendiri, masing-masing dengan "Ditulis dalam bahasa Jawa:" dan tautan ke halamannya, serta "Versi penulis sendiri dalam bahasa Indonesia" kalau penulisnya menulis versi itu. "Semua 5 usulan dalam kelompok ini" membuka daftar usulannya; kelompok yang berisi lebih dari 50 usulan menautkan dari sana ke halaman yang memuat semuanya. Begitu sebagian usulan sebuah kelompok tidak boleh lagi ditampilkan, misalnya karena ditarik, label dari mesin hanya ditampilkan selama masih ada sedikitnya tiga usulan lain yang boleh ditampilkan, dan kata kuncinya selama masih ada sedikitnya dua, karena keduanya kata-kata penulisnya sendiri.
- **Di ambang batas.** Kelompok bertanda "Di ambang batas:" berada di tepi ambang batas mesin. Kalau mesin mengelompokkan sedikit lebih ketat, kelompok itu akan terpecah; kalau sedikit lebih longgar, lebih banyak usulan akan masuk ke dalamnya. Komputer lain, atau beberapa usulan tambahan, bisa membentuknya secara berbeda. Tanda itu menyebut apa yang perlu diperiksa: baca lagi usulan-usulannya untuk melihat apakah semuanya berbagi satu gagasan, atau telusuri suara unik dan kelompok lain untuk mencari usulan yang cocok di sana. "Tanda ini hanya petunjuk tentang pengelompokan, bukan tentang usulan atau orang yang menulisnya." Tanda itu tidak mengubah apa pun dengan sendirinya; hanya kurator yang bisa.
- **Suara unik.** "Usulan yang gagasannya tidak sama dengan usulan lain. Usulan ini tetap disimpan dan ditampilkan, tidak pernah dibuang." Gagasan yang hanya diangkat satu orang bisa sama pentingnya dengan kelompok besar, jadi baca juga bagian ini.
- **Usulan yang ditandai.** "Usulan yang mungkin perlu dicek manusia", misalnya usulan tanpa teks, usulan yang hampir sama dengan usulan sebelumnya, atau usulan yang memuat sesuatu yang tampak seperti nomor telepon. "Tanda ini hanya saran, bukan penilaian, dan tidak ada yang dihapus karenanya." Hanya kurator yang memegang hak mengelola catatan persetujuan yang melihat daftar ini dan alasannya. Semua orang lain, termasuk kurator yang tidak memegang hak itu, hanya melihat satu baris sebagai gantinya: "Beberapa usulan tidak dikutip di sini. Masing-masing bisa dibaca di halamannya sendiri."

Sebuah usulan hanya dikutip kalau boleh dipakai: secara bawaan, penulisnya sudah menyatakan "ya" dan kurator sudah mencatat bahwa orang tua atau wali setuju, atau bahwa penulisnya sudah berusia 18 tahun ke atas (lihat [Mengelola catatan persetujuan](#mengelola-catatan-persetujuan)). Usulan yang Anda tahu ada tetapi tidak Anda temukan mungkin sedang menunggu salah satunya, atau, di wiki yang meninjau suntingan sebelum pembaca melihatnya, menunggu peninjau.

### Arti angka-angkanya

Angka-angka tentang seberapa dekat usulan hanya petunjuk tentang apa yang diukur komputer, tidak pernah skor untuk sebuah usulan atau seseorang. Angka itu paling tinggi 1 dan bukan persentase:

- **Kepaduan**, pada sebuah kelompok: seberapa dekat usulan-usulannya, rata-rata, dengan titik tengahnya, dari 0 sampai 1.
- **Kemiripan**, di bawah setiap usulan pada halaman usulan sebuah kelompok: "kemiripan dengan anggota lain kelompok buatan mesin", paling tinggi 1. Usulan yang dipindahkan kurator menunjukkan "dipindahkan ke sini oleh kurator, jadi tidak diukur mesin".
- **Kelompok terdekat**, di bawah setiap usulan pada halaman suara unik: kelompok yang paling dekat dengannya dan seberapa mirip, "di bawah ambang batas pengelompokan" hasil itu.
- **Ambang batas pengelompokan**, di baris di atas daftar pada kedua halaman itu: "mesin menyatukan usulan ke dalam satu kelompok selama kemiripan rata-rata di antara usulan itu setidaknya sebesar itu."

Hanya kurator yang melihat kemiripan dan kelompok terdekat.

Angka yang tinggi tidak membuktikan bahwa dua usulan berbagi gagasan, dan angka yang rendah tidak membuktikan sebaliknya. Hanya dengan membacanya Anda bisa tahu.

## Bertindak pada kelompok

![Sebuah kelompok seperti yang dilihat kurator, dengan "Tinjau kelompok g1" terbuka: tombol untuk mengonfirmasi, menolak, atau menjadikannya prioritas, kolom label dalam bahasa Inggris dan Indonesia, catatan, dan tautan untuk menggabungkannya serta memindahkan usulannya](img/mediawiki-curate-id.png)

Di bawah setiap kelompok, buka "Tinjau kelompok g1" (dengan id kelompok itu sendiri) untuk melihat kendalinya. Di bawah "Keputusan untuk kelompok g1":

| Tombol | Gunanya |
|---|---|
| **Konfirmasi** | Menyatakan bahwa kelompok itu memuat satu gagasan. Setelah itu, kelompok tersebut mempertahankan usulannya saat mesin berjalan lagi. |
| **Tolak** | Menyatakan bahwa kelompok itu tidak memuat satu gagasan. Kelompoknya tetap ada di halaman, bertanda "Ditolak", jadi usulannya tidak hilang. |
| **Jadikan prioritas**, **Hapus prioritas** | "Kelompok prioritas tampil di setiap halaman yang menyematkan hasil ini": halaman wiki mana pun yang menampilkannya, misalnya halaman Wikithon itu sendiri kalau halaman itu menampilkannya. |
| **Simpan label** | Menyimpan kolom "Label dalam bahasa Inggris", "Label dalam bahasa Indonesia", dan bahasa lain yang ditampilkan: "Nama singkat untuk gagasan yang sama dalam kelompok ini. Kosongkan kolom sebuah bahasa untuk menghapus label dalam bahasa itu." |
| **Simpan catatan** | Menyimpan "Catatan untuk kelompok g1": "Konteks untuk kurator lain dan pembaca. Simpan catatan kosong untuk menghapusnya." Pembaca juga melihatnya, jadi jangan tulis apa pun tentang penulis di sana. |

Di bawah kendali itu ada dua tautan.

**"Gabungkan kelompok g1 ke kelompok lain"** membuka halaman tersendiri:

![Halaman penggabungan kelompok g15, kelompok berisi dua usulan yang bertanda di ambang batas, dengan menu kelompok tujuan penggabungan, yang dimulai dengan "Pilih kelompok"](img/mediawiki-merge-id.png)

Baca lagi usulan-usulan kelompok itu lebih dulu: halaman ini menautkan ke semuanya. Di "Gabungkan kelompok g15 ke", menunya dimulai dengan "Pilih kelompok", jadi tidak ada yang terjadi tanpa sengaja. Pilih kelompoknya, lalu pilih **Gabungkan**, atau **Batalkan** untuk kembali ke kelompok itu. "Usulannya pindah ke kelompok yang dipilih. Tidak ada yang dihapus: penggabungan bisa dibatalkan dari kelompok tujuan." Di kelompok tujuan, di bawah "Digabungkan ke kelompok ini", **Batalkan penggabungan** memisahkannya lagi.

**"Pindahkan usulan kelompok g1, atau buat kelompok baru dari sebagian usulannya"** membuka halaman usulan kelompok itu, paling banyak 500 sekaligus. Centang kotak setiap usulan yang akan dipindahkan. Di "Pindahkan usulan yang dipilih ke", menunya dimulai dengan "Pilih tujuannya": pilih kelompok lain, atau "suara unik, keluar dari semua kelompok", lalu pilih **Pindahkan**. Atau pilih **Buat kelompok baru dari usulan yang dipilih**, dengan sedikitnya dua usulan dicentang; kelompok baru itu belum berlabel, supaya Anda bisa memberinya label. Suara unik punya halaman yang sama: di bawahnya, buka "Pindahkan suara unik ke sebuah kelompok, atau buat kelompok baru dari sebagiannya". "Sebuah kelompok berisi setidaknya dua usulan: kelompok yang tinggal punya satu usulan dibubarkan, dan usulan itu pindah ke suara unik."

Setelah setiap tindakan, halaman terbuka di tempat perubahannya terlihat, misalnya di kelompok itu atau di daftar tempat Anda memilih usulan, dan menyebut "Tersimpan, dengan ringkasan suntingan" beserta ringkasannya. Di sampingnya, "lihat perubahannya" menunjukkan apa yang berubah, dan "batalkan" membatalkannya. Kalau kurator lain mengubah kelompok yang sama di sela waktu itu, tidak ada yang disimpan: halaman menampilkan hasil seperti sekarang, menyebut kelompok yang berubah, dan menyimpan apa yang sudah Anda ketik, supaya Anda bisa melihat lagi dan memutuskan.

Untuk membatalkan perubahan yang lebih lama, buka "riwayat" di samping "Halaman hasil:", lalu batalkan suntingannya di sana, seperti di halaman wiki mana pun.

## Setelah mesin berjalan lagi

Selama anak muda masih menulis, mesin bisa mengelompokkan usulan lagi setiap malam, supaya usulan baru mendapat tempatnya. Hasil kerja Anda tetap ada: kelompok yang Anda konfirmasi, tolak, gabungkan, atau isi dengan usulan yang Anda pindahkan mempertahankan usulan dan keputusan Anda, dan usulan yang Anda pindahkan tetap di tempat yang Anda pilih. Perhatikan hal-hal ini:

- **baru**: di halaman usulan sebuah kelompok dan di halaman suara unik, usulan yang ditambahkan putaran terakhir bertanda "baru".
- **Saran.** Kelompok yang dipertahankan bisa menyebut "Ada 3 usulan yang disarankan untuk kelompok g1 sejak impor terakhir": mesin sekarang menempatkan usulan itu bersama usulan kelompok tersebut. Usulan itu tetap di tempatnya sampai Anda memutuskan. Di halaman usulan kelompok itu, di bawah "Disarankan untuk kelompok ini", centang usulannya, lalu pilih **Pindahkan ke kelompok ini** atau **Jangan sarankan lagi**. Usulan yang tidak disarankan lagi tetap di tempatnya, dan putaran berikutnya tidak menyarankannya lagi untuk kelompok itu.
- **Tidak disarankan lagi.** "Ada 2 usulan yang tidak disarankan lagi untuk kelompok g1" membuka daftar usulan itu. **Boleh disarankan lagi** membuat putaran berikutnya boleh menyarankan usulan yang dicentang lagi; usulannya tidak dipindahkan.
- **Keputusan yang perlu dilihat.** Kalau sebuah putaran tidak bisa memastikan label, catatan, atau prioritas milik kelompok baru yang mana, putaran itu tidak menebak. Keputusan itu disimpan di "Keputusan yang perlu dilihat", di atas kelompok, beserta tempat usulan kelompok itu sekarang. Pilih kelompok di "Berikan keputusan kelompok g5 ke", lalu pilih **Berikan**, atau pilih **Keluarkan dari daftar** kalau keputusan itu sudah tidak berlaku.
- **Usulan yang ditarik.** Usulan yang ditarik penulisnya keluar dari kelompoknya. Kelompok yang Anda pertahankan lalu kehilangan label dari mesin dan kata kuncinya, kecuali kalau mesin membentuk kelompok yang sama tanpa usulan itu: beri kelompok itu label Anda sendiri. Label dan catatan yang ditulis kurator tetap ada, jadi kalau Anda tahu sebuah usulan ditarik, hapus kata-kata yang berasal dari usulan itu.

Ringkasan suntingan setiap putaran, di riwayat halaman, menyebut apa yang dibawa serta dan apa yang perlu dilihat.

## Usulan serupa dalam bahasa lain

Di halaman usulan sebuah kelompok, dan di halaman suara unik, sebuah usulan bisa menampilkan baris "usulan serupa dalam bahasa lain:" dengan paling banyak tiga usulan dalam bahasa lain yang menurut mesin paling dekat dengannya, dari yang terdekat. Masing-masing ditautkan dengan nama halamannya, beserta bahasanya dan tempatnya sekarang: "kelompok ini", kelompok lain, yang ditautkan ke halaman usulan kelompok itu, atau "suara unik".

Pakai baris itu kalau sebuah usulan ditulis dalam bahasa yang tidak Anda baca: baris itu menunjuk usulan dalam bahasa lain untuk dibaca berdampingan. "Dekat berarti tampaknya membahas hal yang serupa. Itu perkiraan komputer, bukan penilaian terhadap siapa pun, jadi baca keduanya sebelum memindahkan salah satunya." Baris itu tidak menampilkan angka, dan di halaman-halaman ini hanya kurator yang melihatnya. Pada data uji sintetis, 30 dari 36 usulan serupa yang ditemukan mesin memang membahas gagasan yang sama, dan 33 dari 63 usulan tidak mendapat satu pun, jadi usulan tanpa baris itu tetap bisa bergagasan sama dengan usulan lain ([evaluasi, dalam bahasa Inggris](evaluation.md#closest-proposals-in-other-languages-1)).

## Mengelola catatan persetujuan

Bagian ini hanya untuk Anda kalau tuan rumah memberi Anda hak mengelola catatan persetujuan.

Secara bawaan, Benang Merah hanya memakai sebuah usulan kalau kedua hal ini terpenuhi:

1. **Penulisnya menyatakan "ya"**: di wiki, dalam suntingannya sendiri, atau di luar wiki, misalnya di atas kertas, yang Anda catat.
2. **Untuk penulis di bawah 18 tahun, orang tua atau wali setuju**, atau penulisnya sudah berusia 18 tahun ke atas, sesuai pendaftaran tuan rumah sendiri. Ini juga Anda catat. Kalau wiki menanyakan rentang usia penulis di halamannya, usulan yang halamannya selalu memberi 18 tahun ke atas tidak memerlukan catatan itu, kecuali tuan rumah memintanya untuk setiap usulan.

Pernyataan "tidak" selalu menang, begitu pula catatan bahwa persetujuan sudah ditarik, walaupun halamannya menyatakan "ya". Kalau kemudian persetujuan dicatat lagi, yang berlaku adalah catatan terbaru: untuk setiap usulan, catatan terbaru tentang persetujuan penulis, dan catatan terbaru tentang persetujuan wali atau usia penulis. Catatan berlaku sejak tampilan dan ekspor berikutnya.

Pernyataan "tidak" di halaman juga mengakhiri persetujuan yang Anda catat sebelumnya. Kalau pernyataan itu kemudian dihapus oleh orang lain, bukan oleh pembuat halamannya, usulan itu tetap tidak dipakai sampai pembuat halamannya menyatakan "ya" di halaman, atau sampai Anda mencatat persetujuan lagi. Catat hanya kalau penulisnya memang sudah menyampaikannya kepada Anda. Kalau penulis menyampaikan "tidak" di luar wiki, catat "Persetujuan ditarik": catatan itu tidak bisa dibatalkan dengan menyunting halaman.

### Formulirnya

Di `Special:BenangMerahConsent` ("Catat persetujuan untuk usulan"):

1. Di "Halaman usulan:", tulis judul halaman itu saat ini. Atau, untuk banyak usulan sekaligus, pakai "Atau beberapa halaman usulan, satu per baris:", paling banyak 100 halaman, misalnya untuk satu kelas yang formulirnya kembali bersamaan. Setiap halaman mendapat catatannya sendiri di log, dengan alasan yang sama.
2. Di "Yang dicatat:", pilih salah satu:
   - "Penulis memberi persetujuan di luar wiki, misalnya di atas kertas"
   - "Persetujuan ditarik"
   - "Orang tua atau wali setuju, di luar wiki"
   - "Penulis sudah berusia 18 tahun ke atas, sesuai pendaftaran tuan rumah sendiri"
   - "Persetujuan orang tua atau wali, atau catatan bahwa penulis sudah berusia 18 tahun ke atas, ditarik"
3. Di "Alasan:", "Jelaskan bagaimana dan kapan ini diberikan supaya kurator lain bisa memeriksanya. Jangan tulis nama, kontak, atau usia: catatan ini tetap tersimpan di wiki."
4. Pilih **Catat**.

Setelah itu, halaman menyebut apa yang dicatat dan, untuk satu halaman saja, menautkan ke "Lihat catatan untuk halaman ini". Judul yang tidak menunjuk halaman yang boleh Anda baca tidak dicatat, dan halaman menyebutkannya. Simpan formulir yang sudah ditandatangani, atau apa pun yang diminta proses tuan rumah, di tempat yang ditentukan tuan rumah, di luar wiki: Benang Merah hanya mencatat bahwa wali setuju.

### Daftar tunggu

Di bawah formulir, "Menunggu persetujuan orang tua atau wali" mencantumkan usulan yang tinggal menunggu catatan itu: penulisnya sudah menyatakan "ya" (atau, di wiki dengan mode *opt-out*, tidak menyatakan "tidak"). Pilih Wikithon-nya di "Wikithon:", lalu pilih **Tampilkan usulan yang menunggu**. Menu itu hanya memuat Wikithon yang halamannya boleh Anda baca, dan daftarnya hanya memuat judul usulan yang boleh Anda baca, 100 sekaligus.

Centang usulan yang persetujuannya sudah kembali, lalu pilih **Masukkan usulan yang dicentang ke formulir**, atau ambil semua usulan di halaman daftar itu dengan **Masukkan 12 usulan ini ke formulir** (tombolnya menyebut jumlahnya). Usulan itu masuk ke kolom untuk beberapa halaman usulan. Pilih yang dicatat, tulis alasannya, lalu pilih **Catat**. Setelah itu, daftarnya menampilkan usulan yang masih menunggu.

Usulan yang ditandai "Persetujuannya, atau catatan 18 tahun ke atas, sudah ditarik." juga menunggu, tetapi mungkin walinya sudah menyatakan "tidak". Baca dulu catatannya lewat tautan di sebelahnya. Usulan itu hanya masuk ke formulir kalau Anda mencentangnya, tidak lewat tombol untuk seluruh halaman.

Kalau wiki tidak meminta persetujuan wali, halaman itu menyebutkannya, dan tidak ada usulan yang menunggu. Usulan yang persetujuannya Anda catat sudah ditarik tetap tidak dipakai.

## Bacaan lanjutan

- [README ekstensi](../mediawiki/README.md) (bahasa Inggris), untuk tuan rumah dan pengurus wiki: setiap pengaturan, hak akses, dan apa yang ditampilkan setiap halaman.
- [Panduan menjalankan di wiki](runbook.id.md), untuk tim wiki sendiri: cara putaran berjalan, catatan wali, dan cara menghapus semuanya.
- [Prinsip-prinsip](principles.id.md): apa yang akan dan tidak akan dilakukan Benang Merah.
