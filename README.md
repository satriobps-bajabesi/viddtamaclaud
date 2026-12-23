# Kesabaran Manusia — Wadah dan Tebing (9:16 Short)

Pipeline otomatis GitHub Actions untuk menghasilkan video pendek vertikal **9:16** bertema serius (*"Jangan tunggu kesabaran manusia itu habis"*) dengan visual minimalis **HTML5 Canvas + Playwright → FFmpeg**.

## Isi Paket
- `assets/vo/part_01.mp3`, `part_02.mp3`, `part_03.mp3` — 3 potongan suara asli Anda.
- `assets/sfx/` — Opsional jika ingin menimpa efek hujan/drone/longsoran bawaan kode.
- `config/project.json` — Teks subtitle, warna, durasi jeda, filter mastering suara, dan kredit akhir (`bajabesi`).
- `scripts/prepare_audio.py` — Trim hening ujung, deteksi jeda alami, perpanjangan jeda klimaks di `part_03`, sintesis suara drone/hujan/tetesan/retakan, dan mastering FFmpeg.
- `scripts/render_video.py` — Render frame-by-frame headless Chromium ke FFmpeg (`libx264` + `AAC`).
- `src/scene.html` — Visual **Wadah & Tebing** (bisa juga dibuka langsung di Chrome untuk preview animasi).
- `.github/workflows/render_short.yml` — Workflow GitHub Actions (`timeout-minutes: 20`).

## Cara Menjalankan di GitHub
1. Ekstrak ZIP lalu upload seluruh **isi di dalam folder `kesabaran-manusia-short/`** ke root repository GitHub (pastikan path menjadi `.github/workflows/render_short.yml`, bukan `kesabaran-manusia-short/.github/...`).
2. Buka tab **Actions** → pilih **Render Short - Kesabaran Manusia**.
3. Klik **Run workflow**:
   - **quality:** pilih `1080p_30fps` (standar tajam), `720p_30fps_cepat` (tes cepat), atau `1080p_60fps_halus`.
   - **ambience:** `true` untuk menyalakan drone & hujan pelan prosedural.
   - **credit_text:** ubah teks kredit akhir atau kosongkan bila tidak ingin ditampilkan.
4. Setelah selesai (~1–3 menit), unduh hasilnya di bagian **Artifacts**:
   - `kesabaran_manusia_final.mp4`
   - `kesabaran_manusia_audio_only.mp3`
   - `kesabaran_manusia.srt`
   - `thumbnail.jpg`
   - `timeline.json`

## Preview Cepat Sebelum Render
Buka file `src/scene.html` langsung di browser untuk mengecek gerak ombak air, aliran meluap, retakan tanah, longsoran, dan tipografi tanpa perlu render video.

## Kustomisasi Cepat
- Edit `config/project.json` untuk mengubah ejaan subtitle, besar volume drone (`drone_volume_db`), jeda antar bagian (`gap_01_to_02_sec`, `gap_02_to_03_sec`), atau durasi tahanan hitam di akhir (`tail_out_sec`).
- Letakkan `ambience.mp3`, `droplet.mp3`, atau `collapse.mp3` di `assets/sfx/` jika ingin memakai efek suara rekaman sendiri.
