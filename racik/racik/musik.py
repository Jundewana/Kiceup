"""Musik orisinal: Claude menulis partitur `racik/work/<ID>/musik.json`, kode menyintesisnya (numpy; tanpa sampel/model → bebas hak cipta).

Format partitur & instrumen: docstring `autoreels/musik_sintesis.py`. Hasil: public/<ID>/musik.wav (+ sfx.wav) dan
`data.json → audio` diperbarui (Bingkai menurunkan musik di bawah narasi; sfx tidak).
"""

from __future__ import annotations

import json
from pathlib import Path

from racik import paths, sfx as efek


class MusikGagal(Exception):
    pass


def score_path(task_id: str) -> Path:
    return paths.WORK / task_id / "musik.json"


def gubah(task_id: str, log=print) -> bool:
    """Gubah musik dari partitur. False bila partitur tidak ada (video tanpa musik)."""
    sp = score_path(task_id)
    if not sp.exists():
        return False
    paths.apply_autoreels_paths()
    from autoreels.musik_sintesis import render_score, validate_score

    try:
        score = json.loads(sp.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise MusikGagal(f"{sp.name} bukan JSON valid: {e}") from e
    galat = validate_score(score)
    if galat:
        raise MusikGagal(f"partitur {task_id} tidak valid: " + "; ".join(galat))
    df = paths.PUBLIC / task_id / "data.json"
    if not df.exists():
        raise MusikGagal(f"{df} belum ada; siapkan data video dulu.")
    data = json.loads(df.read_text(encoding="utf-8"))
    vdir = paths.PUBLIC / task_id
    _, sfx = render_score(score, data["durasi"], vdir / "musik.wav", vdir / "sfx.wav", efek.bank())
    data["audio"]["musik"] = f"{task_id}/musik.wav"
    data["audio"]["sfx"] = f"{task_id}/sfx.wav" if sfx else None
    data["audio"]["musik_db"] = float(score.get("musik_db", -20.0))
    if "sfx_db" in score:
        data["audio"]["sfx_db"] = float(score["sfx_db"])
    df.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"  musik orisinal: {score.get('bpm')} bpm, {score.get('kunci')} {score.get('skala', 'mayor')}, "
        f"{len(score.get('sfx', []))} efek suara")
    return True
