// Benda 3D khusus T53-07: jambul yang bisa memegang barang, walkie-talkie, sisir, cermin, rak sepatu.
import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import * as THREE from 'three';
import {TINTA, WARNA, goyang, lerp, masuk, pop, useDetik} from '../../kit';
import {Euis3D, Gembul, Kamera3D, Kosan3D, KunciKamera, PanggungSakedap, Sandal3D, Tabung, Ujang3D, V3, Vinil, ukurProporsi} from '../../kit3d';

// ---------------------------------------------------------------- kamera
/** Satuan dunia per piksel layar pada jarak 1 (fov 34, tinggi 1920). */
const PER_PX = (2 * Math.tan((17 * Math.PI) / 180)) / 1920;

export type Bidik = {
  /** Tinggi titik acuan di dunia, dan letaknya di layar (px dari atas). */
  y: number; px: number; jarak: number;
  x?: number; z?: number;
  /** Kamera mengelilingi titik pandang (radian): ke kanan, ke atas. */
  putar?: number; dongak?: number;
};

const pusatY = ({y, px, jarak}: Bidik) => y - (960 - px) * jarak * PER_PX;

const kunci = (t: number, b: Bidik): KunciKamera => {
  const {jarak, x = 0, z = 0, putar = 0, dongak = 0} = b, cy = pusatY(b);
  return {t, fov: 34, lihat: [x, cy, z], pos: [x + Math.sin(putar) * Math.cos(dongak) * jarak, cy + Math.sin(dongak) * jarak, z + Math.cos(putar) * Math.cos(dongak) * jarak]};
};

/** Kamera bergerak pelan dari bidikan `a` ke `b`; tanpa `b`, maju sedikit. */
export const pelan = (dari: number, sampai: number, a: Bidik, b: Partial<Bidik> = {jarak: a.jarak * 0.93}): KunciKamera[] => [kunci(dari, a), kunci(Math.max(sampai, dari + 0.1), {...a, ...b})];

// ---------------------------------------------------------------- tempat
/** Kamar kos dicerminkan: pintu di kiri dan kasur di kanan layar, searah kemauan kedua belahan jambul. */
export const Kamar: React.FC<{pintu?: number; perabot?: boolean}> = ({pintu = 0, perabot = true}) => (
  <group scale={[-1, 1, 1]}><Kosan3D pintu={pintu} perabot={perabot} /></group>
);
// ---------------------------------------------------------------- jambul
export type Pisah = {buka: number; kiri: number; kanan: number; condong?: number; besar?: number};
const UKUR = ukurProporsi('ramping', 1.15, 0.292);

/** Euis dengan proporsi yang sama dengan Ujang di video ini. */
export const Euis: React.FC<React.ComponentProps<typeof Euis3D>> = (p) => <Euis3D {...p} proporsi="ramping" />;

/** Isi ditempel ke satu belahan jambul; urutan transformasinya sama dengan rambut di Ujang3D. */
const DiBelahan: React.FC<{s: -1 | 1; pisah: Pisah; children: React.ReactNode}> = ({s, pisah, children}) => {
  const t = useDetik();
  const miring = s === -1 ? pisah.kiri : pisah.kanan;
  return (
    <group position={[0, UKUR.y + UKUR.naik - goyang(t, 0.005, 0.4), 0.01]} rotation={[0, 0, -goyang(t, 0.024, 0.45)]} scale={UKUR.kepala}>
      <group position={[0, 0.2, 0]} rotation={[0, 0, -goyang(t, 0.03, 0.9)]}>
        <group position={[s * (0.02 + 0.045 * pisah.buka), 0, 0]} rotation={[0, 0, -s * (0.16 * pisah.buka + miring)]}>
          <group position={[s * 0.23, 0.34, 0.1]}>{children}</group>
        </group>
      </group>
    </group>
  );
};

/** Ujang dengan jambul yang bisa pecah, memegang barang, dan menyeret badannya. */
export const JambulUjang: React.FC<Omit<React.ComponentProps<typeof Ujang3D>, 'jambulPisah'> & {
  pisah?: Pisah;
  /** Condong seluruh badan dari telapak kaki (radian; positif = ke kiri layar). */
  condong?: number;
  diKiri?: React.ReactNode;
  diKanan?: React.ReactNode;
}> = ({posisi = [0, 0, 0], hadap = 0, skala = 1, pisah, condong = 0, diKiri, diKanan, ...lain}) => (
  <group position={posisi} rotation={[0, 0, condong]} scale={skala}>
    <group rotation={[0, hadap, 0]}>
      <Ujang3D {...lain} jambulPisah={pisah} proporsi="ramping" />
      {pisah && diKiri ? <DiBelahan s={-1} pisah={pisah}>{diKiri}</DiBelahan> : null}
      {pisah && diKanan ? <DiBelahan s={1} pisah={pisah}>{diKanan}</DiBelahan> : null}
    </group>
  </group>
);

// ---------------------------------------------------------------- foto studio
/** [detik muncul, detik hilang, letak]: tiga kemunculan pertama makin jauh, yang terakhir kembali rapat. Jatuh di ketukan lagunya. */
const HADIR: [number, number, V3][] = [[-1, 0.82, [0.27, 0, -0.05]], [1.54, 2.25, [0.27, 0, -0.05]], [4.5, 5.45, [0.56, 0, -1.5]], [6.7, 7.5, [0.92, 0, -5]], [8.44, 99, [0.27, 0, -0.05]]];
const STUDIO = '#ECECF1';
/** Dua belahan jambul sebagai dua sahabat yang berfoto saling membelakangi. */
export const FotoDuo: React.FC<{mulai: number; sampai: number}> = ({mulai, sampai}) => {
  const t = useDetik(), d = t - mulai;
  const kini = HADIR.find(([a, b]) => d >= a - 0.1 && d < b + 0.16);
  const ada = kini ? Math.min(1, Math.max(0, (d - kini[0] + 0.1) / 0.14)) * Math.min(1, Math.max(0, (kini[1] + 0.16 - d) / 0.16)) : 0;
  const kamera = <Kamera3D kunci={pelan(mulai, sampai, {y: 1.2, px: 900, jarak: 4.5, x: 0.07}, {jarak: 4})} />;
  const kiri = (
    <Ujang3D proporsi="ramping" posisi={[-0.27, 0, 0]} hadap={-1.05} ekspresi={[[0, 'biasa'], [mulai + 2.25, 'capek'], [mulai + 8.44, 'biasa']]} bicara={[]} tunduk={-0.3} lirik={[-0.2, -0.5]} fase={0.3}
      busana={{kaus: '#1B1B22', celana: '#1B1B22'}} jambulPisah={{buka: 0, hanya: 'kiri', kiri: goyang(t, 0.03, 0.6)}} />
  );
  return (
    <AbsoluteFill>
      <PanggungSakedap suasana="siang" latar={STUDIO}>{kamera}{kiri}</PanggungSakedap>
      <AbsoluteFill style={{opacity: ada}}>
        <PanggungSakedap suasana="siang" latar={STUDIO}>
          {kamera}{kiri}
          <Ujang3D proporsi="ramping" posisi={(kini ?? HADIR[0])[2]} hadap={1.05} ekspresi="capek" bicara={[]} tunduk={0.22} lirik={[0.1, 0.7]}
            busana={{kaus: '#F7F7FA', celana: '#1B1B22', rompi: '#1B1B22'}} jambulPisah={{buka: 0, hanya: 'kanan', kanan: goyang(t, 0.03, 0.6, 0.5) - 0.3}} />
        </PanggungSakedap>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Tanda kesal komik: empat lengkung merah berdenyut. */
export const Kesal3D: React.FC<{mulai: number; posisi?: V3}> = ({mulai, posisi = [0, 0.12, 0.05]}) => {
  const t = useDetik();
  return (
    <group position={posisi} scale={Math.max(0.001, pop(t, mulai) * (1 + goyang(t, 0.14, 2.4)))}>
      {[0, 1, 2, 3].map((i) => (
        <group key={i} rotation={[0, 0, (i * Math.PI) / 2]}><Tabung titik={[[0.02, 0.075, 0], [0.028, 0.028, 0], [0.075, 0.02, 0]]} jari={[0.011]} warna={WARNA.merah} ruas={12} bayangan={false} /></group>
      ))}
    </group>
  );
};

// ---------------------------------------------------------------- barang kecil
export const Walkie3D: React.FC<{warna: string; posisi?: V3; rotasi?: V3; skala?: number}> = ({warna, posisi, rotasi, skala = 1}) => (
  <group position={posisi} rotation={rotasi} scale={skala}>
    <Gembul r={[0.058, 0.09, 0.034]} n={6} warna={warna} />
    <Tabung titik={[[0.034, 0.08, 0], [0.034, 0.2, 0]]} jari={[0.011, 0.009]} warna={TINTA} ruas={6} />
    {[0.045, 0.022, -0.001].map((y) => <Gembul key={y} r={[0.036, 0.006, 0.006]} n={4} warna={TINTA} posisi={[0, y, 0.034]} />)}
    <Gembul r={[0.018, 0.018, 0.012]} n={2.2} warna={WARNA.merah} posisi={[0, -0.045, 0.034]} />
  </group>
);

/** Sisir tegak; (0, 0, 0) = ujung gagangnya. */
export const Sisir3D: React.FC<{posisi?: V3; rotasi?: V3; skala?: number}> = ({posisi, rotasi, skala = 1}) => (
  <group position={posisi} rotation={rotasi} scale={skala}>
    <Gembul r={[0.024, 0.22, 0.018]} n={4} warna={WARNA.hijau} posisi={[0, 0.2, 0]} />
    {Array.from({length: 11}, (_, i) => (
      <mesh key={i} position={[-0.06, 0.14 + i * 0.026, 0]} castShadow><boxGeometry args={[0.1, 0.011, 0.014]} /><Vinil warna={WARNA.hijau} /></mesh>
    ))}
  </group>
);

/** Sisir yang sedang menyisir: gagangnya di `posisi`, giginya ke bawah, dipegang lengan Euis dari luar bingkai kanan. */
export const SisirDipegang: React.FC<{posisi: V3}> = ({posisi: [x, y, z]}) => (
  <group>
    <Sisir3D posisi={[x, y, z]} rotasi={[0, 0, Math.PI / 2]} skala={1.15} />
    <Tabung titik={[[x + 0.03, y - 0.01, z], [x + 0.3, y - 0.14, z + 0.06], [x + 0.75, y - 0.5, z + 0.12]]} jari={[0.045, 0.066, 0.08]} warna="#8E6FD8" bahan="kain" />
    <Gembul r={[0.056, 0.06, 0.05]} n={2.3} warna="#F7C39C" bahan="kulit" posisi={[x - 0.02, y, z]} />
  </group>
);

/** Kilau yang memancar dari jambul begitu dua belahannya menyatu. */
export const Kilau3D: React.FC<{mulai: number; posisi: V3}> = ({mulai, posisi}) => {
  const d = useDetik() - mulai;
  if (d < 0 || d > 0.7) return null;
  const p = d / 0.7, jauh = 0.24 + 0.22 * (1 - (1 - p) ** 3);
  return (
    <group position={posisi}>
      {Array.from({length: 9}, (_, i) => (i / 8) * Math.PI).map((a) => (
        <Tabung key={a} titik={[[Math.cos(a) * jauh, Math.sin(a) * jauh, 0], [Math.cos(a) * (jauh + 0.09), Math.sin(a) * (jauh + 0.09), 0]]} jari={[0.013 * (1 - p) + 0.002]} warna={WARNA.kuning} ruas={6} bayangan={false} />
      ))}
    </group>
  );
};

/** Panah dua arah: jarak yang cuma sejengkal. */
export const Sejengkal3D: React.FC<{mulai: number; posisi: V3; lebar: number}> = ({mulai, posisi, lebar}) => {
  const n = (lebar / 2) * masuk(useDetik(), mulai, 0.4);
  if (n < 0.03) return null;
  return (
    <group position={posisi}>
      <Tabung titik={[[-n, 0, 0], [n, 0, 0]]} jari={[0.012]} warna={WARNA.merah} ruas={6} bayangan={false} />
      {[-1, 1].map((s) => <Tabung key={s} titik={[[s * (n - 0.045), 0.045, 0], [s * n, 0, 0], [s * (n - 0.045), -0.045, 0]]} jari={[0.012]} warna={WARNA.merah} ruas={12} bayangan={false} />)}
    </group>
  );
};

/** Not balok yang naik berputar selama jeda lagu. */
export const Not3D: React.FC<{mulai: number; posisi: V3; warna: string; fase?: number}> = ({mulai, posisi, warna, fase = 0}) => {
  const t = useDetik();
  const d = Math.max(0, t - mulai - fase * 0.35);
  return (
    <group position={[posisi[0] + goyang(t, 0.06, 0.8, fase), posisi[1] + d * 0.13, posisi[2]]} rotation={[0, 0, goyang(t, 0.25, 1, fase)]} scale={Math.max(0.001, pop(t, mulai + fase * 0.35))}>
      <Gembul r={[0.05, 0.036, 0.022]} n={2.1} warna={warna} rotasi={[0, 0, 0.35]} />
      <Tabung titik={[[0.042, 0.01, 0], [0.042, 0.2, 0]]} jari={[0.011]} warna={warna} ruas={6} />
      <Tabung titik={[[0.042, 0.2, 0], [0.09, 0.17, 0], [0.105, 0.11, 0]]} jari={[0.016, 0.013, 0.006]} warna={warna} ruas={12} />
    </group>
  );
};

// ---------------------------------------------------------------- cermin
const RX = 0.185, RY = 0.3, JARAK_CERMIN = 1.25;

/** Penonton melihat dari dalam cermin: dinding dengan bukaan lonjong, bingkai kayu, dan kilau kaca di depan kamera. */
export const Cermin3D: React.FC<{bidik: Bidik}> = ({bidik}) => {
  const dinding = useMemo(() => {
    const s = new THREE.Shape([new THREE.Vector2(-1, -1), new THREE.Vector2(1, -1), new THREE.Vector2(1, 1), new THREE.Vector2(-1, 1)]);
    s.holes.push(new THREE.Path().absellipse(0, 0, RX, RY, 0, Math.PI * 2, true));
    return new THREE.ShapeGeometry(s, 64);
  }, []);
  const tepi = useMemo(() => Array.from({length: 33}, (_, i): V3 => [Math.cos((i / 32) * Math.PI * 2) * RX, Math.sin((i / 32) * Math.PI * 2) * RY, 0.004]), []);
  return (
    <group position={[bidik.x ?? 0, pusatY(bidik), (bidik.z ?? 0) + bidik.jarak - JARAK_CERMIN]}>
      <mesh geometry={dinding}><meshStandardMaterial color={WARNA.langit} roughness={0.95} /></mesh>
      <Tabung titik={tepi} jari={[0.015]} warna={WARNA.kuning} ruas={96} bayangan={false} />
      {([[-0.075, 0.1, 0.03], [-0.03, 0.1, 0.012]] as const).map(([x, y, l]) => (
        <mesh key={x} position={[x, y, 0.001]} rotation={[0, 0, -0.55]}><planeGeometry args={[l, 0.26]} /><meshBasicMaterial color={WARNA.putih} transparent opacity={0.2} depthWrite={false} /></mesh>
      ))}
      <Gembul r={[0.15, 0.011, 0.03]} n={8} warna={WARNA.unguMuda} posisi={[0, -RY - 0.022, 0.02]} bayangan={false} />
    </group>
  );
};

// ---------------------------------------------------------------- rak sepatu
/** Rak yang tersenggol di detik `jatuh`; sandalnya berhamburan ke lantai. */
export const Rak3D: React.FC<{posisi: V3; jatuh: number}> = ({posisi, jatuh}) => {
  const d = Math.max(0, useDetik() - jatuh);
  return (
    <group position={posisi}>
      <group rotation={[0, 0, 1.45 * Math.min(1, d * 2.2) ** 2]}>
        {[-0.2, 0.2].map((x) => <Tabung key={x} titik={[[x, 0.02, 0], [x, 0.78, 0]]} jari={[0.022]} warna={WARNA.hijauMuda} ruas={6} />)}
        {[0.12, 0.42, 0.72].map((y) => <Gembul key={y} r={[0.24, 0.018, 0.13]} n={8} warna={WARNA.krem} posisi={[0, y, 0]} />)}
      </group>
      {([[-0.1, 0.74, WARNA.merah], [0.1, 0.74, WARNA.ungu], [-0.1, 0.44, WARNA.hijau], [0.1, 0.44, WARNA.merah]] as const).map(([x, y, tali], i) => {
        const turun = Math.max(0.01, y + 1.3 * d - 4.9 * d * d), jalan = Math.min(d, 0.55);
        return <Sandal3D key={i} tali={tali} posisi={[x - jalan * (0.5 + i * 0.32), turun, 0.02 + jalan * (0.4 + (i % 2) * 0.7)]} rotasi={[0, i * 1.1 * Math.min(1, d * 2), turun > 0.02 ? d * 5 : 0]} skala={0.8} />;
      })}
    </group>
  );
};

/** Lintasan lempar melengkung dari `a` ke `b`. */
export const lempar = (a: V3, b: V3, p: number, tinggi: number): V3 => [lerp(a[0], b[0], p), lerp(a[1], b[1], p) + Math.sin(p * Math.PI) * tinggi, lerp(a[2], b[2], p)];
