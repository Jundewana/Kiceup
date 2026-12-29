// T53-01: kepanjangan josjis. Resep kinetik-tebal, gaya kiceup-flat, 2D.
// Benang gambarnya: huruf J-O-S-J-I-S yang dibuka jadi kepanjangan, dan tali jemuran EUIS yang makin kosong.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {
  Adegan, Euis, IkonBebas, Kamera, KartuIkuti, Latar, MangGalon, Ujang, Ucapan, VideoData, ZONA, gayaHuruf, goyang, lerp, masuk, pop, useData, useDetik, waktuKata, warna,
} from '../../kit';
import {BilahJatuh, Cucian, DeretHuruf, Ember, Frasa, JepitBebas, Jemuran, JosMemanjang, Menara, Tali} from './Alat';

const LANTAI = 1535;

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

const ke = (buka: number[], t: number) => Math.max(0, buka.filter((b) => t >= b).length - 1);

/** Hook: JOSJIS raksasa, utuh sejak frame 0; hurufnya melompat bergantian. */
const JudulHook: React.FC<{teks: string}> = ({teks}) => {
  const t = useDetik();
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: ZONA.atas + 14, display: 'flex'}}>
      {teks.split('').map((h, i) => (
        <span key={i} style={{...gayaHuruf(256, warna(i < 3 ? 'kuning' : 'putih')), display: 'inline-block', transform: `translateY(${-26 * Math.max(0, Math.sin((t * 1.5 - i * 0.12) * Math.PI * 2)) * masuk(t, 0.05, 0.3)}px)`}}>
          {h}
        </span>
      ))}
    </div>
  );
};

/** Mang Galon membuka enam kata; airnya naik setingkat per kata. */
const LATAR_GALON = ['langit', 'hijau', 'ungu', 'merah', 'merah', 'unguMuda'];
const KepanjanganGalon: React.FC<{buka: number[]; sampai: number}> = ({buka, sampai}) => {
  const t = useDetik();
  const air = 0.2 + (0.78 * buka.reduce((a, b) => a + masuk(t, b, 0.35), 0)) / buka.length;
  return (
    <>
      <Latar warna={LATAR_GALON[ke(buka, t)]} pola="titik" />
      <Kamera dari={buka[0]} sampai={sampai} zoom={[1, 1]} hentak={buka} fokus={[0.4, 0.5]}>
        <MangGalon x={620} y={LANTAI} ukuran={600} ekspresi="senang" aksi={[[0, 'diam'], [buka[3], 'condong']]} air={air} />
        <Menara mulai={buka[0] - 1} baris={['JERNIH', 'ORISINAL', 'SEGAR', 'JANGAN', 'ISI', 'SEMBARANGAN']} buka={buka} />
      </Kamera>
    </>
  );
};

/** Ujang membuka enam kata versinya: tiap kata satu layar, jemurannya makin habis. */
const LATAR_UJANG = ['langit', 'merah', 'hijau', 'hijau', 'langit', 'ungu'];
const ISI_TALI: Jemuran[][] = [
  ['kaos', 'papan', 'handuk', 'celana'],
  ['kaos', 'papan', 'handuk', 'celana'],
  ['kosong', 'papan', 'handuk', 'celana'],
  ['kosong', 'papan', 'kosong', 'celana'],
  ['kosong', 'papan', 'kosong', 'celana'],
  ['kosong', 'papan', 'kosong', 'kosong'],
];
const Pengakuan: React.FC<{buka: number[]; sampai: number}> = ({buka, sampai}) => {
  const t = useDetik();
  const i = ke(buka, t);
  const x = [540, 780, lerp(300, 620, masuk(t, buka[2], 0.6)), 660, 480, 640][i];
  const besar = i === 5 ? 700 : 540;
  const s = besar / 1800;
  const tanganY = LANTAI - (1800 - 740) * s;
  return (
    <>
      <Latar warna={LATAR_UJANG[i]} pola={i === 5 ? 'sinar' : 'titik'} />
      <Kamera dari={buka[0]} sampai={sampai} zoom={[1, 1]} hentak={buka}>
        <Tali isi={ISI_TALI[i]} y={730} papanBesar={i === 1 ? 1 + 0.5 * Math.min(1.2, pop(t, buka[1])) : 1} bidik={i === 4 ? buka[4] : undefined} />
        <Ujang
          x={x} y={LANTAI} ukuran={besar} ekspresi="senang"
          aksi={[[0, 'pinggang'], [buka[1], 'jempol'], [buka[2], 'jalan'], [buka[3], 'jempol'], [buka[4], 'tunjuk'], [buka[5], 'angkat']]}
          lirik={i === 1 ? [-0.8, -0.6] : i === 4 ? [0.9, -0.7] : [0.2, 0]}
        />
        {i === 5 ? (
          <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{position: 'absolute', overflow: 'visible'}}>
            <g transform={`translate(${x - 420 * s} ${tanganY}) rotate(${goyang(t, 9, 1.6)})`}><Cucian jenis="kaos" /></g>
            <g transform={`translate(${x + 420 * s} ${tanganY}) rotate(${goyang(t, 9, 1.6, 0.4)})`}><Cucian jenis="celana" /></g>
          </svg>
        ) : null}
      </Kamera>
      <DeretHuruf buka={buka} />
      <Adegan dari={buka[0]} sampai={buka[1]}><Frasa baris={['JEMURAN']} mulai={[buka[0]]} atas={410} maks={230} /></Adegan>
      <Adegan dari={buka[1]} sampai={buka[2]}><Frasa baris={['ORANG']} mulai={[buka[1]]} atas={410} maks={230} /></Adegan>
      <Adegan dari={buka[2]} sampai={buka[3]}><Frasa baris={['SELALU']} mulai={[buka[2]]} atas={410} maks={230} /></Adegan>
      <Adegan dari={buka[3]} sampai={buka[4]}><Frasa baris={['JADI']} mulai={[buka[3]]} atas={410} maks={230} /></Adegan>
      <Adegan dari={buka[4]} sampai={buka[5]}><Frasa baris={['INCARAN']} mulai={[buka[4]]} atas={410} maks={230} sorot={0} /></Adegan>
      <Adegan dari={buka[5]} sampai={sampai}><Frasa baris={['SAYA']} mulai={[buka[5]]} atas={410} maks={196} sorot={0} /></Adegan>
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
  const lari = t - tAwas;
  const sLari = 400 / 1800;
  const xEuis = 170 + lari * 150;
  const yEuis = LANTAI - Math.abs(goyang(t, 24, 1.6));

  return (
    <AbsoluteFill>
      {/* 1. hook */}
      <Adegan dari={0} sampai={tPanjang}>
        <Latar warna="ungu" pola="sinar" />
        <Tali isi={['kosong', 'papan', 'kosong', 'kosong']} y={730} ayun={7} />
        <Ujang x={225} y={1500} ukuran={600} ekspresi="senang" aksi="pinggang" lirik={[0.8, 0.1]} />
        <Euis x={855} y={1500} ukuran={590} ekspresi="capek" lirik={[-0.7, 0.1]} />
        <MangGalon x={540} y={LANTAI} ukuran={560} ekspresi="senang" />
        <JudulHook teks="JOSJIS" />
        <Frasa baris={['ADA KEPANJANGANNYA?']} mulai={[-1]} atas={556} />
      </Adegan>
      <Adegan dari={tPanjang} sampai={nggakTahu.start}>
        <Latar warna="merah" pola="titik" />
        <MangGalon x={690} y={LANTAI} ukuran={470} ekspresi="senang" aksi="lompat" lirik={[-0.5, -0.6]} />
        <Menara mulai={tPanjang} atas={440} langkah={98} />
        <Frasa baris={['KEPANJANGANNYA?']} mulai={[tPanjang]} />
      </Adegan>

      {/* 2. Ujang tidak tahu, Mang Galon membuka enam huruf */}
      <Adegan dari={nggakTahu.start} sampai={bukaGalon[0]}>
        <Latar warna="hijau" pola="titik" />
        <Kamera dari={nggakTahu.start} sampai={bukaGalon[0]} zoom={[1, 1.04]} hentak={[tApa]} fokus={[0.5, 0.8]}>
          <Ujang x={540} y={LANTAI} ukuran={840} ekspresi={[[0, 'biasa'], [tApa, 'senang']]} aksi="gestur" lirik={t < tApa ? [0.2, -0.7] : [0.8, 0.2]} />
        </Kamera>
        <Frasa baris={['NGGAK TAHU.', 'APA TUH?']} mulai={[nggakTahu.start, tApa]} sorot={1} />
      </Adegan>
      <Adegan dari={bukaGalon[0]} sampai={tMuncrat}>
        <KepanjanganGalon buka={bukaGalon} sampai={tMuncrat} />
      </Adegan>
      <Adegan dari={tMuncrat} sampai={euis.start}>
        <Latar warna="kuning" pola="sinar" kuatPola={0.35} />
        <MangGalon x={540} y={LANTAI} ukuran={1080} ekspresi={[[0, 'senang'], [tMuncrat + 0.06, 'kaget']]} aksi="lompat" air={1} />
      </Adegan>

      {/* 3. Euis meluruskan */}
      <Adegan dari={euis.start} sampai={tPujian}>
        <Latar warna="unguMuda" pola="titik" />
        <Menara mulai={euis.start - 1} baris={['JERNIH', 'ORISINAL', 'SEGAR', 'JANGAN', 'ISI', 'SEMBARANGAN']} buka={[0, 0, 0, 0, 0, 0]} coret={euis.start + 0.08} atas={470} langkah={92} />
        <MangGalon x={270} y={LANTAI} ukuran={440} ekspresi={[[0, 'kaget'], [euis.start + 0.15, 'capek']]} />
        <Euis x={680} y={LANTAI} ukuran={530} ekspresi="biasa" aksi="tunjuk" lirik={[-0.6, -0.3]} />
        <Frasa baris={['ITU CUMA']} mulai={[euis.start]} />
      </Adegan>
      <Adegan dari={tPujian} sampai={tDari}>
        <Latar warna="hijau" pola="sinar" />
        <Euis x={600} y={LANTAI} ukuran={860} ekspresi="biasa" aksi={[[0, 'diam'], [tPujian + 0.05, 'jempol']]} />
        <IkonBebas nama="kilau" x={270} y={900} mulai={tPujian + 0.2} ukuran={170} warna="kuning" />
        <Frasa baris={['PUJIAN,']} mulai={[tPujian]} sorot={0} maks={210} />
      </Adegan>
      <Adegan dari={tDari} sampai={tNggak}>
        <Latar warna="ungu" pola="titik" />
        <Euis x={540} y={LANTAI} ukuran={740} ekspresi="biasa" aksi="gestur" lirik={[lerp(-0.6, 0.6, masuk(t, tJos + 0.2, 0.5)), -0.6]} />
        <JosMemanjang mulai={tDari} panjang={tJos + 0.2} atas={510} />
        <Frasa baris={['DARI KATA JOS.']} mulai={[tDari]} />
      </Adegan>
      <Adegan dari={tNggak} sampai={ada.start}>
        <Latar warna="merah" pola="titik" />
        <BilahJatuh mulai={tNggak} atas={640} />
        <Euis x={540} y={LANTAI} ukuran={620} ekspresi="capek" aksi="pinggang" />
        <Frasa baris={['NGGAK ADA', 'KEPANJANGANNYA.']} mulai={[tNggak, tNggak + 0.12]} sorot={0} maks={140} />
      </Adegan>

      {/* 4. Ujang ngotot */}
      <Adegan dari={ada.start} sampai={yakin.start}>
        <Latar warna="langit" pola="titik" />
        <Euis x={lerp(540, -330, dorong)} y={LANTAI} ukuran={760} ekspresi="kaget" lirik={[1, 0]} />
        <Ujang x={lerp(1250, 560, dorong)} y={LANTAI} ukuran={820} ekspresi="senang" aksi="pinggang" />
        <Frasa baris={['ADA.']} mulai={[ada.start]} sorot={0} maks={200} />
      </Adegan>
      <Adegan dari={yakin.start} sampai={bukaUjang[0]}>
        <Latar warna="ungu" pola="sinar" />
        <Ember x={540} y={LANTAI} />
        <Ujang x={540} y={LANTAI - 150 - 60 * (1 - masuk(t, yakin.start, 0.18))} ukuran={700} ekspresi="senang" aksi="pinggang" />
        <Frasa baris={['TENANG,', 'SAYA YAKIN.']} mulai={[yakin.start, tSaya]} sorot={1} maks={140} />
      </Adegan>

      {/* 5. pengakuan */}
      <Adegan dari={bukaUjang[0]} sampai={tNoleh}>
        <Pengakuan buka={bukaUjang} sampai={tNoleh} />
      </Adegan>
      <Adegan dari={tNoleh} sampai={josjis.start}>
        <Latar warna="krem" pola="polos" />
        <Tali isi={['kosong', 'papan', 'kosong', 'kosong']} y={430} ayun={6} />
        <Euis x={540} y={1960} ukuran={1300} ekspresi="biasa" lirik={[lerp(0.7, -0.6, masuk(t, tNoleh + 0.15, 0.45)), lerp(0.1, -0.9, masuk(t, tNoleh + 0.15, 0.45))]} />
      </Adegan>
      <Adegan dari={josjis.start} sampai={tJepit}>
        <Latar warna="hijau" pola="sinar" />
        <Ujang x={660} y={LANTAI} ukuran={560} ekspresi="senang" aksi="angkat" />
        <Menara mulai={josjis.start - 1} baris={['JEMURAN', 'ORANG', 'SELALU', 'JADI', 'INCARAN', 'SAYA']} buka={[0, 0, 0, 0, 0, 0]} denyut={josjis.start} atas={500} langkah={92} />
        <Frasa baris={['JOSJIS!']} mulai={[josjis.start]} sorot={0} maks={145} />
      </Adegan>

      {/* 6. sunyi: jepitan kosong, lalu tatapan Euis */}
      <Adegan dari={tJepit} sampai={tTatap}>
        <Latar warna="langit" pola="polos" />
        <Kamera dari={tJepit} sampai={tTatap} zoom={[1.7, 2]} fokus={[0.4, 0.42]}>
          <Tali isi={['kosong', 'papan', 'kosong', 'kosong']} y={760} ayun={11} />
        </Kamera>
      </Adegan>
      <Adegan dari={tTatap} sampai={ajak.start}>
        <Latar warna="merah" pola="polos" />
        <Tali isi={['kosong', 'papan', 'kosong', 'kosong']} y={480} ayun={5} />
        <Euis x={290} y={LANTAI} ukuran={790} ekspresi="marah" lirik={[1, 0]} />
        <Ujang x={730} y={LANTAI} ukuran={760} ekspresi={[[0, 'senang'], [tTatap + 0.18, 'kaget']]} aksi="angkat" lirik={[-1, 0]} />
      </Adegan>

      {/* 7. ajakan */}
      <Adegan dari={ajak.start} sampai={tAwas}>
        <Latar warna="ungu" pola="titik" />
        <MangGalon x={lerp(1300, 730, Math.min(1.05, pop(t, ajak.start + 0.1)))} y={LANTAI} ukuran={400} ekspresi="senang" aksi="condong" lirik={[-0.6, -0.4]} />
        <Menara mulai={ajak.start} atas={550} langkah={94} />
        <Frasa baris={['KEPANJANGAN JOSJIS', 'VERSIMU APA?']} mulai={[ajak.start, ajak.start + 0.12]} sorot={1} maks={110} />
      </Adegan>
      <Adegan dari={tAwas} sampai={data.durasi + 1}>
        <Latar warna="putih" pola="polos" />
        <Euis x={xEuis} y={yEuis} ukuran={400} ekspresi="marah" aksi="tunjuk" arah={-1} lirik={[-0.8, 0]} />
        <JepitBebas x={xEuis + 520 * sLari} y={yEuis - 855 * sLari} ukuran={120} />
        <Ujang x={440 + lari * 155} y={LANTAI} ukuran={400} ekspresi="kaget" aksi="jalan" lirik={[-0.9, 0]} />
        <Frasa baris={['AWAS', 'KETAHUAN.']} mulai={[tAwas, tAwas + 0.12]} sorot={1} warnaSorot="merah" warnaDasar="kuning" maks={130} />
        <KartuIkuti mulai={tAwas + 0.35} judul="Tulis versimu!" y={870} />
      </Adegan>
    </AbsoluteFill>
  );
};
