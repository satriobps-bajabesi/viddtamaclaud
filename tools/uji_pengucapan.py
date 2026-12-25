"""Buat MP3 pembanding ejaan. Jalankan: python tools/uji_pengucapan.py"""
import asyncio
from pathlib import Path
import edge_tts

UJI = {
    "rw": ["di er we nol delapan", "di èr wé nol delapan"],
    "rt": ["Ketua er te", "Ketua èr té"],
    "pkk": ["ibu-ibu pe ka ka", "ibu-ibu pé ka ka"],
    "hp": ["Ha pe Padil bergetar", "Ha pé Padil bergetar"],
    "essen": ["admin esen", "admin èsèn"],
    "caddy": ["jadi kedinya Adit", "jadi kédinya Adit"],
    "baboon": ["Babun! Straik!", "Babon! Straik!"],
    "bangke": ["bangke ikan", "bangké ikan"],
    "gede": ["Gede banget itu", "Gedé banget itu"],
    "lembek": ["biar lembek", "biar lembék"],
    "kresek": ["kresek hitam", "krèsèk hitam"],
    "serok": ["Serok, serok!", "Sérok, sérok!"],
}

async def main():
    out = Path("output/uji_pengucapan")
    out.mkdir(parents=True, exist_ok=True)
    for nama, varian in UJI.items():
        for huruf, teks in zip("AB", varian):
            await edge_tts.Communicate(teks, "id-ID-ArdiNeural").save(str(out / f"{nama}_{huruf}.mp3"))
            print(nama, huruf, teks)

asyncio.run(main())
