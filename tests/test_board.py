import pytest
from pydantic import ValidationError

from dalang.board import Board, BoardError
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status, Task


@pytest.fixture
def board(tmp_path):
    return Board(tmp_path / "board.csv", tmp_path / "board.log")


def item(**kw):
    base = dict(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja="Promo motor akhir tahun",
                tanggal_tayang="2026-12-04", jam_tayang="19:00", format_cadangan=Format.carousel, alasan="Slot default, pilar prioritas")
    base.update(kw)
    return PlanItem(**base)


def plan(n=3, minggu="2026-W49"):
    return Plan(minggu=minggu, items=[item(judul_kerja=f"Konten nomor {i}") for i in range(n)])


def test_add_plan_membuat_id_berurutan(board):
    tasks = board.add_plan(plan(3))
    assert [t.id for t in tasks] == ["T49-01", "T49-02", "T49-03"]
    assert all(t.status == Status.direncanakan for t in tasks)
    assert board.next_id("2026-W49") == "T49-04"


def test_persisten_dan_urutan_kolom(board, tmp_path):
    board.add_plan(plan(1))
    header = (tmp_path / "board.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    assert header.startswith("id,minggu,pilar,format,judul_kerja,tanggal_tayang,jam_tayang,status,pic")
    assert Board(tmp_path / "board.csv", tmp_path / "board.log").get("T49-01").judul_kerja == "Konten nomor 0"


def test_rencana_ganda_ditolak(board):
    board.add_plan(plan(1))
    with pytest.raises(BoardError, match="sudah punya tugas aktif"):
        board.add_plan(plan(1))


def test_alur_status_sah_dan_log(board, tmp_path):
    board.add_plan(plan(1))
    for s in (Status.disetujui, Status.menunggu_rekaman, Status.siap_diedit):
        board.set_status("T49-01", s, actor="admin")
    t = board.set_status("T49-01", Status.dianalisis, file_mentah="inbox/T49-01_take1.mp4")
    assert t.file_mentah.endswith("take1.mp4")
    log = (tmp_path / "board.log").read_text(encoding="utf-8")
    assert "Direncanakan → Disetujui oleh=admin" in log


def test_lompat_status_ditolak(board):
    board.add_plan(plan(1))
    with pytest.raises(BoardError, match="tidak diizinkan"):
        board.set_status("T49-01", Status.tayang)  # belum disetujui admin: tidak boleh tayang


def test_batal_dan_final(board):
    board.add_plan(plan(1))
    t = board.cancel("T49-01", "tidak jadi")
    assert t.status == Status.dibatalkan and "tidak jadi" in t.catatan
    with pytest.raises(BoardError, match="final"):
        board.set_status("T49-01", Status.disetujui)
    # tugas batal tetap ada (tidak dihapus) dan tidak menghalangi rencana baru, ID tidak dipakai ulang
    assert len(board.list()) == 1
    board.add_plan(plan(1))
    assert board.list()[-1].id == "T49-02"


def test_kolom_tidak_dikenal_ditolak(board):
    board.add_plan(plan(1))
    with pytest.raises(BoardError, match="Kolom tidak dikenal"):
        board.set_status("T49-01", Status.disetujui, warna="merah")


def test_tugas_tidak_ada(board):
    with pytest.raises(BoardError, match="tidak ada"):
        board.get("T49-99")


def test_validasi_skema():
    with pytest.raises(ValidationError):
        item(format_cadangan=Format.reels_broll)       # cadangan sama dengan utama
    with pytest.raises(ValidationError):
        item(jam_tayang="25:00")
    with pytest.raises(ValidationError):
        Task(id="49-1", minggu="2026-W49", pilar="skit", format="poster", judul_kerja="x")
    with pytest.raises(ValidationError):
        Plan(minggu="2026-49", items=[item()])
