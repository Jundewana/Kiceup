"""Tambah konten dari kalimat biasa di bot (17 Des 2026): "buatkan 1 tambahan konten untuk w52, poster skit soal jemuran".

Program (tanpa model) mengambil minggu, pilar, format, tanggal, jam, ide/judul, dan cara video dari kalimat. Yang wajib dan belum
disebut (pilar, format, ide) ditanyakan; tanggal dan jam yang tidak disebut diisi hari kosong pertama jam 19:00. Hasil akhirnya
tetap perintah `tambah` biasa yang ditanya dulu lewat tombol.
"""

from __future__ import annotations

import re
from datetime import date

from dalang import chat
from dalang import plan as plan_mod

# kalimat yang meminta konten BARU (bukan mengerjakan konten yang sudah ada)
MINTA_RE = re.compile(
    r"\b(?:tambah\w*|nambah\w*)\b.{0,30}?\b(?:konten|postingan|post|poster|carousel|reels?|video|story)\b|"
    r"\b(?:konten|postingan)\s+(?:baru|tambahan)\b|"
    r"\b(?:bikin\w*|buat\w*)\b.{0,25}?\b(?:konten|postingan)\b.{0,20}?\b(?:baru|tambahan|lagi|satu|1)\b|"
    r"\b(?:bikin\w*|buat\w*)\b.{0,10}?\b(?:1|satu|sebuah)\s+(?:konten|postingan|poster|carousel|reels?|video|story)\b|"
    r"\b(?:bikin\w*|buat\w*)\b.{0,20}?\b(?:poster|carousel|reels?|story)\s+(?:baru|lagi)\b", re.I | re.S)
# "kasih ide dong buat konten musim hujan", "ada saran untuk konten minggu depan?": meminta gagasan, bukan menambah konten
MINTA_IDE_RE = re.compile(r"\b(?:ide|saran|usul\w*|rekomendasi|inspirasi)\b", re.I)
# "buatkan konten untuk t52-08", "buat konten animasi story": hanya dianggap konten baru bila ada rincian (nomor, pilar, format, tanggal);
# "bisa gak buatin konten skrg?" tanpa rincian tetap ditawari pilihan konten yang sudah ada
MINTA_UMUM_RE = re.compile(r"\b(?:bikin\w*|buat\w*)\b.{0,20}?\bkonten\b(?!\s+(?:ini|itu|tadi|yang|yg)\b)", re.I | re.S)

# "pilar : skit", "format : reels", "jam : 4": titik dua milik isian, bukan awal judul
LABEL_RE = re.compile(r"\b(pilar|format|jam|pukul|tanggal|tgl|hari)\s*[:=]\s*", re.I)
# "judul anda carikan sendiri", "terserah", "sesuai trend": admin menyerahkan idenya ke Dalang
BEBAS_RE = re.compile(
    r"\b(?:cari\w*|pilih\w*|tentu\w*|pikir\w*|susun\w*)\s+(?:sendiri|aja|saja)\b|\b(?:anda|kamu|dalang|bot)\s+(?:yang\s+)?(?:cari|pilih|tentu|pikir)\w*|"
    r"\bterserah\b|\bsesuai\s+(?:tren|trend|riset|brief)\b|\b(?:tema|ide|judul)\w*\s+bebas\b", re.I)
BEBAS_TANGGAL_RE = re.compile(
    r"\b(?:tanggal|tgl|hari|jadwal|waktu)\w*\s+(?:nya\s+)?(?:bebas|terserah|(?:anda|kamu|dalang)\s+(?:yang\s+)?(?:pilih|tentu)\w*)|"
    r"^\s*(?:bebas|terserah)(?:\s+(?:aja|saja|deh|dong))?\s*[.!]?\s*$", re.I)
JUDUL_BEBAS = "Ide bebas sesuai tren minggu ini"      # penanda sementara; diganti ide dari brief tren sebelum dikonfirmasi
GAMBAR = ("carousel", "poster")
BULAN = {"jan": 1, "januari": 1, "feb": 2, "februari": 2, "mar": 3, "maret": 3, "apr": 4, "april": 4, "mei": 5, "jun": 6, "juni": 6,
         "jul": 7, "juli": 7, "agu": 8, "agt": 8, "agustus": 8, "sep": 9, "sept": 9, "september": 9, "okt": 10, "oktober": 10,
         "nov": 11, "november": 11, "des": 12, "desember": 12}
_BULAN_POLA = "|".join(sorted(BULAN, key=len, reverse=True))
TGL_BULAN_RE = re.compile(rf"\b(\d{{1,2}})\s*({_BULAN_POLA})\b", re.I)

PILAR = [("skit", r"skit|receh|lucu"), ("fakta", r"fakta"), ("lore", r"lore|misteri"), ("selingan", r"selingan")]
FORMAT = [("before_after", r"before[ _-]?after|sebelum[- ]sesudah"), ("reels_bicara", r"reels? (?:bicara|ngomong)|talking"),
          ("carousel", r"carousel|karosel|slide\w*|geser"), ("poster", r"poster|gambar|foto|feed"), ("story", r"story|stori|sg"),
          ("reels_broll", r"reels?|video|vid")]
HARI = {"senin": 0, "selasa": 1, "rabu": 2, "kamis": 3, "jumat": 4, "jum'at": 4, "sabtu": 5}
JUDUL_RE = re.compile(r"(?:\bjudul(?:nya)?\b\s*[:=]?|\b(?:tentang|soal|temanya|tema|idenya|ide)\b\s*[:=]?|(?<!\d):)\s*[\"“]?(?P<j>[^\"”\n]{3,})", re.I)
KATA_SAMPAH = set("buatkan buatin bikinin bikin buat tambah tambahin tambahkan nambah dong donk ya yah deh nih bang min kang mas tolong coba "
                  "konten postingan post baru tambahan lagi satu 1 sebuah untuk buat buat di ke minggu week depan ini pilar format pakai "
                  "pake yang yg aja saja jam tanggal tgl hari dan juga, , . terus trus nanti mau pengen pingin ingin kak gan sih lah "
                  "desember des jan januari feb februari mar maret apr april mei jun juni jul juli agu agt agustus sep sept september "
                  "okt oktober nov november".split())


def _cari(daftar, teks: str) -> str | None:
    return next((nama for nama, pola in daftar if re.search(rf"\b(?:{pola})\b", teks, re.I)), None)


def _tanggal_bulan(teks: str, hari: date) -> str | None:
    """"23 des" / "tanggal 23 desember" → 2026-12-23 (tahun ini; yang sudah lewat jauh dianggap tahun depan)."""
    if not (m := TGL_BULAN_RE.search(teks)):
        return None
    try:
        d = date(hari.year, BULAN[m.group(2).lower()], int(m.group(1)))
        if (hari - d).days > 60:
            d = d.replace(year=hari.year + 1)
    except ValueError:
        return None
    return d.isoformat()


def _tanggal(teks: str, minggu: str | None, hari: date | None = None) -> str | None:
    if m := re.search(r"\b(\d{4}-\d{2}-\d{2})\b", teks):
        return m.group(1)
    kini = hari or date.today()
    if tg := _tanggal_bulan(teks, kini):
        return tg
    if not minggu:
        return None
    hari = plan_mod.week_dates(minggu)
    if m := re.search(r"\b(?:tanggal|tgl)\s*(\d{1,2})\b", teks, re.I):
        if tg := next((d.isoformat() for d in hari if d.day == int(m.group(1))), None):
            return tg
        for bulan in (kini.month, kini.month % 12 + 1):              # "tanggal 23" di luar minggu draf: tanggal terdekat dengan nomor itu
            try:
                d = date(kini.year + (1 if bulan < kini.month else 0), bulan, int(m.group(1)))
            except ValueError:
                continue
            if d >= kini:
                return d.isoformat()
        return f"tanggal {m.group(1)}"
    if m := re.search(rf"\b(?:hari\s+)?({'|'.join(HARI)})\b", teks, re.I):
        return hari[HARI[m.group(1).lower()]].isoformat()
    if re.search(r"\bhari\s+minggu\b", teks, re.I):
        return hari[6].isoformat()
    return None


def _jam(teks: str) -> str | None:
    if m := re.search(r"\b(?:jam|pukul)\s*(\d{1,2})(?:[.:](\d{2}))?\s*(pagi|siang|sore|malam|malem)?", teks, re.I) or \
            re.search(r"\b(\d{1,2})[.:](\d{2})\b()", teks):
        j = int(m.group(1))
        waktu = (m.group(3) or "").lower()
        kata_jam = bool(re.match(r"\s*(?:jam|pukul)", m.group(0), re.I))
        if j < 12 and (waktu in ("sore", "malam", "malem") or (waktu == "siang" and j < 7)
                       or (kata_jam and not waktu and 1 <= j <= 6)):        # "jam 4" tanpa keterangan = 16.00 (tak ada unggahan dini hari)
            j += 12
        if j < 24:
            return f"{j:02d}:{m.group(2) or '00'}"
    return None


def _judul_sisa(teks: str) -> str:
    """Balasan lanjutan ("skit poster, Ujang nyuci pakai sampo"): yang tersisa sesudah kata yang dikenali = judulnya."""
    s = re.sub(r"\b(?:\d{4}-)?w\d{1,2}\b|\b\d{4}-\d{2}-\d{2}\b|\b(?:jam|pukul)\s*\d{1,2}(?:[.:]\d{2})?\s*(?:pagi|siang|sore|malam|malem)?\b|"
               r"\b\d{1,2}[.:]\d{2}\b|\b(?:tanggal|tgl)\s*\d{1,2}\b|#?\b(?:footage|animasi)\b", " ", teks, flags=re.I)
    for _, pola in FORMAT:
        s = re.sub(rf"^\s*(?:{pola})\b", " ", s.strip(), flags=re.I)
    kata = s.replace(",", " , ").split()
    while kata and (kata[0].lower() in KATA_SAMPAH or kata[0].lower() in {p for p, _ in PILAR} or _cari(FORMAT, kata[0])
                    or kata[0].lower() in HARI):
        kata.pop(0)
    while kata and (kata[-1].lower() in KATA_SAMPAH or kata[-1].isdigit()):                  # "... bang", "... 24 desember"
        kata.pop()
    hasil = " ".join(kata).strip(" ,.")
    return hasil if len(hasil.split()) >= 3 else ""


def urai(teks: str, hari: date, *, lanjutan: bool = False, minggu: str | None = None, judul_saja: bool = False) -> dict:
    """Bidang yang disebut di kalimat (hanya yang ada). `lanjutan` = balasan atas pertanyaan; sisa kalimat boleh jadi judul.
    `minggu` = minggu draf yang sedang berjalan (untuk "kamis" atau "tanggal 23" tanpa menyebut minggu).
    `judul_saja` = pilar dan format sudah ada, hanya ide yang ditunggu (jadi balasan polos boleh menjadi judul)."""
    teks = LABEL_RE.sub(r"\1 ", " ".join((teks or "").split()))
    out: dict = {}
    if m := re.search(r"\b(?:\d{4}-)?[wW]\d{1,2}\b|\bminggu (?:depan|ini)\b", teks, re.I):
        if mg := chat.minggu_iso(m.group(0), hari):
            out["minggu"] = mg
    elif m := re.search(r"\bT(\d{2})-\d{2}\b", teks, re.I):            # "buatkan konten untuk t52-08": minggunya dari nomor itu
        if mg := chat.minggu_iso(f"w{m.group(1)}", hari):
            out["minggu"] = mg
    judul = ""
    if m := JUDUL_RE.search(teks):
        judul = m.group("j").strip(" .,!")
    bebas = bool(BEBAS_RE.search(judul if judul else teks))
    kepala = teks[:m.start()] if m else teks                          # pilar/format dicari di luar judul ("poster soal motor mogok")
    if p := _cari(PILAR, kepala) or (_cari(PILAR, teks) if not judul else None):
        out["pilar"] = p
    if f := _cari(FORMAT, kepala):
        out["format"] = f
    if re.search(r"\b(?:footage|klip asli|video asli|rekaman asli)\b", teks, re.I):
        out["cara"] = "footage"
    if j := _jam(teks):
        out["jam"] = j
    if tg := _tanggal(teks, out.get("minggu") or minggu or chat.minggu_bawaan(hari), hari):
        out["tanggal"] = tg
        if "minggu" not in out and re.fullmatch(r"\d{4}-\d{2}-\d{2}", tg):   # "23 des" tanpa minggu: minggunya dari tanggal itu
            iso = date.fromisoformat(tg).isocalendar()
            out["minggu"] = f"{iso[0]}-W{iso[1]:02d}"
    if BEBAS_TANGGAL_RE.search(teks):
        out["tanggal_bebas"] = True
    if bebas:                                                         # "judul anda carikan sendiri": Dalang yang memilih, bukan kata-kata itu
        out["judul"], out["judul_bebas"] = JUDUL_BEBAS, True
        return out
    if not judul and lanjutan and (out.get("pilar") or out.get("format") or judul_saja):
        judul = _judul_sisa(teks)                       # sisa kalimat jadi judul hanya bila masuk akal; "mau bikin konten bang" bukan judul
    if judul := _bersihkan_judul(judul):
        out["judul"] = judul[:120]
    return out


JADWAL_DI_JUDUL_RE = re.compile(
    r"[,;]?\s*(?:(?:untuk|buat|di|pada)\s+)?(?:(?:\d{4}-)?w\d{1,2}\b|minggu (?:depan|ini)\b|\d{4}-\d{2}-\d{2}\b|(?:tanggal|tgl)\s*\d{1,2}\b|"
    rf"(?:(?:tanggal|tgl)\s*)?\d{{1,2}}\s*(?:{_BULAN_POLA})\b|(?:hari\s+)?(?:{'|'.join(HARI)}|hari minggu)\b|(?:jam|pukul)\s*\d{{1,2}}(?:[.:]\d{{2}})?(?:\s*(?:pagi|siang|sore|malam|malem))?|"
    r"(?:pakai|pake|dari)\s+(?:footage|klip|video|rekaman)\s+asli\b|#?(?:footage|animasi)\b)", re.I)


def _bersihkan_judul(judul: str) -> str:
    """"tahapan irigasi sawah untuk w49, hari sabtu jam 10 pagi" → "tahapan irigasi sawah"."""
    return " ".join(JADWAL_DI_JUDUL_RE.sub(" ", judul or "").split()).strip(" ,.;")


JAM_CADANGAN = ("19:00", "12:00", "16:00", "20:00", "10:00", "08:00")


def slot_bawaan(minggu: str, terpakai: set[tuple[str, str]], hari: date, tanggal: str | None = None, jam: str | None = None) -> tuple[str, str]:
    """Jadwal yang belum dipakai: tanggal/jam yang disebut admin dipertahankan; selain itu hari kosong pertama (mulai hari ini)
    jam 19:00, lalu jam cadangan bila semua hari sudah terisi jam itu."""
    calon = [d.isoformat() for d in plan_mod.week_dates(minggu) if d >= hari] or [d.isoformat() for d in plan_mod.week_dates(minggu)]
    hari_terisi = {tg for tg, _ in terpakai}
    urut_hari = [tanggal] if tanggal else [d for d in calon if d not in hari_terisi] + [d for d in calon if d in hari_terisi]
    for j in ([jam] if jam else JAM_CADANGAN):
        for tg in urut_hari:
            if (tg, j) not in terpakai:
                return tg, j
    return (tanggal or calon[0]), (jam or JAM_CADANGAN[0])                  # semua penuh: biar program yang menolak bentroknya


def _ringkas(ide: str, maks: int = 120) -> str:
    """Satu kalimat ide dari brief, dipotong di batas kata (judul kerja satu baris)."""
    ide = " ".join(ide.split())
    kal = re.split(r"(?<=[.!?])\s|:\s", ide, maxsplit=1)[0].rstrip(" :")
    if len(kal) > maks:
        kal = kal[:maks].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return kal


def ide_dari_brief(root, minggu: str, pilar: str, format_: str, cara: str, judul_terpakai: list[str]) -> dict | None:
    """Ide untuk "judul anda carikan sendiri": diambil dari `rekomendasi` brief tren Anoman (minggu itu, bila belum ada brief
    terbaru yang ada), yang cocok dengan pilar dan format, belum dipakai konten lain minggu itu, dan tidak menuntut footage asli
    bila videonya animasi. Mengembalikan {"judul", "alasan", "hook", "minggu_brief"} atau None bila tidak ada yang cocok."""
    from pathlib import Path

    from dalang import brief as brief_mod

    folder = Path(root) / "data" / "briefs"
    jalur = folder / f"{minggu}.md"
    if not jalur.exists():
        ada = sorted(p for p in folder.glob("*.md")) if folder.exists() else []
        jalur = ada[-1] if ada else None
    if jalur is None:
        return None
    try:
        b, _ = brief_mod.parse(jalur, Path(root))
    except brief_mod.BriefError:
        return None
    pakai = {j.lower()[:40] for j in judul_terpakai}
    calon = []
    for r in b.rekomendasi:
        if r.pilar.value != pilar or (r.butuh_footage_asli and cara != "footage"):
            continue
        if _ringkas(r.ide).lower()[:40] in pakai or (r.format.value in GAMBAR) != (format_ in GAMBAR):
            continue                                                  # ide carousel tidak dijadikan reels, dan sebaliknya
        calon.append((0 if r.format.value == format_ else 1, r))
    if not calon:
        return None
    calon.sort(key=lambda x: x[0])                                   # format yang sama dulu; urutan brief = urutan keyakinan Anoman
    r = calon[0][1]
    return {"judul": _ringkas(r.ide), "alasan": r.alasan, "hook": r.hook_contoh, "minggu_brief": jalur.stem}


def yang_kurang(d: dict) -> list[str]:
    """Yang masih ditanyakan. Tanggal ikut ditanya (di depan) hanya bila ada yang lain yang kurang; pesan yang sudah lengkap
    tanpa tanggal tetap jatuh ke hari kosong pertama."""
    kurang = [nama for kunci, nama in (("pilar", "pilar (skit, fakta, lore, selingan)"), ("format", "format (poster, carousel, reels, story)"),
                                       ("judul", "ide atau judulnya (atau tulis: idenya anda pilih)")) if not d.get(kunci)]
    if kurang and not (d.get("tanggal") or d.get("tanggal_bebas")):
        kurang.insert(0, "tanggal tayang (mis. 23 des atau kamis; atau tulis: tanggalnya bebas)")
    return kurang
