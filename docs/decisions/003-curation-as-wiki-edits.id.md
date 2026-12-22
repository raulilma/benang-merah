# 003: Kurasi berlangsung sebagai suntingan wiki biasa

[English](003-curation-as-wiki-edits.md)

- **Status:** diputuskan, terbuka untuk ditinjau panel
- **Diputuskan oleh:** pengelola
- **Tanggal:** 2026-12
- **Tinjauan panel:** belum

Sejak [#163](https://github.com/raulilma/benang-merah/pull/163), kurator juga bisa memindahkan usulan antarkelompok serta dari dan ke suara unik, dan membuat kelompok baru dari sebagian usulan. Sejak [#176](https://github.com/raulilma/benang-merah/pull/176), impor baru membawa serta kerja kurator, usulan demi usulan, dan hanya `--force` yang memulai lagi dari kelompok buatan mesin ([saat mesin berjalan lagi](../../mediawiki/README.md#when-the-engine-runs-again), bahasa Inggris). Jadi akibat ketiga di bawah tidak berlaku lagi.

Sejak [#346](https://github.com/raulilma/benang-merah/pull/346), hak kurator hanya mencakup pengelompokan, dan hak kedua, `benangmerah-consent`, mencakup catatan persetujuan, log persetujuan, dan alasan sebuah usulan ditahan dari kutipan. Tuan rumah yang memutuskan siapa memegang hak yang mana ([hak](../../mediawiki/README.md#rights), bahasa Inggris), jadi pertanyaan terbuka pertama di bawah kini menjadi dua: siapa yang mengelompokkan, dan siapa yang mengelola catatan persetujuan.

## Latar belakang

Memutuskan usulan mana yang dikelompokkan bersama, apa nama sebuah kelompok, dan kelompok mana yang paling penting akan mengubah cara gagasan anak muda dilihat. Keputusan seperti itu perlu terlihat, jelas siapa yang membuatnya, dan mudah dibatalkan. Wiki sudah memberi setiap suntingan riwayat, nama penyunting, ringkasan, dan tombol batalkan, dan sudah punya cara memberi hak kepada orang-orang yang dipercayainya.

## Keputusan

Setiap tindakan kurator (mengonfirmasi, menolak, mengganti nama, menggabungkan dan membatalkan penggabungan, menandai atau mencabut prioritas, menambah catatan) adalah suntingan biasa pada halaman hasil, lengkap dengan nama kurator, ringkasan suntingan, tag perubahan, dan tempat di riwayat halaman, dan setiap tindakan bisa dikembalikan seperti suntingan lain. Hanya orang yang diberi hak `benangmerah-curate` oleh wiki itu yang bisa melakukannya. Alat ini menyarankan; manusia yang memutuskan ([prinsip 5](../principles.id.md#5-manusia-yang-memutuskan-dan-bisa-membatalkan), [cara kerjanya](../../mediawiki/README.md#curation-history), bahasa Inggris).

## Akibatnya

- Siapa memutuskan apa, dan kapan, terlihat jelas, dan setiap keputusan bisa dibatalkan dengan alat yang sudah dikenal di wiki.
- Kurator perlu akun wiki dan hak kurator. Belum ada tampilan khusus untuk kontributor: belum ada yang menunjukkan kelompok tempat usulan mereka masuk, atau memberi mereka cara menyatakan bahwa usulannya semestinya ada di kelompok lain.
- Kurator bisa menggabungkan kelompok, tetapi tidak bisa memindahkan satu usulan ke kelompok lain, dan setiap kali hasil baru diimpor, semuanya dimulai lagi dari kelompok buatan mesin ([keterbatasan yang diketahui](../../mediawiki/README.md#known-limits), bahasa Inggris).
- "Prioritas" adalah tanda dari kurator. Tanda itu bisa berbeda dari apa yang diangkat banyak anak muda.

## Pertanyaan terbuka untuk panel

- Siapa yang sebaiknya memegang hak kurator: staf, juri, anggota panel, atau kontributor?
- Perlukah kontributor melihat kelompok tempat usulannya masuk dan bisa menyatakan bahwa usulannya semestinya ada di kelompok lain? Siapa yang menjawab mereka, dan seberapa cepat?
- Perlukah tanda dari kurator diberi nama selain "prioritas", supaya tidak tertukar dengan prioritas bersama yang diangkat banyak kontributor?
