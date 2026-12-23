# Kisah Padil — Caddy Galatama RW 08 (`@bajabesi`)

Proyek video animasi 2D vertikal (`9:16`) lengkap dengan **7 karakter suara otomatis (`edge-tts` + FFmpeg DSP)**, **musik latar & efek suara prosedural + auto-ducking**, **lip-sync mengikuti volume suara asli**, **subtitle anti lompat-lompat (fixed 2-line dock)**, serta **transisi & palet siang hari yang lembut (tidak norak/menor/gelap)**.

## Struktur Folder
- `.github/workflows/render_video.yml` — Workflow otomatis GitHub Actions
- `config/script.json` — Naskah lengkap 5 adegan + override pelafalan fonetik TTS
- `config/voices.json` — Preset 7 warna suara (Narator, Padil, Adit, Pak RT, Pak RW, Ibu PKK 1 & 2, Warga Galatama)
- `engine/build_audio.py` — Generator TTS per baris, pemangkasan hening, filter suara/telepon/chorus, BGM & SFX prosedural, ducking, dan ekspor `timeline.json`
- `engine/build_video.py` — Render deterministik frame-by-frame lewat Playwright Chromium ke FFmpeg (`yuv420p`, H.264 High, AAC 192k)
- `engine/qa_check.py` — Pengecekan otomatis (overlap suara = 0, clipping, panjang baris subtitle, sinkron durasi audio-video, contact sheet PNG)
- `engine/build_all.py` — Orkestrator satu perintah
- `renderer/` — Preview interaktif browser (`index.html`) sekaligus mesin animasi Canvas2D

## Cara Menjalankan di GitHub Actions
1. Ekstrak ZIP ini, lalu upload seluruh isinya ke repository GitHub baru (branch `main`).
2. Buka tab **Actions** → pilih **Render Video - Kisah Padil (RW 08)**.
3. Klik **Run workflow**, pilih resolusi (`720x1280` cepat atau `1080x1920` tajam), FPS (`30`), dan format frame (`png` direkomendasikan agar teks bebas artefak).
4. Setelah selesai (± 2–5 menit), unduh artifact **`kisah-padil-output-*`** yang berisi:
   - `kisah_padil_final.mp4` (siap upload Reels/TikTok/Shorts)
   - `qa_contact_sheet.png` (grid pratinjau semua adegan untuk cek visual cepat)
   - `qa_report.json` (laporan cek audio, overlap, & subtitle)

## Preview Lokal di Browser (HP / PC)
Buka `renderer/index.html` lewat local server (`python -m http.server 8000` lalu buka `http://localhost:8000/renderer/`). Tanpa audio final pun animasi tetap bisa diputar dan di-scrub per adegan! Setelah `build_audio.py` menghasilkan `output/timeline.json` dan `output/master_audio.wav`, preview otomatis sinkron dengan suara asli.
