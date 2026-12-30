// T53-09 "Formulir Ujang": nol yang copot dari IPK dan gelar S.E. yang dipecah. Resep jelas-bergambar dalam 3D.
// Benang gambarnya: formulir di tangan Ujang, dari angka yang jatuh sampai tulisan TERKIRIM.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, WARNA, useData, useDetik, waktuKata} from '../../kit';
import {Kamera3D, Kosan3D, PanggungSakedap} from '../../kit3d';
import {BalokNama, Cokelat, Euis, GarisSama, Tablet, Ujang, pelan} from './Benda';
import {Balon, Tanda} from './Teks';

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const [, gimana, tadi, samaJang, potong, numpang, kolom, satuGelar, kirain, belum, tenang, tanya] = data.ucapan ?? [];
  const w = (kata: string, dari: number) => waktuKata(data, kata, dari);
  const tCopot = w('disunat', 0) + 0.1;
  const tSekarang = w('sekarang', tadi.start);
  const tCokelat = w('nih', samaJang.start) - 0.05;
  const tIris10 = w('sepuluh', potong.start), tAmbil7 = w('tujuh', tIris10);
  const tPotong2 = w('potong', tAmbil7), tIris100 = w('seratus', tPotong2), tAmbil70 = w('tujuh', tIris100);
  const tSama = w('sama', tAmbil70);
  const tS = w('s', w('depan', kolom.start)) - 0.05, tE = w('belakang', tS) + 0.2;
  const tSatu = w('satu', satuGelar.start), tLompat = w('semuanya', satuGelar.start) + 0.1;
  const tRoboh = w('jatuh', kirain.start) + 0.05;
  const tUdah = w('udah', tenang.start);
  const akhir = data.durasi + 1;
  const bidikBalok = {y: 1.76, px: 540, jarak: 5, z: 0, dongak: 0.14};

  return (
    <AbsoluteFill>
      {/* 1. nolnya copot dari formulir */}
      <Adegan dari={0} sampai={gimana.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(0, gimana.start, {y: 1.76, px: 560, jarak: 4.6, dongak: 0.1}, {jarak: 4.45})} />
          <Kosan3D />
          <Ujang ekspresi="kaget" aksi="pinggang" lirik={t < tCopot ? [0, 0.2] : [0.1, 0.9]} />
          <Tablet layar="copot" copot={tCopot} />
        </PanggungSakedap>
        <Balon teks="IPK sepupu saya disunat formulir!" siapa="ujang" mulai={0} sampai={gimana.start - 0.05} />
      </Adegan>

      {/* 2. Euis belum paham */}
      <Adegan dari={gimana.start - 0.05} sampai={tadi.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(gimana.start, tadi.start, {y: 1.7, px: 640, jarak: 3.2, putar: 0.12}, {jarak: 2.95, putar: 0.05})} />
          <Kosan3D />
          <Euis ekspresi={[[0, 'kaget'], [gimana.start + 0.5, 'biasa']]} lirik={[-0.6, 0.1]} />
        </PanggungSakedap>
        <Balon teks="Disunat gimana?" siapa="euis" mulai={gimana.start - 0.05} sampai={tadi.start - 0.05} />
      </Adegan>

      {/* 3. formulirnya dari dekat: tempat nolnya kosong */}
      <Adegan dari={tadi.start - 0.05} sampai={samaJang.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tadi.start, samaJang.start, {y: 1.76, px: 200, jarak: 3.3}, {jarak: 3.15})} />
          <Kosan3D />
          <Ujang ekspresi="marah" aksi="pinggang" lirik={[0, 0.6]} />
          <Tablet layar={t < tSekarang ? 'utuh' : 'copot'} copot={tSekarang} />
        </PanggungSakedap>
        <Balon teks="Tadi 3,70." siapa="ujang" mulai={tadi.start - 0.05} sampai={tSekarang} />
        <Balon teks="Sekarang 3,7!" siapa="ujang" mulai={tSekarang} sampai={samaJang.start - 0.05} />
      </Adegan>

      {/* 4. Euis meluruskan */}
      <Adegan dari={samaJang.start - 0.05} sampai={tCokelat}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(samaJang.start, tCokelat, {y: 1.76, px: 640, jarak: 5, putar: -0.08}, {jarak: 4.7})} />
          <Kosan3D />
          <group position={[-0.46, 0, 0]} rotation={[0, 0.12, 0]}><Ujang ekspresi="marah" aksi="pinggang" lirik={[0.8, 0]} /><Tablet layar="copot" /></group>
          <Euis posisi={[0.5, 0, 0.05]} hadap={-0.3} ekspresi="capek" aksi="gestur" lirik={[-0.8, 0.1]} />
        </PanggungSakedap>
        <Balon teks="Itu sama, Jang." siapa="euis" mulai={samaJang.start - 0.05} sampai={tCokelat} ekor={0.85} />
      </Adegan>

      {/* 5. dua cokelat sama besar: dipotong 10, dipotong 100, yang diambil sama panjang */}
      <Adegan dari={tCokelat} sampai={numpang.start - 0.05}>
        <PanggungSakedap suasana="siang" latar={WARNA.langit}>
          <Kamera3D kunci={pelan(tCokelat, numpang.start, {y: 0, px: 760, jarak: 4.45, putar: -0.08, dongak: 0.06}, {jarak: 4.3, putar: 0.06})} />
          <Cokelat y={0.3} kolom={10} baris={1} iris={tIris10} ambil={tAmbil7} />
          <Cokelat y={-0.3} kolom={10} baris={10} iris={tIris100} ambil={tAmbil70} />
          <GarisSama mulai={tSama} atas={0.49} bawah={-0.49} />
        </PanggungSakedap>
        <Tanda teks="Nih, cokelat." mulai={tCokelat} sampai={potong.start} atas={290} warna={WARNA.kuning} />
        <Tanda teks="Dipotong 10" mulai={tIris10} sampai={tAmbil7} atas={290} />
        <Tanda teks="7 dari 10" mulai={tAmbil7} sampai={numpang.start} atas={290} />
        <Tanda teks="Dipotong 100" mulai={tIris100} sampai={tAmbil70} atas={1122} />
        <Tanda teks="70 dari 100" mulai={tAmbil70} sampai={numpang.start} atas={1122} />
        <Tanda teks="SAMA BANYAK!" mulai={tSama} sampai={numpang.start} atas={690} warna={WARNA.hijau} tinta={WARNA.putih} ukuran={104} />
      </Adegan>

      {/* 6. nolnya numpang di atas tablet */}
      <Adegan dari={numpang.start - 0.05} sampai={kolom.start - 0.1}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(numpang.start, kolom.start, {y: 1.76, px: 400, jarak: 3.7}, {jarak: 3.5})} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi="pinggang" lirik={[0.35, 0.8]} />
          <Tablet layar="copot" numpang />
        </PanggungSakedap>
        <Balon teks="Oh, nolnya cuma numpang." siapa="ujang" mulai={numpang.start - 0.05} sampai={kolom.start - 0.1} />
      </Adegan>

      {/* 7. gelar versi Ujang: depan S, belakang E */}
      <Adegan dari={kolom.start - 0.1} sampai={satuGelar.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(kolom.start, satuGelar.start, bidikBalok, {jarak: 4.85})} />
          <Kosan3D />
          <Ujang posisi={[0, 0, -0.15]} ekspresi="senang" aksi="gestur" lirik={[0, 0.7]} />
          <BalokNama s={tS} e={tE} />
        </PanggungSakedap>
        <Balon teks="Gelarnya, depan S, belakang E." siapa="ujang" mulai={kolom.start - 0.1} sampai={satuGelar.start - 0.05} />
      </Adegan>

      {/* 8. yang benar: satu gelar, semuanya di belakang */}
      <Adegan dari={satuGelar.start - 0.05} sampai={kirain.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(satuGelar.start, kirain.start, bidikBalok, {jarak: 4.8})} />
          <Kosan3D />
          <Euis posisi={[0, 0, -0.15]} ekspresi={[[0, 'capek'], [tLompat, 'biasa']]} aksi="gestur" lirik={[0, 0.6]} />
          <BalokNama satu={tSatu} lompat={tLompat} />
        </PanggungSakedap>
        <Balon teks="S.E. itu satu gelar, Jang." siapa="euis" mulai={satuGelar.start - 0.05} sampai={tLompat - 0.1} />
        <Balon teks="Semuanya di belakang nama." siapa="euis" mulai={tLompat - 0.1} sampai={kirain.start - 0.05} />
      </Adegan>

      {/* 9. tanpa pengapit, namanya betulan roboh */}
      <Adegan dari={kirain.start - 0.05} sampai={belum.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(kirain.start, belum.start, {...bidikBalok, jarak: 4.9, dongak: 0.24}, {jarak: 4.8})} hentak={[tRoboh + 0.32]} />
          <Kosan3D />
          <Ujang posisi={[0, 0, -0.3]} ekspresi={[[0, 'biasa'], [tRoboh + 0.2, 'kaget']]} aksi="diam" lirik={[-0.2, 0.9]} />
          <BalokNama lompat={0} roboh={tRoboh} />
        </PanggungSakedap>
        <Balon teks="Kirain biar namanya nggak jatuh." siapa="ujang" mulai={kirain.start - 0.05} sampai={belum.start - 0.05} />
      </Adegan>

      {/* 10. firasat Euis */}
      <Adegan dari={belum.start - 0.05} sampai={tenang.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(belum.start, tenang.start, {y: 1.7, px: 640, jarak: 3.1, putar: -0.1}, {jarak: 2.7})} />
          <Kosan3D />
          <Euis ekspresi="biasa" lirik={[-0.6, 0.1]} />
        </PanggungSakedap>
        <Balon teks="Formulirnya belum dikirim, kan?" siapa="euis" mulai={belum.start - 0.05} sampai={tenang.start - 0.05} />
      </Adegan>

      {/* 11. sudah telanjur */}
      <Adegan dari={tenang.start - 0.05} sampai={tanya.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tenang.start, tanya.start, {y: 1.76, px: 400, jarak: 3.7}, {jarak: 3.5})} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi="pinggang" lirik={[0, 0]} />
          <Tablet layar={t < tUdah ? 'copot' : 'terkirim'} />
        </PanggungSakedap>
        <Balon teks="Tenang." siapa="ujang" mulai={tenang.start - 0.05} sampai={tUdah} />
        <Balon teks="Udah!" siapa="ujang" mulai={tUdah} sampai={tanya.start - 0.05} />
      </Adegan>

      {/* 12. ajakan */}
      <Adegan dari={tanya.start - 0.05} sampai={akhir}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tanya.start, data.durasi, {y: 1.76, px: 880, jarak: 5.9, x: 0.03}, {jarak: 5.7})} />
          <Kosan3D />
          <group position={[-0.46, 0, 0]} rotation={[0, 0.1, 0]}><Ujang ekspresi="senang" aksi="pinggang" lirik={[0.2, 0]} /><Tablet layar="terkirim" /></group>
          <Euis posisi={[0.5, 0, 0.05]} hadap={-0.1} ekspresi="capek" aksi={[[0, 'tepok'], [tanya.start + 1.1, 'diam']]} lirik={[0, 0.1]} />
        </PanggungSakedap>
        <KartuIkuti mulai={tanya.start - 0.1} judul="Pernah salah isi apa?" y={530} />
      </Adegan>
    </AbsoluteFill>
  );
};
