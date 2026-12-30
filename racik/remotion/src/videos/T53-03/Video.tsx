// T53-03 (lore): karcis parkir Ujang bertanggal besok, alamatnya kamar pojok. Jejak bannya cuma masuk, tetapi karcisnya dicap SUDAH KELUAR.
// Misterinya sengaja tidak dijawab. Penghuni kamar pojok tidak disebut namanya (tokohnya belum aktif di kanon).
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, CaptionKata, KartuIkuti, lerp, masuk, useData, useDetik, waktuKata} from '../../kit';
import {BidikMaket, Euis3D, Kamera3D, MangGalon3D, PanggungSakedap, Ujang3D, V3, bidikMaket} from '../../kit3d';
import {JejakBan, JejakKaki, KALENDER, Kalender, Karcis, Lorong, halus} from './Benda';

const LATAR = '#1B1440';
type Lirik = [number, number];

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const [, tanggal, markir, alamat, mang, sumpah, jejak, keluar, tanya] = data.ucapan ?? [];
  const tIni = waktuKata(data, 'ini', tanggal.start) - 0.08, tSobek = sumpah.end + 1.05, tBan = sumpah.end + 2, tBanSampai = jejak.start - 0.55;
  const tCap = jejak.end + 1.05, tPadam = keluar.end + 0.25, tLangkah = keluar.end + 1.25;
  const akhir = data.durasi + 1;

  const kedip = t > tSobek && t < tPadam + 1 && Math.sin(t * 31) + Math.sin(t * 13.7) > 1.25 ? 0.15 : 1;
  const mati = (i: number) => (t > tPadam + (2 - i) * 0.32 ? 0 : 1);
  const lampu: [number, number, number] = [mati(0), mati(1), mati(2) * kedip];
  const gelap = 0.22 * masuk(t, tSobek + 0.1, 0.5) + 0.13 * (3 - mati(0) - mati(1) - mati(2));

  const lorong = <><Lorong lampu={lampu} /><Kalender sobek={tSobek} />{t > tBan ? <JejakBan maju={lerp(0.17, 1, halus((t - tBan) / (tBanSampai - tBan)))} /> : null}</>;
  const ujang = (p: V3, ekspresi: React.ComponentProps<typeof Ujang3D>['ekspresi'], lirik: Lirik) => (
    <group position={p}><Ujang3D proporsi="ramping" ekspresi={ekspresi} aksi="angkat" lirik={lirik} /><Karcis cap={tCap} /></group>
  );
  const euis = (p: V3, ekspresi: React.ComponentProps<typeof Euis3D>['ekspresi'], lirik: Lirik, hadap = 0.25, aksi: React.ComponentProps<typeof Euis3D>['aksi'] = 'diam') => <Euis3D proporsi="ramping" posisi={p} hadap={hadap} ekspresi={ekspresi} aksi={aksi} lirik={lirik} />;
  const U1: V3 = [-0.2, 0, 0.6], U2: V3 = [-0.2, 0, -3.7];
  const dekatKarcis = (u: V3, y = 1.47): BidikMaket => ({pusat: [u[0] + 0.42, y, u[2] + 0.1], px: 720, jarak: 1.9, putar: -0.1, dongak: 0.02});
  const bidikKalender = [{t: tanggal.start, pos: [1.1, 1.58, 0.02] as V3, lihat: [KALENDER[0], 1.4, KALENDER[2]] as V3, fov: 34}, {t: tanggal.end, pos: [0.9, 1.58, 0] as V3, lihat: [KALENDER[0], 1.42, KALENDER[2]] as V3, fov: 34}];

  return (
    <AbsoluteFill style={{background: LATAR}}>
      {/* 1. karcis */}
      <Adegan dari={0} sampai={tanggal.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(0, tanggal.start, {pusat: [0.03, 1.22, 0.65], px: 800, jarak: 3.5, putar: -0.06, dongak: 0.04}, {jarak: 3.1})} />
          {lorong}{ujang(U1, 'kaget', [0.5, 0])}
        </PanggungSakedap>
      </Adegan>
      {/* 2. masuk tanggal dua, sekarang baru tanggal satu */}
      <Adegan dari={tanggal.start - 0.08} sampai={tIni}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(tanggal.start, tIni, dekatKarcis(U1), {jarak: 1.65})} />
          {lorong}{ujang(U1, 'kaget', [0.6, 0.2])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={tIni} sampai={markir.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={LATAR}><Kamera3D kunci={bidikKalender} />{lorong}</PanggungSakedap>
      </Adegan>
      <Adegan dari={markir.start - 0.08} sampai={alamat.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(markir.start, alamat.start, {pusat: [-0.1, 1.05, 0.55], px: 780, jarak: 5.1, putar: 0.03, dongak: 0.06})} />
          {lorong}{ujang([0.1, 0, 0.6], 'kaget', [-0.6, 0])}{euis([-0.74, 0, 0.5], 'biasa', [0.7, 0.1])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={alamat.start - 0.08} sampai={alamat.end + 0.12}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(alamat.start, alamat.end, dekatKarcis(U1, 1.36), {jarak: 1.45})} />
          {lorong}{ujang(U1, 'kaget', [0.6, 0.2])}
        </PanggungSakedap>
      </Adegan>
      {/* 3. menoleh ke kamar pojok */}
      <Adegan dari={alamat.end + 0.12} sampai={mang.start - 0.1}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={[{t: alamat.end + 0.1, pos: [0.05, 1.35, 2.9], lihat: [0, 0.98, -6], fov: 34}, {t: mang.start, pos: [0, 1.3, 1.5], lihat: [0, 1, -6], fov: 34}]} />
          {lorong}<Ujang3D proporsi="ramping" posisi={[-0.5, 0, -1.3]} hadap={Math.PI} ekspresi="kaget" />{euis([0.5, 0, -1.3], 'biasa', [0, 0], Math.PI)}
        </PanggungSakedap>
      </Adegan>
      {/* 4. Mang Galon: airnya melonjak sebelum ia menjawab */}
      <Adegan dari={mang.start - 0.1} sampai={mang.end + 0.35}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(mang.start, mang.end, {pusat: [0, 0.8, -4.3], px: 740, jarak: 4.6, putar: 0, dongak: 0.08})} />
          {lorong}<Ujang3D proporsi="ramping" posisi={[-0.46, 0, -4.3]} hadap={0.55} ekspresi="biasa" lirik={[0.8, 0.4]} /><MangGalon3D posisi={[0.42, 0, -4.3]} hadap={-0.3} skala={0.86} ekspresi={[[0, 'senang'], [mang.end + 0.1, 'kaget']]} lirik={[-0.5, -0.3]} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={mang.end + 0.35} sampai={sumpah.end + 0.55}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(mang.end + 0.3, sumpah.end, {pusat: [0.42, 0.6, -4.2], px: 760, jarak: 3.6, putar: -0.12, dongak: 0.06}, {jarak: 3.1})} />
          {lorong}<MangGalon3D posisi={[0.42, 0, -4.3]} hadap={-0.1} skala={0.86} ekspresi={[[0, 'kaget'], [sumpah.start - 0.15, 'biasa']]} lirik={t < sumpah.start - 0.5 ? [-0.9, 0] : t > sumpah.end + 0.05 ? [-0.9, 0] : [0, 0]} />
        </PanggungSakedap>
      </Adegan>
      {/* 5. besok malam: kalender berganti, jejak ban merambat */}
      <Adegan dari={sumpah.end + 0.55} sampai={tBan - 0.05}>
        <PanggungSakedap suasana="malam" latar={LATAR}><Kamera3D kunci={bidikKalender} />{lorong}</PanggungSakedap>
      </Adegan>
      <Adegan dari={tBan - 0.05} sampai={jejak.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={[{t: tBan, pos: [0.1, 1.15, 6.4], lihat: [0, 0.35, 2.6], fov: 34}, {t: tBanSampai, pos: [0.1, 1.05, -2.4], lihat: [0, 0.62, -6], fov: 34}]} />
          {lorong}
        </PanggungSakedap>
      </Adegan>
      {/* 6. jejaknya cuma masuk */}
      <Adegan dari={jejak.start - 0.08} sampai={waktuKata(data, 'jejaknya', jejak.start) - 0.05}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(jejak.start, jejak.end, {pusat: [-0.1, 1.08, -3.7], px: 780, jarak: 5.1, putar: 0.02, dongak: 0.06})} />
          {lorong}{ujang([0.1, 0, -3.7], 'kaget', [-0.6, 0.2])}{euis([-0.74, 0, -3.8], 'kaget', [0.7, 0.1])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={waktuKata(data, 'jejaknya', jejak.start) - 0.05} sampai={jejak.end + 0.2}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(jejak.start, jejak.end, {pusat: [0, 0.2, -5.8], px: 850, jarak: 2.9, putar: 0.3, dongak: 0.38}, {jarak: 2.5})} />
          {lorong}
        </PanggungSakedap>
      </Adegan>
      {/* 7. cap */}
      <Adegan dari={jejak.end + 0.2} sampai={keluar.start - 0.1}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(jejak.end + 0.2, keluar.start, dekatKarcis(U2), {jarak: 1.75})} hentak={[tCap]} />
          {lorong}{ujang(U2, 'kaget', [0.6, 0.2])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={keluar.start - 0.1} sampai={keluar.end + 0.12}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(keluar.start, keluar.end, {pusat: [0.03, 1.22, -3.65], px: 800, jarak: 3.4, putar: -0.06, dongak: 0.03}, {jarak: 2.9})} />
          {lorong}{ujang(U2, 'kaget', [0, 0])}
        </PanggungSakedap>
      </Adegan>
      {/* 8. lampu padam satu per satu, lalu ada jejak kaki yang keluar */}
      <Adegan dari={keluar.end + 0.12} sampai={akhir}>
        <PanggungSakedap suasana="malam" latar={LATAR}>
          <Kamera3D kunci={bidikMaket(keluar.end, data.durasi, {pusat: [0, 0.75, -2], px: 1090, jarak: 7.4, putar: 0, dongak: 0.2}, {jarak: 7})} />
          {lorong}<JejakKaki mulai={tLangkah} jeda={0.27} banyak={8} />
          <Ujang3D proporsi="ramping" posisi={[-0.8, 0, -1.9]} hadap={0.3} ekspresi="kaget" lirik={[0.5, 0.9]} />{euis([0.82, 0, -1.9], [[0, 'kaget'], [tanya.start - 0.1, 'biasa']], t < tanya.start - 0.1 ? [-0.5, 0.9] : [0, 0], -0.15)}
        </PanggungSakedap>
      </Adegan>

      <AbsoluteFill style={{background: '#0A1040', opacity: lerp(0, 1, gelap), mixBlendMode: 'multiply'}} />
      {t < tanya.start - 0.08 ? <CaptionKata kata={data.kata} ucapan={data.ucapan} posisi={1190} maksKata={3} ukuran={104} /> : null}
      <KartuIkuti mulai={tanya.start - 0.05} judul="Yang keluar siapa?" y={400} />
    </AbsoluteFill>
  );
};
