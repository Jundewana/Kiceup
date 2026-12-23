"""Satu-satunya pintu panggilan API LLM (Gemini/Groq/dll.) untuk agen Dalang: litellm + retry + cache + fallback + biaya.

- Cache per (model, pesan): panggilan identik tidak memakai kuota lagi (data/cache/llm/).
- Fallback: daftar model dicoba berurutan bila model utama gagal/kena limit.
- Setiap panggilan nyata dicatat ke data/logs/cost.csv (token & estimasi biaya; 0 untuk tier gratis bila harga tak diketahui).
- Kunci API hanya dari lingkungan (.env); tidak pernah ditulis ke log/cache/pesan galat.
- Mode `dry_run`: tidak memanggil apa pun.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
Completion = Callable[..., object]
AWALAN_CLAUDE = "claude-cli/"      # mis. KREATIF_MODEL=claude-cli/claude-sonnet-5-6


class LLMError(Exception):
    pass


def _split(s: str) -> list[str]:
    return [m.strip() for m in (s or "").split(",") if m.strip()]


KUOTA_HABIS = re.compile(r"429|quota|rate.?limit|resource.?exhausted|too many requests", re.I)


def _kunci_env(nama: str) -> list[str]:
    load_dotenv(ROOT / ".env")
    semua = [os.getenv(nama, "")] + [os.getenv(f"{nama}_{i}", "") for i in range(2, 10)]
    return list(dict.fromkeys(k.strip() for k in semua if k and k.strip()))


def kunci_gemini() -> list[str]:
    """Kunci Gemini dari .env berurutan: GEMINI_API_KEY, lalu GEMINI_API_KEY_2, _3, … (akun gratis cadangan). Tanpa duplikat."""
    return _kunci_env("GEMINI_API_KEY")


def kunci_groq() -> list[str]:
    """Kunci Groq dari .env berurutan: GROQ_API_KEY, GROQ_API_KEY_2, _3, … (akun gratis cadangan). Tanpa duplikat."""
    return _kunci_env("GROQ_API_KEY")


def kunci_untuk(model: str) -> list[str]:
    """Daftar kunci bergilir untuk penyedia model (gemini/ atau groq/); kosong untuk penyedia lain."""
    return kunci_gemini() if model.startswith("gemini/") else kunci_groq() if model.startswith("groq/") else []


def models_for(agen: str) -> list[str]:
    """[utama, *cadangan] dari .env: <AGEN>_MODEL / <AGEN>_FALLBACK_MODEL (cadangan umum: LLM_FALLBACK_MODEL)."""
    load_dotenv(ROOT / ".env")
    up = agen.upper()
    bawaan = {"qa": "groq/openai/gpt-oss-120b"}.get(agen.lower(), "gemini/gemini-3.1-flash-lite")   # CLAUDE.md: QA = Groq gpt-oss-120b
    if not kunci_untuk(bawaan) and shutil.which("claude"):      # tanpa kunci gratis: cukup login Claude Code
        bawaan = f"{AWALAN_CLAUDE}sonnet"
    main = os.getenv(f"{up}_MODEL") or os.getenv("DALANG_DEFAULT_MODEL") or bawaan
    fb = _split(os.getenv(f"{up}_FALLBACK_MODEL", "")) or _split(os.getenv("LLM_FALLBACK_MODEL", ""))
    return [main] + [m for m in fb if m != main]


def extract_json(text: str) -> dict:
    """Ambil objek JSON dari jawaban model (boleh dibungkus ```json ... ```)."""
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", t, re.S)
    if m:
        t = m.group(1)
    else:
        a, b = t.find("{"), t.rfind("}")
        if a == -1 or b <= a:
            raise LLMError("jawaban model tidak berisi JSON")
        t = t[a:b + 1]
    try:
        return json.loads(t)
    except json.JSONDecodeError as e:
        raise LLMError(f"JSON dari model rusak: {e}") from None


class LLMClient:
    def __init__(self, agen: str, *, models: list[str] | None = None, root: Path = ROOT, completion: Completion | None = None,
                 dry_run: bool = False, use_cache: bool = True, retries: int = 2, temperature: float | None = None) -> None:
        # Penilai (QA) dan pemahaman perintah (dalang) butuh jawaban stabil; penulis (Kreatif) boleh lebih bervariasi.
        temperature = temperature if temperature is not None else (0.1 if agen in ("qa", "dalang") else 0.4)
        self.agen, self.root, self.dry_run, self.use_cache = agen, root, dry_run, use_cache
        self.models = models or models_for(agen)
        self._completion = completion
        self.retries, self.temperature = retries, temperature
        self.cache_dir = root / "data" / "cache" / "llm"
        self.cost_path = root / "data" / "logs" / "cost.csv"
        self.last_model = ""
        self._kunci_ke: dict[str, int] = {}                        # penyedia → indeks kunci aktif

    # --- cache
    def _key(self, model: str, messages: list[dict]) -> str:
        return hashlib.sha256(json.dumps([model, self.temperature, messages], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]

    def _cost(self, model: str, usage: dict, cost: float, cached: bool) -> None:
        self.cost_path.parent.mkdir(parents=True, exist_ok=True)
        new = not self.cost_path.exists()
        with open(self.cost_path, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["waktu", "agen", "model", "token_masuk", "token_keluar", "biaya_usd", "cache"])
            w.writerow([f"{datetime.now():%Y-%m-%d %H:%M:%S}", self.agen, model, usage.get("prompt_tokens", 0),
                        usage.get("completion_tokens", 0), f"{cost:.6f}", int(cached)])

    # --- panggilan
    def _call_claude(self, model: str, messages: list[dict]) -> tuple[str, dict, float]:
        """Model "claude-cli/<nama>": Claude Code tanpa layar dan tanpa alat (kuota Pro, bukan API; keputusan operator 22 Des 2026)."""
        from dalang import kuota
        from dalang.penilai_claude import BATAS_DETIK, perintah
        from dalang.revisi import lingkungan_claude

        if kuota.jeda(self.root):
            raise LLMError("kuota Claude sedang habis")
        exe = shutil.which("claude")
        if not exe:
            raise LLMError("perintah `claude` tidak ditemukan")
        r = subprocess.run(perintah(exe, model.removeprefix(AWALAN_CLAUDE)), cwd=self.root,
                           input="\n\n".join(m["content"] for m in messages), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=lingkungan_claude(dict(os.environ)), timeout=BATAS_DETIK,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            d = json.loads(r.stdout)
        except ValueError:
            raise LLMError(str(kuota.deteksi(f"{r.stdout}\n{r.stderr}") or (r.stderr or r.stdout).strip()[-200:])) from None
        isi = str(d.get("result") or d.get("subtype"))
        if d.get("is_error") or r.returncode != 0:
            raise LLMError(str(kuota.deteksi(isi) or isi[:200]))
        u = d.get("usage") or {}
        masuk = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        return isi, {"prompt_tokens": masuk, "completion_tokens": int(u.get("output_tokens") or 0)}, 0.0

    def _call(self, model: str, messages: list[dict]) -> tuple[str, dict, float]:
        fn = self._completion
        if fn is None and model.startswith(AWALAN_CLAUDE):
            return self._call_claude(model, messages)
        if fn is None:
            import litellm

            litellm.suppress_debug_info = True
            litellm.drop_params = True                  # model yang menolak parameter (mis. temperature) tidak menggagalkan panggilan
            fn = litellm.completion
        ekstra = {}
        if self._completion is None:
            kunci = kunci_untuk(model)
            if len(kunci) > 1:                          # akun cadangan: kuota habis → _kunci_ke maju ke kunci berikutnya
                ekstra["api_key"] = kunci[self._kunci_ke.get(model.split("/")[0], 0) % len(kunci)]
        resp = fn(model=model, messages=messages, timeout=90, temperature=self.temperature, **ekstra)
        text = resp.choices[0].message.content or ""
        u = getattr(resp, "usage", None)
        usage = {"prompt_tokens": getattr(u, "prompt_tokens", 0) or 0, "completion_tokens": getattr(u, "completion_tokens", 0) or 0}
        cost = 0.0
        try:
            import litellm

            cost = float(litellm.completion_cost(completion_response=resp) or 0)
        except Exception:
            pass                      # model tier gratis / harga tak dikenal → 0
        return text, usage, cost

    def complete(self, messages: list[dict]) -> str:
        """Teks jawaban. Dry-run → LLMError (pemanggil harus menanganinya sendiri)."""
        if self.dry_run:
            raise LLMError("dry-run: tidak ada panggilan API")
        errors = []
        for model in self.models:
            ck = self.cache_dir / f"{self._key(model, messages)}.json"
            if self.use_cache and ck.exists():
                data = json.loads(ck.read_text(encoding="utf-8"))
                self.last_model = model
                self._cost(model, data["usage"], 0.0, True)
                return data["text"]
            for attempt in range(self.retries + 1):
                try:
                    text, usage, cost = self._call(model, messages)
                    if not text.strip():
                        raise LLMError("jawaban kosong")
                    self.last_model = model
                    if self.use_cache:
                        ck.parent.mkdir(parents=True, exist_ok=True)
                        ck.write_text(json.dumps({"text": text, "usage": usage}, ensure_ascii=False), encoding="utf-8")
                    self._cost(model, usage, cost, False)
                    return text
                except Exception as e:  # litellm melempar banyak jenis galat; pesan disaring dari kunci/URL
                    msg = re.sub(r"(key|token)=\S+", r"\1=***", f"{type(e).__name__}: {str(e)[:200]}")
                    errors.append(f"{model}: {msg}")
                    if KUOTA_HABIS.search(msg) and len(kunci_untuk(model)) > 1:
                        penyedia = model.split("/")[0]
                        self._kunci_ke[penyedia] = self._kunci_ke.get(penyedia, 0) + 1     # ganti akun, coba lagi tanpa menunggu
                        continue
                    if attempt < self.retries:
                        time.sleep(min(2 ** attempt, 4))
        raise LLMError("semua model gagal:\n  " + "\n  ".join(errors[-4:]))

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Vektor tiap teks (model embedding = self.models[0]). Cache per teks; panggilan nyata dicatat di cost.csv."""
        if self.dry_run:
            raise LLMError("dry-run: tidak ada panggilan API")
        model = self.models[0]
        berkas = [self.cache_dir / f"embed-{hashlib.sha256(f'{model}|{t}'.encode()).hexdigest()[:24]}.json" for t in texts]
        hasil = [json.loads(p.read_text(encoding="utf-8")) if self.use_cache and p.exists() else None for p in berkas]
        baru = [i for i, v in enumerate(hasil) if v is None]
        if not baru:
            return hasil
        fn = self._completion
        if fn is None:
            import litellm

            litellm.suppress_debug_info = True
            fn = litellm.embedding
        try:
            resp = fn(model=model, input=[texts[i] for i in baru], timeout=90)
        except Exception as e:
            raise LLMError(re.sub(r"(key|token)=\S+", r"\1=***", f"{model}: {type(e).__name__}: {str(e)[:200]}")) from None
        for i, d in zip(baru, resp.data):
            hasil[i] = list(d["embedding"])
            if self.use_cache:
                berkas[i].parent.mkdir(parents=True, exist_ok=True)
                berkas[i].write_text(json.dumps(hasil[i]), encoding="utf-8")
        self._cost(model, {"prompt_tokens": getattr(getattr(resp, "usage", None), "prompt_tokens", 0) or 0}, 0.0, False)
        return hasil

    def transcribe(self, audio: Path, bahasa: str = "id", kosakata: str = "") -> list[dict]:
        """Kata berwaktu [{start, end, text}] dari model transkripsi (self.models[0], mis. Groq Whisper). Cache per isi berkas."""
        if self.dry_run:
            raise LLMError("dry-run: tidak ada panggilan API")
        load_dotenv(ROOT / ".env")
        model = self.models[0]
        ck = self.cache_dir / f"suara-{hashlib.sha256(f'{model}|{bahasa}|{kosakata}|'.encode() + audio.read_bytes()).hexdigest()[:24]}.json"
        if self.use_cache and ck.exists():
            return json.loads(ck.read_text(encoding="utf-8"))
        fn = self._completion
        if fn is None:
            import litellm

            litellm.suppress_debug_info = True
            litellm.drop_params = True                  # litellm menambah parameter yang ditolak Groq
            fn = litellm.transcription
        kunci = kunci_untuk(model) if self._completion is None else []
        for i, k in enumerate(kunci or [None]):            # akun cadangan: kuota habis → kunci berikutnya
            try:
                with open(audio, "rb") as f:
                    # litellm membuang `timestamp_granularities` untuk Groq, jadi dikirim lewat extra_body
                    resp = fn(model=model, file=f, response_format="verbose_json", timeout=120,
                              extra_body={"timestamp_granularities[]": "word"}, **({"prompt": kosakata} if kosakata else {}),
                              **({"language": bahasa} if bahasa else {}),          # kosong = Whisper mendeteksi sendiri
                              **({"api_key": k} if k and len(kunci) > 1 else {}))
                ambil = lambda x, kk: x[kk] if isinstance(x, dict) else getattr(x, kk)
                kata = [{"start": float(ambil(w, "start")), "end": float(ambil(w, "end")), "text": str(ambil(w, "word")).strip()}
                        for w in ambil(resp, "words") or []]
                utuh = str(ambil(resp, "text") or "").split()
                break
            except Exception as e:
                pesan = re.sub(r"(key|token)=\S+", r"\1=***", f"{model}: {type(e).__name__}: {str(e)[:200]}")
                if KUOTA_HABIS.search(pesan) and i + 1 < len(kunci):
                    continue
                raise LLMError(pesan) from None
        if not kata:
            raise LLMError(f"{model}: transkripsi kosong")
        if len(utuh) == len(kata):                       # teks utuh memuat tanda baca yang tidak ada di daftar kata
            kata = [{**k, "text": t} for k, t in zip(kata, utuh)]
        if self.use_cache:
            ck.parent.mkdir(parents=True, exist_ok=True)
            ck.write_text(json.dumps(kata, ensure_ascii=False), encoding="utf-8")
        self._cost(model, {}, 0.0, False)
        return kata

    def complete_json(self, messages: list[dict]) -> dict:
        return extract_json(self.complete(messages))
