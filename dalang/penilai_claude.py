"""Penilai QA lewat Claude Code tanpa layar: keutuhan cerita (keputusan operator 2026-12-08).
Dulu Groq, yang tidak konsisten menangkap konteks.

Kuota Pro, bukan API. Tanpa alat apa pun (`--tools ""`): Claude hanya membaca teks yang dikirim dan menjawab JSON.
Satu konten dinilai sekali (cache menurut isi), jadi pengulangan QA memberi vonis yang sama dan tidak memakai kuota lagi.
Claude tidak ada, gagal, atau kuotanya habis → penilai cadangan (Groq). `QA_UTUH=groq` / `QA_JANJI=groq` mematikannya.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from dalang import kuota
from dalang.llm import LLMError, extract_json
from dalang.revisi import lingkungan_claude

ROOT = Path(__file__).resolve().parent.parent
BATAS_DETIK = 180


def perintah(exe: str, model: str) -> list[str]:
    return [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
            "--permission-mode", "dontAsk", "--permission-prompts", "none", "--no-session-persistence",
            "--model", model, "--tools", ""]


class PenilaiClaude:
    """Antarmuka sama dengan LLMClient.complete. `tetap`: jangan memberi variasi pada pengulangan QA (vonisnya satu)."""

    tetap = True

    def __init__(self, cadangan, root: Path = ROOT, jalankan=subprocess.run, tugas: str = "utuh") -> None:
        self.cadangan, self.root, self._jalankan = cadangan, root, jalankan
        self.tugas, self.kunci = tugas, {"utuh": "masalah"}[tugas]      # kunci JSON yang wajib ada
        self.model = os.getenv(f"QA_{tugas.upper()}_MODEL") or "sonnet"

    def complete(self, messages: list[dict]) -> str:
        prompt = "\n\n".join(m["content"] for m in messages)
        simpan = self.root / "data" / "cache" / self.tugas /f"{hashlib.sha256(f'{self.model}|{prompt}'.encode()).hexdigest()[:24]}.json"
        if simpan.exists():
            return simpan.read_text(encoding="utf-8")
        try:
            teks = self._claude(prompt)
        except (OSError, ValueError, KeyError, TypeError, LLMError, subprocess.TimeoutExpired, kuota.KuotaHabis) as e:
            print(f"Penilai Claude ({self.tugas}) tidak bisa dipakai ({str(e)[:150]}); memakai Groq.", flush=True)
            return self.cadangan.complete(messages)
        simpan.parent.mkdir(parents=True, exist_ok=True)
        simpan.write_text(teks, encoding="utf-8")
        return teks

    def _claude(self, prompt: str) -> str:
        if kuota.jeda(self.root):
            raise ValueError("kuota Claude sedang habis")
        exe = shutil.which("claude")
        if not exe:
            raise ValueError("perintah `claude` tidak ditemukan")
        r = self._jalankan(perintah(exe, self.model), cwd=self.root, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=lingkungan_claude(dict(os.environ)), timeout=BATAS_DETIK,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            d = json.loads(r.stdout)
        except ValueError:
            raise kuota.deteksi(f"{r.stdout}\n{r.stderr}") or ValueError((r.stderr or r.stdout).strip()[-200:]) from None
        isi = str(d.get("result") or d.get("subtype"))
        if d.get("is_error") or r.returncode != 0:
            raise kuota.deteksi(isi) or ValueError(isi[:200])
        extract_json(isi)[self.kunci]                    # jawaban tak berbentuk tidak disimpan: dialihkan ke cadangan
        return isi


def penilai(cadangan, root: Path = ROOT, tugas: str = "utuh"):
    """Penilai yang dipakai `dalang qa` untuk `tugas` "utuh". `cadangan` = None (tanpa LLM) tetap None."""
    if cadangan is None or (os.getenv(f"QA_{tugas.upper()}") or "claude").lower() != "claude":
        return cadangan
    return PenilaiClaude(cadangan, root, tugas=tugas)
