"""Papan tugas: SATU-SATUNYA modul yang membaca/menulis status konten.

Backend prototipe: CSV lokal (`data/board.csv`). Backend Google Sheet (gspread) menyusul dengan antarmuka yang sama;
agen dan CLI hanya memanggil fungsi di modul ini. Setiap perubahan dicatat ke `data/logs/board.log`.
Tidak ada penghapusan permanen: batalkan lewat status `Dibatalkan`, atau arsipkan (dalang/arsip.py, bisa dipulihkan).
"""

from __future__ import annotations

import csv
import os
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from dalang import events, rubrik
from dalang.schemas import COLUMNS, WEEK_RE, Plan, Status, Task

ROOT = Path(__file__).resolve().parent.parent
S = Status

# Peralihan status yang sah (selain apa pun → Dibatalkan). Status sama → sama diizinkan (ubah catatan saja).
TRANSITIONS: dict[Status, set[Status]] = {
    S.direncanakan: {S.disetujui, S.revisi_rencana},
    S.revisi_rencana: {S.direncanakan},
    S.disetujui: {S.menunggu_rekaman, S.diganti_format, S.siap_diedit},  # siap_diedit: prototipe, footage stok dari operator
    S.menunggu_rekaman: {S.siap_diedit, S.diganti_format},
    S.diganti_format: {S.menunggu_rekaman, S.siap_diedit},
    S.siap_diedit: {S.dianalisis},
    S.dianalisis: {S.dirender},
    S.dirender: {S.siap_disetujui, S.revisi_edit},
    S.siap_disetujui: {S.terjadwal, S.tayang, S.revisi_edit},
    S.revisi_edit: {S.dirender, S.dianalisis},
    S.terjadwal: {S.tayang, S.revisi_edit},  # revisi_edit: ditarik manusia selama belum diunggah
    S.tayang: {S.dievaluasi},
    S.dievaluasi: set(),
    S.dibatalkan: set(),
}


class BoardError(Exception):
    pass


def _ulang_bila_terkunci(aksi, kali: int = 50) -> None:
    """Windows menolak ganti/hapus berkas sesaat bila proses lain sedang membukanya."""
    for sisa in range(kali, 0, -1):
        try:
            aksi()
            return
        except PermissionError:
            if sisa == 1:
                raise
            time.sleep(0.02)


class Board:
    def __init__(self, path: Path | str | None = None, log_path: Path | str | None = None) -> None:
        self.path = Path(path or os.getenv("DALANG_BOARD", ROOT / "data" / "board.csv"))
        self.log_path = Path(log_path or ROOT / "data" / "logs" / "board.log")

    # ------------------------------------------------------------ penyimpanan
    def _read(self) -> list[Task]:
        if not self.path.exists():
            return []
        with open(self.path, newline="", encoding="utf-8-sig") as f:
            return [Task(**row) for row in csv.DictReader(f)]

    def _write(self, tasks: list[Task]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            for t in tasks:
                row = t.model_dump(mode="json")
                w.writerow({c: row[c] for c in COLUMNS})
        _ulang_bila_terkunci(lambda: tmp.replace(self.path))

    @contextmanager
    def _gembok(self):
        """Satu penulis pada satu waktu (server Panggung, pekerja revisi, dan CLI bisa jalan bersamaan)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        kunci = self.path.with_suffix(".lock")
        batas = time.monotonic() + 10
        while True:
            try:
                os.close(os.open(kunci, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except (FileExistsError, PermissionError):
                try:
                    if time.time() - kunci.stat().st_mtime > 30:      # sisa proses yang mati
                        kunci.unlink(missing_ok=True)
                except OSError:
                    pass
                if time.monotonic() > batas:
                    raise BoardError("Papan tugas sedang ditulis proses lain; coba lagi.") from None
                time.sleep(0.02)
        try:
            yield
        finally:
            _ulang_bila_terkunci(lambda: kunci.unlink(missing_ok=True))

    def _emit(self, dari: str, ke: str, aksi: str, task: Task) -> None:
        events.emit(dari, ke, aksi, task.id, task.minggu, path=self.log_path.parent / "events.jsonl")

    def _log(self, msg: str) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")

    # ------------------------------------------------------------------- baca
    def list(self, minggu: str | None = None, status: Status | None = None) -> list[Task]:
        return [t for t in self._read()
                if (minggu is None or t.minggu == minggu) and (status is None or t.status == status)]

    def get(self, task_id: str) -> Task:
        for t in self._read():
            if t.id == task_id:
                return t
        raise BoardError(f"Tugas {task_id} tidak ada di papan tugas.")

    # ------------------------------------------------------- arsip (dalang/arsip.py)
    def keluarkan(self, ids: list[str], catatan: str) -> list[Task]:
        """Keluarkan baris dari papan untuk diarsipkan. Hanya dipanggil dalang/arsip.py, yang menyimpan salinan barisnya."""
        with self._gembok():
            tasks = self._read()
            keluar = [t for t in tasks if t.id in ids]
            self._write([t for t in tasks if t.id not in ids])
        for t in keluar:
            self._log(f"{t.id} DIARSIPKAN dari status {t.status.value}: {catatan}")
        return keluar

    def masukkan(self, daftar: list[Task], catatan: str) -> None:
        """Kembalikan baris yang diarsipkan (status apa adanya). Ditolak bila ada ID yang sudah dipakai lagi."""
        with self._gembok():
            tasks = self._read()
            bentrok = sorted({t.id for t in tasks} & {t.id for t in daftar})
            if bentrok:
                raise BoardError(f"ID sudah dipakai konten lain: {', '.join(bentrok)}.")
            self._write(sorted(tasks + daftar, key=lambda t: (t.minggu, t.id)))
        for t in daftar:
            self._log(f"{t.id} DIPULIHKAN status={t.status.value}: {catatan}")

    def ubah_isi(self, task_id: str, kolom: dict, status: Status | None, catatan: str) -> Task:
        """Ubah isi konten oleh admin (dalang/konten.py, yang memutuskan boleh tidaknya dan akibatnya). `status` boleh mundur
        ke Direncanakan, di luar TRANSITIONS: konsep yang diganti harus disetujui lagi."""
        boleh = {"judul_kerja", "pilar", "format", "tanggal_tayang", "jam_tayang"}
        if set(kolom) - boleh:
            raise BoardError(f"Kolom tidak boleh diubah: {sorted(set(kolom) - boleh)}")
        with self._gembok():
            tasks = self._read()
            for i, t in enumerate(tasks):
                if t.id == task_id:
                    data = {**t.model_dump(), **kolom, "status": status or t.status,
                            "catatan": f"{t.catatan} | {catatan}".strip(" |")}
                    tasks[i] = baru = Task(**data)
                    self._write(tasks)
                    break
            else:
                raise BoardError(f"Tugas {task_id} tidak ada di papan tugas.")
        self._log(f"{task_id} DIUBAH {t.status.value} → {baru.status.value}: {catatan}")
        return baru

    def next_id(self, minggu: str) -> str:
        """ID `T<nomor minggu ISO>-<urut>`; urut dihitung dari tugas minggu itu (termasuk yang dibatalkan)."""
        if not WEEK_RE.match(minggu):
            raise BoardError(f"minggu '{minggu}' tidak valid (contoh: 2026-W49)")
        wk = minggu.split("-W")[1]
        used = [int(t.id.split("-")[1]) for t in self._read() if t.minggu == minggu]
        return f"T{wk}-{max(used, default=0) + 1:02d}"

    # ------------------------------------------------------------------- tulis
    def add(self, task: Task) -> Task:
        with self._gembok():
            tasks = self._read()
            if any(t.id == task.id for t in tasks):
                raise BoardError(f"ID {task.id} sudah ada.")
            tasks.append(task)
            self._write(tasks)
        self._log(f"{task.id} DIBUAT status={task.status.value} pilar={task.pilar.value} format={task.format.value}")
        d, k = events.STATUS_ALUR[task.status]
        self._emit(d, k, f"{task.id} masuk papan ({task.pilar.value}/{task.format.value})", task)
        return task

    def add_plan(self, plan: Plan, status: Status = Status.direncanakan) -> list[Task]:
        """Rencana Perencana → tugas baru (satu per item). Minggu yang sudah berisi tugas aktif ditolak
        agar rencana tidak terduplikasi. Mode prototipe: kolom rekaman (tenggat_rekaman, format_cadangan) dan PIC
        tim lapangan sengaja dikosongkan/tidak dipakai."""
        if any(t.status != Status.dibatalkan for t in self.list(minggu=plan.minggu)):
            raise BoardError(f"Minggu {plan.minggu} sudah punya tugas aktif; batalkan dulu bila ingin rencana baru.")
        out = []
        for it in plan.items:
            out.append(self.add(Task(
                id=self.next_id(plan.minggu), minggu=plan.minggu, pilar=it.pilar, format=it.format,
                judul_kerja=it.judul_kerja, tanggal_tayang=it.tanggal_tayang, jam_tayang=it.jam_tayang,
                status=status, catatan=it.alasan + (f" [produksi: {it.cara_produksi}]" if it.cara_produksi else "")
                + (f" [resep: {it.resep}]" if it.resep else "") + rubrik.penanda(it.rubrik))))
        return out

    def set_status(self, task_id: str, new: Status, note: str = "", actor: str = "sistem", **fields: str) -> Task:
        """Ubah status (divalidasi) + isi kolom lain (mis. file_mentah=...). `note` ditambahkan ke catatan."""
        with self._gembok():
            return self._ubah(task_id, new, note, actor, fields)

    def _ubah(self, task_id: str, new: Status, note: str, actor: str, fields: dict[str, str]) -> Task:
        tasks = self._read()
        for i, t in enumerate(tasks):
            if t.id != task_id:
                continue
            if new != t.status and new != Status.dibatalkan and new not in TRANSITIONS[t.status]:
                allowed = ", ".join(s.value for s in sorted(TRANSITIONS[t.status], key=lambda s: s.value)) or "(final)"
                raise BoardError(f"{task_id}: {t.status.value} → {new.value} tidak diizinkan. Boleh: {allowed}.")
            if t.status in (Status.dievaluasi, Status.dibatalkan) and new != t.status:
                raise BoardError(f"{task_id}: status {t.status.value} sudah final.")
            if t.status == Status.terjadwal and new == Status.revisi_edit and t.ig_media_id:
                raise BoardError(f"{task_id}: sudah diunggah (ig_media_id terisi); tidak bisa ditarik untuk direvisi.")
            unknown = set(fields) - set(COLUMNS) - {"id"}
            if unknown or "id" in fields:
                raise BoardError(f"Kolom tidak dikenal/tidak boleh diubah: {sorted(unknown | ({'id'} & set(fields)))}")
            data = t.model_dump()
            data.update(fields)
            data["status"] = new
            if note:
                data["catatan"] = f"{t.catatan} | {note}".strip(" |")
            updated = Task(**data)
            tasks[i] = updated
            self._write(tasks)
            self._log(f"{task_id} {t.status.value} → {new.value} oleh={actor}" + (f" catatan={note!r}" if note else "")
                      + (f" kolom={sorted(fields)}" if fields else ""))
            if new != t.status:
                d, k = events.STATUS_ALUR[new]
                if new == Status.revisi_edit and t.status in (Status.siap_disetujui, Status.terjadwal):
                    d = "Admin"              # revisi dari persetujuan tayang, bukan penolakan QA
                self._emit(d, k, f"{task_id} → {new.value}", updated)
            return updated
        raise BoardError(f"Tugas {task_id} tidak ada di papan tugas.")

    def cancel(self, task_id: str, reason: str, actor: str = "sistem") -> Task:
        return self.set_status(task_id, Status.dibatalkan, note=f"dibatalkan: {reason}", actor=actor)

    def summary(self, minggu: str | None = None) -> dict[str, int]:
        counts: dict[str, int] = {}
        for t in self.list(minggu=minggu):
            counts[t.status.value] = counts.get(t.status.value, 0) + 1
        return counts
