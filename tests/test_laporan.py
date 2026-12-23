"""Laporan kinerja: dihitung dari riwayat papan; ID yang dipakai ulang tetap dua konten."""
from dalang import laporan

LOG = """2027-01-01 10:00:00  T01-01 DIBUAT status=Direncanakan pilar=skit format=carousel
2027-01-01 10:01:00  T01-01 Direncanakan → Disetujui oleh=admin(panggung) catatan='ok'
2027-01-01 10:11:00  T01-01 Dirender → Siap disetujui oleh=QA catatan='QA render lolos'
2027-01-01 11:00:00  T01-01 Siap disetujui → Terjadwal oleh=admin(panggung)
2027-01-01 11:05:00  T01-01 DIARSIPKAN dari status Terjadwal: 2027-W01 oleh admin(panggung) → data/arsip/x
2027-01-02 10:00:00  T01-01 DIBUAT status=Direncanakan pilar=skit format=reels_broll
2027-01-02 10:00:00  T01-01 Direncanakan → Disetujui oleh=admin(panggung)
2027-01-02 10:05:00  T01-01 Dirender → Revisi edit oleh=QA catatan='QA render menolak'
2027-01-02 10:30:00  T01-01 Dirender → Siap disetujui oleh=QA
2027-01-02 10:40:00  T01-01 Siap disetujui → Revisi edit oleh=admin(panggung) catatan="revisi: logo 'kecil' saja" kolom=['catatan']
2027-01-02 10:41:00  T99-01 DIBUAT status=Direncanakan pilar=skit format=poster
"""


def test_dihitung_dari_riwayat(tmp_path):
    f = tmp_path / "data" / "logs" / "board.log"
    f.parent.mkdir(parents=True)
    f.write_text(LOG, encoding="utf-8")
    (f.parent / "cost.csv").write_text("waktu,agen,model,token_masuk,token_keluar,biaya_usd,cache\n"
                                       "x,qa,m,10,5,0.5,0\nx,qa,m,10,5,0.5,1\n", encoding="utf-8")
    d = laporan.susun(tmp_path)
    assert (d["dibuat"], d["jadi"], d["lolos_langsung"], d["disetujui"], d["menit_median"]) == (2, 2, 1, 1, 20)
    assert d["ditolak"] == {"qa": 1, "admin": 1} and d["format"] == {"carousel": 1, "reels_broll": 1}
    assert d["catatan_admin"][0]["isi"] == "logo 'kecil' saja"
    assert d["model"] == [{"model": "m", "panggilan": 1, "token": 15, "usd": 0.5}] and d["biaya_usd"] == 0.5


def test_proyek_kosong(tmp_path):
    d = laporan.susun(tmp_path)
    assert d["dibuat"] == 0 and d["menit_median"] is None and d["sejak"] is None
