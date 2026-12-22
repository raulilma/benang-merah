# 006: Secara bawaan, hanya usulan yang penulisnya menyatakan "ya" yang dipakai

[English](006-consent-by-default.md)

- **Status:** diputuskan, terbuka untuk ditinjau panel, dalam batas aman
- **Diputuskan oleh:** pengelola
- **Tanggal:** 2026-12
- **Tinjauan panel:** belum

Sejak [#191](https://github.com/raulilma/benang-merah/pull/191), persetujuan yang dicatat kurator adalah persetujuan penulisnya sendiri, yang diberikan di luar wiki, misalnya di atas kertas, sedangkan persetujuan orang tua atau wali punya catatan tersendiri. Secara bawaan, usulan yang penulisnya belum 18 tahun, atau tidak mengisi rentang usia, memerlukan keduanya: catatan wali melengkapi "ya" dari penulisnya, tidak pernah menggantikannya ([catatan wali](../runbook.id.md#catatan-wali)). Jadi persetujuan di luar wiki yang disebut keputusan di bawah adalah persetujuan penulisnya, bukan persetujuan orang tua atau wali.

Sejak [#346](https://github.com/raulilma/benang-merah/pull/346), catatan persetujuan tersimpan di log yang hanya bisa dibaca pemegang hak `benangmerah-consent`, hak yang diberikan tuan rumah terpisah dari hak untuk mengelompokkan ([hak](../../mediawiki/README.md#rights), bahasa Inggris). Jadi akibat terakhir di bawah kini berlaku seperti itu, dan tuan rumah menjawab siapa yang boleh mencatat persetujuan wali dengan memberikan hak itu.

Sejak [#368](https://github.com/raulilma/benang-merah/issues/368), pernyataan "tidak" dalam mode opt-in tetap berlaku meskipun setelah itu halamannya disunting orang lain: hanya pembuat halamannya, atau catatan kurator yang lebih baru, yang bisa memberikan persetujuan lagi. Catatan kurator bahwa persetujuan wali ditarik berlaku dengan cara yang sama, apa pun isi pengaturan wali atau rentang usianya.

## Latar belakang

[Batas aman](../principles.id.md#batas-aman-yang-tetap) menyatakan bahwa tidak ada tulisan asli anak muda yang dipakai tanpa persetujuan mereka, atau tanpa persetujuan orang tua atau wali bila mereka belum 18 tahun. Namun saat itu ekstensi masih mengekspor, mengelompokkan, dan mengutip setiap usulan, kecuali halamannya masuk kategori keluar (opt-out) ([#90](https://github.com/raulilma/benang-merah/issues/90)). Siapa pun yang bisa menyunting halaman bisa melepas kategori itu, halaman yang dipindahkan meninggalkannya di pengalihan, dan salah ketik di pengaturan menyebut kategori kosong sementara ekspor tetap berjalan.

## Keputusan

Ekstensi berjalan dalam mode opt-in, kecuali wiki mengaturnya lain. Usulan hanya diekspor, dikelompokkan, dan dikutip bila penulisnya menyatakan "ya" dalam suntingannya sendiri, atau bila kurator mencatat persetujuan yang diberikan di luar wiki, misalnya persetujuan orang tua atau wali, di `Special:BenangMerahConsent` beserta alasannya. "Ya" yang ditambahkan orang lain ke halaman itu tidak dihitung. Pernyataan "tidak", dan catatan kurator bahwa persetujuan sudah ditarik, selalu menang, sejak tampilan dan ekspor berikutnya. Usulan yang halamannya dipindahkan diikuti ke judul barunya. Pengaturan persetujuan yang tidak bisa dipakai menghentikan ekspor dan membuat semua usulan tidak ditampilkan. Mode opt-out tetap ada sebagai pengaturan, untuk Wikithon yang semua penulisnya sudah dewasa ([privasi](../../mediawiki/README.md#privacy), bahasa Inggris).

Catatan ini tidak memutuskan kalimat pertanyaan persetujuannya. Formulir di wiki pengembangan berisi teks sementara, ditandai sebagai draf, untuk ditulis oleh tuan rumah dan panel anak muda, dalam bahasa Indonesia dan bahasa daerah.

## Akibatnya

- Usulan tanpa "ya" tidak diekspor, tetapi dihitung dalam laporan ekspor, menurut alasannya, sehingga tuan rumah bisa melihat berapa banyak usulan yang masih menunggu persetujuan.
- Sebelum Benang Merah memakai apa pun di sebuah wiki, wiki itu perlu pertanyaan persetujuan di formulirnya, kategori persetujuan dan kategori keluar yang sama-sama punya halaman, dan templat yang dilindungi.
- Usulan yang diketikkan orang lain untuk penulis muda perlu dicatat kurator, karena penulisnya adalah akun yang membuat halaman itu.
- Catatan persetujuan tersimpan di log yang hanya bisa dibaca kurator, masing-masing dengan alasan yang bisa diperiksa kurator lain.

## Pertanyaan terbuka untuk panel

- Apa bunyi pertanyaan persetujuannya, dalam bahasa Indonesia dan dalam setiap bahasa daerah, dan apa yang perlu ditanyakan kepada orang tua atau wali?
- Haruskah usulan yang masih menunggu persetujuan tetap dihitung dalam kelompok, tanpa kata-katanya?
- Siapa yang boleh mencatat persetujuan wali, dan apa yang perlu disimpan kurator sebagai bukti, dan di mana?
