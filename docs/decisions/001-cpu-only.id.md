# 001: Mesin berjalan di CPU biasa

[English](001-cpu-only.md)

- **Status:** diputuskan, terbuka untuk ditinjau panel
- **Diputuskan oleh:** pengelola
- **Tanggal:** 2026-12
- **Tinjauan panel:** belum

Sejak [#157](https://github.com/raulilma/benang-merah/pull/157), wiki yang membutuhkan kelompok yang sama di setiap CPU bisa memakai `e5-small-fp32`, model yang sama dalam berkas presisi penuhnya, dengan waktu sekitar dua kali lipat, memori sekitar 365 MB lebih banyak, dan unduhan 3,6 kali lebih besar ([kelompok yang sama di CPU mana pun](../../engine/README.md#the-same-groups-on-any-cpu), bahasa Inggris). Bawaannya tetap `e5-small`.

## Latar belakang

Benang Merah dimaksudkan untuk berjalan di server milik komunitas sendiri ([prinsip 4](../principles.id.md#4-tetap-di-rumah-sendiri)), dan sebuah komunitas semestinya bisa terus menjalankannya tanpa GPU, akun cloud, atau vendor ([prinsip 9](../principles.id.md#9-kecil-dan-terjangkau)). Model yang lebih besar, atau layanan berbayar, mungkin mengelompokkan sebagian bahasa dengan lebih baik, tetapi membuat alat ini tidak terjangkau oleh wiki kecil, atau mengirim usulan keluar dari servernya.

## Keputusan

Mesin berjalan di CPU biasa, lewat penyedia CPU dari ONNX Runtime, dengan model multibahasa yang kecil; bawaannya `e5-small`. Setiap model diunduh sekali dari sumber publik, dikunci pada satu commit dan dicocokkan dengan SHA-256-nya, lalu dijalankan tanpa internet. Tidak ada jalur GPU dan tidak ada model yang dijalankan di layanan luar.

## Akibatnya

- Server kecil sudah cukup, dan berapa waktu serta memori yang dibutuhkan diukur, bukan ditebak ([kecepatan dan memori](../../engine/README.md#speed-and-memory), bahasa Inggris).
- Tidak ada yang keluar dari server, dan tidak ada layanan luar yang bisa berubah tanpa sepengetahuan komunitas.
- Hanya model kecil yang muat. Dalam [evaluasi](../evaluation.md#default-model) (bahasa Inggris), model yang lebih besar sedikit lebih baik dalam menemukan terjemahan, tetapi butuh memori dan waktu beberapa kali lipat, dan bahasa Bugis serta Madura tertinggal dari bahasa fokus lainnya.
- Hasil perhitungan di CPU dibulatkan sedikit berbeda dari satu mesin ke mesin lain. Sejak [#24](https://github.com/raulilma/benang-merah/issues/24), mesin memilih ambangnya dari langkah yang tetap, sehingga perbedaan kecil lebih jarang menggesernya, tetapi usulan yang berada di tepi sebuah kelompok masih bisa masuk kelompok lain di mesin lain. Setiap hasil mencatat CPU yang dipakai untuk membuatnya dan menandai kelompok yang berada di tepi ([seberapa sering ini terjadi](../../engine/README.md#results-on-other-cpus), bahasa Inggris).

## Pertanyaan terbuka untuk panel

- Kalau model kecil kurang baik untuk sebuah bahasa, apa yang paling membantu penulisnya: model yang lebih besar di server yang lebih besar, daftar kata dari penutur, atau orang yang membaca usulan-usulan itu dengan lebih teliti?
- Adilkah kalau usulan di tepi sebuah kelompok bisa masuk kelompok lain di mesin lain, asalkan kurator bisa melihat kelompok mana yang berada di tepi?
