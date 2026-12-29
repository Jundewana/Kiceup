"""Item rencana ↔ tugas papan: konten yang ditambah admin tidak boleh menggeser catatan konten lain (kejadian T53-06)."""

from types import SimpleNamespace

from dalang import plan


def test_konten_buatan_admin_tidak_menggeser_pasangan():
    t = lambda i, catatan="": SimpleNamespace(id=f"T53-0{i}", catatan=catatan)
    rencana = SimpleNamespace(items=["a", "b", "c"])
    tugas = [t(1), t(2), t(3), t(4, "dibuat manual oleh admin(panggung) | disetujui")]
    pas = lambda daftar: [(i, x.id) for i, x in plan.pasangan(rencana, daftar)]
    assert pas(tugas) == [("a", "T53-01"), ("b", "T53-02"), ("c", "T53-03")]
    assert pas([t(1), t(2), t(3), t(5), t(6), t(7)]) == [("a", "T53-05"), ("b", "T53-06"), ("c", "T53-07")]    # rombongan lama di depan
    assert plan.pasangan(rencana, tugas[1:]) is None
