# 🚗 POV Jogja–Solo Studio (`@pov_jogja_solo`)

Studio produksi & dashboard konten animasi TikTok harian (1 hari 1 video) dengan karakter **Mas POV** yang 100% konsisten, berita fakta terbaru Jalan Jogja–Solo, suara narator Indonesia (`ArdiNeural`), *lip-sync*, subtitle karaoke, dan musik lo-fi bebas hak cipta.

## 🌐 Aplikasi Web Dashboard (Langsung Buka di HP!)
👉 **[Buka Dashboard Konten @pov_jogja_solo](https://andypombob-ai.github.io/pov-jogja-solo-studio/)**

Fitur di dalam Web Dashboard:
- **🎬 Stok Video Minggu 1 (Episode 1–7):** Link unduh langsung ke Google Drive `Tiktok/`, tombol 1-klik **Copy Caption + Hashtag**, tombol 1-klik **Copy Pinned Comment**, tombol pintas ke **TikTok Studio**, dan pelacak status upload (*Belum Upload / Terjadwal / Sudah Tayang*).
- **🔥 Radar Berita Tren:** Tautan cepat pantau berita terbaru Jalan & Tol Jogja–Solo (detikJogja, Kompas, Radar Jogja, Google News).
- **🚀 Checklist FYP:** Panduan jam tayang optimal **19.00 WIB** & trik cepat naik views/followers.

---

## ⚙️ Render Video Baru Otomatis di GitHub Actions
Anda bisa merender episode animasi **Mas POV** ukuran `1080×1920` langsung di server GitHub secara gratis:
1. Tambah atau edit file JSON di folder `episodes/`.
2. Buka tab **Actions** ➔ pilih workflow **Render Episode TikTok (@pov_jogja_solo)** ➔ klik **Run workflow**.
3. Pilih path file episode JSON (misalnya `episodes/ep01_tol_jogja_solo_nataru.json`) ➔ tunggu ±3 menit ➔ unduh file `.mp4` + caption `.txt` langsung dari **Artifacts**!

---

## 📁 Struktur Proyek
- `docs/index.html` — Dashboard Web App (dipublikasikan via GitHub Pages)
- `animator.html` — Mesin animasi vektor 2D karakter **Mas POV** (`1080×1920`)
- `render_video.py` — Pipeline otomatis (JSON ➔ TTS Indonesia + *WordBoundary* + *Lip-Sync* + Lo-Fi BGM ➔ Chrome Canvas ➔ FFmpeg MP4)
- `episodes/` — Skrip & metadata faktual Episode 1 sampai Episode 7
- `apps_script/` — Kode opsional Google Apps Script (`Code.gs` & `Index.html`) jika ingin pengingat email otomatis jam 18.45 WIB
- `.github/workflows/render-episode.yml` — Workflow GitHub Actions untuk render video di cloud
