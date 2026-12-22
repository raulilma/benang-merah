# Panduan menjalankan Benang Merah di wiki

[English](runbook.md)

Panduan ini untuk tim wiki sendiri: orang yang mengurus server wiki, baik pengembang maupun bukan. Isinya meliputi cara memasang Benang Merah, putaran pengelompokan pertama, putaran selama Wikithon, arti setiap pesan, cara memperbarui, dan cara menghapus semuanya lagi.

Satu putaran pengelompokan terdiri atas tiga langkah:

1. **Ekspor.** Usulan-usulan untuk satu Wikithon diambil dari wiki, hanya yang boleh dipakai (lihat [Privasi, dalam bahasa Inggris](../mediawiki/README.md#privacy)), bersama pertanyaan Wikithon itu.
2. **Pengelompokan.** Mesin Benang Merah menyarankan kelompok usulan yang mungkin berbagi gagasan, di server ini sendiri, tanpa layanan dari luar. Sisanya dikerjakan kurator di wiki.
3. **Penyimpanan.** Hasilnya disimpan di wiki sebagai halaman `BenangMerah:<nama Wikithon>`. Kurator lalu meninjaunya di `Special:BenangMerah`: mengonfirmasi, memberi nama, dan menggabungkan kelompok, serta memindahkan usulan ke sebuah kelompok, keluar dari kelompok, atau ke kelompok baru.

Satu perintah, `round.sh`, menjalankan ketiganya. Perintah ini berhenti di langkah pertama yang gagal dan menyebutkan sebabnya, tidak pernah menyimpan hasil setengah jadi, menolak berjalan dua kali bersamaan, dan mencatat apa yang dilakukannya di sebuah log pendek. Berkas-berkas putaran memuat kata-kata para penulis usulan, jadi hanya bisa dibaca pengguna yang menjalankannya, dan dihapus begitu putaran selesai, berhasil atau tidak.

- [Yang dibutuhkan](#yang-dibutuhkan)
- [Memasang](#memasang)
- [Pertanyaan Wikithon](#pertanyaan-wikithon)
- [Catatan wali](#catatan-wali)
- [Putaran pertama](#putaran-pertama)
- [Selama Wikithon](#selama-wikithon)
- [Arti setiap pesan](#arti-setiap-pesan)
- [Memperbarui](#memperbarui)
- [Menghapus semuanya](#menghapus-semuanya)

## Yang dibutuhkan

- Server Linux tempat wiki berjalan, dan akun yang boleh memakai `sudo` di sana.
- MediaWiki 1.43 dengan Semantic MediaWiki. Langkah ekspor membaca usulan lewat Semantic MediaWiki, yang belum mendukung MediaWiki 1.47; di 1.47 putaran berhenti di langkah 1 ([versi yang diuji, dalam bahasa Inggris](../mediawiki/README.md#tested-versions)).
- PHP untuk baris perintah, yang sama dengan yang menjalankan skrip pemeliharaan wiki.
- Perintah `flock` dan `timeout`, dari util-linux dan GNU coreutils, yang selalu ada di Debian, Ubuntu, dan kebanyakan sistem Linux lain.
- Memori kosong sekitar 1 GB selama mesin berjalan, dan ruang disk untuk model mesin (135 MB) serta lingkungan Python-nya ([angka hasil pengukuran](compatibility.id.md#server-terkecil-untuk-mesin)).
- Internet sekali saja, saat memasang: untuk mengambil kode, uv, paket Python mesin, dan modelnya. Sesudah itu, putaran tidak memakai jaringan sama sekali.
- Untuk memeriksa rilis yang Anda pasang: GitHub CLI, `gh`, yang sudah masuk log ke akun GitHub, akun apa saja, di server ini atau di komputer Anda sendiri ([langkah 1 pemasangan](#1-ambil-rilisnya-lalu-periksa)).

Contoh-contoh di panduan ini memakai tempat-tempat berikut. Kalau server Anda berbeda, ganti saja di setiap perintah dan di pengaturan:

| Apa | Contoh di panduan ini |
|---|---|
| Kode Benang Merah | `/opt/benang-merah` |
| Folder MediaWiki, yang memuat `LocalSettings.php` | `/var/www/mediawiki` |
| Pengguna server web, yang menjalankan putaran | `www-data` (Debian dan Ubuntu) |
| Pengaturan putaran | `/etc/benang-merah/round.conf` |
| Folder kerja: log, model, berkas putaran | `/var/lib/benang-merah` |
| Wikithon yang dikelompokkan | `Wikithon:Sampah_Upacara` |

Selalu jalankan putaran sebagai pengguna server web (`sudo -u www-data ...`), sama seperti skrip pemeliharaan wiki lainnya. Dengan begitu, berkas cache dan log wiki tidak berganti pemilik, dan model yang diunduh tetap bisa dibaca oleh putaran berikutnya.

## Memasang

### 1. Ambil rilisnya, lalu periksa

Wiki tempat anak muda menulis menjalankan sebuah rilis, bukan apa pun yang terakhir digabungkan ke main: rilis tidak berubah, catatannya menjelaskan apa yang berubah, dan rilis bisa diperiksa. [Daftar rilis](https://github.com/raulilma/benang-merah/releases) memuat rilis terbaru paling atas. Perintah-perintah ini mencari rilis terbaru dan mengambil kodenya:

```sh
VERSION=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/raulilma/benang-merah/releases/latest)
VERSION=${VERSION##*/v}
echo "$VERSION"
sudo mkdir /opt/benang-merah
sudo chown "$USER" /opt/benang-merah
git clone --branch "v$VERSION" https://github.com/raulilma/benang-merah.git /opt/benang-merah
COMMIT=$(git -C /opt/benang-merah rev-parse HEAD)
echo "$COMMIT"
```

Perintah `echo` yang pertama mencetak nomor rilisnya, misalnya `0.3.1`, dan yang kedua mencetak commit yang ada di salinan Anda. Git menyebut salinan itu dalam keadaan "detached HEAD", dan memang begitulah seharusnya untuk sebuah rilis.

Periksa salinan itu sebelum ada isinya yang dijalankan. GitHub membangun berkas setiap rilis dari tag-nya dan menandatangani catatan tentang commit asal berkas itu, yaitu atestasi asal usul build (*build provenance*) yang dijelaskan [CHANGELOG.md](../CHANGELOG.md). Bila catatan itu menyebut commit yang ada di salinan Anda, berarti salinan Anda sama persis dengan kode rilis itu: tidak ada yang mengubahnya di perjalanan, dan tidak ada yang memindahkan tag-nya sejak itu.

```sh
curl -fsSLO "https://github.com/raulilma/benang-merah/releases/download/v$VERSION/BenangMerah-$VERSION.tar.gz"
gh attestation verify "BenangMerah-$VERSION.tar.gz" --repo raulilma/benang-merah \
  --signer-workflow raulilma/benang-merah/.github/workflows/release.yml \
  --source-ref "refs/tags/v$VERSION" --source-digest "$COMMIT"
rm "BenangMerah-$VERSION.tar.gz"
```

`gh` harus sudah masuk log ke akun GitHub, akun apa saja ([cara memasangnya](https://github.com/cli/cli#installation), dalam bahasa Inggris). Kalau tidak ingin ada akun GitHub yang masuk log di server wiki, jalankan ketiga perintah ini di komputer Anda sendiri, setelah mengisi `VERSION` dan `COMMIT` di sana dengan dua nilai yang dicetak di atas. Pemeriksaannya lolos bila perintah itu mencetak `Verification succeeded!`. Pesan lain, misalnya `Policy verification failed`, berarti salinan Anda bukan rilis itu: jangan dipasang, hapus `/opt/benang-merah`, dan laporkan seperti yang dijelaskan [SECURITY.id.md](../SECURITY.id.md).

Panduan ini menjelaskan kode di main, yang bisa lebih baru daripada rilis terbaru. Bila sebuah langkah tidak cocok dengan salinan Anda, ikuti panduan di dalamnya, `/opt/benang-merah/docs/runbook.id.md`, yang menjelaskan kode di salinan itu.

### 2. Pasang ekstensinya di wiki

```sh
sudo ln -s /opt/benang-merah/mediawiki/BenangMerah /var/www/mediawiki/extensions/BenangMerah
```

Lalu tambahkan baris ini di akhir `/var/www/mediawiki/LocalSettings.php`:

```php
wfLoadExtension( 'BenangMerah' );
```

Sebelum ekspor pertama, atur juga di `LocalSettings.php` ruang nama mana yang memuat usulan, properti mana yang memuat setiap kolom usulan, mode persetujuannya, dan siapa yang memerlukan [catatan wali](#catatan-wali). Semua itu dijelaskan di [README ekstensi](../mediawiki/README.md#configuration) (bahasa Inggris), termasuk bagian [Privasi](../mediawiki/README.md#privacy), yang perlu dibaca lebih dulu.

Lalu jalankan `update.php`, yang membuat tiga tabel ekstensi: satu tempat Benang Merah mencatat jawaban setiap revisi baru sebuah usulan saat revisi itu disimpan, satu untuk temuan pemeriksaan mesin, yang hanya dilihat pemegang hak `benangmerah-consent`, dan satu yang memberi tahu kotak bacaan hasil mana saja yang menyebut sebuah usulan. Setelah itu, catat jawaban revisi yang disimpan sebelumnya, sekali saja, sebelum ada yang mengubah templat respons:

```sh
cd /var/www/mediawiki
sudo -u www-data php maintenance/run.php update --quick
sudo -u www-data php maintenance/run.php BenangMerah:recordConsentAnswers
```

Perintah kedua membaca setiap revisi lama halaman usulan dengan templat seperti sekarang, lalu menyimpan jawabannya, supaya perubahan templat kelak tidak bisa mengubahnya. Revisi yang disimpan setelah perintah pertama dilewati: jawabannya sudah dicatat saat disimpan, atau revisi itu dianggap tidak terbaca. Di wiki yang belum punya usulan, perintah ini tidak mengerjakan apa pun.

Setelah impor XML berisi usulan, atau setelah `$wgBenangMerahProposalNamespaces` mendapat ruang nama yang sudah berisi usulan, sebutkan halaman-halaman itu, satu judul per baris dalam sebuah berkas, saat itu juga dan sebelum ada yang mengubah templat: `sudo -u www-data php maintenance/run.php BenangMerah:recordConsentAnswers --pages judul.txt`. Perintah ini memperingatkan bahwa jawabannya diambil dari templat seperti sekarang.

### 3. Pasang mesinnya

Mesin dipasang dengan uv. Pasang uv seperti di [panduan pemasangannya](https://docs.astral.sh/uv/getting-started/installation/), misalnya dengan:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Lalu, di folder mesin:

```sh
cd /opt/benang-merah/engine
UV_PYTHON_INSTALL_DIR=/opt/benang-merah/python uv sync --locked --no-dev --python 3.13
```

Perintah ini mengunduh paket-paket Python yang dibutuhkan mesin, sekali saja, untuk Python 3.13, versi terbaru yang dipakai dalam pengujian mesin. `--no-dev` meninggalkan alat untuk mengerjakan kode mesin itu sendiri, yaitu pengujian, linter, dan pemeriksa tipenya, yang tidak dibutuhkan wiki: alat-alat itu memakan 95 sampai 109 MB. Kalau server belum punya Python 3.13, uv mengunduhnya juga, ke `/opt/benang-merah/python`, supaya pengguna `www-data` juga bisa memakainya. Jangan hilangkan `--python 3.13`: kalau dibiarkan memilih sendiri, uv mengunduh Python terbaru, yang pada 22 Desember 2026 adalah 3.15, dan ONNX Runtime yang dipakai mesin belum punya paket untuknya, jadi pemasangan berhenti. Saat memperbarui, lingkungan itu tetap memakai Python yang sudah ada. Untuk memeriksa:

```sh
/opt/benang-merah/engine/.venv/bin/benang-merah --version
```

### 4. Tulis pengaturannya

```sh
sudo mkdir /etc/benang-merah
sudo cp /opt/benang-merah/mediawiki/round/round.conf.example /etc/benang-merah/round.conf
sudo nano /etc/benang-merah/round.conf
```

Satu pengaturan per baris, ditulis `NAMA=nilai`. Baris yang diawali `#` hanya catatan. Jalur folder dan berkas ditulis lengkap, diawali `/`. Berkas ini hanya dibaca, tidak pernah dijalankan.

| Pengaturan | Isinya |
|---|---|
| `WIKI` | Folder MediaWiki, yang memuat `LocalSettings.php`. Wajib. |
| `WIKITHON` | Judul halaman Wikithon, misalnya `Wikithon:Sampah_Upacara`. Wajib. |
| `WORK` | Folder kerja: log putaran (`round.log`), model mesin, dan berkas putaran selama putaran berjalan. Wajib. |
| `ENGINE` | Program mesin, `/opt/benang-merah/engine/.venv/bin/benang-merah`. |
| `OFFLINE` | `yes`: putaran tidak pernah memakai jaringan, jadi model harus sudah diunduh (langkah 6). `no`: kalau model belum ada, putaran pertama mengunduhnya sendiri. |
| `QUESTION` | Tidak wajib. Berkas pertanyaan yang ditulis sendiri, dipakai sebagai ganti yang ditulis ekspor (lihat [Pertanyaan Wikithon](#pertanyaan-wikithon)). |
| `DICTIONARY`, `NEEDS_CARE` | Tidak wajib. Daftar kata komunitas untuk alat bantu baca dan kata kunci, serta daftar kata komunitas yang perlu perhatian ([README mesin, dalam bahasa Inggris](../engine/README.md#group-proposals)). |
| `SAVE_AS` | Tidak wajib. Pengguna wiki yang tercatat menyimpan hasil. Bawaannya `Maintenance script`. |
| `TIME_LIMIT` | Tidak wajib. Berapa lama tiap langkah putaran boleh berjalan sebelum dihentikan, bersama putarannya: dalam detik, atau dalam menit atau jam dengan `m` atau `h`, misalnya `45m`. Bawaannya `1h`. Unduhan pertama model ikut dihitung dalam langkah pengelompokan. |
| `PHP`, `MODEL`, `MODELS` | Tidak wajib. Program PHP (bawaan `php`), model mesin (bawaan `e5-small`; `e5-small-fp32` memberi kelompok yang sama di komputer mana pun, dengan unduhan lebih besar dan memori lebih banyak, lihat [tempat mesin berjalan](compatibility.id.md#6-tempat-mesin-berjalan)), dan folder modelnya (bawaan `models` di dalam `WORK`). |

### 5. Siapkan folder kerja

```sh
sudo mkdir /var/lib/benang-merah
sudo chown www-data:www-data /var/lib/benang-merah
sudo chmod 700 /var/lib/benang-merah
```

### 6. Unduh modelnya, sekali

```sh
sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --fetch-model
```

Model bawaan berukuran 135 MB dan dicocokkan dengan SHA-256-nya setelah diunduh. Server tanpa internet bisa memakai salinan dari komputer lain: unduh di sana dengan `BENANG_MERAH_CACHE=./models benang-merah models --fetch e5-small`, lalu salin folder yang terbentuk, `models/Xenova--multilingual-e5-small`, ke `/var/lib/benang-merah/models/` di server dan jadikan `www-data` pemiliknya (folder yang sama juga memuat `e5-small-fp32` kalau model itu ikut diunduh) ([internet sekali, atau salinan luring](compatibility.id.md#8-internet-sekali-atau-salinan-luring)).

Setelah model ada, biarkan `OFFLINE=yes`. Dengan begitu, putaran tidak pernah memakai jaringan, bahkan kalau model rusak atau terhapus: putaran berhenti dan menyebutkan hal itu.

### 7. Periksa semuanya

```sh
sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --check
```

`--check` hanya memeriksa, tanpa menjalankan putaran: pengaturan, PHP, folder wiki, mesin, model, dan folder kerja. Setiap masalah yang ditemukannya disebut sekaligus. Kalau semuanya siap, baris terakhirnya `Everything a round needs is in place.`

Perintah di panduan ini tidak menyebut `--config`, karena `round.sh` membaca `/etc/benang-merah/round.conf` kecuali disebutkan lain. Pengaturan di tempat lain disebutkan dengan `--config /jalur/ke/round.conf`.

## Pertanyaan Wikithon

Mesin perlu tahu pertanyaan Wikithon, dalam setiap bahasa yang dipakai untuk menanyakannya, supaya hasilnya bisa menampilkannya. Ekspor menuliskannya sendiri dari halaman Wikithon, kalau halaman itu menyimpan pertanyaannya sebagai properti Semantic MediaWiki. Secara bawaan, properti itu bernama `Wikithon question id`, `Wikithon question ban`, dan `Wikithon question en`. Contohnya, di halaman `Wikithon:Sampah_Upacara`:

```
{{#set:Wikithon question id=Bagaimana sampah upacara bisa dikurangi?
|Wikithon question en=How can ceremony waste be reduced?
}}
```

Buat juga halaman propertinya, misalnya `Property:Wikithon question id`, berisi `[[Has type::Text]]`. Kalau Wikithon memakai bahasa lain, misalnya bahasa Jawa, atau templat Wikithon sudah menyimpan pertanyaannya di properti dengan nama lain, sebutkan di `LocalSettings.php`:

```php
$wgBenangMerahFieldMap = [
	'question' => [ 'jv' => 'Wikithon question jv' ],
];
```

Kalau halaman Wikithon tidak menyimpan pertanyaannya, putaran tetap berjalan: ekspor memberi peringatan, dan hasilnya tidak menampilkan pertanyaan. Cara lainnya, tulis berkas pertanyaan sendiri dan sebutkan di pengaturan, `QUESTION=/etc/benang-merah/wikithon.json`. Berkas yang ditulis sendiri selalu menang atas berkas yang ditulis ekspor:

```json
{
  "id": "Wikithon:Sampah_Upacara",
  "question": {
    "id": "Bagaimana sampah upacara bisa dikurangi?",
    "en": "How can ceremony waste be reduced?"
  }
}
```

`id` harus sama persis dengan judul halaman Wikithon, dengan garis bawah sebagai pengganti spasi, seperti yang ditulis ekspor.

## Catatan wali

Banyak penulis dalam sebuah Wikithon belum berusia 18 tahun. Bagi mereka, "ya" dari penulis sendiri belum cukup: orang tua atau wali juga harus setuju, dan kurator yang memegang hak `benangmerah-consent` mencatatnya di `Special:BenangMerahConsent`. Benang Merah hanya mencatat bahwa wali setuju. Apa yang ditanyakan kepada wali, dan bagaimana caranya, ditulis oleh tuan rumah dan panel anak muda; formulir yang ditandatangani, atau apa pun yang disimpan menurut proses tuan rumah sendiri, tetap berada di luar wiki.

Tentukan bersama tuan rumah usulan mana yang memerlukan catatan itu, dengan `$wgBenangMerahGuardianRecord` di `LocalSettings.php`:

- `'under18'`, yang menjadi bawaan: setiap usulan yang halamannya pernah memuat rentang usia di bawah 18 tahun, atau pernah tidak memuat rentang usia apa pun. Bila `$wgBenangMerahAgeBandProperty` tidak diisi, seperti bawaannya, itu berarti setiap usulan.
- `'all'`: setiap usulan. Pilih ini untuk Wikithon pelajar sekolah.
- `'none'`: tidak ada usulan. Pilih ini hanya untuk Wikithon yang semua penulisnya sudah berusia 18 tahun ke atas, atau bila proses tuan rumah sendiri sudah mendapat persetujuan setiap wali sebelum ada yang menulis.

**Jauhkan usia dari wiki.** Rentang usia di formulir bersifat publik: siapa pun bisa membacanya di teks halaman, riwayatnya, kueri Semantic MediaWiki, dan API. Untuk Wikithon apa pun yang terbuka bagi pelajar sekolah, jangan taruh di halaman: biarkan `$wgBenangMerahAgeBandProperty` tidak diisi, seperti bawaannya, dan ambil usia setiap penulis dari pendaftaran tuan rumah sendiri. Setiap usulan lalu menunggu salah satu dari dua catatan kurator: bahwa orang tua atau wali setuju, atau bahwa penulisnya sudah berusia 18 tahun ke atas. Ini disengaja: tidak ada yang dipakai berdasarkan tebakan. Bila rentang usia tetap ada di halaman, sebutkan propertinya di `$wgBenangMerahAgeBandProperty` (Semantic MediaWiki yang membacanya) dan tanyakan hanya "di bawah 18" atau "18 ke atas". Meski begitu, rentang usia hanya dihitung bila pembuat halaman mengisi 18 ke atas di setiap revisi: satu revisi saja yang di bawah 18, atau kosong, termasuk suntingan orang lain, membuat usulan itu tetap menunggu sampai kurator mencatatnya.

**Mencatatnya.** Di `Special:BenangMerahConsent`, kurator memilih "Orang tua atau wali setuju, di luar wiki", atau "Penulis sudah berusia 18 tahun ke atas, sesuai pendaftaran tuan rumah sendiri", menulis halaman usulannya, atau beberapa halaman, satu per baris (paling banyak 100 sekaligus, misalnya untuk satu kelas yang formulirnya kembali bersamaan), dan alasan yang menyebut di mana persetujuan atau pendaftaran itu disimpan, tanpa nama, kontak, atau usia. Setiap halaman mendapat catatannya sendiri di log persetujuan, beserta siapa yang mencatat dan kapan. Judul yang tidak menunjuk halaman yang boleh dibaca kurator dilewati, dan kurator diberi tahu. Bila wali menarik persetujuannya, atau catatan 18 tahun ke atas ternyata keliru, catat "Persetujuan orang tua atau wali, atau catatan bahwa penulis sudah berusia 18 tahun ke atas, ditarik": usulan itu tidak dipakai lagi sejak tampilan dan ekspor berikutnya, apa pun isi pengaturan atau rentang usianya, sampai kurator mencatat salah satunya lagi. `exportResponses.php --verbose` mencantumkan usulan yang masih menunggu, sebagai "belum ada catatan persetujuan orang tua atau wali" atau "persetujuan orang tua atau wali ditarik".

**Yang masih menunggu.** Di bawah formulir, halaman yang sama menampilkan usulan dari Wikithon yang dipilih kurator yang hanya menunggu salah satu dari dua catatan itu: persetujuannya sudah berlaku, jadi yang kurang tinggal catatannya. Daftarnya hanya berisi judul, 100 sekaligus. Centang usulan yang persetujuannya sudah kembali, masukkan ke formulir dengan tombol di bawah daftar, pilih catatannya, lalu tulis alasannya. Usulan yang catatannya sudah ditarik diberi tanda, dan hanya masuk ke formulir kalau dicentang, karena mungkin walinya sudah menyatakan "tidak". Daftar ini memerlukan Semantic MediaWiki, seperti ekspor.

## Putaran pertama

Sebelum putaran pertama dengan usulan asli, periksa [Sebelum usulan asli](before-real-data.id.md) bersama tuan rumah: keputusan tuan rumah dan panel anak muda, pengaturan yang aman, apa yang perlu dilindungi, dan cara menjalankan putaran.

1. **Uji coba tanpa menyimpan.** Putaran berjalan seperti biasa, tetapi langkah 3 hanya memeriksa hasilnya:

   ```sh
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --dry-run
   ```

   Baca laporannya. `Exported responses` adalah jumlah usulan yang diekspor, dan `Left out` (`Tidak diekspor` di wiki berbahasa Indonesia) jumlah yang tidak diekspor beserta alasannya, misalnya tanpa persetujuan. Baris dari mesin menyebut berapa kelompok yang terbentuk. Baris terakhirnya `Done. This was a dry run, so nothing was saved on the wiki.`

2. **Putaran sungguhan.**

   ```sh
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh
   ```

   Baris terakhirnya `Done. The result is on the wiki, on the page BenangMerah:Wikithon:Sampah_Upacara.`

3. **Lihat hasilnya di wiki**, di `Special:BenangMerah/Wikithon:Sampah_Upacara`.

4. **Baca lognya** kapan saja:

   ```sh
   sudo tail -n 40 /var/lib/benang-merah/round.log
   ```

   Log menyimpan 1.000 baris terakhir: waktu dan keluaran setiap langkah, tanpa kata-kata usulan.

## Selama Wikithon

Selama anak muda masih menulis usulan, putaran bisa dijalankan setiap malam, supaya kurator selalu melihat pengelompokan terbaru.

### Setiap malam, dengan systemd

```sh
sudo cp /opt/benang-merah/mediawiki/round/benang-merah-round.service /opt/benang-merah/mediawiki/round/benang-merah-round.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now benang-merah-round.timer
```

Pengatur waktu ini menjalankan putaran pukul 02.30 menurut jam server. Ubah jamnya di `benang-merah-round.timer` (baris `OnCalendar`), dan pengguna atau jalurnya di `benang-merah-round.service`, lalu ulangi `daemon-reload`.

| Untuk | Perintah |
|---|---|
| Melihat kapan putaran berikutnya berjalan | `systemctl list-timers benang-merah-round.timer` |
| Melihat bagaimana putaran terakhir berakhir | `systemctl status benang-merah-round.service` |
| Membaca pesan-pesannya | `journalctl -u benang-merah-round.service`, atau log di folder kerja |
| Menjalankan putaran sekarang | `sudo systemctl start benang-merah-round.service` |

Saat dijalankan lewat layanan ini, putaran melihat seluruh sistem sebagai baca saja, kecuali folder kerja, sama sekali tidak melihat folder pribadi pengguna, dan dihentikan setelah 4 jam apa pun yang terjadi (`TimeoutStartSec`), lebih lama daripada waktu yang bisa dipakai tiga langkah dengan `TIME_LIMIT`. Kalau skrip pemeliharaan wiki menulis ke tempat lain, misalnya ke folder basis data wiki yang memakai SQLite, ke `$wgCacheDirectory` atau ke berkas lognya, atau kalau wiki atau kodenya ada di bawah `/home`, ubah layanannya seperti yang dijelaskan komentar di dalamnya.

### Atau dengan cron

Tulis satu baris ini di berkas baru, `/etc/cron.d/benang-merah`:

```
30 2 * * * www-data sh /opt/benang-merah/mediawiki/round/round.sh --quiet
```

Dengan `--quiet`, putaran tidak mencetak apa-apa kalau semuanya lancar, jadi cron hanya mengirim surel kalau ada masalah (asalkan server bisa mengirim surel). Lognya tetap lengkap.

Apa yang dicetak putaran bisa menyebut halaman usulan, dan semuanya masuk ke surel cron dan ke jurnal systemd, jadi keduanya hanya untuk administrator wiki: kirim surel cron ke administrator (baris `MAILTO=` di berkas cron), dan pastikan hanya administrator yang bisa membaca jurnal (di Debian dan Ubuntu, grup `adm` dan `systemd-journal`).

### Dengan tangan

Putaran bisa dijalankan kapan saja dengan perintah yang sama seperti di putaran pertama. Kalau putaran lain sedang berjalan, misalnya dari pengatur waktu, yang kedua langsung berhenti dan tidak mengubah apa pun.

### Saat kurator mulai meninjau

Putaran boleh terus berjalan selama kurator bekerja. Setiap putaran membawa pekerjaan mereka ke hasil baru dari mesin, usulan demi usulan: kelompok yang mereka konfirmasi, tolak, atau gabungkan tetap memuat usulannya, usulan yang mereka pindahkan tetap di tempat yang mereka pilih, dan label, catatan, serta prioritas ikut ke kelompok yang memuat sebagian besar usulan dari kelompok lamanya. Usulan baru masuk ke tempat yang dipilih mesin, ditandai sebagai baru untuk kurator, dan usulan yang sekarang ditaruh mesin bersama kelompok yang dipertahankan kurator hanya disarankan untuk kelompok itu. Kalau putaran tidak bisa memastikan sebuah keputusan milik kelompok mana, keputusan itu disimpan di daftar untuk kurator, bukan ditebak. Kurator memberikan setiap keputusan di daftar itu ke sebuah kelompok, atau mengeluarkannya dari daftar, dan memindahkan setiap usulan yang disarankan ke kelompoknya atau menolaknya, supaya putaran berikutnya tidak menyarankannya lagi. Aturannya, dengan contoh, ada di [When the engine runs again](../mediawiki/README.md#when-the-engine-runs-again) (bahasa Inggris). Ringkasan suntingan tiap putaran menyebutkan apa yang dibawa dan apa yang perlu dilihat, jadi riwayat halaman menunjukkannya. [Panduan kurator](curator-guide.id.md) menjelaskan semua ini kepada kurator dengan kata-kata sederhana, dan tautan **Bantuan** di `Special:BenangMerah` membukanya.

Untuk mulai lagi dari kelompok-kelompok mesin, misalnya kalau tim memutuskan kelompoknya tidak cocok lagi setelah banyak usulan baru masuk, jalankan sekali dengan `--force`. Keputusan kurator tetap tersimpan di riwayat halaman hasil, tetapi yang ditampilkan mulai lagi dari kelompok-kelompok mesin. Untuk menghentikan putaran, misalnya saat peninjauan selesai:

```sh
sudo systemctl disable --now benang-merah-round.timer
```

atau beri `#` di depan baris cron-nya.

### Wikithon lain

Ganti `WIKITHON` di pengaturan, atau untuk sekali jalan saja tambahkan `--wikithon Wikithon:Nama_Lain` ke perintahnya.

## Arti setiap pesan

Pesan dari `round.sh` sendiri berbahasa Inggris. Pesan dari langkah-langkahnya ditampilkan apa adanya, menjorok empat spasi, dan sebagian laporan ekspor muncul dalam bahasa wiki.

### Kode keluar

| Kode | Artinya |
|---|---|
| 0 | Semua lancar. |
| 1 | Sebuah langkah gagal atau berjalan lebih lama daripada `TIME_LIMIT`, atau putaran dihentikan di tengah jalan. Wiki tetap menampilkan apa yang ditampilkannya sebelum putaran. |
| 2 | Ada pengaturan, berkas, atau program yang hilang atau salah. Belum ada yang dijalankan. |
| 3 | Putaran lain sedang berjalan. Tidak ada yang dijalankan. |

### Pesan dari round.sh

| Pesan | Artinya, dan yang perlu dilakukan |
|---|---|
| `Round for … started (process …).` | Putaran dimulai. Nomornya adalah nomor proses putaran ini. |
| `Step 1 of 3: exporting the proposals of …` | Ekspor dimulai. Pesan ini juga menyebut dari mana pertanyaannya: dari wiki, atau dari berkas yang ditulis sendiri. |
| `Step 2 of 3: grouping them with the engine.` | Mesin sedang mengelompokkan. |
| `Step 3 of 3: saving the result on the wiki.` | Hasil sedang disimpan di wiki. Dengan `--dry-run`: hanya diperiksa. |
| `Done. The result is on the wiki, on the page …` | Putaran berhasil. Buka `Special:BenangMerah` untuk melihatnya. |
| `Done. This was a dry run, so nothing was saved on the wiki.` | Uji coba berhasil. Tidak ada yang berubah di wiki. |
| `The files of this round, which held proposals' words, are deleted.` | Berkas ekspor dan hasil mesin, yang memuat kata-kata usulan, sudah dihapus. Ini selalu terjadi di akhir putaran. |
| `Stopped at step 1 of 3 (export), which ended with exit code …` | Ekspor gagal. Baris-baris menjorok di atasnya menyebut sebabnya (lihat tabel berikutnya). Tidak ada yang disimpan. |
| `Stopped after step 1 of 3 (export): there is no proposal of … to group.` | Belum ada usulan yang boleh dipakai: belum ada yang menulis, atau belum ada yang setuju. Baca laporan ekspor di log. |
| `Stopped at step 2 of 3 (grouping), which ended with exit code 3. The engine's model files are missing or damaged …` | Model mesin belum ada atau rusak, dan tidak diunduh. Jalankan `--fetch-model` sekali (langkah 6 pemasangan). |
| `Stopped at step 2 of 3 (grouping), which ended with exit code …` | Mesin gagal. Baris `benang-merah: error:` di atasnya menyebut sebab dan jalan keluarnya. |
| `Stopped at step … of 3 (…): it ran longer than the time limit of …` | Langkah itu berjalan lebih lama daripada `TIME_LIMIT` lalu dihentikan. Di langkah 2, unduhan pertama model lewat koneksi yang lambat bisa memakan waktu lama: unduh lebih dulu dengan `--fetch-model` (langkah 6 pemasangan). Kalau bukan itu sebabnya, naikkan `TIME_LIMIT` di pengaturan. Tidak ada yang disimpan, kecuali langkah 3 sudah menyimpan seluruh hasilnya tepat sebelum dihentikan. |
| `Stopped at step 3 of 3 (saving), which ended with exit code …` | Hasil tidak disimpan. Sebabnya ada di baris-baris menjorok di atasnya (lihat tabel berikutnya). |
| `The round was stopped (TERM) before it ended.` | Putaran dihentikan, misalnya dengan Ctrl+C atau `systemctl stop`. Wiki tetap menampilkan apa yang ditampilkannya sebelum putaran, atau hasil baru kalau langkah 3 sudah menyimpannya. |
| `Another round is still running (process …), so this one did not start.` | Putaran lain sedang berjalan; tunggu sampai selesai. Kuncinya berakhir bersama putarannya, bagaimanapun putaran itu berakhir, jadi putaran yang terputus karena server mati tidak menghalangi putaran berikutnya. |
| `A round that stopped without cleaning up (process …) left its lock behind; it was removed.` | Putaran dari versi `round.sh` yang lebih lama terputus, misalnya karena server mati, dan folder kuncinya sudah dibersihkan. Tidak perlu berbuat apa-apa. |
| `The lock … cannot be made` | `round.lock` di folder kerja bukan berkas yang boleh ditulisi `www-data`. Ulangi langkah 5 pemasangan. |
| `Settings: …` | Ada yang salah di berkas pengaturan; pesannya menyebut baris dan pengaturan mana. Perbaiki di `/etc/benang-merah/round.conf`. |
| `There is no maintenance/run.php in …` | `WIKI` bukan folder MediaWiki. Isi dengan folder yang memuat `LocalSettings.php`. |
| `PHP is not found as "php".` | PHP untuk baris perintah belum terpasang, atau ada di tempat lain. Pasang PHP, atau isi `PHP` dengan jalur lengkapnya. |
| `The engine is not found at …` atau `The engine at … does not start.` | Mesin belum terpasang, atau perlu dipasang ulang. Ulangi langkah 3 pemasangan. |
| `QUESTION is …, but that file cannot be read.` | Berkas itu tidak ada, atau `www-data` tidak boleh membacanya. Begitu juga untuk `DICTIONARY` dan `NEEDS_CARE`. |
| `The work folder … cannot be created or written to by this user.` | Ulangi langkah 5 pemasangan. |
| `The command flock is not found.` atau `The command timeout is not found.` | Pasang util-linux (untuk `flock`) atau GNU coreutils (untuk `timeout`). |
| `The model … is not downloaded in …, and OFFLINE is yes.` | Dari `--check`: jalankan `--fetch-model` sekali. |
| `The model … could not be downloaded.` | Dari `--fetch-model`: periksa koneksi internetnya lalu coba lagi, atau salin modelnya dari komputer lain (langkah 6 pemasangan). |

### Pesan dari langkah-langkahnya

| Pesan | Artinya, dan yang perlu dilakukan |
|---|---|
| `Exported responses: …` | Jumlah usulan yang diekspor. |
| `Left out: …` (`Tidak diekspor: …`) | Jumlah usulan yang tidak diekspor, per alasan: tanpa persetujuan, memilih keluar, belum ditinjau, dan seterusnya. Begitulah aturan persetujuan bekerja ([Privasi, dalam bahasa Inggris](../mediawiki/README.md#privacy)). |
| `Records with each field: …` | Berapa usulan yang punya setiap kolom. Angka 0 biasanya berarti nama properti di `$wgBenangMerahFieldMap` tidak sama dengan yang dipakai wiki. |
| `Question: in id, en, written to …` | Pertanyaan Wikithon ditemukan di halamannya, dalam bahasa-bahasa itu. |
| `Warning: … holds no question in the properties …` | Halaman Wikithon tidak menyimpan pertanyaannya. Putaran tetap berjalan, tetapi hasilnya tanpa pertanyaan. Lihat [Pertanyaan Wikithon](#pertanyaan-wikithon). |
| `The "SemanticMediaWiki" extension must be installed for this script to run.` | Ekspor butuh Semantic MediaWiki, yang hanya berjalan di MediaWiki 1.43 ([versi yang diuji, dalam bahasa Inggris](../mediawiki/README.md#tested-versions)). |
| `The export stopped before reading any proposal, because a setting is not usable:` | Ada pengaturan Benang Merah di `LocalSettings.php` yang tidak bisa dipakai, misalnya kategori persetujuan yang halamannya belum ada. Baris berikutnya menyebut yang mana. |
| `No page has … as its "…", so nothing was exported and no file was written.` (`Tidak ada halaman yang mencantumkan … sebagai "…"-nya, …`) | Tidak ada halaman yang menyebut Wikithon ini: nama di `WIKITHON` tidak sama dengan judul halaman Wikithon-nya, paling sering karena salah ketik. Perbaiki di `/etc/benang-merah/round.conf`. |
| `… does not hold a grouping result that this wiki can read:` (`… tidak berisi hasil pengelompokan yang dapat dibaca wiki ini:`) | Halaman hasilnya diubah di luar Benang Merah, misalnya lewat impor XML, menjadi sesuatu yang tidak dapat dibaca wiki; baris-baris di bawahnya menyebut apa masalahnya. Batalkan perubahan itu lewat riwayat halaman, atau jalankan putaran dengan `--force` untuk menimpanya dengan hasil baru. |
| `The database is currently locked to new entries and other modifications …` (`Pangkalan data sedang dikunci …`) | Wiki sedang dalam mode baca saja, misalnya selama pemeliharaan, jadi tidak ada yang disimpan. Di akhir pesannya ada alasan yang diberikan administrator. Jalankan putaran lagi setelah wiki bisa ditulisi. |
| `"…" is not a valid value of the property "Response wikithon".` | Nama di `WIKITHON` tidak cocok dengan properti Wikithon. Tulis judul halaman Wikithon dengan tepat. |
| `benang-merah: … proposals: … in … groups …` | Ringkasan mesin: berapa usulan, berapa kelompok, berapa suara unik, dan berapa yang ditandai untuk dibaca orang. |
| `benang-merah: error: … the proposals are for …, but the question is …` | `id` di berkas pertanyaan yang ditulis sendiri tidak sama dengan Wikithon yang diekspor. Samakan. |
| `Created …` atau `Updated …, revision …` | Hasil tersimpan di wiki, dengan nomor revisinya. |
| `… already holds this result; nothing to do.` | Wiki sudah menyimpan hasil yang persis sama. |
| `As the curators had worked on it, the import carried over the curators' work: …` | Hasil baru tersimpan dengan pekerjaan kurator dibawa ke dalamnya, dan sisa barisnya menyebutkan apa yang perlu dilihat ([Saat kurator mulai meninjau](#saat-kurator-mulai-meninjau)). Ringkasan suntingan di riwayat halaman menyebutkan hal yang sama. |
| `… already holds this result, with the curators' work carried over; nothing to do.` | Hasil ini sudah pernah diimpor, dan pekerjaan kurator sudah dibawa ke dalamnya. |
| `The result page changed while this was being saved, so nothing was saved. …` (`Halaman hasil ini berubah ketika sedang disimpan, …`) atau `Edit conflict.` (`Konflik penyuntingan.`) | Seorang kurator menyimpan perubahan setelah impor membaca halaman itu. Impor tidak menyimpan apa pun, jadi perubahan itu tetap ada. Jalankan putaran lagi, dan perubahan itu ikut dibawa ke hasil baru. |
| `The page keeps no copy of the words of the … quoted proposals …` | Memang seharusnya begitu: halaman hasil hanya menunjuk ke usulan, tidak mengutipnya. |
| `Carrying the curators' work over gave a result that is not valid, so nothing was saved. …` | Pekerjaan kurator tidak bisa dibawa ke hasil baru; baris-baris di atasnya menyebutkan apa yang tidak cocok. Jalankan putaran dengan `--force` untuk menyimpan hasil baru seperti yang dibuat mesin: keputusan kurator tetap tersimpan di riwayat halaman ([Saat kurator mulai meninjau](#saat-kurator-mulai-meninjau)). |
| `This result would take up …, more than the … that a page on this wiki may hold, so it was not saved.` | Hasilnya terlalu besar untuk satu halaman wiki. Pengurus wiki bisa menaikkan `$wgMaxArticleSize` ([jumlah usulan](compatibility.id.md#10-banyaknya-usulan)). |
| `There is no user called "…".` | Nama di `SAVE_AS` bukan pengguna wiki. Perbaiki atau hapus pengaturannya. |

## Memperbarui

Perbarui dengan pindah ke rilis yang lebih baru setelah membaca catatannya, dan kembali ke rilis sebelumnya kalau rilis baru itu tidak berjalan baik. Perbarui di luar jam putaran, atau hentikan dulu jadwalnya. Sebelum mulai, buat cadangan basis data wiki, seperti sebelum setiap kali menjalankan `update.php` ([panduan MediaWiki](https://www.mediawiki.org/wiki/Manual:Backing_up_a_wiki/id)): perubahan yang dibuat pembaruan di basis data hanya bisa dikembalikan dengan cadangan itu.

1. **Catat rilis yang sedang berjalan, lalu baca apa saja yang datang sesudahnya.**

   ```sh
   PREVIOUS=$(git -C /opt/benang-merah describe --tags)
   echo "$PREVIOUS"
   ```

   Perintah ini mencetak rilis yang sedang berjalan, misalnya `v0.2.0`. Catatlah: kembali ke rilis sebelumnya berarti kembali ke rilis ini. Lalu baca catatan setiap rilis sesudahnya, di halaman [daftar rilis](https://github.com/raulilma/benang-merah/releases) atau di [CHANGELOG.md](../CHANGELOG.md), keduanya dalam bahasa Inggris. Bagian tentang pembaruan di catatan itu (*Upgrading*) menyebutkan apa yang dibutuhkan setiap rilis di luar langkah-langkah di sini; ikuti secara berurutan.

2. **Ambil rilis yang lebih baru, lalu periksa.**

   ```sh
   VERSION=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/raulilma/benang-merah/releases/latest)
   VERSION=${VERSION##*/v}
   echo "$VERSION"
   git -C /opt/benang-merah fetch --tags origin
   git -C /opt/benang-merah checkout "v$VERSION"
   COMMIT=$(git -C /opt/benang-merah rev-parse HEAD)
   echo "$COMMIT"
   ```

   Perintah ini mengambil rilis terbaru. Untuk pindah dulu ke rilis di antaranya, lewati dua baris pertama dan isi `VERSION` dengan nomor rilis itu. Lalu periksa dengan tiga perintah pemeriksaan salinan di [langkah 1 pemasangan](#1-ambil-rilisnya-lalu-periksa), dan lanjutkan hanya bila pemeriksaannya lolos.

3. **Selaraskan sisanya dengan rilis itu.**

   ```sh
   cd /opt/benang-merah/engine
   UV_PYTHON_INSTALL_DIR=/opt/benang-merah/python uv sync --locked --no-dev
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --check
   sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --dry-run
   ```

   - Pindah ke sebuah rilis memperbarui ekstensi, mesin, dan `round.sh` sekaligus, karena wiki memakai ekstensi lewat tautan ke folder ini.
   - `uv sync --locked --no-dev` menyesuaikan paket Python mesin dengan versi barunya, dan menghapus alat pengembangan mesin kalau pemasangan sebelumnya sempat memasangnya.
   - Jalankan `update.php` setiap kali memperbarui, seperti untuk ekstensi apa pun: `cd /var/www/mediawiki && sudo -u www-data php maintenance/run.php update --quick`. Pembaruan yang pertama kali mencatat jawaban persetujuan setiap revisi saat disimpan membuat tabel untuk itu; tepat setelah pembaruan tersebut, jalankan `sudo -u www-data php maintenance/run.php BenangMerah:recordConsentAnswers` sekali, sebelum ada yang mengubah templat respons. Jalankan lagi tepat setelah pembaruan yang pertama kali mencatat rentang usia setiap revisi, yang menambah satu kolom ke tabel itu: perintah ini mengisi rentang usia revisi yang dicatat sebelumnya. Kalau dijalankan lagi, perintah ini hanya mencatat yang masih kurang. Revisi yang disimpan sejak jawaban mulai dicatat tidak pernah dibacanya sekarang, kecuali revisi itu disebut dengan `--pages` atau `--revisions`.
   - Kalau `--check` menyebutkan bahwa modelnya belum diunduh, berarti versi baru memakai model lain: jalankan `--fetch-model` sekali lagi.
   - Kalau `benang-merah-round.service` atau `.timer` di folder `mediawiki/round` berubah, salin lagi ke `/etc/systemd/system/` dan jalankan `sudo systemctl daemon-reload`.

### Kembali ke rilis sebelumnya

Kalau rilis baru tidak berjalan baik di wiki, kembalilah ke rilis yang Anda catat di langkah 1. Di shell baru, isi dulu `PREVIOUS` dengan rilis itu.

```sh
git -C /opt/benang-merah checkout "$PREVIOUS"
cd /opt/benang-merah/engine
UV_PYTHON_INSTALL_DIR=/opt/benang-merah/python uv sync --locked --no-dev
sudo -u www-data sh /opt/benang-merah/mediawiki/round/round.sh --check
```

Seperti setelah memperbarui, salin lagi berkas systemd kalau berubah. Kembali ke rilis sebelumnya hanya mengubah kodenya, bukan wikinya: apa yang ditambahkan `update.php` ke basis data tetap ada. Hasil yang disimpan rilis yang lebih baru dalam format yang tidak dibaca rilis lama tidak ditampilkan di `Special:BenangMerah`, yang menyebutkan sebabnya, dan putaran berikutnya berhenti di langkah 3 dengan pesan `… does not hold a grouping result that this wiki can read:` (`… tidak berisi hasil pengelompokan yang dapat dibaca wiki ini:`), yang dijelaskan di [pesan dari langkah-langkahnya](#pesan-dari-langkah-langkahnya). Untuk mengembalikan semuanya, pulihkan cadangan yang dibuat sebelum pembaruan. Kembalilah hanya ke rilis yang pernah dijalankan wiki ini, dan jangan pernah ke 0.1.0: berkasnya tidak punya atestasi, dan rilis itu memakai setiap usulan yang penulisnya tidak memilih keluar.

### Di wiki percobaan

Wiki percobaan, yang tidak memuat usulan asli, boleh mengikuti main, untuk mencoba apa yang akan datang sebelum dirilis. Di langkah 1 pemasangan, hilangkan `--branch "v$VERSION"` dan pemeriksaannya, karena main bukan rilis. Untuk memperbarui, jalankan `git -C /opt/benang-merah pull` sebagai ganti langkah 1 dan 2 di atas. Salinan sebuah rilis tidak bisa menjalankan `pull`, karena tidak berada di cabang mana pun.

## Menghapus semuanya

Benang Merah menyimpan lebih dari sekadar halamannya di wiki: tiga tabel, log yang hanya bisa dibaca pemegang hak `benangmerah-consent`, tag perubahan, entri daftar pantauan, dan satu kelompok pengguna. Langkah-langkah ini menghapus semuanya, dalam urutan ini: `removeData.php` membutuhkan ekstensi yang masih terpasang, dan tabelnya baru boleh dihapus setelah ekstensi keluar dari `LocalSettings.php`. [README ekstensi](../mediawiki/README.md#removing-it) (bahasa Inggris) mencantumkan semua yang disimpannya dan di mana.

1. **Hentikan jadwalnya.**

   ```sh
   sudo systemctl disable --now benang-merah-round.timer
   sudo rm /etc/systemd/system/benang-merah-round.service /etc/systemd/system/benang-merah-round.timer
   sudo systemctl daemon-reload
   ```

   Dengan cron: `sudo rm /etc/cron.d/benang-merah`.

2. **Putuskan dua hal bersama tuan rumah dan kurator.** Keduanya tidak bisa dibatalkan.

   - **Halaman hasil.** Langkah 4 menghapus setiap halaman `BenangMerah:<nama Wikithon>` beserta halaman pembicaraannya, dan membuang setiap revisinya untuk selamanya, termasuk yang sudah dihapus sebelumnya: dari basis data, bukan hanya dari tampilan. Revisi terbaru sebuah hasil menyimpan penunjuk ke usulan, kata kunci setiap kelompok, serta keputusan, label, dan catatan kurator; revisi yang disimpan versi-versi sebelumnya juga memuat kata-kata usulan yang dikutipnya dan alasan tanda ([hasil yang disimpan versi sebelumnya, dalam bahasa Inggris](../mediawiki/README.md#results-saved-by-earlier-versions)). Untuk menyimpan keputusan kurator, simpan dulu revisi terbaru setiap halaman hasil, dari folder wiki: `sudo -u www-data php maintenance/run.php dumpBackup --current --filter=namespace:2440 > results.xml`, dengan nomor ruang nama milik wiki itu kalau memilih nomor lain, lalu jaga berkas itu sama hati-hatinya dengan cadangan. Wiki tidak bisa menampilkan hasil tanpa ekstensinya, jadi tuan rumah yang ingin hasilnya tetap ada di wiki sebaiknya mempertahankan ekstensinya dan cukup menyembunyikan revisi-revisi lamanya.
   - **Log persetujuan.** Catatan kurator tentang persetujuan, penarikan, dan persetujuan wali, masing-masing dengan alasan dari kuratornya. Ekstensi ini hanya membolehkan pemegang hak `benangmerah-consent` membacanya. Begitu ekstensinya dilepas, MediaWiki menampilkan log itu kepada siapa pun yang bisa membaca wiki, dan catatan wali menunjukkan bahwa penulisnya berusia di bawah 18 tahun. Hapus log itu di langkah 4 dengan `--consent-log`, atau simpan dengan `--keep-consent-log` dan tambahkan baris ini ke `LocalSettings.php` sebelum langkah 5, supaya hanya pengurus yang bisa membacanya:

     ```php
     $wgLogRestrictions['benangmerah'] = 'deletelogentry';
     ```

3. **Lihat apa saja yang ada, dan lepaskan hasil dari halaman lain.**

   ```sh
   cd /var/www/mediawiki
   sudo -u www-data php maintenance/run.php BenangMerah:removeData
   ```

   Perintah ini tidak mengubah apa pun. Skrip ini menghitung halaman hasil dan halaman pembicaraannya beserta revisinya, revisi yang sudah dihapus, entri daftar pantauan, entri log persetujuan, tag perubahan, dan tabelnya, lalu mencantumkan halaman yang menampilkan hasil dengan `{{#benangmerah:}}`, misalnya halaman isu sebuah Wikithon. Tanpa ekstensinya, halaman-halaman itu menampilkan kode tersebut sebagai teks biasa, jadi suntinglah sesuai keinginan komunitas.

4. **Hapus yang disimpan ekstensinya**, selagi ekstensinya masih terpasang:

   ```sh
   sudo -u www-data php maintenance/run.php BenangMerah:removeData --remove --consent-log
   ```

   Atau `--keep-consent-log`, sesuai keputusan di langkah 2. Bila tidak satu pun dari keduanya diberikan, perintah ini menolak berjalan selama log itu masih berisi entri. Skrip ini menghapus setiap halaman hasil dan halaman pembicaraannya seperti MediaWiki menghapus halaman, sehingga tautan, entri pencarian, dan baris yang disimpan ekstensi untuk halaman itu ikut hilang, dan log penghapusan mendapat satu entri untuk setiap halaman, dengan alasan "Benang Merah sedang dilepas dari wiki ini", dalam bahasa wiki itu (`--reason` memberi alasan lain). Lalu skrip ini membuang setiap revisinya untuk selamanya, beserta teksnya dan ringkasan suntingan yang tidak dipakai di tempat lain, mencabutnya dari setiap daftar pantauan, menghapus tag perubahan `benangmerah-import` dan `benangmerah-curation`, dan, dengan `--consent-log`, log persetujuan beserta alasan para kurator. Halaman usulan tidak pernah diubahnya. Terakhir, skrip ini menampilkan apa yang tersisa, yang semestinya tinggal tabel-tabelnya saja. Bila ada halaman yang gagal dihapus, disebutkan halaman mana dan sebabnya; jalankan lagi setelah masalahnya beres. Bila wiki menyimpan teks revisinya di penyimpanan eksternal, disebutkan berapa teks yang ada di sana, untuk dihapus oleh administrator basis data. `deleteArchivedRevisions.php` bawaan MediaWiki tidak cocok untuk ini: skrip itu mengosongkan arsip seluruh wiki dan membiarkan teksnya tetap di basis data.

5. **Lepas ekstensinya.** Hapus `wfLoadExtension( 'BenangMerah' );`, pengaturan `$wgBenangMerah...`, dan baris apa pun yang memberi hak `benangmerah-curate` atau `benangmerah-consent` dari `LocalSettings.php`. Lalu:

   ```sh
   sudo -u www-data php maintenance/run.php sql /opt/benang-merah/mediawiki/BenangMerah/sql/drop-tables.sql
   sudo -u www-data php maintenance/run.php emptyUserGroup benangmerah-curator
   sudo rm /var/www/mediawiki/extensions/BenangMerah
   ```

   Perintah pertama menghapus ketiga tabelnya, dengan awalan tabel wiki kalau ada, di MySQL, MariaDB, SQLite, atau PostgreSQL: `benangmerah_answer`, jawaban setiap revisi halaman usulan saat disimpan, misalnya apakah revisi itu menjawab ya atau tidak, dan apakah rentang usianya 18 tahun ke atas; `benangmerah_screening`, alasan tanda dari mesin beserta catatannya, untuk pemegang hak `benangmerah-consent`; dan `benangmerah_reading`, hasil mana yang menyebut usulan mana, dan di halaman mana. Setiap tabel dihapus utuh, apa pun isinya yang masih tersisa. Perintah itu juga menghapus catatan yang disimpan `update.php` tentang kapan ekstensi mulai mencatat jawaban, supaya pemasangan berikutnya mulai dari awal. Perintah kedua mengeluarkan semua orang dari kelompok kurator; jalankan lagi untuk setiap kelompok yang dibuat wiki untuk salah satu hak itu.

6. **Hapus pengaturan, folder kerja, dan kodenya.** Folder kerja memuat log dan model.

   ```sh
   sudo rm -r /etc/benang-merah /var/lib/benang-merah /opt/benang-merah
   ```

7. **Bersihkan cache uv**, dengan akun yang memasangnya: `uv cache clean`. Untuk menghapus uv sendiri, ikuti [panduannya](https://docs.astral.sh/uv/getting-started/installation/#uninstallation).

Yang tetap ada di wiki: halaman-halaman usulan, persis seperti ditulis penulisnya, beserta kategori persetujuan dan kategori pilihan keluar; log MediaWiki sendiri tentang halaman hasil, yang menyebut nama Wikithon dan siapa yang membuat, mengimpor, memindahkan, melindungi, atau menghapus setiap halaman, seperti untuk halaman apa pun; log persetujuan, kalau tuan rumah menyimpannya; ringkasan suntingan dan alasan yang juga dipakai di tempat lain di wiki, karena MediaWiki menyimpan setiap teks sekali saja untuk semua yang memakainya; dan catatan MediaWiki tentang siapa yang pernah menjadi kurator. Cache MediaWiki membuang isinya tentang hasil begitu kedaluwarsa, dan entri milik ekstensi di sana kedaluwarsa dalam seminggu, kecuali catatan kapan tiap hasil terakhir berubah, yang hanya berisi waktu dan nomor halaman dan disimpan setahun. Kalau cache objek menolak pembersihan entri itu, pembersihannya menunggu di antrean pekerjaan sampai dijalankan, sebagai pekerjaan yang hanya berisi nomor halaman; yang masih menunggu setelah ekstensi dilepas tetap ada sampai dihapus dengan `sudo -u www-data php maintenance/run.php manageJobs --type=benangMerahPurgeDecisions --action=delete`. Cadangan yang dibuat sebelumnya masih memuat semuanya: hapuslah sesuai aturan tuan rumah tentang cadangan.

## Lisensi

Dokumen ini berlisensi [CC BY-SA 4.0](../LICENSES/CC-BY-SA-4.0.txt).
