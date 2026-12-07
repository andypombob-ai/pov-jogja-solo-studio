# Rencana Konten Animasi Harian `@pov_jogja_solo` (1 Hari 1 Video)

Panduan produksi harian dengan karakter konsisten **Mas POV** (jaket oranye sunset bergaris putih, gaya animasi 2D seragam, suara narator `ArdiNeural`, ukuran vertikal TikTok **1080×1920 / 9:16**, durasi ideal **40–50 detik**).

---

## Jadwal 7 Hari Pertama (Trending Jalan Jogja–Solo Desember 2026)

### Hari 1 — ✅ SUDAH JADI (`ep01_tol_jogja_solo_nataru.mp4`)
- **Topik Trending:** Tol Jogja–Solo Fungsional GRATIS 14,73 Km Nataru & Rekayasa Lalin Pasar Kalasan
- **Hook:** *"Warga Jogja–Solo, stop scroll dulu! Ada kabar gembira sekaligus info penting buat kamu yang lewat Jalan Jogja–Solo jelang libur Nataru!"*
- **CTA:** Tim Tol Baru vs Tim Jalur Arteri?

### Hari 2 — Viral Komedi + Edukasi Lalu Lintas
- **Topik Trending:** Belajar dari Viral Emak-Emak Pemotor Lawan Arah di Jalan Jogja–Solo Km 26 Ceper Klaten ("Ras Terkuat di Bumi" Akhirnya Ditilang!)
- **Hook:** *"Padahal jalan Jogja–Solo udah lebar banget, kok masih ada yang nekat lawan arah di Km 26 Ceper?!"*
- **Isi:** Cerita ringan + animasi Mas POV menjelaskan bahaya lawan arus di jalur cepat arteri Jogja–Solo & sanksi tilang.
- **CTA:** Pernah ketemu kejadian unik apa lagi di Jalan Jogja–Solo? Cerita di komen!

### Hari 3 — Kuliner Wajib Singgah Sepanjang Jalan Jogja–Solo
- **Topik:** 3 Kuliner Legendaris Anti-Nyesel di Jalur Jogja–Solo (Soto Seger Boyolali/Klaten, Ayam Panggang Klaten, Sop Ayam Pak Min)
- **Hook:** *"Lewat Jalan Jogja–Solo tapi cuma lewat doang? Rugi banget kalau belum mampir 3 kuliner legendaris ini!"*
- **CTA:** Kuliner favoritmu di jalur Jogja–Solo apa nih?

### Hari 4 — Tips Anti Macet Nataru & Jam Rawan Padat
- **Topik:** 4 Titik Langganan Padat Jalan Jogja–Solo Jelang Libur Akhir Tahun (Simpang Prambanan, Pasar Kalasan, Kota Klaten, Kartasura) + Jam Terbaik Berangkat
- **Hook:** *"Mau ke Jogja atau Solo pas liburan tapi males kejebak macet? Catat 4 titik ini dan jam berangkat paling aman!"*
- **CTA:** Jam berapa biasanya kamu berangkat biar lancar?

### Hari 5 — Update Proyek Tol Layang Jogja–Solo (Maguwoharjo – Ringroad)
- **Topik Trending:** Wajah Baru Jalan Jogja–Solo: Pilar Tol Melayang Masuk Kawasan Maguwoharjo & Ringroad Jogja!
- **Hook:** *"Yang jarang lewat Ringroad Timur bakal kaget lihat perubahan Jalan Jogja–Solo sekarang!"*
- **CTA:** Menurutmu nanti Jogja–Solo jadi cuma 30 menit beneran nggak?

### Hari 6 — Panduan Pemula Naik Tol Jogja–Solo (Biar Nggak Salah Exit!)
- **Topik:** Jangan Salah Keluar! Panduan Singkat Gerbang Tol Kartasura – Polanharjo – Klaten – Prambanan – Purwomartani
- **Hook:** *"Baru pertama kali lewat Tol Jogja–Solo? Save video ini biar nggak salah exit tol!"*
- **CTA:** Kamu paling sering keluar di gerbang tol mana?

### Hari 7 — Spot Sunset & Hidden Gem Dekat Jalan Jogja–Solo
- **Topik:** Capek Nyetir? 3 Spot Santai Dekat Jalur Jogja–Solo (Candi Prambanan, Tebing Breksi / Bokoharjo, Umbul Klaten)
- **Hook:** *"Capek perjalanan Jogja–Solo? Mampir bentar ke 3 spot estetik yang cuma beberapa menit dari jalan utama!"*
- **CTA:** Minggu depan mau Mas POV bahas apa lagi di Jalan Jogja–Solo?

---

## Cara Membuat Episode Baru Setiap Hari (Otomatis & Konsisten)

1. Duplikat file `episodes/ep01_tol_jogja_solo_nataru.json` menjadi `episodes/ep02_nama_topik.json`.
2. Ubah teks `narration`, `headline`, `subheadline`, dan `tiktok_caption`.
3. Jalankan perintah:
   ```bash
   python3 /home/antigravity/pov_jogja_solo/render_video.py /home/antigravity/pov_jogja_solo/episodes/ep02_nama_topik.json
   ```
4. Video `.mp4` ukuran **1080×1920** dengan karakter **Mas POV** yang 100% sama + suara + subtitle karaoke + caption siap upload langsung jadi di folder `output/`!
