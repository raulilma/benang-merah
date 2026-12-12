# Evaluasi: ringkasan dalam bahasa Indonesia

[English](evaluation.md)

Halaman ini meringkas [evaluasi Benang Merah](evaluation.md), yang lengkapnya berbahasa Inggris; setiap temuan menautkan ke bagiannya. Angkanya sama, ditulis dengan cara Indonesia (0,89 untuk 0.89).

## Pertanyaannya

Benang Merah menyarankan kelompok di antara usulan kebijakan Wikithon. Evaluasi ini bertanya: apakah gagasan yang sama, ditulis dalam bahasa Bali, Banjar, Bugis, Jawa, Madura (lima bahasa fokus), atau Indonesia, masuk ke kelompok yang sama? Datanya dari tiga sumber:

- **NusaX** ([Winata dkk., 2023](https://aclanthology.org/2023.eacl-main.57/)): berisi 1.000 kalimat komentar dan ulasan berbahasa Indonesia, masing-masing diterjemahkan penutur asli ke sepuluh bahasa daerah dan bahasa Inggris. Korpus ini menguji terjemahan, bukan gagasan sama dalam kata-kata berbeda.
- **LoraxBench** ([Aji dan Cohn, 2025](https://aclanthology.org/2025.emnlp-main.881/)): memuat 250 kalimat bahasa Indonesia yang berlainan dari Wikipedia dan berita, diterjemahkan penutur asli ke bahasa lain di Indonesia, termasuk Sasak, yang tidak ada di NusaX. Korpus ini juga hanya menguji terjemahan, dan kalimatnya yang panjang dan penuh nama mudah dicocokkan.
- **Wikithon sintetis** ([`data/synthetic/`](../data/synthetic/README.md)): berisi 72 usulan rekaan yang ditulis pengelola repositori ini, sebagian besar membawa salah satu dari 14 gagasan. Hanya set ini yang memuat gagasan sama dalam kata-kata berbeda, tetapi kecil dan tanpa satu pun usulan sungguhan: **hanya pemeriksaan kasar** (*smoke check*), bukan tolok ukur.

## Temuannya

Butir-butir bagian [In short](evaluation.md#in-short):

- **Ya, asalkan vektornya dipusatkan per bahasa.** Dengan `e5-small`, model bawaan, terjemahan yang benar ada di urutan pertama (top 1) untuk 89% kalimat bahasa fokus, dan pengelompokannya mencapai ARI 0,87 (kecocokan dengan kunci jawaban; paling tinggi satu). Bugis (0,73) dan Madura (0,84) tertinggal dari tiga lainnya (0,94 sampai 0,99) ([retrieval](evaluation.md#retrieval), [pengelompokan](evaluation.md#grouping)).
- **Pemusatan lebih penting daripada pilihan model.** Tanpa pemusatan, `e5-small` hanya mencapai 71%, kurang dari pembanding yang hanya melihat ejaan (84%). Pemusatan juga bertahan dalam uji tekanan, ketika bahasa dan isi tulisan saling berkaitan ([uji tekanan](evaluation.md#stress-test)).
- **Ambang terjemahan NusaX adalah batas atas, bukan titik awal.** Usulan bergagasan sama dalam kata-kata berbeda tidak semirip terjemahan: di Wikithon sintetis, memulai dari ambang itu (0,32 untuk `e5-small`) menurunkan ARI dari 0,16 ke 0,14 dan menambah suara unik (usulan tanpa kelompok) dari 34 ke 44. Jadi mesin memulai dari datanya ([alasannya](evaluation.md#why-the-engine-does-not-start-from-it)).
- **Tidak ada kelompok di bawah batas bawah.** Sejak [#109](https://github.com/raulilma/benang-merah/issues/109), ambang `e5-small` tidak pernah di bawah 0,28, kemiripan yang hanya dicapai satu dari seratus pasangan kalimat NusaX yang berlainan isi dan bahasa. ARI di NusaX naik dari 0,79 ke 0,87; di Wikithon sintetis, ikatannya lebih sedikit tetapi lebih aman, dan ARI turun dari 0,29 ke 0,16 ([NusaX](evaluation.md#grouping), [Wikithon sintetis](evaluation.md#why-the-engine-does-not-start-from-it)).
- **HDBSCAN menyamai mesin pada terjemahan, dan lebih baik pada kata-kata berbeda.** Dengan pengaturan yang dipilih tanpa melihat jawaban, HDBSCAN mencapai ARI 0,87 di NusaX, sama dengan mesin dan sama stabilnya. Di Wikithon sintetis, skornya 0,25 berbanding 0,16. Perlu tidaknya beralih masih terbuka ([metode pengelompokan](evaluation.md#grouping-methods)).
- **Aturan pengelompokan tetap, menurut kriteria yang ditetapkan lebih dulu.** Dari sembilan aturan calon ([#136](https://github.com/raulilma/benang-merah/issues/136)), tidak ada yang menjauhkan usulan yang tidak berhubungan dari kelompok sekaligus mengungguli aturan yang dirilis di Wikithon sintetis. Aturan itu pun membentuk 4 pasangan di antara 40 usulan yang tidak berhubungan, padahal kriterianya membolehkan 2. `bge-m3` menemukan lebih banyak gagasan bersama (F1 pasangan 0,30 berbanding 0,18), tetapi memasangkan 12 dari 40 usulan itu. Keputusannya menunggu usulan berlabel gagasan dari penutur ([memilih aturan](evaluation.md#choosing-the-grouping-rule)).
- **Daftar kata komunitas sedikit membantu pencocokan.** NusaX-Lexicon menaikkan top 1 setiap model (`e5-small` 0,89 ke 0,92, paling banyak di bahasa Bugis), tetapi hampir tidak mengubah pengelompokan ([kamus](evaluation.md#dictionary)).
- **Cukup dengan CPU biasa.** `e5-small` memproses 1.000 kalimat dalam 7,3 detik dengan 2 thread dan puncak memori 638 MB di Apple M3 Pro ([biaya](evaluation.md#cost), [di server x86](../engine/README.md#on-x86)).
- **`e5-small` tetap menjadi model bawaan.** `labse` dan `bge-m3` sedikit lebih baik dalam pencocokan (0,92), tetapi butuh 1,5 sampai 2,6 GB memori dan sekitar delapan sampai sepuluh kali waktunya; `minilm-l12` dan `e5-base` muat di server kecil, tetapi lebih lemah. Tidak ada yang memenuhi ketiga syarat pengganti ([model bawaan](evaluation.md#default-model)).
- **Memproses teks satu per satu sedikit mengubah NusaX, lebih banyak Wikithon sintetis.** Sejak [#28](https://github.com/raulilma/benang-merah/issues/28), vektor sebuah usulan tidak bergantung pada usulan lain. Top 1 di NusaX bergeser kurang dari 0,01, sedangkan ARI `e5-small` di Wikithon sintetis turun dari 0,34 ke 0,23, lalu menjadi 0,29 dengan aturan ambang [#24](https://github.com/raulilma/benang-merah/issues/24) dan 0,16 dengan batas bawah [#109](https://github.com/raulilma/benang-merah/issues/109) ([Wikithon sintetis](evaluation.md#why-the-engine-does-not-start-from-it)).
- **Bahasa Sasak dekat dengan terjemahan Indonesianya, tetapi ejaan saja pun begitu.** Di LoraxBench, top 1 `e5-small` adalah 0,988 untuk bahasa Sasak dan 0,980 sampai 1,000 untuk bahasa Bali, Bugis, Banjar, dan Jawa, tetapi pembanding ejaan pun mencapai 0,960 sampai 1,000. Jadi **bahasa Sasak baru diukur dengan ujian yang mudah**. Kalimat berlabel Makassar di sana sebagian besar berbahasa Bugis, jadi **bahasa Makassar belum diukur sama sekali** ([LoraxBench](evaluation.md#loraxbench-sasak-and-four-languages-again)).
- **Aksara Bali dan Jawa yang dibaca dengan aturan dicocokkan sama baiknya dengan teks Latin** (top 1 0,988 sampai 1,000; tanpa dibaca, 0,016 sampai 0,020). Lontara dan Makasar tidak menuliskan konsonan akhir dan rangkap, jadi bacaannya hanya tebakan, tetapi top 1 tetap naik dari sekitar 0,34 ke 0,780. Aksaranya hasil konversi, bukan tulisan orang ([aksara](evaluation.md#traditional-scripts-read-by-rule)).
- **Usulan terdekat dalam bahasa lain biasanya memuat terjemahannya, dan bisa keliru.** Mesin mencatat sampai tiga per usulan, di atas batas bawah. Di NusaX, terjemahannya ada di antaranya untuk 0,91 dari kalimat bahasa fokus. Tanpa terjemahannya, hanya 0,31 yang tidak diberi apa-apa, dan sisanya diberi kalimat lain. Di Wikithon sintetis, 30 dari 36 usulan terdekat membawa gagasan yang dimaksud. Ini bacaan pendamping, bukan bukti kesamaan ([hasilnya](evaluation.md#closest-proposals-in-other-languages-1)).
- **Kelompok yang sama di CPU mana pun butuh berkas yang lebih besar.** Berkas 8-bit bawaan membulatkan angka sedikit berbeda di tiap jenis CPU, jadi sampai 7 dari 67 usulan sintetis bisa pindah kelompok. Berkas presisi penuh, `e5-small-fp32`, memberi kelompok yang sama di keempat jenis CPU yang diukur, tetapi unduhannya 487 MB alih-alih 135 MB dan waktunya sekitar dua kali lipat ([hasilnya](evaluation.md#the-same-groups-on-every-cpu)).
- **Baca bersama batasannya.** NusaX berisi ulasan terjemahan, bukan usulan kebijakan; bahasa Sasak hanya diukur dengan ujian yang mudah, dan bahasa Makassar tidak sama sekali; Wikithon sintetis hanya pemeriksaan kasar; biaya diukur di laptop yang dipakai bersama, bukan server ([keterbatasan](evaluation.md#limits)).

Lebih banyak model sedang diukur ([#147](https://github.com/raulilma/benang-merah/issues/147)).

## Cara membaca angkanya

- **Pembanding ejaan di samping setiap angka.** Pembanding ini, `hash`, hanya melihat ejaan, bukan makna, jadi skornya menunjukkan apa yang bisa dicapai dari kemiripan kata saja. Contoh: di LoraxBench, top 1 `e5-small` untuk bahasa Sasak 0,988, tetapi `hash` pun 0,994: ujiannya mudah.
- **Selang kepercayaan 95%** menunjukkan seberapa jauh sebuah skor bergantung pada kalimat yang kebetulan diuji. Kalau selang dua skor bertumpuk, tidak ada yang terbukti unggul. Contoh: untuk bahasa Bali di NusaX, top 1 `e5-small` 0,939 (0,916 sampai 0,959) dan `hash` 0,944 (0,922 sampai 0,964); selangnya bertumpuk.
- **Sesudah pemusatan (*centred*), bukan mentah (*raw*).** Model multibahasa cenderung mendekatkan teks yang sebahasa, apa pun isinya, jadi mesin memusatkan vektor: rata-rata setiap bahasa dikurangkan. Contoh: dengan `e5-small`, kalimat Bugis dan terjemahan Indonesianya nyaris tak pernah sekelompok sebelum pemusatan (ARI 0,05), dan jauh lebih sering sesudahnya (0,61).
- **Presisi pasangan dan recall pasangan.** Presisi: dari pasangan usulan yang disatukan mesin, berapa bagian yang memang berbagi gagasan. Recall: dari pasangan yang berbagi gagasan, berapa bagian yang disatukan. Contoh: di Wikithon sintetis, presisi pasangan 0,86 dan recall pasangan 0,10. Ikatannya sebagian besar tepat, tetapi kebanyakan pasangan bergagasan sama terlewat dan tersisa untuk kurator.

## Untuk ahli bahasa dan penutur

Menurut evaluasi ini, data paling berguna berikutnya adalah usulan yang diberi label gagasan oleh penutur. Yang paling membantu:

- **Usulan bergagasan sama dalam kata-kata berbeda, berlabel gagasan**, ditulis khusus untuk itu, bukan diambil dari Wikithon sungguhan.
- **Set uji untuk bahasa Sasak dan Makassar**, dan penutur yang bisa memeriksa kalimat berlabel Makassar di LoraxBench, yang tampaknya sebagian besar berbahasa Bugis ([isinya](evaluation.md#what-the-makassarese-sentences-hold)).
- **Glosa dan kata needs_care**: kata-kata dalam bahasa Anda dengan glosa bahasa Indonesia, seperti [daftar contoh bahasa Jawa](../data/synthetic/dictionary.tsv) yang juga bisa Anda periksa, dan kata yang semestinya membuat usulan dibaca manusia sebelum dikutip, seperti makian atau ancaman. Daftar bawaan mesin, berbahasa Indonesia dan Inggris, hanya titik awal: setiap komunitas menulis daftarnya sendiri dalam bahasa kontributornya ([prinsip 8](principles.id.md#8-peduli-saat-seseorang-sedang-tidak-baik-baik-saja)).

[Peta jalan](roadmap.id.md#kuartal-1-juni-sampai-agustus-2027-memahami-dan-merancang-bersama), yang berupa usulan dan bukan janji, merencanakan kedua jenis set itu bersama penutur.

Anda bisa ikut tanpa GitHub atau bahasa Inggris: lihat [Tanpa GitHub](../CONTRIBUTING.id.md#tanpa-github). Untuk pekerjaan lebih besar yang diminta proyek ini, apa yang dikerjakan, cara nama Anda dicantumkan, dan bayarannya, kalau ada, disepakati secara tertulis sebelum Anda mulai. Aturan dasar pertama: **jangan pernah mengirim atau menambahkan usulan kebijakan asli yang ditulis anak muda**, milik Anda maupun orang lain, juga tidak dalam bentuk parafrase ([aturan dasar](../CONTRIBUTING.id.md#aturan-dasar)). Sumbangan data dan dokumentasi, juga lewat jalur tanpa GitHub, berlisensi CC BY-SA 4.0, dan pengelola memastikannya dengan Anda sebelum menerbitkan apa pun ([lisensi](../CONTRIBUTING.id.md#lisensi)).

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt); atribusi NusaX dan LoraxBench ada di [bagian Licence](evaluation.md#licence).
