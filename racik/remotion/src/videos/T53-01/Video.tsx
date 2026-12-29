// T53-01: kepanjangan josjis. Resep kinetik-tebal, gaya kiceup-flat, 3D.
// Benang gambarnya: kubus huruf J-O-S-J-I-S yang dibuka jadi kepanjangan, dan tali jemuran EUIS yang makin kosong.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, Ucapan, VideoData, WARNA, goyang, lerp, masuk, pop, useData, useDetik, waktuKata} from '../../kit';
import {Euis3D, Gang3D, Kamera3D, Kata3D, Konfeti3D, Kosan3D, MangGalon3D, PanggungSakedap, Ujang3D} from '../../kit3d';
import {Frasa} from './Alat';
import {Cipratan3D, Cucian3D, Ember3D, Jemuran, Jepit3D, MejaHuruf, Studio, TINGGI_EMBER, Tali3D, bidik, maju} from './Alat3D';

/** Puncak kepala (termasuk jambul, cepol, tutup galon) dalam satuan dunia. */
const PUNCAK = {ujang: 1.78, euis: 1.72, galon: 1.22};
const TALI_KOSONG: Jemuran[] = ['kosong', 'papan', 'kosong', 'kosong'];

/** Ucapan ke-n (mulai 0) milik tokoh; '' = narator. */
const ucapan = (data: VideoData, tokoh: string, n: number): Ucapan => {
  const u = (data.ucapan ?? []).filter((x) => x.tokoh === tokoh)[n];
  if (!u) throw new Error(`Ucapan ke-${n + 1} dari "${tokoh || 'narator'}" tidak ada di narasi.`);
  return u;
};

/** Detik tiap kata, berjarak paling sedikit `jarak` supaya kata yang diucapkan cepat tetap sempat terbaca. */
const berjarak = (data: VideoData, kata: string[], mulai: number, jarak = 0.3): number[] => {
  const hasil: number[] = [];
  let cari = mulai;
  for (const k of kata) {
    const w = waktuKata(data, k, cari);
    hasil.push(hasil.length ? Math.max(w, hasil[hasil.length - 1] + jarak) : w);
    cari = w + 0.02;
  }
  return hasil;
};

/** Enam kata bergantian di layar, satu kata satu hentakan. */
const KataBergilir: React.FC<{kata: string[]; buka: number[]; sampai: number; sorot?: number[]}> = ({kata, buka, sampai, sorot = []}) => (
  <>
    {kata.map((k, i) => (
      <Adegan key={k} dari={buka[i]} sampai={buka[i + 1] ?? sampai}>
        <Frasa baris={[k]} mulai={[buka[i]]} maks={sorot.includes(i) ? 190 : 230} sorot={sorot.includes(i) ? 0 : -1} />
      </Adegan>
    ))}
  </>
);

/** Mang Galon membuka enam kata: J, O, S masing-masing satu bidikan, lalu J-I-S beruntun. Airnya naik setingkat per kata. */
const KepanjanganGalon: React.FC<{buka: number[]; sampai: number}> = ({buka, sampai}) => {
  const t = useDetik();
  const air = 0.2 + (0.78 * buka.reduce((a, b) => a + masuk(t, b, 0.35), 0)) / buka.length;
  const potong = [buka[0], buka[1], buka[2], buka[3], sampai];
  const i = Math.max(0, potong.slice(0, 4).filter((b) => t >= b).length - 1);
  const sudut = [
    {jarak: 4.3, dongak: 0.05}, {jarak: 4.7, dongak: 0.16}, {jarak: 4.3, dongak: -0.08}, {jarak: 4.4, dongak: 0.1},
  ][i];
  return (
    <>
      <Studio latar={['langit', 'hijau', 'ungu', 'merah'][i]} sinar={i % 2 === 1} kunci={maju(potong[i], potong[i + 1], {atas: PUNCAK.galon, px: 620, ...sudut})}>
        <MangGalon3D posisi={[0, 0, 0]} hadap={[0.18, -0.25, 0.1, -0.1][i]} ekspresi="senang" aksi={[[0, 'diam'], [buka[3], 'condong']]} air={air} />
        <MejaHuruf tinggi={0.19} buka={buka} />
      </Studio>
      <KataBergilir kata={['JERNIH', 'ORISINAL', 'SEGAR', 'JANGAN', 'ISI', 'SEMBARANGAN']} buka={buka} sampai={sampai} />
    </>
  );
};

/** Ujang membuka enam kata versinya di depan jemuran Euis; tiap kata jemurannya makin habis. */
const ISI_TALI: Jemuran[][] = [
  ['kaos', 'papan', 'handuk', 'celana'],
  ['kaos', 'papan', 'handuk', 'celana'],
  ['kosong', 'papan', 'handuk', 'celana'],
  ['kosong', 'papan', 'kosong', 'celana'],
  ['kosong', 'papan', 'kosong', 'celana'],
];
const Pengakuan: React.FC<{buka: number[]; sampai: number}> = ({buka, sampai}) => {
  const t = useDetik();
  const i = Math.max(0, buka.filter((b) => t >= b).length - 1);
  const kunci =
    i < 2 ? maju(buka[0], buka[2], {atas: PUNCAK.ujang, px: 640, jarak: 5.5, putar: -0.08})
      : i < 4 ? maju(buka[2], buka[4], {atas: PUNCAK.ujang, px: 640, jarak: 4.8, putar: 0.14, dongak: 0.05})
        : maju(buka[4], buka[5], {atas: PUNCAK.ujang, px: 640, jarak: 4.7, x: 0.4});
  return (
    <>
      <Adegan dari={buka[0]} sampai={buka[5]}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={kunci} />
          <Gang3D suasana="siang" bendera={false} />
          <Tali3D isi={ISI_TALI[Math.min(i, 4)]} papanBesar={i === 1 ? 1 + 0.4 * Math.min(1.2, pop(t, buka[1])) : 1} bidikMulai={i >= 4 ? buka[4] : undefined} />
          <Ujang3D
            posisi={[i < 2 ? 0 : i < 4 ? lerp(-0.22, 0.1, masuk(t, buka[2], 0.7)) : 0, 0, 0]} hadap={i < 2 ? 0.05 : i < 4 ? 0.3 : 0.15} ekspresi="senang"
            aksi={[[0, 'pinggang'], [buka[1], 'jempol'], [buka[2], 'jalan'], [buka[3], 'jempol'], [buka[4] - 0.2, 'tunjuk']]}
            lirik={i === 1 ? [-0.8, -0.5] : i === 4 ? [0.9, -0.5] : [0.1, 0]}
          />
          <MejaHuruf tinggi={0.5} posisi={[i >= 4 ? 0.38 : 0, 0, 0.75]} buka={buka} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={buka[5]} sampai={sampai}>
        <Studio latar="ungu" sinar kunci={maju(buka[5], sampai, {atas: PUNCAK.ujang, px: 640, jarak: 4.7, dongak: -0.05})}>
          <Ujang3D ekspresi="senang" aksi="angkat" />
          {/* cucian di kedua tangan: titiknya sama dengan gerak tangan aksi `angkat` */}
          <group position={[-0.42 + goyang(t, 0.022, 3.4), 1.07 - goyang(t, 0.026, 2.9, 0.2), 0.12]} rotation={[0, 0, goyang(t, 0.14, 1.6)]}><Cucian3D jenis="kaos" /></group>
          <group position={[0.42 + goyang(t, 0.022, 3.1, 0.5), 1.07 - goyang(t, 0.026, 3.3), 0.12]} rotation={[0, 0, goyang(t, 0.14, 1.6, 0.4)]}><Cucian3D jenis="celana" /></group>
          <MejaHuruf tinggi={0.42} posisi={[0, 0, 0.75]} buka={buka} />
        </Studio>
      </Adegan>
      <KataBergilir kata={['JEMURAN', 'ORANG', 'SELALU', 'JADI', 'INCARAN', 'SAYA']} buka={buka} sampai={sampai} sorot={[4, 5]} />
    </>
  );
};

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();

  const tanya = ucapan(data, 'galon', 0);
  const nggakTahu = ucapan(data, 'ujang', 0);
  const jawab = ucapan(data, 'galon', 1);
  const euis = ucapan(data, 'euis', 0);
  const ada = ucapan(data, 'ujang', 1);
  const yakin = ucapan(data, 'ujang', 2);
  const aku = ucapan(data, 'ujang', 3);
  const josjis = ucapan(data, 'ujang', 4);
  const ajak = ucapan(data, '', 0);

  const tPanjang = waktuKata(data, 'kepanjangannya', tanya.start);
  const tApa = waktuKata(data, 'apa', nggakTahu.start);
  const bukaGalon = berjarak(data, ['jernih', 'orisinal', 'segar', 'jangan', 'isi', 'sembarangan'], jawab.start);
  const tMuncrat = Math.max(jawab.end, bukaGalon[5] + 0.5);
  const tPujian = waktuKata(data, 'pujian', euis.start);
  const tDari = waktuKata(data, 'dari', tPujian);
  const tJos = waktuKata(data, 'jos', tDari);
  const tNggak = waktuKata(data, 'nggak', tJos);
  const tSaya = waktuKata(data, 'saya', yakin.start);
  const bukaUjang = berjarak(data, ['jemuran', 'orang', 'selalu', 'jadi', 'incaran', 'saya'], aku.start);
  // jeda sunyi: Euis menoleh sebelum "Josjis!", lalu jepitan kosong dan tatapannya sesudahnya
  const tNoleh = Math.min(josjis.start - 0.4, Math.max(aku.end + 0.05, bukaUjang[5] + 0.4));
  const tJepit = Math.max(josjis.start + 0.5, josjis.end - 0.2);
  const tTatap = (tJepit + ajak.start) / 2;
  const tAwas = waktuKata(data, 'awas', ajak.start);

  const dorong = masuk(t, ada.start, 0.4);
  const noleh = masuk(t, tNoleh + 0.15, 0.45);
  const lari = Math.max(0, t - tAwas);

  return (
    <AbsoluteFill>
      {/* 1. hook: JOSJIS raksasa sudah utuh di frame 0 */}
      <Adegan dari={0} sampai={tPanjang}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={[bidik(0, {atas: PUNCAK.ujang, px: 710, jarak: 5.6, putar: -0.05}), bidik(tPanjang, {atas: PUNCAK.ujang, px: 710, jarak: 5.35, putar: 0.05})]} />
          <Gang3D suasana="siang" bendera={false} />
          <Tali3D isi={TALI_KOSONG} z={-0.9} papanX={0} />
          <Ujang3D posisi={[-0.62, 0, -0.2]} hadap={0.25} ekspresi="senang" aksi="pinggang" lirik={[0.7, 0.1]} />
          <Euis3D posisi={[0.62, 0, -0.2]} hadap={-0.25} ekspresi="capek" lirik={[-0.7, 0.1]} />
          <MangGalon3D posisi={[0, 0, 0.5]} skala={0.88} ekspresi="senang" />
          <Kata3D teks="JOSJIS" posisi={[-0.05, 2.32, 0]} mulai={-2} ukuran={0.52} maksLebar={1.36} warna={WARNA.kuning} sisi={WARNA.merah} />
        </PanggungSakedap>
        <Frasa baris={['ADA KEPANJANGANNYA?']} mulai={[-1]} atas={578} />
      </Adegan>
      <Adegan dari={tPanjang} sampai={nggakTahu.start}>
        <Studio latar="merah" sinar kunci={maju(tPanjang, nggakTahu.start, {atas: PUNCAK.galon, px: 560, jarak: 4.1, putar: 0.12, dongak: 0.08})}>
          <MangGalon3D hadap={-0.15} ekspresi="senang" aksi="lompat" lirik={[0.1, 0.5]} />
          <MejaHuruf tinggi={0.25} mulai={tPanjang} />
        </Studio>
        <Frasa baris={['KEPANJANGANNYA?']} mulai={[tPanjang]} />
      </Adegan>

      {/* 2. Ujang tidak tahu, Mang Galon membuka enam huruf */}
      <Adegan dari={nggakTahu.start} sampai={bukaGalon[0]}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={maju(nggakTahu.start, bukaGalon[0], {atas: PUNCAK.ujang, px: 700, jarak: 3.1, putar: 0.22})} />
          <Gang3D suasana="siang" />
          <Ujang3D hadap={0.12} ekspresi={[[0, 'biasa'], [tApa, 'senang']]} aksi="gestur" lirik={t < tApa ? [0.2, -0.7] : [0.6, 0.2]} />
        </PanggungSakedap>
        <Frasa baris={['NGGAK TAHU.', 'APA TUH?']} mulai={[nggakTahu.start, tApa]} sorot={1} />
      </Adegan>
      <Adegan dari={bukaGalon[0]} sampai={tMuncrat}>
        <KepanjanganGalon buka={bukaGalon} sampai={tMuncrat} />
      </Adegan>
      <Adegan dari={tMuncrat} sampai={euis.start}>
        <Studio latar="kuning" sinar kunci={maju(tMuncrat, euis.start, {atas: PUNCAK.galon, px: 640, jarak: 3, dongak: 0.06})}>
          <MangGalon3D ekspresi={[[0, 'senang'], [tMuncrat + 0.06, 'kaget']]} aksi="lompat" air={1} />
          <Cipratan3D mulai={tMuncrat + 0.08} y={1.2} />
        </Studio>
      </Adegan>

      {/* 3. Euis meluruskan */}
      <Adegan dari={euis.start} sampai={tPujian}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={maju(euis.start, tPujian, {atas: PUNCAK.euis, px: 580, jarak: 4.2, putar: -0.12})} />
          <Kosan3D />
          <Euis3D posisi={[0.24, 0, 0]} hadap={-0.2} ekspresi="biasa" aksi="tunjuk" lirik={[-0.6, 0.3]} />
          <MangGalon3D posisi={[-0.36, 0, 0.15]} skala={0.55} hadap={0.25} ekspresi={[[0, 'kaget'], [euis.start + 0.15, 'capek']]} lirik={[0.6, -0.4]} />
        </PanggungSakedap>
        <Frasa baris={['ITU CUMA']} mulai={[euis.start]} />
      </Adegan>
      <Adegan dari={tPujian} sampai={tDari}>
        <Studio latar="hijau" sinar kunci={maju(tPujian, tDari, {atas: PUNCAK.euis, px: 620, jarak: 3.3, x: -0.08, putar: 0.1})}>
          <Euis3D ekspresi="biasa" aksi="jempol" />
          <Konfeti3D mulai={tPujian - 2} lebar={2.4} />
        </Studio>
        <Frasa baris={['PUJIAN,']} mulai={[tPujian]} sorot={0} maks={200} />
      </Adegan>
      <Adegan dari={tDari} sampai={tNggak}>
        <Studio latar="ungu" kunci={maju(tDari, tNggak, {atas: PUNCAK.euis, px: 520, jarak: 4.4, putar: -0.1, dongak: 0.06})}>
          <Euis3D ekspresi="biasa" aksi="gestur" lirik={[lerp(-0.5, 0.5, masuk(t, tJos + 0.2, 0.5)), 0.7]} />
          <MejaHuruf tinggi={0.55} mulai={tDari} kuning={3} panjang={tJos + 0.2} />
        </Studio>
        <Frasa baris={['DARI KATA JOS.']} mulai={[tDari]} />
      </Adegan>
      <Adegan dari={tNggak} sampai={ada.start}>
        <Studio latar="merah" kunci={maju(tNggak, ada.start, {atas: PUNCAK.euis, px: 660, jarak: 4.6, putar: 0.12, dongak: 0.12})}>
          <Euis3D ekspresi="capek" aksi="pinggang" lirik={[0, 0.6]} />
          <MejaHuruf tinggi={0.62} kuning={6} jatuh={tNggak + 0.35} />
        </Studio>
        <Frasa baris={['NGGAK ADA', 'KEPANJANGANNYA.']} mulai={[tNggak, tNggak + 0.12]} sorot={0} maks={140} />
      </Adegan>

      {/* 4. Ujang ngotot */}
      <Adegan dari={ada.start} sampai={yakin.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={maju(ada.start, yakin.start, {atas: PUNCAK.ujang, px: 610, jarak: 3.4, putar: -0.2})} />
          <Gang3D suasana="siang" />
          <Euis3D posisi={[lerp(0, -1.3, dorong), 0, 0]} hadap={0.3} ekspresi="kaget" lirik={[1, 0]} />
          <Ujang3D posisi={[lerp(1.3, 0, dorong), 0, 0]} hadap={lerp(-0.7, 0, dorong)} ekspresi="senang" aksi="pinggang" />
        </PanggungSakedap>
        <Frasa baris={['ADA.']} mulai={[ada.start]} sorot={0} maks={200} />
      </Adegan>
      <Adegan dari={yakin.start} sampai={bukaUjang[0]}>
        <Studio latar="ungu" sinar kunci={maju(yakin.start, bukaUjang[0], {atas: PUNCAK.ujang + TINGGI_EMBER, px: 650, jarak: 5.4, putar: 0.12, dongak: -0.08})}>
          <Ember3D />
          <Ujang3D posisi={[0, TINGGI_EMBER + 0.14 * (1 - masuk(t, yakin.start, 0.18)), 0]} ekspresi="senang" aksi="pinggang" />
        </Studio>
        <Frasa baris={['TENANG,', 'SAYA YAKIN.']} mulai={[yakin.start, tSaya]} sorot={1} maks={140} />
      </Adegan>

      {/* 5. pengakuan */}
      <Adegan dari={bukaUjang[0]} sampai={tNoleh}>
        <Pengakuan buka={bukaUjang} sampai={tNoleh} />
      </Adegan>
      {/* wajah Euis memenuhi layar, tanpa teks: ia menoleh ke talinya */}
      <Adegan dari={tNoleh} sampai={josjis.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={[bidik(tNoleh, {atas: 1.18, px: 900, jarak: 1.75, z: 0.2}), bidik(josjis.start, {atas: 1.18, px: 900, jarak: 1.5, z: 0.2})]} />
          <Gang3D suasana="senja" bendera={false} />
          <Tali3D isi={TALI_KOSONG} y={1.75} />
          <Euis3D hadap={lerp(0.2, -0.35, noleh)} ekspresi="biasa" lirik={[lerp(0.6, -0.8, noleh), lerp(0.1, -0.7, noleh)]} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={josjis.start} sampai={tJepit}>
        <Studio latar="hijau" sinar kunci={maju(josjis.start, tJepit, {atas: PUNCAK.ujang, px: 660, jarak: 3.5, dongak: -0.04})}>
          <Ujang3D ekspresi="senang" aksi="angkat" />
          <Kata3D teks="JOSJIS!" posisi={[-0.03, 2.03, 0]} mulai={josjis.start} ukuran={0.3} maksLebar={0.86} warna={WARNA.kuning} sisi={WARNA.merah} />
          <Konfeti3D mulai={josjis.start - 1.5} lebar={2.4} />
        </Studio>
      </Adegan>

      {/* 6. sunyi: jepitan kosong, lalu tatapan Euis */}
      <Adegan dari={tJepit} sampai={tTatap}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={[bidik(tJepit, {atas: 1.86, px: 760, jarak: 3.6, x: -0.08, z: -0.7}), bidik(tTatap, {atas: 1.86, px: 760, jarak: 3.2, x: 0.05, z: -0.7})]} />
          <Gang3D suasana="siang" bendera={false} />
          <Tali3D isi={TALI_KOSONG} ayun={0.16} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={tTatap} sampai={ajak.start}>
        <Studio latar="merah" kunci={[bidik(tTatap, {atas: PUNCAK.euis, px: 520, jarak: 4}), bidik(ajak.start, {atas: PUNCAK.euis, px: 520, jarak: 3.7})]}>
          <Euis3D posisi={[-0.3, 0, 0.2]} hadap={0.45} ekspresi="marah" lirik={[1, 0]} />
          <Ujang3D posisi={[0.38, 0, -0.35]} hadap={-0.15} ekspresi={[[0, 'senang'], [tTatap + 0.18, 'kaget']]} aksi="angkat" lirik={[-1, 0]} />
        </Studio>
      </Adegan>

      {/* 7. ajakan */}
      <Adegan dari={ajak.start} sampai={tAwas}>
        <Studio latar="langit" sinar kunci={maju(ajak.start, tAwas, {atas: PUNCAK.galon, px: 640, jarak: 4.1, putar: -0.1, dongak: 0.06})}>
          <MangGalon3D posisi={[lerp(1.4, 0.08, Math.min(1.05, pop(t, ajak.start + 0.1))), 0, 0]} hadap={-0.2} ekspresi="senang" aksi="condong" lirik={[-0.2, 0.2]} />
          <MejaHuruf tinggi={0.25} mulai={ajak.start} />
        </Studio>
        <Frasa baris={['KEPANJANGAN JOSJIS', 'VERSIMU APA?']} mulai={[ajak.start, ajak.start + 0.12]} sorot={1} maks={110} />
      </Adegan>
      {/* Ujang kabur, Euis mengejar sambil mengacungkan satu jepitan */}
      <Adegan dari={tAwas} sampai={data.durasi + 1}>
        <Studio latar="putih" kunci={[bidik(tAwas, {atas: PUNCAK.ujang, px: 1170, jarak: 11}), bidik(data.durasi, {atas: PUNCAK.ujang, px: 1170, jarak: 10.4, x: 0.1})]}>
          <Ujang3D posisi={[-0.05 + lari * 0.32, 0, 0]} hadap={0.9} ekspresi="kaget" aksi="jalan" lirik={[-0.9, 0]} />
          <group position={[-1.1 + lari * 0.32, Math.abs(goyang(t, 0.07, 1.6)), 0]} rotation={[0, 0.25, 0]}>
            <Euis3D ekspresi="marah" aksi="angkat" lirik={[0.5, 0]} />
            <Jepit3D posisi={[-0.44 + goyang(t, 0.022, 3.4, 0.4), 1.22 - goyang(t, 0.026, 2.9, 0.6), 0.12]} rotasi={[0, 0, goyang(t, 0.25, 2.4)]} skala={2.4} />
          </group>
        </Studio>
        <Frasa baris={['AWAS', 'KETAHUAN.']} mulai={[tAwas, tAwas + 0.12]} sorot={1} warnaSorot="merah" warnaDasar="kuning" maks={130} />
        <KartuIkuti mulai={tAwas + 0.35} judul="Tulis versimu!" y={870} />
      </Adegan>
    </AbsoluteFill>
  );
};
