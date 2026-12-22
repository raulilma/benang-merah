# 004: Halaman hasil menunjuk ke usulan, bukan menyalinnya

[English](004-pointers-not-copies.md)

- **Status:** diputuskan, terbuka untuk ditinjau panel, dalam batas aman
- **Diputuskan oleh:** pengelola
- **Tanggal:** 2026-12
- **Tinjauan panel:** belum

Sejak [006](006-consent-by-default.id.md), secara bawaan usulan hanya dipakai dengan persetujuan penulisnya, dan usulan yang halamannya dipindahkan diikuti ke judul barunya. Sejak [#167](https://github.com/raulilma/benang-merah/issues/167), hasil menyebut halaman setiap usulan lewat id-nya dan revisi yang diperiksa mesin, dan usulan hanya dikutip selama isinya masih sama dengan yang diperiksa. Sejak [#191](https://github.com/raulilma/benang-merah/pull/191), secara bawaan usulan yang penulisnya belum 18 tahun juga memerlukan catatan kurator bahwa orang tua atau wali setuju, sebagai tambahan atas "ya" dari penulisnya.

## Latar belakang

Versi ekstensi sebelumnya menyimpan salinan kata-kata setiap usulan yang dikutip sebuah hasil. Memilih keluar memang menyembunyikan kutipannya, tetapi kata-kata itu tetap ada di halaman hasil, riwayatnya, diff-nya, tampilan mentahnya, dan API, dan usulan yang halamannya sudah dihapus masih dikutip utuh ([#63](https://github.com/raulilma/benang-merah/issues/63)).

## Keputusan

Halaman hasil hanya menyimpan penunjuk ke setiap usulan: id-nya dan bahasa tempat usulan itu ditulis. `Special:BenangMerah` membaca kata-katanya dari halaman usulan itu sendiri setiap kali menampilkannya, dan hanya selama halaman itu ada, teksnya tidak disembunyikan, pembaca boleh membacanya, dan usulan itu tidak memilih keluar. Kalau tidak, tampilan itu menyebutkan bahwa usulan sudah ditarik, tanpa kata-kata dan tanpa namanya. Sejak [#81](https://github.com/raulilma/benang-merah/pull/81), usulan yang diberi tanda oleh mesin untuk dibaca manusia ditautkan, bukan dikutip. Penyimpanan yang akan memasukkan kembali kata-kata itu ditolak ([#73](https://github.com/raulilma/benang-merah/pull/73), [privasi](../../mediawiki/README.md#privacy), bahasa Inggris).

Keputusan ini sekarang bagian dari [batas aman](../principles.id.md#batas-aman-yang-tetap), jadi panel bisa memperketatnya, tetapi tidak bisa membatalkannya.

## Akibatnya

- Usulan yang memilih keluar, atau yang halamannya dihapus atau disembunyikan, langsung hilang dari semua tampilan, dan tidak ada revisi hasil yang menyimpan teksnya. Yang tetap ada di riwayat adalah kata kunci setiap kelompok, dan label yang disarankan mesin dari kata kunci itu: kata yang dipakai sedikitnya dua usulan dalam kelompok itu ([prinsip 10](../principles.id.md#10-apa-yang-disimpan)).
- Riwayat menunjukkan usulan mana yang menjadi pokok sebuah keputusan, tetapi tidak menunjukkan isinya saat itu. Kutipan menampilkan usulan seperti bunyi halamannya sekarang, yaitu yang sudah diperiksa mesin: begitu halamannya berubah setelah putaran, tampilan menautkannya dengan catatan bahwa usulan itu berubah, tanpa kata-katanya, sampai putaran berikutnya.
- Di wiki tanpa Semantic MediaWiki, tampilan itu menautkan ke setiap usulan, bukan mengutipnya. Usulan yang halamannya dipindahkan dihitung sebagai sudah ditarik.
- Hasil yang disimpan oleh versi sebelumnya masih memuat kata-kata di riwayatnya sampai pengurus menyembunyikan revisi-revisi itu ([caranya](../../mediawiki/README.md#results-saved-by-earlier-versions), bahasa Inggris).

## Pertanyaan terbuka untuk panel

- Kalau penulis mengubah usulannya setelah dikelompokkan, perlukah kutipan menampilkan bunyinya yang sekarang, atau menyebutkan bahwa usulan itu sudah berubah?
- Bagaimana sebuah kelompok sebaiknya menampilkan usulan yang ditarik setelah pengelompokan, dan apakah usulan itu masih perlu dihitung?
