// T53-08: resolusi Ujang cuma satu, yaitu menyelesaikan resolusi tahun lalu, dan seterusnya. Video pendek, resep skit-kartun dalam 3D.
// Benang gambarnya: satu gulungan kertas yang terus terulur. Lembar paling awal menunjuk sandal Ujang yang beda sebelah sejak detik 0.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, lerp, masuk, pop, useData, useDetik, waktuKata} from '../../kit';
import {Kamera3D, Kosan3D, PanggungSakedap} from '../../kit3d';
import {Euis, Gulungan, Kilau3D, Lingkar3D, PANJANG, SandalDigenggam, TapakGelap, Ujang, pelan, titikKertas} from './Benda';
import {Balon, Cap} from './Teks';

const LEMBAR = PANJANG / 10;

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const [, tumben, tahunLalu, apa, sama, awal, sandal, tenang, beda, macet] = data.ucapan ?? [];
  const tApa = waktuKata(data, 'apa', tumben.start);
  const tLagi = waktuKata(data, 'yang', sama.start);
  const tSepasang = waktuKata(data, 'yang', sandal.start);
  const tUdah = waktuKata(data, 'udah', tenang.start);
  const tBeda = waktuKata(data, 'beda', beda.start);
  const tCap = sandal.end - 0.08;
  const tGelinding = sama.end + 0.05;
  const akhir = data.durasi + 1;

  // satu gulungan, satu garis waktu: judul → lembar 2027 → 2026 → menggelinding sampai 2019 → lembar terakhir
  const ulur = lerp(0.28, LEMBAR * 1.2, masuk(t, tahunLalu.start + 0.1, 0.45))
    + LEMBAR * masuk(t, sama.start + 0.05, 0.4) + LEMBAR * 0.55 * masuk(t, tLagi, 0.4)
    + (PANJANG - LEMBAR * 3.85) * Math.min(1, Math.max(0, (t - tGelinding) / 1.35)) ** 1.5 + LEMBAR * 1.1 * masuk(t, sandal.start - 0.05, 0.5);
  const depan = titikKertas(Math.min(ulur, PANJANG))[1];
  const pamer = pop(t, tUdah, 200, 12);
  // tumitnya digenggam tangan yang terangkat: titiknya mengikuti goyangan tangan `angkat`, jari menutup di depannya
  const sandalBaru = <SandalDigenggam besar={Math.max(0.001, pamer)} />;

  return (
    <AbsoluteFill>
      {/* 1. pembuka: Ujang bangga, judulnya terbaca, sandal beda sebelah sudah terlihat */}
      <Adegan dari={0} sampai={tumben.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(0, tumben.start, {y: 1.76, px: 640, jarak: 4.5}, {jarak: 3.9})} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi="pinggang" lirik={[0, 0]} />
          <Gulungan ulur={ulur} />
        </PanggungSakedap>
        <Balon teks="Resolusi saya cuma satu!" siapa="ujang" mulai={0} sampai={tumben.start} />
      </Adegan>

      {/* 2. Euis heran */}
      <Adegan dari={tumben.start} sampai={tahunLalu.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tumben.start, tahunLalu.start, {y: 1.7, px: 640, jarak: 3.3, putar: 0.12}, {jarak: 3, putar: 0.04})} />
          <Kosan3D />
          <Euis ekspresi={[[0, 'biasa'], [tumben.start + 0.15, 'kaget'], [tApa, 'biasa']]} aksi="pinggang" lirik={[-0.6, 0]} />
        </PanggungSakedap>
        <Balon teks="Tumben." siapa="euis" mulai={tumben.start} sampai={tApa} />
        <Balon teks="Apa?" siapa="euis" mulai={tApa} sampai={tahunLalu.start} />
      </Adegan>

      {/* 3. lembar pertama terbuka */}
      <Adegan dari={tahunLalu.start} sampai={apa.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tahunLalu.start, apa.start, {y: 1.76, px: 600, jarak: 3.3}, {jarak: 3})} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi="pinggang" lirik={[0, 0.3]} />
          <Gulungan ulur={ulur} />
        </PanggungSakedap>
        <Balon teks="Nyelesaiin resolusi tahun lalu." siapa="ujang" mulai={tahunLalu.start} sampai={apa.start} />
      </Adegan>

      {/* 4. Euis bertanya, Ujang tetap bangga */}
      <Adegan dari={apa.start} sampai={sama.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(apa.start, sama.start, {y: 1.76, px: 640, jarak: 5, putar: -0.08}, {jarak: 4.7})} />
          <Kosan3D />
          <group position={[-0.44, 0, 0]} rotation={[0, 0.12, 0]}><Ujang ekspresi="senang" aksi="pinggang" lirik={[0.7, 0]} /><Gulungan ulur={ulur} /></group>
          <Euis posisi={[0.48, 0, 0.05]} hadap={-0.3} ekspresi="biasa" aksi="gestur" lirik={[-0.8, 0.2]} />
        </PanggungSakedap>
        <Balon teks="Tahun lalu apa?" siapa="euis" mulai={apa.start} sampai={sama.start} ekor={0.85} />
      </Adegan>

      {/* 5. lembar berikutnya, isinya sama lagi */}
      <Adegan dari={sama.start} sampai={tGelinding}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(sama.start, tGelinding, {y: 1.76, px: 500, jarak: 3.1}, {px: 330, jarak: 2.9})} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi="angkat" lirik={[0, 0.5]} />
          <group scale={[1.14, 1, 1]}><Gulungan ulur={ulur} posisi={[0, 0.4, -0.12]} jari={false} /></group>
        </PanggungSakedap>
        <Balon teks="Sama." siapa="ujang" mulai={sama.start} sampai={tLagi} />
        <Balon teks="Yang tahun lalunya lagi." siapa="ujang" mulai={tLagi} sampai={tGelinding} />
      </Adegan>

      {/* 6. gulungannya lepas; kamera mundur mengejar tahun demi tahun */}
      <Adegan dari={tGelinding} sampai={awal.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={[{t: 0, fov: 40, lihat: [0, 0.02, depan - 0.25], pos: [0.12, 1.45, depan + 1.0]}]} />
          <Kosan3D />
          <Ujang ekspresi="kaget" aksi="pinggang" bicara={[]} lirik={[0, 0.8]} />
          <Gulungan ulur={ulur} />
        </PanggungSakedap>
      </Adegan>

      {/* 7. Euis menatap ujungnya */}
      <Adegan dari={awal.start} sampai={sandal.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(awal.start, sandal.start, {y: 1.7, px: 640, jarak: 3.2, putar: -0.12}, {jarak: 2.75})} />
          <Kosan3D />
          <Euis ekspresi={[[0, 'kaget'], [awal.start + 0.5, 'capek']]} lirik={[-0.2, 0.7]} />
        </PanggungSakedap>
        <Balon teks="Yang paling awal apa?" siapa="euis" mulai={awal.start} sampai={sandal.start - 0.05} />
      </Adegan>

      {/* 8. lembar terakhir, lalu buktinya di kaki Ujang */}
      <Adegan dari={sandal.start - 0.05} sampai={tSepasang}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={[{t: sandal.start, fov: 34, lihat: [0, 0, depan + 0.02], pos: [0, 1.75, depan + 0.85]}]} />
          <Kosan3D />
          <Gulungan ulur={ulur} />
        </PanggungSakedap>
        <Balon teks="Beli sandal..." siapa="ujang" mulai={sandal.start - 0.05} sampai={tSepasang} ekor={null} atas={1090} />
      </Adegan>
      <Adegan dari={tSepasang} sampai={tenang.start - 0.1}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tSepasang, tenang.start, {y: 0.08, px: 1000, jarak: 1.5, dongak: 0.42}, {jarak: 1.32})} hentak={[tCap]} />
          <Kosan3D />
          <Ujang ekspresi="biasa" />
          <TapakGelap />
        </PanggungSakedap>
        <Balon teks="...yang sepasang." siapa="ujang" mulai={tSepasang} sampai={tenang.start - 0.1} />
        <Cap teks="BEDA SEBELAH" kena={tCap} atas={1370} />
      </Adegan>

      {/* 9. punchline: kebeli satu, warnanya beda lagi */}
      <Adegan dari={tenang.start - 0.1} sampai={beda.start - 0.05}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tenang.start - 0.1, beda.start, {y: 1.76, px: 660, jarak: 4.1, x: 0.06}, {jarak: 3.8})} hentak={[tUdah + 0.1]} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi={[[0, 'pinggang'], [tUdah - 0.15, 'angkat']]} lirik={[0, 0]} />
          {t >= tUdah ? sandalBaru : null}
          <Kilau3D mulai={tUdah + 0.12} posisi={[0.43, 1.33, 0.02]} />
        </PanggungSakedap>
        <Balon teks="Tenang." siapa="ujang" mulai={tenang.start - 0.1} sampai={tUdah} />
        <Balon teks="Udah kebeli satu!" siapa="ujang" mulai={tUdah} sampai={beda.start - 0.05} />
      </Adegan>

      {/* 10. ketiga sandalnya dalam satu bingkai: tidak ada yang sepasang */}
      <Adegan dari={beda.start - 0.05} sampai={macet.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(beda.start, macet.start, {y: 1.76, px: 520, jarak: 4.9, x: 0.06, dongak: 0.22}, {jarak: 4.7})} />
          <Kosan3D />
          <Ujang ekspresi="senang" aksi="angkat" lirik={[0, 0.7]} />
          {sandalBaru}
          <TapakGelap />
          <Lingkar3D mulai={tBeda} posisi={[-0.103, 0.165, 0.3]} r={[0.099, 0.1]} />
          <Lingkar3D mulai={tBeda + 0.22} posisi={[0.107, 0.165, 0.3]} r={[0.099, 0.1]} />
          <Lingkar3D mulai={tBeda + 0.44} posisi={[0.415, 1.36, 0.24]} r={[0.155, 0.23]} />
        </PanggungSakedap>
        <Balon teks="Itu beda lagi, Jang." siapa="euis" mulai={beda.start - 0.05} sampai={macet.start} ekor={null} />
      </Adegan>

      {/* 11. ajakan */}
      <Adegan dari={macet.start} sampai={akhir}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(macet.start, data.durasi, {y: 1.76, px: 880, jarak: 5.9, x: 0.03}, {jarak: 5.7})} />
          <Kosan3D />
          <group position={[-0.44, 0, 0]} rotation={[0, 0.1, 0]}><Ujang ekspresi="senang" aksi="angkat" lirik={[0.2, 0]} />{sandalBaru}</group>
          <Euis posisi={[0.5, 0, 0.05]} hadap={-0.1} ekspresi="capek" aksi={[[0, 'tepok'], [macet.start + 1.1, 'diam']]} lirik={[0, 0.1]} />
        </PanggungSakedap>
        <KartuIkuti mulai={macet.start - 0.1} judul="Macet dari tahun berapa?" y={530} />
      </Adegan>
    </AbsoluteFill>
  );
};
