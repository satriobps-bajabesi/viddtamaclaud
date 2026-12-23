# Kisah Restu 3D — Jangan Pernah Manasin Motor di Atas Kuali

Pipeline otomatis **100% 3D Blender headless** untuk memproduksi video komedi vertikal **9:16** siap upload ke Reels / TikTok / YouTube Shorts langsung di **GitHub Actions**.

Seluruh 11 scene memakai **diorama 3D penuh suasana & pencahayaan** (bukan latar belakang kosong):
- **Dapur Subuh (`kitchen`)**: dinding keramik backsplash + plester, jendela kaca menghadap langit subuh, kabinet kayu & countertop granit, rice cooker, jam dinding `05:30`, kulkas retro, kompor lantai + gas LPG 3kg hijau melon + selang, kuali besi raksasa penuh minyak keemasan, uap & api biru animasi, lampu gantung hangat.
- **Garasi Subuh Berkabut (`garage`)**: lantai beton, pilar bata, pagar besi terbuka menghadap jalan subuh & lampu jalan natrium, rak helm & selang hijau, kabut pagi melayang, ikon 3D `2% LOADING` berputar.
- **Jalan Kampung Pagi Cerah (`village_road`)**: jalan aspal ber-marka, trotoar, 4 rumah warna-warni beratap genteng terakota, pagar, pohon pisang, tiang listrik & kabel melengkung, bukit hijau, langit gradien cerah + awan, 2 warga menoleh & mengendus asap harum.
- **Bengkel Resmi (`workshop`)**: lantai epoksi bergaris kuning, papan nama `SERVIS RESMI MOTOR`, kabinet merah beroda, pegboard kunci pas, rak oli & tumpukan ban, lift hidrolik motor, bangku tunggu, baskom oli + aliran kuah cokelat keemasan, filter udara krispi.

---

## Struktur Folder
```
.github/workflows/render_video.yml   # Workflow paralel 11 job (anti timeout!)
story.json                           # Naskah, dialog, suara TTS, SFX, & profil resolusi
preview.html                         # Storyboard visual offline (buka di browser)
render_all.py                        # Jalankan lokal / Google Colab dengan 1 perintah
requirements.txt                     # Dependensi Python
assets/
  faces/                             # 11 ekspresi wajah kartun transparan (Restu, Mekanik, Warga)
  textures/                          # Jam 05:30, papan bengkel, plat B 5824 RST, filter krispi, dll.
scripts/
  generate_assets.py                 # Generator tekstur & HUD badge/subtitle via Pillow
  audio_gen.py                       # TTS Bahasa Indonesia (edge-tts + fallback gTTS) + SFX & BGM numpy
  run_scene_render.py                # Wrapper Blender cerdas (auto fallback EEVEE -> Cycles CPU) + FFmpeg
  merge_final.py                     # Penggabung klip final + pembuat contact_sheet.jpg
  blender/
    compat.py                        # Kompatibilitas Blender 3.6 - 4.5+
    materials.py                     # Material PBR prosedural
    props.py                         # Motor matic, kuali, kompor, LPG 3kg, rice cooker, oil stream, dll.
    characters.py                    # Karakter 3D chibi-toy (Restu jaket kebalik/sandal jepit/celemek, Mekanik, Warga)
    environments.py                  # 4 dunia 3D lengkap + pencahayaan 3 titik
    scenes.py                        # Koreografi 11 scene & potongan kamera
    render_scene.py                  # Entrypoint CLI Blender
```

---

## Cara Upload & Render di GitHub Actions

1. **Buat repository baru** di GitHub (disarankan `public` agar runner gratis unlimited, atau `private` dengan kuota 2.000 menit/bulan).
2. **Ekstrak ZIP** ini di komputer/HP kamu, lalu upload **semua file & folder di root repository**.
   > **Penting:** Pastikan file `.github/workflows/render_video.yml` berada langsung di root repo (bukan di dalam sub-folder seperti `kisah-restu/.github/...`). Jika upload via browser HP/PC ternyata melewatkan folder tersembunyi `.github`, buat manual via **Add file → Create new file** dengan path `.github/workflows/render_video.yml` lalu salin isinya.
3. Buka tab **Actions** → pilih workflow **Render Video 3D - Kisah Restu** → klik **Run workflow**.
4. Pilih pengaturan:
   - `quality`:
     - `preview` (`540x960`, 18 fps) — paling cepat untuk cek blocking/kamera.
     - `hd` (`720x1280`, 24 fps) — default seimbang, tajam & cepat.
     - `fullhd` (`1080x1920`, 24 fps) — resolusi penuh untuk upload final.
   - `engine`:
     - `auto` *(disarankan)* — tes frame 1 pakai EEVEE cepat; jika frame kosong/gelap di runner headless, otomatis pindah ke **Cycles CPU**.
     - `cycles` — paksa Cycles CPU untuk bayangan & pantulan paling realistis.
     - `eevee` — paksa EEVEE.
   - `single_scene`: isi misalnya `scene_01_hook` jika mau uji cepat 1 scene saja; kosongkan untuk render lengkap 11 scene paralel!
5. Setelah semua 11 job selesai dan job **3. Gabung Video Final** hijau, buka halaman run tersebut → scroll ke bagian **Artifacts** → download **`Kisah-Restu-3D-Final`** berisi:
   - `Kisah_Restu_3D_Final.mp4` (video final lengkap audio + subtitle + cut hitam ending)
   - `contact_sheet.jpg` (grid thumbnail semua scene untuk inspeksi cepat)
   - `timeline.json` (durasi & timing exact per kalimat)

---

## Cara Menjalankan di Google Colab / Lokal
```bash
pip install -r requirements.txt
# Pastikan Blender & ffmpeg sudah terinstal
python render_all.py --quality hd --engine auto
# Uji 1 scene dulu:
python render_all.py --only scene_09_reveal --quality preview
```

---

## Mengubah Naskah / Warna Motor / Handle Kreator
Edit saja `story.json`:
- `meta.creator_handle` — default `@bajabesi`
- `meta.plate_number` — default `B 5824 RST`
- `meta.scooter_color` — RGB 0–1 (default merah marun sporty `[0.74, 0.12, 0.14]`)
- `scenes[].lines[].text` — ubah dialog/narasi, otomatis re-sync audio & durasi video saat dijalankan!

Jika `story.json` di-push ke branch `main`, workflow otomatis jalan ulang dan menghasilkan video terbaru.
