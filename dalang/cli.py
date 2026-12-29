"""CLI Dalang. Saat ini: status papan tugas. (kreatif, qa, publish, … menyusul sesuai milestone.)"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import typer

from dalang.board import Board, BoardError

for _s in (sys.stdout, sys.stderr):  # konsol Windows (cp1252) tak bisa mencetak "→", "—", emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
from dalang.schemas import Status

app = typer.Typer(help="Dalang: orkestrator agen media sosial.", no_args_is_help=True)


@app.command()
def status(minggu: str = typer.Option(None, help="mis. 2026-W49 (default: semua)")) -> None:
    """Ringkasan papan tugas."""
    board = Board()
    tasks = board.list(minggu=minggu)
    if not tasks:
        typer.echo("Papan tugas kosong.")
        return
    for t in tasks:
        typer.echo(f"{t.id}  {t.status.value:<16} {t.pilar.value:<10} {t.format.value:<13} "
                   f"{t.tanggal_tayang} {t.jam_tayang}  {t.judul_kerja}")
    typer.echo("\n" + ", ".join(f"{k}: {v}" for k, v in board.summary(minggu).items()))


@app.command()
def ubah(task_id: str, status: str, catatan: str = typer.Option("", "--catatan")) -> None:
    """Ubah status satu tugas (divalidasi; dicatat di data/logs/board.log)."""
    try:
        if status == Status.revisi_edit.value:
            from dalang.revisi import tandai_catatan
            catatan = tandai_catatan(catatan)               # awalan yang dibaca pekerja revisi (revisi.catatan_dari_papan)
        t = Board().set_status(task_id, Status(status), note=catatan, actor="operator")
    except (BoardError, ValueError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"{t.id} → {t.status.value}")


@app.command("eval")
def eval_cmd(
    agen: str = typer.Argument(..., help="perencana | kreatif | qa | riset | router | kebaruan | suara"),
    jalankan: bool = typer.Option(False, "--jalankan", help="riset/perencana: jalankan agen dulu (Claude Code tanpa layar, kuota Pro)"),
    siapkan: bool = typer.Option(False, "--siapkan", help="tulis masukan semua kasus ke evals/<agen>/_sandbox/"),
    label: str = typer.Option(None, "--label", help="nama folder keluaran agen di evals/<agen>/keluaran/ yang dinilai"),
    versi_prompt: str = typer.Option(None, "--versi-prompt", help="catat versi prompt (default: header versi di prompt)"),
    hanya: str = typer.Option(None, "--hanya", help="awalan nama kasus dipisah koma, mis. 14,15,16"),
    tanpa_cache: bool = typer.Option(False, "--tanpa-cache", help="eval: panggil API ulang (abaikan cache)"),
    holdout: bool = typer.Option(False, "--holdout", help="eval: jalankan kasus holdout (tidak dipakai menyetel prompt)"),
    lanjutkan: bool = typer.Option(False, "--lanjutkan", help="riset/perencana: lewati kasus yang keluarannya sudah ada (sesudah kuota Claude habis)"),
    ulang: int = typer.Option(1, "--ulang", help="kreatif: jalankan N kali tanpa cache, laporkan rata-rata dan rentang"),
    buka: bool = typer.Option(False, "--buka", help="suara/kebaruan: bandingkan sesudah nilai_operator.yaml diisi"),
) -> None:
    """Eval agen: --siapkan menulis masukan kasus; --label menilai keluaran agen dan mencatat skor."""
    from dalang import evals

    try:
        if agen == "kebaruan":
            from dalang import evals_kebaruan as kb

            if not label:
                raise evals.EvalError("Beri --label untuk eval kebaruan.")
            if buka:
                h = kb.buka(label)
                for k, v in h["kriteria"].items():
                    typer.echo(f"{k:10} operator {v['operator']} | juri {v['juri']} | selisih {v['selisih']} | korelasi {v['korelasi']} | "
                               + ("juri dipercaya" if v["dipercaya"] else "juri BELUM bisa dipercaya"))
                typer.echo(f"({h['contoh']} contoh; ambang selisih ≤ {h['ambang']['selisih']}, korelasi ≥ {h['ambang']['korelasi']})")
                return
            r = kb.buat(label, catat=lambda tid: typer.echo(f"dinilai {tid}"))
            typer.echo(f"\n{r['jumlah']} naskah dinilai. Isi evals/kebaruan/{label}/nilai_operator.yaml SEBELUM melihat angka juri, "
                       f"lalu: dalang eval kebaruan --label {label} --buka")
            return
        if agen == "suara":
            from dalang import evals_suara as sv

            if not label:
                raise evals.EvalError("Beri --label untuk eval suara.")
            if buka:
                h = sv.buka(label)
                typer.echo(f"butir: {h['butir']}\nrata-rata per mesin: {json.dumps(h['rata'], ensure_ascii=False)}\nmenang: {h['menang']}")
                return
            d = sv.buat(label)
            typer.echo(f"Siap: {d}\nDengarkan pasangan NN_A.wav / NN_B.wav, isi nilai_operator.yaml, lalu: dalang eval suara --label {label} --buka\n"
                       "Jangan membuka kunci.json sebelum menilai.")
            return
        if agen == "qa":
            if not label:
                raise evals.EvalError("Beri --label untuk eval qa (kasus dijalankan lewat Groq; cache aktif).")
            from dalang import evals_qa

            out = evals_qa.run(label, versi_prompt=versi_prompt, hanya=hanya.split(",") if hanya else None, tanpa_cache=tanpa_cache, holdout=holdout)
            for r in out["hasil"]:
                gagal = [c for c in r["checks"] if not c["lolos"]]
                typer.echo(f"{r['skor']:6.1f}  {r['kasus']}" + ("" if not gagal else "   ✗ " + "; ".join(
                    f"{c['cek']}" + (f" ({c['detail']})" if c["detail"] else "") for c in gagal)))
            typer.echo(f"\nSKOR RATA-RATA qa (prompt v{out['versi_prompt']} #{out['hash_prompt']}, model {out['model'][0] if out['model'] else '-'}): "
                       f"{out['skor_rata']}   LOLOS PALSU: {out['lolos_palsu'] or 'tidak ada'}")
            return
        if agen in ("router", "dalang_chat"):
            if not label:
                raise evals.EvalError("Beri --label untuk eval router (model Gemini dipanggil sungguhan; cache aktif).")
            from dalang import evals_router

            out = evals_router.run(label, versi_prompt=versi_prompt, hanya=hanya.split(",") if hanya else None, tanpa_cache=tanpa_cache, holdout=holdout)
            for r in out["hasil"]:
                gagal = [c for c in r["checks"] if not c["lolos"]]
                typer.echo(f"{r['skor']:6.1f}  {r['kasus']}" + ("" if not gagal else "   ✗ " + "; ".join(
                    f"{c['cek']}" + (f" ({c['detail']})" if c["detail"] else "") for c in gagal)))
            typer.echo(f"\nSKOR RATA-RATA router (prompt v{out['versi_prompt']} #{out['hash_prompt']}, model {out['model'][0]}): "
                       f"{out['skor_rata']}   AKSI BERBAHAYA LOLOS: {out['lolos_palsu'] or 'tidak ada'}")
            return
        if agen == "kreatif":
            if not label:
                raise evals.EvalError("Beri --label untuk eval kreatif (kasus dijalankan lewat API Gemini; cache aktif).")
            from dalang import evals_kreatif

            if ulang > 1:
                h = evals_kreatif.run_ulang(label, ulang, versi_prompt=versi_prompt, hanya=hanya.split(",") if hanya else None, holdout=holdout)
                lebar = max(h["tertinggi"] - h["rata"], h["rata"] - h["terendah"])
                typer.echo(f"SKOR kreatif {ulang} jalan: rata-rata {h['rata']} ± {lebar:.1f} (rentang {h['terendah']}–{h['tertinggi']}; {h['skor']})")
                return
            out = evals_kreatif.run(label, versi_prompt=versi_prompt, hanya=hanya.split(",") if hanya else None, tanpa_cache=tanpa_cache, holdout=holdout)
            for r in out["hasil"]:
                gagal = [c for c in r["checks"] if not c["lolos"]]
                typer.echo(f"{r['skor']:6.1f}  {r['kasus']}" + ("" if not gagal else "   ✗ " + "; ".join(
                    f"{c['cek']}" + (f" ({c['detail']})" if c["detail"] else "") for c in gagal)))
            typer.echo(f"\nSKOR RATA-RATA kreatif (prompt v{out['versi_prompt']} #{out['hash_prompt']}, model {out['model'][0]}): {out['skor_rata']}")
            return
        if agen == "tren_harian":
            if not label:
                raise evals.EvalError("Beri --label untuk eval tren_harian (tambah --jalankan untuk menjalankan agennya).")
            import os

            from dalang import antrean, evals_tren

            out = evals_tren.run(label, jalankan=evals.agen_asli(os.getenv("TREN_MODEL") or antrean.MODEL_TREN, evals_tren.TULIS) if jalankan else None,
                                 hanya=hanya.split(",") if hanya else None, lanjutkan=lanjutkan, log=typer.echo)
            for r in out["hasil"]:
                gagal = [c for c in r["checks"] if not c["lolos"]]
                typer.echo(f"{r['skor']:6.1f}  {r['kasus']}" + ("" if not gagal else "   ✗ " + "; ".join(f"{c['cek']} ({c['detail']})" for c in gagal)))
            typer.echo(f"\nSKOR RATA-RATA tren_harian (prompt v{out['versi_prompt']} #{out['hash_prompt']}): {out['skor_rata']}   "
                       f"SALAH BUANG: {'; '.join(out['salah_buang']) or 'tidak ada'}")
            return
        if agen == "riset":
            if not label:
                raise evals.EvalError("Beri --label untuk eval riset (tambah --jalankan untuk menjalankan agennya).")
            import os

            from dalang import evals_riset

            model = os.getenv("RISET_MODEL") or "sonnet"
            out = evals_riset.run(label, jalankan=evals_riset.agen_asli(model) if jalankan else None, holdout=holdout,
                                  hanya=hanya.split(",") if hanya else None, versi_prompt=versi_prompt, lanjutkan=lanjutkan, log=typer.echo)
            for r in out["hasil"]:
                gagal = [c for c in r["checks"] if not c["lolos"]]
                typer.echo(f"{r['skor']:6.1f}  {r['kasus']}" + ("" if not gagal else "   ✗ " + "; ".join(
                    f"{c['cek']}" + (f" ({c['detail']})" if c["detail"] else "") for c in gagal)))
            typer.echo(f"\nSKOR RATA-RATA riset (prompt v{out['versi_prompt']} #{out['hash_prompt']}, model {model}): {out['skor_rata']}")
            return
        if siapkan:
            dirs = evals.siapkan(agen)
            typer.echo(f"{len(dirs)} sandbox siap di evals/{agen}/_sandbox/. Jalankan agen per kasus lalu tulis ke "
                       f"evals/{agen}/keluaran/<label>/<kasus>.json")
            return
        if not label:
            raise evals.EvalError("Beri --label (atau --siapkan).")
        agen_jalan = None
        if jalankan:
            import os

            agen_jalan = evals.agen_asli(os.getenv("PERENCANA_MODEL") or "sonnet")
        out = evals.run(agen, label, versi_prompt=versi_prompt, hanya=hanya.split(",") if hanya else None, jalankan=agen_jalan,
                        lanjutkan=lanjutkan, log=typer.echo, holdout=holdout)
    except evals.EvalError as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    for r in out["hasil"]:
        gagal = [c for c in r["checks"] if not c["lolos"]]
        typer.echo(f"{r['skor']:6.1f}  {r['kasus']}" + ("" if not gagal else "   ✗ " + "; ".join(
            f"{c['cek']}" + (f" ({c['detail']})" if c["detail"] else "") for c in gagal)))
    typer.echo(f"\nSKOR RATA-RATA {agen} (prompt v{out['versi_prompt']} #{out['hash_prompt']}): {out['skor_rata']}")


@app.command("plan-cek")
def plan_cek(minggu: str) -> None:
    """Validasi data/plans/<minggu>.json (keluaran agen Perencana): skema + aturan keras + rujukan ke brief."""
    from dalang import plan as plan_mod

    try:
        p = plan_mod.load(plan_mod.plan_path(minggu))
        if p.minggu != minggu:
            raise plan_mod.PlanError(f"isi minggu={p.minggu} tidak cocok dengan nama file {minggu}")
        # rencana baru (belum ada konten aktif di papan) wajib sudah diideasikan; revisi minggu lama tidak
        papan = Board().list()
        baru = not any(t.status != Status.dibatalkan and t.minggu == minggu for t in papan)
        from dalang import resep as resep_mod

        sebelum = (resep_mod.riwayat_papan(papan, sebelum=minggu) or [None])[-1]
        errors, warns = plan_mod.check(p, wajib_konsep=baru, wajib_resep=baru, resep_sebelum=sebelum, wajib_tren=baru)
    except (plan_mod.PlanError, FileNotFoundError) as e:
        typer.echo(f"Rencana TIDAK lolos: {e}", err=True)
        raise typer.Exit(1)
    for w in warns:
        typer.echo(f"  peringatan: {w}")
    if errors:
        typer.echo("Rencana TIDAK lolos:\n  - " + "\n  - ".join(errors), err=True)
        raise typer.Exit(1)
    typer.echo(f"Rencana {minggu} lolos: {len(p.items)} konten, {len(warns)} peringatan.")


@app.command("plan-ke-papan")
def plan_ke_papan(minggu: str, dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan saja, jangan tulis")) -> None:
    """Masukkan rencana yang lolos plan-cek ke papan tugas dengan status Direncanakan (menunggu persetujuan admin)."""
    from dalang import plan as plan_mod
    from dalang.board import Board

    try:
        p = plan_mod.load(plan_mod.plan_path(minggu))
        errors, _ = plan_mod.check(p)
        if errors:
            raise plan_mod.PlanError("belum lolos plan-cek:\n  - " + "\n  - ".join(errors))
        board = Board()
        if dry_run:
            wk = minggu.split("-W")[1]
            for i, it in enumerate(p.items, 1):
                typer.echo(f"[dry-run] T{wk}-{i:02d}  {it.tanggal_tayang} {it.jam_tayang}  {it.pilar.value:<10} "
                           f"{it.format.value:<13} {it.judul_kerja}")
            return
        tasks = board.add_plan(p)
    except (plan_mod.PlanError, BoardError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"{len(tasks)} tugas masuk papan ({tasks[0].id}–{tasks[-1].id}), status Direncanakan. Menunggu persetujuan admin.")


@app.command("plan-revisi")
def plan_revisi(minggu: str, dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan saja, jangan tulis")) -> None:
    """Terapkan rencana yang sudah ditulis ulang ke konten berstatus Revisi rencana (→ Direncanakan)."""
    from dalang import plan as plan_mod

    try:
        hasil = plan_mod.terapkan_revisi(minggu, dry_run=dry_run)
    except (plan_mod.PlanError, BoardError, FileNotFoundError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    for t in hasil:
        typer.echo(f"{'[dry-run] ' if dry_run else ''}{t.id}  {t.tanggal_tayang} {t.jam_tayang}  {t.pilar.value:<10} "
                   f"{t.format.value:<13} {t.judul_kerja}")
    if not dry_run:
        typer.echo(f"{len(hasil)} konten kembali ke Direncanakan. Menunggu persetujuan admin.")


@app.command("kreatif")
def kreatif(
    task_id: str = typer.Argument(None, help="ID tugas, mis. T49-01 (kosong bila memakai --semua)"),
    semua: str = typer.Option(None, "--semua", help="semua tugas Disetujui minggu itu yang belum punya kreatif.json, mis. 2026-W49"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan konteks yang akan dikirim; tidak memanggil API"),
    ulang: bool = typer.Option(False, "--ulang", help="timpa kreatif.json yang sudah ada"),
    tanpa_cache: bool = typer.Option(False, "--tanpa-cache"),
    revisi: bool = typer.Option(False, "--revisi", help="perbaiki konten yang ditolak QA: catatan dari qa.json dikirim ke Kreatif"),
) -> None:
    """Agen Kreatif: struktur, caption, hashtag, CTA, dan daftar footage dicari untuk satu/semua tugas yang sudah Disetujui."""
    from dalang.agents import kreatif as k
    from dalang.board import Board
    from dalang.llm import LLMClient

    board = Board()
    sah = {Status.disetujui, Status.menunggu_rekaman, Status.siap_diedit, Status.dianalisis, Status.dirender, Status.revisi_edit}
    if semua:
        ids = [t.id for t in board.list(minggu=semua) if t.status in sah]
    elif task_id:
        ids = [task_id]
    else:
        typer.echo("Beri ID tugas atau --semua <minggu>.", err=True)
        raise typer.Exit(1)
    if not ids:
        typer.echo("Tidak ada tugas yang memenuhi syarat (harus sudah Disetujui).", err=True)
        raise typer.Exit(1)
    client = LLMClient("kreatif", dry_run=dry_run, use_cache=not tanpa_cache)
    gagal = 0
    for i in ids:
        try:
            t = board.get(i)
            if t.status not in sah:
                raise BoardError(f"{i} berstatus {t.status.value}; Kreatif hanya untuk tugas yang sudah Disetujui admin.")
            m = k.masukan_dari_papan(i, board=board)
            if revisi:
                import json as _json

                qp = k.ROOT / "data" / "tasks" / i / "qa.json"
                if not qp.exists():
                    raise BoardError(f"{i}: qa.json belum ada; jalankan `dalang qa {i}` dulu.")
                lap = _json.loads(qp.read_text(encoding="utf-8"))
                if lap.get("lolos"):
                    typer.echo(f"{i}: sudah lolos QA, tidak perlu revisi")
                    continue
                m.revisi = list(lap.get("masalah", [])) + [f"saran QA: {s}" for s in lap.get("saran", [])]
                ulang = True
            target = k.ROOT / "data" / "tasks" / i / "kreatif.json"
            if target.exists() and not ulang and semua:
                typer.echo(f"{i}: sudah ada kreatif.json (lewati; --ulang untuk menimpa)")
                continue
            if dry_run:
                ctx = k.bangun_konteks(m)
                typer.echo(f"[dry-run] {i}: model {client.models[0]} · konteks {len(ctx)} huruf (±{len(ctx) // 4} token)\n{ctx[:1500]}")
                continue
            from dalang import bahan, events, permintaan

            events.emit("Dalang", "Kreatif", f"dalang kreatif {i} dimulai", i, m.minggu)
            minta = permintaan.baca(i, k.ROOT) or {}
            bahan.lihat(i, k.ROOT, minta.get("teks", ""))                    # tanpa unggahan: tidak ada panggilan
            if minta.get("contoh"):
                bahan.bedah_contoh(i, minta["contoh"], k.ROOT, minta.get("teks", ""))
            from dalang import kemiripan

            out, n = k.jalankan(m, client, embed=kemiripan.pembuat_embed())
            p = k.simpan(out, m)
            typer.echo(f"{i}: OK ({n} percobaan, model {client.last_model}) → {p}\n   hook: {out.hook}\n   caption: {out.caption[:100]}…")
        except (k.KreatifGagal, BoardError) as e:
            gagal += 1
            typer.echo(f"{i}: GAGAL — {e}", err=True)
    if gagal:
        raise typer.Exit(1)


@app.command("qa")
def qa(
    task_id: str = typer.Argument(None, help="ID tugas, mis. T49-01 (kosong bila memakai --semua)"),
    semua: str = typer.Option(None, "--semua", help="semua tugas minggu itu yang punya kreatif.json, mis. 2026-W49"),
    tanpa_llm: bool = typer.Option(False, "--tanpa-llm", help="hanya pemeriksaan otomatis (tanpa Groq)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan pemeriksaan otomatis + konteks; tidak memanggil API"),
    cek_saja: bool = typer.Option(False, "--cek", help="periksa dan tampilkan hasilnya, tanpa menulis qa.json, papan, atau log"),
) -> None:
    """Agen QA (Yudistira): cek otomatis + penilaian Groq. Naskah/caption sebelum render; sesudah render: narasi, teks layar,
    dan caption akhir → data/tasks/<ID>/qa.json."""
    from dalang import events, penilai_claude
    from dalang.agents import kreatif as k
    from dalang.agents import qa as q
    from dalang.board import Board
    from dalang.llm import LLMClient
    from dalang.schemas import KreatifOutput

    board = Board()
    if semua:
        ids = [t.id for t in board.list(minggu=semua) if (k.ROOT / "data" / "tasks" / t.id / "kreatif.json").exists()]
    elif task_id:
        ids = [task_id]
    else:
        typer.echo("Beri ID tugas atau --semua <minggu>.", err=True)
        raise typer.Exit(1)
    if not ids:
        typer.echo("Tidak ada tugas dengan kreatif.json. Jalankan `dalang kreatif` dulu.", err=True)
        raise typer.Exit(1)
    client = None if (tanpa_llm or dry_run) else LLMClient("qa")
    gagal = 0
    for i in ids:
        try:
            kp = k.ROOT / "data" / "tasks" / i / "kreatif.json"
            if not kp.exists():
                raise q.QAGagal(f"{i}: kreatif.json belum ada; jalankan `dalang kreatif {i}` dulu.")
            out = KreatifOutput.model_validate_json(kp.read_text(encoding="utf-8"))
            m = k.masukan_dari_papan(i, board=board)
            if dry_run:
                from dalang import hasil as hasil_mod

                h, kurang = hasil_mod.kumpulkan(i)
                cek = q.cek_naskah(out, m, hasil=h) + q.cek_render(i, out, pilar=m.pilar)
                typer.echo(f"[dry-run] {i}: " + ", ".join(f"{c.nama}={'ok' if c.lolos else 'GAGAL'}" for c in cek)
                           + (f" | bahan kurang: {'; '.join(kurang)}" if kurang else ""))
                typer.echo(q.bangun_konteks(out, m, cek, hasil=h)[:1600])
                continue
            if not cek_saja:
                events.emit("Dalang", "QA", f"dalang qa {i} dimulai", i, m.minggu)
            rep = q.jalankan(m, out, client, tanpa_llm=tanpa_llm, client_utuh=penilai_claude.penilai(client))
            if not cek_saja:
                q.simpan(rep, board=board, minggu=m.minggu)
            typer.echo(f"{i}: {'LOLOS' if rep.lolos else 'TIDAK LOLOS'} · skor {rep.skor_qa} · {rep.tahap} · model {rep.model}"
                       f" · diperiksa: {', '.join(rep.diperiksa)}" + (" · (hanya cek, tidak disimpan)" if cek_saja else ""))
            for ms in rep.masalah[:4]:
                typer.echo(f"   - {ms}")
        except (q.QAGagal, BoardError, ValueError) as e:
            gagal += 1
            typer.echo(f"{i}: GAGAL — {e}", err=True)
    if gagal:
        raise typer.Exit(1)


@app.command("panggung")
def panggung(
    port: int = typer.Option(8766, help="port lokal"),
    replay: str = typer.Option(None, "--replay", help="putar ulang kejadian satu minggu, mis. 2026-W49"),
    kecepatan: str = typer.Option("60x", "--kecepatan", help="kecepatan replay, mis. 60x"),
    contoh: bool = typer.Option(False, "--contoh", help="putar data contoh (rekaan) di data/contoh/"),
    tanpa_otomatis: bool = typer.Option(False, "--tanpa-otomatis", help="tombol Revisi hanya mengubah papan (tanpa Claude Code)"),
) -> None:
    """Panggung Dalang: dasbor jalur kerja agen. Live (kejadian baru), atau --replay <minggu> / --contoh."""
    import uvicorn

    from dalang import events
    from dalang.panggung import server

    try:
        kec = server.parse_kecepatan(kecepatan)
    except ValueError as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    evs, label = None, "live"
    if contoh:
        evs, label = events.read_events(server.ROOT / "data" / "contoh" / "events_contoh.jsonl"), "replay contoh"
    elif replay:
        evs, label = events.read_events(minggu=replay), f"replay {replay}"
    if evs is not None and not evs:
        typer.echo(f"Tidak ada kejadian untuk {label}. Untuk minggu lama jalankan `dalang events-impor` dulu.", err=True)
        raise typer.Exit(1)
    otomatis = evs is None and not tanpa_otomatis
    typer.echo(f"Panggung Dalang ({label}) → http://localhost:{port}   (Ctrl+C untuk berhenti)")
    if otomatis:
        typer.echo("Revisi otomatis AKTIF: tombol Revisi menjalankan Claude Code (kuota Pro). Matikan: --tanpa-otomatis")
    uvicorn.run(server.create_app(replay=evs, kecepatan=kec, mode_label=label, otomatis=otomatis),
                host="127.0.0.1", port=port, **server.SETELAN_UVICORN)


@app.command("timeline")
def timeline(minggu: str, keluar: str = typer.Option(None, "--keluar", help="path file (default data/timeline_<minggu>.json)"),
             contoh: bool = typer.Option(False, "--contoh")) -> None:
    """Ekspor timeline.json dari events.jsonl (untuk komposisi Remotion video demo)."""
    import json
    from pathlib import Path

    from dalang import events

    src = Path(__file__).resolve().parent.parent / "data" / "contoh" / "events_contoh.jsonl" if contoh else None
    tl = events.export_timeline(minggu, src)
    if not tl["kejadian"]:
        typer.echo(f"Tidak ada kejadian untuk {minggu}.", err=True)
        raise typer.Exit(1)
    out = Path(keluar or Path(__file__).resolve().parent.parent / "data" / f"timeline_{minggu}.json")
    out.write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    typer.echo(f"{len(tl['kejadian'])} kejadian → {out}")


@app.command("events-impor")
def events_impor() -> None:
    """Isi events.jsonl dari data/logs/board.log yang sudah ada (idempoten). Untuk kejadian sebelum log kejadian dibuat."""
    from pathlib import Path

    from dalang import events
    from dalang.board import Board

    root = Path(__file__).resolve().parent.parent
    log = root / "data" / "logs" / "board.log"
    if not log.exists():
        typer.echo("board.log belum ada.", err=True)
        raise typer.Exit(1)
    n = events.impor_board_log(log, {t.id: t.minggu for t in Board().list()})
    typer.echo(f"{n} kejadian baru ditambahkan ke data/logs/events.jsonl")


@app.command("telegram-rencana")
def telegram_rencana(minggu: str, dry_run: bool = typer.Option(False, "--dry-run", help="cetak saja, jangan kirim")) -> None:
    """Kirim (ulang) tiap konten Direncanakan minggu itu ke Telegram, satu pesan per konten dengan tombol."""
    from dalang import telegram_bot as tb

    berkas = tb.ROOT / "data" / "bot" / "telegram.json"
    state = tb.load_state(berkas)
    for kunci in [k for k in state["terkirim"] if k.startswith(f"rencana:T{minggu.split('-W')[-1]}-")]:
        del state["terkirim"][kunci]
    try:
        n = tb.kirim_menunggu(tb.Telegram.from_env(dry_run=dry_run), tb.ROOT, state, gerbang="rencana", minggu=minggu,
                              simpan=(lambda: None) if dry_run else (lambda: tb.save_state(berkas, state)))
    except tb.TelegramError as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if not n:
        typer.echo(f"Tidak ada konten berstatus Direncanakan untuk {minggu}.", err=True)
        raise typer.Exit(1)
    typer.echo(f"{'[dry-run] ' if dry_run else ''}Rencana {minggu}: {n} konten dikirim ke admin.")


@app.command("telegram-id")
def telegram_id() -> None:
    """Tampilkan chat id yang baru mengirim pesan ke bot (untuk mengisi TELEGRAM_ADMIN_CHAT_ID). Tidak menulis apa pun."""
    from dalang import telegram_bot as tb

    import os

    from dotenv import load_dotenv

    load_dotenv(tb.ROOT / ".env")
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        typer.echo("TELEGRAM_BOT_TOKEN belum diisi di .env", err=True)
        raise typer.Exit(1)
    tg = tb.Telegram(token, os.getenv("TELEGRAM_ADMIN_CHAT_ID") or "0")
    try:
        ups = tg.call("getUpdates", {"offset": 0, "timeout": 0})["result"]
    except tb.TelegramError as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    seen: dict[str, str] = {}
    for u in ups:
        m = u.get("message") or (u.get("callback_query") or {}).get("message") or {}
        chat = m.get("chat") or {}
        frm = (u.get("message") or {}).get("from") or {}
        if chat.get("id") is not None:
            seen[str(chat["id"])] = f"{chat.get('type', '?')} · {frm.get('first_name', chat.get('title', ''))} · @{frm.get('username', '-')}"
    if not seen:
        typer.echo("Belum ada pesan. Kirim /start ke bot Anda di Telegram, lalu jalankan perintah ini lagi.")
        return
    for cid, info in seen.items():
        typer.echo(f"{cid}   ({info})")
    typer.echo("\nPilih id milik ANDA sendiri, lalu isi TELEGRAM_ADMIN_CHAT_ID di .env.")


@app.command("bot")
def bot_cmd(dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan yang akan dikirim; tanpa jaringan"),
            render: Path = typer.Option(None, "--render", help="tulis contoh tampilan tiap aplikasi ke berkas ini (- = terminal)")) -> None:
    """Bot persetujuan Telegram dan Discord: kirim yang menunggu keputusan, terima tombolnya. Ctrl+C untuk berhenti."""
    from dalang import bot

    try:
        if render is not None:
            baris: list[str] = []
            bot.pratinjau_render(bot.ROOT, typer.echo if str(render) == "-" else baris.append)
            if str(render) != "-":
                render.write_text("\n".join(baris) + "\n", encoding="utf-8")
                typer.echo(f"Tampilan ditulis ke {render}")
            return
        if dry_run:
            bot.pratinjau_kiriman(bot.ROOT, typer.echo)
            return
        bot.jalankan(log=lambda s: typer.echo(s))
    except bot.BotGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)


@app.command("minggu-ini")
def minggu_ini(depan: bool = typer.Option(False, "--depan", help="minggu ISO berikutnya")) -> None:
    """Cetak minggu ISO (mis. 2026-W49) agar agen tidak menebak. Default: minggu berjalan."""
    from datetime import date, timedelta

    d = date.today() + (timedelta(days=7) if depan else timedelta(0))
    y, w, _ = d.isocalendar()
    typer.echo(f"{y}-W{w:02d}")


@app.command("senin")
def senin_cmd(
    minggu: str = typer.Argument(None, help="mis. 2026-W50 (default: Senin = minggu ini, hari lain = minggu depan)"),
    catat: bool = typer.Option(False, "--catat", help="beri tahu Panggung bahwa agen langkah ini mulai bekerja"),
) -> None:
    """Alur mingguan (/senin): minggu target dan langkah berikutnya. Tanpa --catat tidak menulis apa pun."""
    from datetime import date

    from dalang import events, senin

    minggu = minggu or senin.minggu_target(date.today())
    try:
        hasil = senin.periksa(minggu)
    except (ValueError, BoardError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if catat and (agen := senin.AGEN_LANGKAH.get(hasil.nama)):
        events.emit("Dalang", agen, f"Mulai langkah {hasil.nama} minggu {minggu}", minggu=minggu,
                    path=events.events_path(senin.ROOT))
    typer.echo(f"minggu: {minggu}\nlangkah: {hasil.nama}\nketerangan: {hasil.keterangan}")


@app.command("edit-siapkan")
def edit_siapkan(
    task_id: str,
    footage_mode: bool = typer.Option(False, "--footage", help="pakai klip stok (bukan animasi)"),
    suara: str = typer.Option("id-ID-GadisNeural", help="suara Edge TTS (mode animasi)"),
    rate: str = typer.Option(None, help="kecepatan bicara mode animasi, mis. +0% (default racik: +10%)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="(mode footage) hanya tampilkan klip terpilih"),
    sumber: str = typer.Option("folder", "--sumber", help="(mode footage) folder = footage/INDEX.csv yang belum terpakai; "
                                                         "unggah = klip Anda di footage/masuk/<ID>/"),
    tanpa_narasi: bool = typer.Option(False, "--tanpa-narasi", help="(mode footage) tanpa suara Edge TTS"),
    gaya: str = typer.Option(None, "--gaya", help="(mode animasi) gaya visual (kit/gaya.json); kosong = dipilih program, bergilir per konten"),
    suara_manusia: bool = typer.Option(False, "--suara-manusia", help="voice over Anda: audio di footage/masuk/<ID>/ dipakai "
                                                                      "(bukan Edge TTS); narasi.txt = naskah bila sesuai, "
                                                                      "selain itu hasil transkripsi"),
) -> None:
    """Default: video animasi Remotion + narasi Edge TTS → data.json (Disetujui → Siap diedit → Dianalisis).
    --footage: pilih klip (folder atau unggahan) → inbox/<ID>_take<n> → `racik prepare`; klip dicatat terpakai."""
    from dalang import edit, footage_pakai
    from dalang.schemas import KreatifOutput

    try:
        rekaman = None
        if suara_manusia:
            rekaman = footage_pakai.rekaman_suara(task_id)
            if rekaman is None:
                raise edit.EditGagal(f"belum ada audio voice over di footage/masuk/{task_id}/ (m4a, mp3, atau wav).")
        if not footage_mode:
            nf = edit.siapkan_animasi(task_id, suara=suara, rate=rate, log=typer.echo, gaya=gaya, rekaman=rekaman)
            typer.echo(f"Narasi: {nf}\nSiap. Lanjut di Claude Code: /edit {task_id}")
            return
        if dry_run:
            t = Board().get(task_id)
            out = KreatifOutput.model_validate_json((edit.ROOT / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8"))
            durasi = sum(b.durasi_detik for b in out.struktur)
            if sumber == "folder":
                klips = footage_pakai.dari_folder(task_id, t.pilar.value, durasi)
            elif sumber == "unggah":
                klips = footage_pakai.dari_unggahan(task_id, t.pilar.value, durasi)
            else:
                raise edit.EditGagal(f"--sumber harus folder atau unggah, bukan {sumber!r}")
            for k in klips:
                typer.echo(f"  {k.file} ({k.orientasi}, {k.durasi_detik:.0f}s) {k.deskripsi}")
            return
        edit.siapkan(task_id, log=typer.echo, sumber=sumber)
        if tanpa_narasi and rekaman is None:
            typer.echo("Tanpa narasi: video footage dengan musik dan teks di layar.")
        else:
            edit.narasi_footage(task_id, suara=suara, rate=rate, rekaman=rekaman, log=typer.echo)
    except (edit.EditGagal, footage_pakai.FootageGagal, BoardError, FileNotFoundError, ValueError) as e:
        typer.echo(f"{task_id}: GAGAL — {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Siap. Lanjut di Claude Code: /edit {task_id}")


@app.command("buat-video")
def buat_video(
    task_id: str,
    sumber: str = typer.Option(None, "--sumber", help="folder | unggah = dari footage asli (Remotion memotong klip); kosong = animasi"),
    tanpa_pekerja: bool = typer.Option(False, "--tanpa-pekerja", help="hanya antre; pekerja dinyalakan terpisah"),
) -> None:
    """Antre pembuatan video baru oleh Nakula tanpa layar (kuota Claude Pro). Footage asli: --sumber folder|unggah."""
    from dalang import revisi

    try:
        job = revisi.antrekan_buat(task_id, sumber=sumber)
    except revisi.RevisiGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"{task_id}: video {'dari footage ' + sumber if sumber else 'animasi'} diantre ({job['status']}).")
    if not tanpa_pekerja:
        revisi.mulai_pekerja()
        typer.echo("Pekerja dinyalakan; lihat Panggung atau data/logs/revisi.log.")


@app.command("pelajaran")
def pelajaran_cmd(
    aksi: str = typer.Argument("daftar", help="usul | daftar | tambah | setujui | tolak | cabut"),
    pid: list[str] = typer.Argument(None, help='ID (setujui/tolak/cabut), atau untuk tambah: <agen> "kalimat pelajaran"'),
) -> None:
    """Belajar dari keputusan operator: usulkan pelajaran dari log, lalu operator menyetujui yang dipakai agen."""
    from dalang import pelajaran

    try:
        if aksi == "usul":
            baru = pelajaran.usulkan()
            typer.echo(f"{len(baru)} usulan baru." if baru else "Tidak ada usulan baru.")
        elif aksi == "tambah":
            if not pid or len(pid) < 2:
                raise pelajaran.PelajaranGagal('Pakai: dalang pelajaran tambah <kreatif|racik|perencana|riset> "kalimat pelajaran"')
            p = pelajaran.tambah(pid[0], " ".join(pid[1:]))
            belum = "" if p["agen"] in pelajaran.DIPAKAI else " (tersimpan; agen ini belum disambungkan)"
            typer.echo(f"{p['id']}: aktif ({p['agen']}){belum}")
            return
        elif aksi in ("setujui", "tolak", "cabut"):
            if not pid:
                raise pelajaran.PelajaranGagal(f"Beri ID pelajaran: dalang pelajaran {aksi} <ID>")
            status = {"setujui": "aktif", "tolak": "ditolak", "cabut": "usulan"}[aksi]
            for i in pid:
                p = pelajaran.putuskan(i, status)
                typer.echo(f"{i}: {p['status']} ({p['agen']})")
            return
        elif aksi != "daftar":
            raise pelajaran.PelajaranGagal(f"aksi tidak dikenal: {aksi!r}")
    except pelajaran.PelajaranGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    for p in pelajaran.baca():
        if p["status"] in ("ditolak", "dihapus"):
            continue
        belum = "" if p["agen"] in pelajaran.DIPAKAI else " (agen belum disambungkan)"
        typer.echo(f"\n{p['id']}  [{p['status']}] {p['agen']}{belum}\n  {p['teks']}")
        for b in p.get("bukti", []):
            typer.echo(f"    bukti: {b}")


@app.command("hapus")
def hapus_cmd(
    sasaran: str = typer.Argument(..., help="ID konten (T02-03) atau minggu (2027-W02)"),
    ya: bool = typer.Option(False, "--ya", help="benar-benar pindahkan ke arsip (tanpa ini hanya diperlihatkan)"),
) -> None:
    """Hapus = pindah ke arsip (bisa dipulihkan). Yang sudah tayang atau sedang dikerjakan ditolak."""
    from dalang import arsip

    try:
        r = arsip.periksa(sasaran)
        typer.echo(arsip.ringkas(r))
        if r["tolak"]:
            raise arsip.ArsipGagal(" ".join(r["tolak"]))
        if not ya:
            typer.echo("\nBelum ada yang diubah. Ulangi dengan --ya untuk menjalankan.")
            return
        h = arsip.hapus(sasaran, "operator(cli)")
    except (arsip.ArsipGagal, BoardError, OSError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"\nDipindah ke data/arsip/{h['arsip']}. Pulihkan: dalang pulihkan {h['arsip']}")


@app.command("pulihkan")
def pulihkan_cmd(
    nama: str = typer.Argument(None, help="nama arsip; kosong = tampilkan daftar"),
    selamanya: str = typer.Option(None, "--hapus-selamanya", help="bukan memulihkan: musnahkan arsip ini; isi dengan sasarannya, mis. 2026-W50"),
) -> None:
    """Kembalikan konten atau minggu dari arsip (atau musnahkan arsipnya dengan --hapus-selamanya)."""
    from dalang import arsip

    if nama and selamanya:
        try:
            h = arsip.musnahkan(nama, selamanya, "operator(cli)")
        except (arsip.ArsipGagal, OSError) as e:
            typer.echo(f"Gagal: {e}", err=True)
            raise typer.Exit(1)
        typer.echo(f"Arsip {h['sasaran']} dihapus selamanya: {', '.join(h['konten']) or 'rencana saja'}")
        return
    if not nama:
        for a in arsip.daftar():
            typer.echo(f"{a['nama']}  {a['waktu']}  oleh {a['oleh']}: {', '.join(a['konten']) or 'rencana saja'}")
        if not arsip.daftar():
            typer.echo("Arsip kosong.")
        return
    try:
        h = arsip.pulihkan(nama, "operator(cli)")
    except (arsip.ArsipGagal, BoardError, OSError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Dipulihkan {h['sasaran']}: {', '.join(h['konten']) or 'rencana saja'}")


@app.command("konten-tambah")
def konten_tambah_cmd(
    minggu: str, pilar: str, format_: str = typer.Argument(..., metavar="FORMAT"), tanggal: str = typer.Argument(...),
    jam: str = typer.Argument(...), judul: str = typer.Argument(..., help="judul kerja, diapit tanda kutip"),
) -> None:
    """Tambah konten manual ke papan (status Direncanakan, tetap perlu disetujui)."""
    from dalang import konten

    try:
        t = konten.tambah(minggu, pilar, format_, tanggal, jam, judul, "operator(cli)")
    except (konten.KontenGagal, BoardError, OSError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"{t.id} ditambahkan ({t.minggu}, {t.tanggal_tayang} {t.jam_tayang}); setujui lewat Panggung atau bot.")


@app.command("konten-ubah")
def konten_ubah_cmd(
    task_id: str,
    judul: str = typer.Option(None), pilar: str = typer.Option(None), format_: str = typer.Option(None, "--format"),
    tanggal: str = typer.Option(None), jam: str = typer.Option(None), caption: str = typer.Option(None),
    hashtag: str = typer.Option(None, help="seluruh hashtag, dipisah spasi"),
    ya: bool = typer.Option(False, "--ya", help="benar-benar tulis (tanpa ini hanya diperlihatkan akibatnya)"),
) -> None:
    """Ubah judul, pilar, format, jadwal, caption, atau hashtag satu konten."""
    from dalang import konten

    isi = {k: v for k, v in (("judul", judul), ("pilar", pilar), ("format", format_), ("tanggal", tanggal), ("jam", jam),
                             ("caption", caption), ("hashtag", hashtag)) if v is not None}
    try:
        r = konten.periksa_ubah(task_id, isi)
        typer.echo(f"{r['id']}: " + ", ".join(sorted(r["perubahan"])) + f" · {r['status_lama']} → {r['status_baru']}")
        for a in r["akibat"]:
            typer.echo(f"- {a}")
        if not ya:
            typer.echo("Belum ada yang diubah. Ulangi dengan --ya untuk menjalankan.")
            return
        konten.ubah(task_id, isi, "operator(cli)")
    except (konten.KontenGagal, BoardError, OSError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo("Diubah.")


@app.command("referensi")
def referensi_cmd(
    url: str,
    tanpa_transkrip: bool = typer.Option(False, "--tanpa-transkrip", help="jangan kirim suara ke Groq Whisper"),
) -> None:
    """Unduh SATU video referensi ke referensi/ dan ukur (potongan, lembar frame, ucapan) untuk dibedah Anoman (/referensi).
    Bukan footage: tidak dipakai Racik, tidak diunggah, tidak dibuat ulang."""
    from dalang import referensi

    try:
        video = referensi.unduh(url)
        a = referensi.analisis(video, transkrip=None if tanpa_transkrip else "groq")
    except (referensi.ReferensiGagal, OSError, ValueError, subprocess.SubprocessError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    rel = video.parent.relative_to(referensi.ROOT).as_posix()
    typer.echo(f"{rel}: {a['durasi']} dtk, {a['orientasi']}, {a['shot']} shot (rata-rata {a['rata_shot']} dtk), "
               f"{len(a['ucapan'])} kata\n  lembar: {rel}/lembar.jpg · angka: {rel}/analisis.json\n"
               f"Lanjut di Claude Code: /referensi {url}  (Anoman menulis bedah polanya ke data/referensi.md)")


@app.command("footage-lepas")
def footage_lepas(task_id: str) -> None:
    """Bebaskan klip yang dicatat terpakai oleh satu tugas (mis. kontennya dibatalkan) supaya bisa dipakai konten lain."""
    from dalang import footage_pakai

    dilepas = footage_pakai.lepas(task_id)
    typer.echo(f"{len(dilepas)} klip dilepas dari {task_id}" + "".join(f"\n  {f}" for f in dilepas))


@app.command("footage-terpakai")
def footage_terpakai() -> None:
    """Daftar klip yang sudah dipakai dan oleh konten mana."""
    from dalang import footage_pakai

    for f, t in sorted(footage_pakai.terpakai().items(), key=lambda x: (x[1], x[0])):
        typer.echo(f"{t}  {f}")


@app.command("edit-selesai")
def edit_selesai(task_id: str) -> None:
    """Setelah `racik render`: status → Dirender + isi file_hasil. Lalu `dalang qa <ID>`."""
    from dalang import edit

    try:
        typer.echo(f"{task_id} → Dirender ({edit.selesai(task_id)})")
    except (edit.EditGagal, BoardError) as e:
        typer.echo(f"{task_id}: GAGAL — {e}", err=True)
        raise typer.Exit(1)


@app.command("revisi")
def revisi_cmd(
    task_id: str = typer.Argument(None, help="ID tugas berstatus Revisi edit"),
    catatan: str = typer.Option("", "--catatan", help="default: catatan revisi terakhir di papan"),
    antrean: bool = typer.Option(False, "--antrean", help="kerjakan semua yang menunggu (dipakai Panggung)"),
    gaya: str = typer.Option(None, "--gaya", help="ganti gaya visual video animasi (nama di kit/gaya.json), mis. kertas, neon-malam"),
) -> None:
    """Revisi otomatis: Claude Code mengubah video, lalu render + QA. Memakai kuota Claude Pro."""
    from dalang import revisi

    try:
        if task_id:
            revisi.antrekan(task_id, catatan=catatan, gaya=gaya)
        elif not antrean:
            typer.echo("Beri ID tugas atau --antrean.", err=True)
            raise typer.Exit(1)
        selesai = revisi.kerjakan_antrean()
    except revisi.RevisiGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if selesai is None:
        typer.echo("Pekerja revisi lain sedang jalan; permintaan akan dikerjakannya.")
        return
    for i in selesai:
        job = revisi.baca(i) or {}
        typer.echo(f"{i}: {job.get('status')} — {job.get('pesan', '')}")


@app.command("unggah")
def unggah_cmd(
    task_id: str = typer.Argument(..., help="ID konten berstatus Terjadwal, mis. T49-03"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan rencana unggah saja; tidak ada yang dikirim"),
    ya: bool = typer.Option(False, "--ya", help="lewati pertanyaan konfirmasi"),
) -> None:
    """Gatotkaca: unggah konten yang sudah disetujui ke akun Instagram yang terdaftar di halaman Mulai."""
    from dalang import gatotkaca, kiriman

    env = kiriman.env_segar(gatotkaca.ROOT)
    papan = Board(gatotkaca.ROOT / "data" / "board.csv", gatotkaca.ROOT / "data" / "logs" / "board.log")
    try:
        t = papan.get(task_id)
        hasil = gatotkaca.unggah(t, gatotkaca.ROOT, env=env, board=papan, dry_run=dry_run, log=typer.echo,
                                 konfirmasi=lambda tanya: ya or typer.confirm(tanya))
    except (gatotkaca.UnggahGagal, BoardError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if dry_run:
        typer.echo(f"DRY-RUN (tidak ada yang dikirim): {hasil['id']} akan diunggah sebagai {hasil['jenis'].upper()}, berkas {', '.join(hasil['berkas'])}")
        typer.echo(f"Kredensial akun tes: {hasil['kredensial']}")
        typer.echo("Caption:\n" + (hasil["caption"] or "(story tidak memakai caption)"))
        return
    typer.echo(f"Terbit di @{hasil['username']}: {hasil['permalink'] or hasil['media_id']}. Status papan: Tayang.")


@app.command("keragaman")
def keragaman_cmd(n: int = typer.Option(10, help="jumlah video terakhir"), label: str = typer.Option("", help="simpan hasil ke evals/keragaman/hasil/")) -> None:
    """Ukur keragaman edit: kemiripan komponen dan susunan kode antar-video terakhir, dan pengulangan resep (hanya mengukur)."""
    from dalang import keragaman

    ids, resep_urut = keragaman.video_terakhir(keragaman.ROOT, n)
    hasil = keragaman.ukur(ids, keragaman.ROOT, resep_urut)
    typer.echo(json.dumps(hasil, ensure_ascii=False, indent=1))
    if label:
        typer.echo(f"Disimpan: {keragaman.simpan(hasil, label, keragaman.ROOT)}")


@app.command("banding-model")
def banding_model_cmd(awalan: str = typer.Argument("", help="ID atau minggu, mis. T52 atau 2026-W52; kosong = semua")) -> None:
    """Bandingkan model Claude Nakula per konten (panggilan, waktu, biaya setara, skor QA); hanya mengukur."""
    from dalang import banding_model

    konten = banding_model.per_konten(banding_model.ROOT, awalan)
    if not konten:
        typer.echo("Belum ada catatan pemakaian Claude (data/tasks/<ID>/claude_pakai.jsonl).")
        return
    for k in konten:
        typer.echo(f"{k['id']:7} {k['format']:12} {k['model']:28} {k['panggilan']} panggilan, {k['menit']} mnt, "
                   f"${k['biaya_setara_usd']} setara, QA {k['skor_qa']}, status {k['status']}")
    typer.echo(json.dumps(banding_model.ringkas(konten), ensure_ascii=False, indent=1))


@app.command("tren")
def tren_cmd(
    aksi: str = typer.Argument("daftar", help="daftar | cepat | perbarui"),
    nama: str = typer.Argument("", help="cepat: nama tren (boleh sebagian)"),
    nomor: int = typer.Option(1, "--ide", help="cepat: ide nomor berapa (1 sampai 3)"),
) -> None:
    """Kartu tren di brief terbaru. `cepat` membuat draf konten hari itu juga dari satu ide; tetap menunggu persetujuan admin."""
    from datetime import date

    from dalang import permintaan, tren

    if aksi == "perbarui":
        from dalang import antrean

        antrean.antrekan("tren", "harian")
        typer.echo("Anoman memperbarui tren dan sound; beberapa menit.")
        antrean.kerjakan_antrean()
        job = antrean.keadaan(antrean.KUNCI_TREN) or {}
        typer.echo(f"{job.get('status')}: {job.get('pesan') or job.get('tahap')}")
        raise typer.Exit(0 if job.get("status") == "selesai" else 1)
    hari, kartu = date.today(), tren.terbaru()
    if aksi == "daftar":
        typer.echo("\n\n".join(tren.tampil(k, hari) for k in kartu) or "Belum ada kartu tren. Jalankan /riset <minggu>.")
        return
    cocok = [k for k in kartu if nama.strip() and nama.strip().lower() in k.nama.lower()]
    if aksi != "cepat" or len(cocok) != 1:
        typer.echo("Pakai: dalang tren cepat <nama tren> [--ide 2]. Yang ada: " + (", ".join(k.nama for k in kartu) or "belum ada"), err=True)
        raise typer.Exit(1)
    k = cocok[0]
    if tolak := tren.alasan_tolak(k, hari) or ("" if 1 <= nomor <= len(k.ide) else "nomor idenya tidak ada"):
        typer.echo(f"Tren '{k.nama}' tidak bisa dipakai: {tolak}.", err=True)
        raise typer.Exit(1)
    i = permintaan.ide_tren(k, k.ide[nomor - 1], hari)
    try:
        t = permintaan.buat(i["teks"], i["pilar"], i["bentuk"], False, tanggal=i["tanggal"], oleh="Anoman (jalur cepat)")
    except permintaan.PermintaanGagal as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from None
    typer.echo(f"{t.id} dibuat, menunggu persetujuan Anda di Panggung ({t.tanggal_tayang} {t.jam_tayang}). Belum ada yang dikerjakan.")


@app.command("pantau")
def pantau_cmd(
    minggu: str = typer.Argument(..., help="minggu ISO brief yang akan ditulis, mis. 2027-W02"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan akun dan sumber yang akan dibaca; tanpa permintaan jaringan"),
) -> None:
    """Data tren nyata untuk Anoman (Instagram Business Discovery, Google Trends RSS, YouTube API opsional) → data/pantau/<minggu>.md."""
    import os

    from dotenv import load_dotenv

    from dalang import pantau
    from dalang.schemas import WEEK_RE

    if not WEEK_RE.match(minggu):
        typer.echo("minggu harus berformat 2027-W02", err=True)
        raise typer.Exit(1)
    load_dotenv(pantau.ROOT / ".env")
    if dry_run:
        akun = pantau.daftar_akun()
        typer.echo(f"DRY-RUN: {len(akun)} akun Instagram: " + ", ".join(f"@{a['akun']} ({a['peran']})" for a in akun))
        typer.echo(f"Google Trends RSS: {pantau.GTRENDS_RSS}")
        typer.echo("YouTube: " + ("ada kunci" if os.getenv("YOUTUBE_API_KEY") else "dilewati (YOUTUBE_API_KEY kosong)"))
        return
    data = pantau.jalankan(minggu, env=os.environ, log=typer.echo)
    ig = data.get("instagram") or {}
    typer.echo(f"Ditulis {pantau.berkas(minggu, akhiran='md')}: {len(ig.get('menonjol', []))} postingan menonjol, "
               f"{len(ig.get('hashtag', []))} hashtag, {sum(x['relevan'] for x in data.get('google_trends', []))} penelusuran relevan, "
               f"{len(data.get('youtube', []))} Shorts.")


@app.command("insights")
def insights_cmd(
    task_id: str = typer.Argument(None, help="satu ID konten; kosong = semua yang sudah terbit"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan yang akan dibaca; tidak ada permintaan ke mana pun"),
) -> None:
    """Sadewa: baca angka konten yang sudah terbit di Instagram, TikTok, YouTube, dan Facebook (hanya membaca)."""
    from dalang import angka, gatotkaca, sadewa

    # Tiap platform berdiri sendiri: yang gagal atau kosong tidak membuat yang lain terlewat
    youtube, env = _youtube()
    ids = [i for i in youtube.tertaut(youtube.ROOT) if task_id in (None, i)] if env.get("YOUTUBE_REFRESH_TOKEN") else []
    if dry_run:
        rencana = [f"YouTube: {', '.join(ids)}"] if ids else []
        rencana += [f"{k['platform']}: {k['id']}" for k in angka.kiriman_terbit(sadewa.ROOT, task_id)]
        rencana += [f"Instagram: {h['id']} ({h['jenis']}), {', '.join(h['metrik'])}" for h in sadewa.semua(sadewa.ROOT, env=env, hanya=task_id, dry_run=True)]
        typer.echo("\n".join(f"DRY-RUN (tidak ada yang dikirim): {r}" for r in rencana) or "Belum ada konten yang terbit.")
        return
    berhasil = _baca_youtube(youtube, env, ids) if ids else 0
    jumlah = len(ids)
    for h in angka.baca(sadewa.ROOT, env=env, hanya=task_id):
        jumlah += 1
        if "galat" in h:
            typer.echo(f"{h['id']} {h['platform']}: GAGAL {h['galat']}", err=True)
        else:
            berhasil += 1
            typer.echo(f"{h['id']} {h['platform']}: tayangan {h.get('tayangan', '-')}, suka {h.get('suka', '-')}, komentar {h.get('komentar', '-')}")
    try:
        hasil = sadewa.semua(sadewa.ROOT, env=env, hanya=task_id, log=typer.echo)
    except (sadewa.SadewaGagal, gatotkaca.UnggahGagal) as e:
        hasil = [{"id": "Instagram", "galat": str(e)}]
    for h in hasil:
        jumlah += 1
        if "galat" in h:
            typer.echo(f"{h['id']} Instagram: GAGAL {h['galat']}", err=True)
        else:
            berhasil += 1
    if berhasil:
        typer.echo(f"Ringkasan: {sadewa.tulis_ringkasan(sadewa.ROOT)}")
    elif jumlah:
        typer.echo("Tidak ada yang berhasil dibaca.")
        raise typer.Exit(1)
    else:
        typer.echo("Belum ada angka baru yang perlu dibaca.")


def _youtube():
    from dalang import kiriman, youtube

    return youtube, kiriman.env_segar(youtube.ROOT)


@app.command("youtube-masuk")
def youtube_masuk_cmd() -> None:
    """Login YouTube sekali lewat peramban (kanal TES); token disimpan di .env."""
    youtube, env = _youtube()
    try:
        nama = youtube.masuk(youtube.ROOT, env=env, konfirmasi=typer.confirm)
    except youtube.YouTubeGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Tersambung ke kanal {nama}. Video yang Anda setujui diunggah saat jam tayangnya selama Panggung menyala (privasi: YOUTUBE_PRIVASI di .env).")


@app.command("youtube-unggah")
def youtube_unggah_cmd(
    task_id: str = typer.Argument(..., help="ID konten video yang sudah disetujui"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan judul dan uraian saja; tidak ada yang dikirim"),
    ya: bool = typer.Option(False, "--ya", help="lewati pertanyaan konfirmasi"),
) -> None:
    """Unggah video ke kanal YouTube tes (privasi dari YOUTUBE_PRIVASI)."""
    youtube, env = _youtube()
    papan = Board(youtube.ROOT / "data" / "board.csv", youtube.ROOT / "data" / "logs" / "board.log")
    try:
        hasil = youtube.unggah(papan.get(task_id), youtube.ROOT, env=env, dry_run=dry_run,
                               konfirmasi=lambda tanya: ya or typer.confirm(tanya))
    except (youtube.YouTubeGagal, BoardError) as e:
        typer.echo(f"{task_id} gagal: {e}", err=True)
        raise typer.Exit(1)
    if dry_run:
        typer.echo(f"DRY-RUN (tidak ada yang dikirim): {hasil['id']}\nJudul: {hasil['judul']}\n{hasil['uraian']}")
        return
    typer.echo(f"{task_id} terunggah ({youtube.PRIVASI.get(hasil['privasi'], hasil['privasi'])}): {hasil['alamat']}")
    if hasil["privasi"] != hasil["diminta"]:
        typer.echo("Google menguncinya, bukan sesuai permintaan (proyek API belum diaudit). Ubah manual di YouTube Studio bila bisa.")
    typer.echo(f"Sampul tidak terpasang: {hasil['sampul']}" if hasil["sampul"] else "Sampul (frame hook) terpasang.")


def _buffer():
    from dalang import buffer

    _, env = _youtube()
    return buffer, env


@app.command("buffer-cek")
def buffer_cek_cmd() -> None:
    """Platform yang lewat Buffer, dan apakah unggahan ke sana sudah diizinkan (hanya membaca)."""
    import httpx

    buffer, env = _buffer()
    try:
        hasil = buffer.keadaan(env, httpx.Client(timeout=30), buffer.ROOT)
    except buffer.BufferGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    for p, d in hasil.items():
        akun = ", ".join(a["nama"] for a in d["akun"])
        typer.echo(f"{buffer.PLATFORM[p]}: {'siap, ' + akun if d['siap'] else (akun + '. ' if akun else '') + d['masalah']}")


@app.command("buffer-unggah")
def buffer_unggah_cmd(
    task_id: str = typer.Argument(..., help="ID konten yang sudah disetujui"),
    platform: str = typer.Argument("tiktok", help="instagram, tiktok, facebook, atau youtube (yang jalurnya Buffer)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan caption dan berkas saja; tidak ada yang dikirim"),
    ya: bool = typer.Option(False, "--ya", help="lewati pertanyaan konfirmasi"),
) -> None:
    """Terbitkan satu konten lewat Buffer (langsung untuk umum)."""
    from dalang import gatotkaca

    buffer, env = _buffer()
    papan = Board(buffer.ROOT / "data" / "board.csv", buffer.ROOT / "data" / "logs" / "board.log")
    try:
        h = buffer.unggah(papan.get(task_id), platform.strip().lower(), buffer.ROOT, env=env, dry_run=dry_run,
                          konfirmasi=lambda tanya: ya or typer.confirm(tanya))
    except (gatotkaca.UnggahGagal, BoardError) as e:
        typer.echo(f"{task_id} gagal: {e}", err=True)
        raise typer.Exit(1)
    if dry_run:
        typer.echo(f"DRY-RUN (tidak ada yang dikirim): {h['id']} ke {h['platform']}, {', '.join(h['berkas'])}\n{h['teks']}")
    elif h["status"] == "sent":
        typer.echo(f"{task_id} terbit di {h['platform']} {h['akun']}: {h['url'] or '(tautan belum ada)'}")
    else:
        typer.echo(f"{task_id} diterima Buffer, status {h['status']}; Buffer melanjutkannya sendiri.")


@app.command("facebook-cek")
def facebook_cek_cmd() -> None:
    """Halaman Facebook yang dipegang token Meta, dan apakah unggahan ke sana sudah siap (hanya membaca)."""
    import httpx

    from dalang import facebook, kiriman

    try:
        d = facebook.keadaan(kiriman.env_segar(facebook.ROOT), httpx.Client(timeout=30), facebook.ROOT)
    except facebook.FacebookGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if d["akun"]:
        typer.echo("Halaman: " + ", ".join(f"{a['nama']} ({a['url']})" for a in d["akun"]))
    typer.echo("Siap mengunggah." if d["siap"] else f"Belum siap: {d['masalah']}")


@app.command("tukar_token_fb")
def tukar_token_fb_cmd() -> None:
    """Tukar FB_USER_TOKEN menjadi token Halaman tanpa masa berlaku dan simpan ke .env (tidak mencetak token, tidak mengunggah)."""
    from datetime import datetime

    from dalang import facebook, kiriman

    try:
        h = facebook.tukar_token(facebook.ROOT, env=kiriman.env_segar(facebook.ROOT))
    except facebook.FacebookGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Token Halaman {h['nama']} ({h['id']}) tersimpan di AccessToken_FP_FB, tanpa masa berlaku. FB_USER_TOKEN sudah dikosongkan.")
    if h["akses_data_sampai"]:
        typer.echo(f"Akses data menurut Meta sampai {datetime.fromtimestamp(h['akses_data_sampai']):%Y-%m-%d}.")


@app.command("facebook-unggah")
def facebook_unggah_cmd(
    task_id: str = typer.Argument(..., help="ID konten yang sudah disetujui"),
    dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan caption dan berkas saja; tidak ada yang dikirim"),
    ya: bool = typer.Option(False, "--ya", help="lewati pertanyaan konfirmasi"),
) -> None:
    """Terbitkan satu konten ke Halaman Facebook langsung lewat Meta (langsung untuk umum)."""
    from dalang import facebook, gatotkaca, kiriman

    papan = Board(facebook.ROOT / "data" / "board.csv", facebook.ROOT / "data" / "logs" / "board.log")
    try:
        h = facebook.unggah(papan.get(task_id), facebook.ROOT, env=kiriman.env_segar(facebook.ROOT), dry_run=dry_run,
                            konfirmasi=lambda tanya: ya or typer.confirm(tanya))
    except (gatotkaca.UnggahGagal, BoardError) as e:
        typer.echo(f"{task_id} gagal: {e}", err=True)
        raise typer.Exit(1)
    if dry_run:
        typer.echo(f"DRY-RUN (tidak ada yang dikirim): {h['id']} sebagai {h['jenis']}, {', '.join(h['berkas'])}\n{h['teks']}")
    elif h["status"] == "sent":
        typer.echo(f"{task_id} terbit di Halaman {h['akun']}: {h['url'] or '(tautan belum ada)'}")
    else:
        typer.echo(f"{task_id} diterima Meta dan masih diproses; terbit sendiri sesudah selesai.")


@app.command("youtube-sampul")
def youtube_sampul_cmd(task_id: str = typer.Argument(..., help="ID konten yang videonya sudah di YouTube")) -> None:
    """Pasang sampul.jpg sebagai thumbnail video yang sudah terunggah."""
    youtube, env = _youtube()
    if alasan := youtube.pasang_sampul(task_id, youtube.ROOT, env=env):
        typer.echo(f"{task_id} sampul tidak terpasang: {alasan}", err=True)
        raise typer.Exit(1)
    typer.echo(f"{task_id} sampul terpasang.")


@app.command("youtube-tautkan")
def youtube_tautkan_cmd(task_id: str = typer.Argument(..., help="ID konten"),
                        video_id: str = typer.Argument(..., help="ID video YouTube yang diunggah manual")) -> None:
    """Tautkan video yang diunggah lewat YouTube Studio ke ID konten, agar statistiknya terbaca."""
    youtube, env = _youtube()
    try:
        youtube.tautkan(task_id, video_id, youtube.ROOT, env=env)
    except youtube.YouTubeGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"{task_id} ditautkan ke https://youtu.be/{video_id}")


@app.command("youtube-insights")
def youtube_insights_cmd(task_id: str = typer.Argument(None, help="satu ID; kosong = semua yang tertaut")) -> None:
    """Baca statistik YouTube saja (hanya membaca), lalu perbarui data/insights/ringkasan.md."""
    youtube, env = _youtube()
    ids = [task_id] if task_id else youtube.tertaut(youtube.ROOT)
    if not ids:
        typer.echo("Belum ada konten yang punya video YouTube.")
        return
    if not _baca_youtube(youtube, env, ids):
        raise typer.Exit(1)
    from dalang import sadewa
    typer.echo(f"Ringkasan: {sadewa.tulis_ringkasan(youtube.ROOT)}")


def _baca_youtube(youtube, env, ids: list[str]) -> int:
    """Baca statistik tiap video; mengembalikan berapa yang berhasil."""
    gagal = 0
    for tid in ids:
        try:
            c = youtube.insights(tid, youtube.ROOT, env=env)
            typer.echo(f"{tid}: tayangan {c['views']}, suka {c['likes']}, komentar {c['comments']}, {c['privasi']}")
        except youtube.YouTubeGagal as e:
            gagal += 1
            typer.echo(f"{tid}: GAGAL {e}", err=True)
    return len(ids) - gagal


@app.command("unggah-cek")
def unggah_cek_cmd() -> None:
    """Periksa akun Instagram tes yang tersambung (hanya membaca nama akun; tidak mengunggah)."""
    from dalang import gatotkaca, kiriman

    env = kiriman.env_segar(gatotkaca.ROOT)
    try:
        typer.echo(f"Tersambung ke akun tes: @{gatotkaca.cek_akun(gatotkaca.ROOT, env=env)}")
        izin = gatotkaca.izin_token(env)
    except gatotkaca.UnggahGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if izin is None:
        typer.echo("Izin token tidak bisa diperiksa dari sini (token Halaman tidak punya daftar izin).")
        return
    typer.echo("Izin token: " + (", ".join(sorted(p for p, s in izin.items() if s == "granted")) or "(tidak ada)"))
    for p, guna in gatotkaca.izin_kurang(izin).items():
        typer.echo(f"  KURANG: {p} (untuk {guna}). Buat token baru dan pastikan izin ini ikut dicentang.")


@app.command("sampul")
def sampul_cmd(sasaran: str = typer.Argument(..., help="ID konten video (T02-01) atau minggu (2027-W02)")) -> None:
    """Sampul Reels: satu frame asli dari bagian hook video. Dipakai Panggung dan saat unggah."""
    from dalang import sampul

    board = Board()
    daftar = [t for t in board.list() if sasaran.upper() in (t.id, t.minggu) and t.status != Status.dibatalkan
              and (sampul.ROOT / "racik" / "output" / t.id / "reel.mp4").is_file() and not t.ig_media_id]
    if not daftar:
        typer.echo(f"Tidak ada video jadi yang belum tayang untuk {sasaran}.", err=True)
        raise typer.Exit(1)
    for t in daftar:
        try:
            typer.echo(f"{t.id}: {sampul.buat(t)}")
        except sampul.SampulGagal as e:
            typer.echo(f"{t.id}: gagal, {e}", err=True)
            raise typer.Exit(1)


@app.command("gambar")
def gambar_cmd(task_id: str = typer.Argument(..., help="ID tugas poster atau carousel, mis. T49-04")) -> None:
    """Buat gambar: Claude Code menata poster/carousel dari naskah, lalu dirender. Memakai kuota Claude Pro."""
    from dalang import gambar, revisi

    try:
        gambar.antrekan(task_id)
        selesai = revisi.kerjakan_antrean()
    except revisi.RevisiGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if selesai is None:
        typer.echo("Pekerja lain sedang jalan; permintaan akan dikerjakannya.")
        return
    for i in selesai:
        job = revisi.baca(i) or {}
        typer.echo(f"{i}: {job.get('status')} — {job.get('pesan', '')}")


@app.command("klip")
def klip_cmd(
    video: Path = typer.Argument(..., help="video orang bicara (podcast, ceramah)"),
    nama: str = typer.Option(..., "--nama", help="nama tugas, mis. KLIP-01"),
    model: str = typer.Option("", help="model Claude untuk Nakula; kosong = REVISI_MODEL di .env, bawaan Opus"),
    effort: str = typer.Option("", help="low | medium | high; kosong = REVISI_EFFORT di .env"),
    mulai: float = typer.Option(None, help="detik awal potongan (kosong = Nakula memilih)"),
    selesai: float = typer.Option(None, help="detik akhir potongan"),
    catatan: str = typer.Option("", help="arahan untuk Nakula"),
) -> None:
    """Video orang bicara → Reels bersubtitle dengan motion penjelas (racik/output/<nama>/reel.mp4). Memakai kuota Claude."""
    from dalang import klip, kuota, revisi

    try:
        klip.jalankan(video, nama, model=model, effort=effort, mulai=mulai, selesai=selesai, catatan=catatan, log=typer.echo)
    except (klip.KlipGagal, revisi.RevisiGagal, kuota.KuotaHabis, RuntimeError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)


@app.command("kerja")
def kerja_cmd(
    naskah: str = typer.Option(None, "--naskah", help="antrekan dulu naskah semua konten Disetujui yang belum beres, mis. 2026-W50"),
) -> None:
    """Pekerja jalur cepat: tulis ulang rencana (Claude, kuota Pro) dan naskah + pemeriksaan (API gratis). Dipakai Panggung."""
    from dalang import antrean
    from dalang.panggung import tugas

    try:
        if naskah:
            for t in tugas.hitung(antrean.ROOT, naskah)["tugas"]:
                if t["perlu_naskah"]:
                    antrean.antrekan("naskah", t["id"])
        selesai = antrean.kerjakan_antrean()
    except antrean.AntreanGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    if selesai is None:
        typer.echo("Pekerja lain sedang jalan; permintaan akan dikerjakannya.")
        return
    for kunci in selesai:
        job = antrean.keadaan(kunci) or {}
        typer.echo(f"{kunci}: {job.get('status')} {job.get('pesan', '')}".rstrip())


@app.command("footage-tambah")
def footage_tambah(dry_run: bool = typer.Option(False, "--dry-run", help="tampilkan saja, jangan tulis CSV")) -> None:
    """Indeks video baru di footage/stock/<folder>/ ke INDEX.csv + LICENSES.csv (durasi/orientasi dari ffprobe)."""
    from dalang import footage

    baru, lewat = footage.scan_new()
    for r in baru:
        typer.echo(f"+ {r['file']}  {r['tag']}  {r['durasi_detik']}s  {r['orientasi']}")
    for f, why in lewat:
        typer.echo(f"! DILEWATI {f}: {why}")
    if baru and not dry_run:
        footage.append_rows(baru)
    typer.echo(f"{len(baru)} klip {'akan ' if dry_run else ''}ditambahkan, {len(lewat)} dilewati. "
               "Isi deskripsi & verifikasi lisensi/sumber di footage/INDEX.csv dan LICENSES.csv.")


@app.command("brief-cek")
def brief_cek(minggu: str, terapkan: bool = typer.Option(False, "--terapkan", help="salin ke trends/brief.md bila lolos"),
              kebaruan: bool = typer.Option(False, "--kebaruan", help="periksa kebaruan juga untuk brief lama (pembanding)")) -> None:
    """Validasi data/briefs/<minggu>.md (keluaran agen Riset); --terapkan menyalinnya ke trends/brief.md."""
    from dalang import brief

    try:
        b, _ = brief.parse(brief.archive_path(minggu), paksa_kebaruan=kebaruan)
        if b.minggu != minggu:
            raise brief.BriefError(f"frontmatter minggu={b.minggu} tidak cocok dengan nama file {minggu}.")
        if terapkan:
            from dalang import tren_harian

            if galat := brief.cek_kandidat(b):
                raise brief.BriefError(galat)
            if bawaan := tren_harian.bawa_kartu(minggu):
                typer.echo(f"Tren yang masih hidup dari riset sebelumnya ikut dibawa: {', '.join(bawaan)}")
                b, _ = brief.parse(brief.archive_path(minggu))
            typer.echo(f"Disalin ke {brief.apply(minggu)}")
    except (brief.BriefError, FileNotFoundError) as e:
        typer.echo(f"Brief TIDAK lolos: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Brief {minggu} lolos: {len(b.kartu_tren)} kartu tren, {len(b.tren_format)} tren format, {len(b.hook_naik)} hook, "
               f"{len(b.momen_musiman)} momen, {len(b.pesaing)} pesaing, {len(b.obrolan)} obrolan,{len(b.tidak_ditemukan)} tidak ditemukan.")
    for p in brief.peringatan(b, brief.ROOT):
        typer.echo(f"Peringatan: {p}")


if __name__ == "__main__":
    app()
