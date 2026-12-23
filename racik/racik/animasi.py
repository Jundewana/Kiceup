"""`racik animasi-prepare <ID>`: narasi (Edge TTS) → racik/remotion/public/<ID>/data.json untuk video animasi 2D tanpa footage.

Claude Code (skill racik-animasi, perintah /edit) lalu menulis Video.tsx dari kit memakai `waktuKata` agar elemen muncul
tepat saat kata diucapkan.
"""

from __future__ import annotations

import json
from pathlib import Path

from racik import paths, tts, voice
from racik.prepare import _brand, _copy_fonts, check_id

TAIL = 1.0          # detik ekor setelah kalimat terakhir (CTA tetap tampil)
GAYA_DEFAULT = "kiceup-flat"


def tambah_narasi_footage(*, task_id: str, narasi: str = "", suara: str = tts.SUARA_DEFAULT, rate: str = "+0%", log=print,
                          rekaman: Path | None = None) -> Path:
    """Video footage + narasi: suara ditambahkan ke data.json hasil `racik prepare` (klip, adegan, preset tetap), sehingga
    Claude bisa memotong klip mengikuti `waktuKata`. Suara = Edge TTS dari `narasi`, atau rekaman manusia (`rekaman`, ditranskripsi;
    teks hasil transkripsi menjadi data/tasks/<ID>/narasi.txt dan tidak boleh diubah karena suaranya tetap). Durasi = narasi + ekor."""
    check_id(task_id)
    df = paths.PUBLIC / task_id / "data.json"
    if not df.exists():
        raise ValueError(f"{df} belum ada; jalankan `racik prepare {task_id}` (footage) dulu.")
    data = json.loads(df.read_text(encoding="utf-8"))
    if data.get("mode") != "footage":
        raise ValueError(f"{task_id} bukan video footage; pakai animasi-prepare.")
    vdir = paths.PUBLIC / task_id
    if rekaman is not None:
        n = _dari_rekaman(task_id, rekaman, vdir / "narasi.wav", narasi, log)
        suara = "manusia"
    else:
        log(f"Narasi ({suara}) …")
        n = tts.sintesis(narasi, vdir / "narasi.wav", suara=suara, rate=rate, log=log)
    data.update({"kata": n["kata"], "frasa": n["frasa"], "durasi_narasi": n["durasi"], "durasi": round(n["durasi"] + TAIL, 3),
                 "alur": "narasi", "suara": n.get("suara", suara), "ucapan": n.get("ucapan", [])})
    data["audio"] = {**data.get("audio", {}), "narasi": f"{task_id}/narasi.wav"}
    df.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    wdir = paths.WORK / task_id
    wdir.mkdir(parents=True, exist_ok=True)
    (wdir / "naskah.txt").write_text(
        "\n".join(f"{p['start']:6.2f}-{p['end']:6.2f}  {p['text']}" for p in n["frasa"]) + "\n", encoding="utf-8")
    log(f"data.json: {len(n['kata'])} kata · {len(n['frasa'])} kalimat · {n['durasi']:.1f} dtk (footage + narasi)")
    return df


def _dari_rekaman(task_id: str, rekaman: Path, wav: Path, narasi: str, log) -> dict:
    """Rekaman manusia → narasi.wav; narasi.txt = naskah yang diketik bila ucapannya sesuai, selain itu transkripsinya."""
    from dalang import dialog as naskah
    from racik import dialog

    lisan = naskah.ucapan(narasi) if naskah.ada_dialog(narasi) else narasi
    n = voice.pakai_ejaan(lisan, voice.dari_rekaman(rekaman, wav, log=log))
    if lisan != narasi and n["teks"] == lisan:                  # ucapannya sesuai dialog: nama tokoh dan gerak mulutnya dipertahankan
        n = {**n, "teks": naskah.rapikan(narasi), "ucapan": dialog.ucapan_dari_kata(naskah.pecah(narasi), n["kata"])}
    nf = paths.TASKS / task_id / "narasi.txt"
    nf.parent.mkdir(parents=True, exist_ok=True)
    nf.write_text(n["teks"] + "\n", encoding="utf-8")
    return n


def prepare_animasi(*, task_id: str, narasi: str, pilar: str, brief: str, suara: str = tts.SUARA_DEFAULT,
                    gaya: str = GAYA_DEFAULT, rate: str = "+0%", hook_text: str | None = None, log=print,
                    rekaman: Path | None = None) -> Path:
    check_id(task_id)
    gaya_ada = json.loads(paths.KIT_GAYA.read_text(encoding="utf-8"))
    if gaya not in gaya_ada:
        raise ValueError(f"Gaya '{gaya}' tidak ada di kit/gaya.json (tersedia: {', '.join(gaya_ada)}).")
    vdir = paths.PUBLIC / task_id
    vdir.mkdir(parents=True, exist_ok=True)
    if rekaman is not None:
        log("[1/2] Narasi (rekaman sendiri) …")
        n = _dari_rekaman(task_id, rekaman, vdir / "narasi.wav", narasi, log)
    else:
        log(f"[1/2] Narasi ({suara}) …")
        n = tts.sintesis(narasi, vdir / "narasi.wav", suara=suara, rate=rate, log=log)
    log(f"[2/2] data.json · {len(n['kata'])} kata · {len(n['frasa'])} kalimat · {n['durasi']:.1f} dtk")
    _copy_fonts()
    data = {
        "nama": task_id, "pilar": pilar, "brief": brief, "fps": paths.FPS, "lebar": 1080, "tinggi": 1920,
        "durasi": round(n["durasi"] + TAIL, 3), "durasi_narasi": n["durasi"],
        "audio": {"narasi": f"{task_id}/narasi.wav", "musik": None, "musik_db": -20.0, "sfx": None, "sfx_db": -10.0},
        "kata": n["kata"], "frasa": n["frasa"], "brand": _brand(pilar), "gaya": gaya, "dimensi": "2d",
        "alur": "animasi", "suara": n.get("suara", suara), "hook_text": hook_text,
        "ucapan": n.get("ucapan", []),
    }
    out = vdir / "data.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    wdir = paths.WORK / task_id
    wdir.mkdir(parents=True, exist_ok=True)
    (wdir / "naskah.txt").write_text(
        "\n".join(f"{p['start']:6.2f}-{p['end']:6.2f}  {p['text']}" for p in n["frasa"]) + "\n", encoding="utf-8")
    return out
