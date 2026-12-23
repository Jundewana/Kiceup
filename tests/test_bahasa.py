from dalang import bahasa


def test_pesan_teknis_menjadi_bahasa_biasa():
    assert bahasa.rapikan("bahan_akhir: caption.json tidak ada atau kosong") == "Bahan video belum lengkap: caption tidak ada atau kosong"
    assert bahasa.rapikan("TIDAK BISA: ada di `narasi.txt`") == "Nakula belum bisa mengerjakannya: ada di naskah suara"
    assert bahasa.rapikan("Tulis di data/tasks/T1/x.json") == "Tulis di berkas"
    assert bahasa.rapikan(None) == ""
