# Kebijakan keamanan

[English](SECURITY.md)

Benang Merah dirancang untuk berjalan di server yang menyimpan tulisan anak muda, dan banyak dari mereka belum berusia 18 tahun. Masalah keamanan dan kebocoran data pribadi ditanggapi dengan serius.

## Melaporkan masalah

Mohon **jangan** membuka issue publik untuk kerentanan atau untuk data pribadi yang Anda temukan di repositori ini.

Laporkan secara privat lewat GitHub: buka tab **Security** di repositori ini, lalu pilih **Report a vulnerability**. Cara ini membuat pemberitahuan keamanan (*security advisory*) privat yang hanya bisa dilihat pengelola. Kalau Anda tidak memakai GitHub, kirim pesan kepada pengelola lewat kontak yang ada di [raulilma.com](https://raulilma.com), dalam bahasa Indonesia atau Inggris, dan sebutkan bahwa itu laporan keamanan.

Rincian yang berguna: apa yang Anda temukan, di mana (berkas, halaman, atau endpoint), cara memunculkannya lagi, dan apa yang bisa dilakukan penyerang dengannya. Jangan pernah menyertakan data pribadi asli dalam laporan. Cukup jelaskan seperti apa data itu.

Anda bisa mengharapkan balasan pertama dalam waktu tujuh hari. Begitu perbaikannya siap, pemberitahuan keamanan itu diterbitkan dengan mencantumkan nama Anda, kecuali Anda lebih suka tidak disebut namanya.

## Dependensi dan rilis

- Setiap berkas lock diperiksa terhadap daftar kerentanan publik setiap kali berubah dan setiap Senin ([`audit.yml`](.github/workflows/audit.yml)).
- Setiap GitHub Action dikunci pada SHA commit-nya dan terus diperbarui oleh Dependabot.
- Mulai versi 0.2.0, berkas rilis dibangun dari tag rilisnya di runner GitHub, masing-masing dengan atestasi asal usul build (*build provenance*) yang ditandatangani. [`CHANGELOG.md`](CHANGELOG.md) menjelaskan cara memeriksa berkas yang Anda unduh.

## Cakupan

- Mesin di `engine/`.
- Ekstensi MediaWiki di `mediawiki/BenangMerah/`, termasuk pemeriksaan hak akses, perlindungan CSRF pada tindakan kurator, escaping keluaran, dan skrip ekspor.
- Situs demo di `site/`.
- Data pribadi asli yang tidak sengaja di-commit di mana pun di repositori ini.

Wiki pengembangan di `mediawiki/dev/` hanya untuk dipakai secara lokal dan tidak dimaksudkan untuk dibuka ke internet.
