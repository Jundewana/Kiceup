"""Musik bergaya phonk buatan sendiri (numpy): cowbell bernada, bass 808 yang dipecah, tendangan, tepuk, dan hi-hat.

Phonk yang sedang ramai hampir semuanya lagu berhak cipta. Dua lagu di sini hanya meminjam bunyi dan iramanya; nadanya ditulis untuk
Gang Sakedap, jadi boleh dipakai bebas. Hasilnya selalu sama untuk nama yang sama.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from autoreels.musik_sintesis import _add, _hat, _hz, _snare
from autoreels.render.sfx import SR, _write

# melodi: 16 langkah per birama (0 = diam), nada MIDI; akar: nada bass per birama
LAGU = {
    "fonk-gang": {"bpm": 130, "akar": [33, 33, 36, 31], "seed": 5, "melodi": [
        [69, 0, 0, 69, 0, 0, 72, 0, 69, 0, 67, 0, 64, 0, 67, 0], [69, 0, 0, 69, 0, 0, 76, 0, 74, 0, 72, 0, 69, 0, 0, 0],
        [72, 0, 0, 72, 0, 0, 76, 0, 72, 0, 71, 0, 67, 0, 71, 0], [67, 0, 0, 67, 0, 71, 0, 74, 0, 72, 0, 71, 0, 67, 64, 0]]},
    "fonk-malam": {"bpm": 112, "akar": [29, 29, 30, 28], "seed": 9, "melodi": [
        [65, 0, 0, 0, 65, 0, 68, 0, 0, 0, 66, 0, 65, 0, 0, 0], [65, 0, 0, 0, 65, 0, 72, 0, 0, 0, 71, 0, 68, 0, 0, 0],
        [66, 0, 0, 0, 66, 0, 70, 0, 0, 0, 68, 0, 66, 0, 0, 0], [64, 0, 0, 64, 0, 0, 68, 0, 0, 71, 0, 0, 70, 0, 68, 0]]},
}
BAGIAN = (("pembuka", 4), ("penuh", 8), ("turun", 4), ("penuh", 8))          # birama; lagunya diputar berulang


def _cowbell(f: float) -> np.ndarray:
    t = np.arange(int(SR * 0.32)) / SR
    nada = sum(a * np.sin(2 * np.pi * f * r * h * t) / h for r, a in ((1, 1.0), (1.503, 0.6)) for h in (1, 3, 5))
    return np.tanh(nada * 1.6) * (0.75 * np.exp(-t / 0.05) + 0.25 * np.exp(-t / 0.14)) * np.clip(t / 0.001, 0, 1)


def _bass808(f: float, dur: float) -> np.ndarray:
    t = np.arange(int(SR * dur)) / SR
    fasa = 2 * np.pi * np.cumsum(f * (1 + 1.6 * np.exp(-t / 0.018))) / SR
    return np.tanh(np.sin(fasa) * np.exp(-t / 0.42) * 3.2) * np.clip((dur - t) / 0.02, 0, 1)


def gubah(nama: str) -> np.ndarray:
    lagu = LAGU[nama]
    rng = np.random.default_rng(lagu["seed"])
    langkah = 60 / lagu["bpm"] / 4
    birama = [b for b, n in BAGIAN for _ in range(n)]
    panjang = int(len(birama) * 16 * langkah * SR)
    y = np.zeros((panjang + SR, 2))

    def taruh(bunyi: np.ndarray, t: float, kiri: float, kanan: float) -> None:
        _add(y[:, 0], bunyi, t, kiri)
        _add(y[:, 1], bunyi, t, kanan)

    for b, bagian in enumerate(birama):
        t0 = b * 16 * langkah
        for i, nada in enumerate(lagu["melodi"][b % 4]):
            if nada:
                taruh(_cowbell(_hz(nada + 12)), t0 + i * langkah, 0.62 if i % 4 else 0.78, 0.78 if i % 4 else 0.62)
        if bagian == "pembuka" and b < 2:
            continue
        for i in (0, 3, 6, 10) if bagian == "penuh" else (0, 10):
            taruh(_bass808(_hz(lagu["akar"][b % 4]), 4 * langkah), t0 + i * langkah, 0.26, 0.26)
        if bagian == "turun":
            continue
        for i in (4, 12):
            taruh(_snare(rng), t0 + i * langkah, 0.5, 0.5)
        for i in range(0, 16, 1 if bagian == "penuh" and b % 2 else 2):
            taruh(_hat(rng, open_=i == 14), t0 + i * langkah, 0.5 if i % 4 else 0.7, 0.6 if i % 4 else 0.6)
    y[:SR] += y[panjang:]                                      # ekor bunyi disambung ke awal supaya putarannya mulus
    return np.tanh(y[:panjang])


def tulis(nama: str, keluar: Path) -> Path:
    _write(keluar, gubah(nama))
    return keluar
