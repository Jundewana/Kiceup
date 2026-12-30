"""Ukuran suara sebuah video contoh: seberapa hening, seberapa banyak bicara, dan bunyi mana yang diulang. Hanya angka; tidak ada audio yang disimpan.

Dari bedah 30 Des 2026: video skit animasi yang ramai ditonton memakai sedikit bunyi, dan satu atau dua di antaranya diulang sampai jadi tanda pengenal leluconnya.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

SR = 16000
HENING_DB = -35.0
MIRIP = 0.85                    # kemiripan spektrum supaya dianggap bunyi yang sama
LANGKAH = 0.02                  # detik per kolom spektrum


def _baca(video: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def _spektrum(y: np.ndarray) -> np.ndarray:
    """Spektrum log 40 pita berjarak kira-kira logaritmis, satu kolom per LANGKAH."""
    n, hop = 1024, int(SR * LANGKAH)
    if len(y) < n:
        return np.zeros((40, 0))
    jendela = np.lib.stride_tricks.sliding_window_view(y, n)[::hop] * np.hanning(n)
    daya = np.abs(np.fft.rfft(jendela, axis=1)) ** 2
    batas = np.unique(np.geomspace(3, daya.shape[1], 41).astype(int))
    return np.log10(np.stack([daya[:, a:b].mean(1) for a, b in zip(batas, batas[1:])]) + 1e-8)


def ukur(y: np.ndarray, ucapan: list[dict]) -> dict:
    """`ucapan` = kata bertanggal detik (`start`, `end`). `diulang` = bunyi di luar ucapan yang muncul lagi, terbanyak dulu."""
    durasi = len(y) / SR
    k = int(SR * 0.25)
    kotak = y[:len(y) // k * k].reshape(-1, k)
    db = 20 * np.log10(np.sqrt((kotak ** 2).mean(1)) + 1e-6)
    bicara = np.zeros(len(db), bool)
    for u in ucapan:
        bicara[int(u["start"] * 4):int(u["end"] * 4) + 1] = True
    m = _spektrum(y)
    lebar = int(0.45 / LANGKAH)
    # calon: bunyi keras di luar ucapan yang datang mendadak
    calon = [i / 4 for i in range(1, len(db) - 1) if not bicara[i] and db[i] > -22 and db[i] - db[i - 1] > 8]
    if m.shape[1] <= lebar:
        return {"hening": 0.0, "kata_per_menit": 0, "diulang": []}
    potong = np.lib.stride_tricks.sliding_window_view(m, lebar, axis=1)[:, ::2].transpose(1, 0, 2).reshape(-1, m.shape[0] * lebar)
    potong = potong - potong.mean(1, keepdims=True)
    potong = potong / (np.linalg.norm(potong, axis=1, keepdims=True) + 1e-6)
    diulang, terpakai = [], []
    for c in calon:
        if any(abs(c - t) < 0.6 for t in terpakai):
            continue
        i = min(int(c / LANGKAH) // 2, len(potong) - 1)
        nilai, waktu = potong @ potong[i], []
        for j in np.argsort(-nilai):
            if nilai[j] < MIRIP:
                break
            t = j * 2 * LANGKAH
            if all(abs(t - w) > 0.8 for w in waktu):
                waktu.append(t)
        terpakai += waktu
        if len(waktu) >= 3:
            diulang.append(sorted(round(float(t), 1) for t in waktu))
    diulang.sort(key=len, reverse=True)
    return {"hening": round(float((db < HENING_DB).mean()), 2), "kata_per_menit": round(len(ucapan) / durasi * 60) if durasi else 0, "diulang": diulang[:4]}


def ukur_video(video: Path, ucapan: list[dict]) -> dict:
    return ukur(_baca(video), ucapan)
