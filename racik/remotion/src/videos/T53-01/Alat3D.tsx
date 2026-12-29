// Benda 3D khusus T53-01: studio warna, kubus huruf J-O-S-J-I-S di atas meja, tali jemuran EUIS, cucian, ember, cipratan.
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';
import {TINTA, WARNA, campur, goyang, lerp, masuk, pop, useDetik, warna} from '../../kit';
import {Gembul, Kamera3D, KunciKamera, PanggungSakedap, PapanTeks, Tabung, V3, Vinil} from '../../kit3d';

// ---------------------------------------------------------------- kamera
/** Satuan dunia per piksel layar pada jarak 1 (fov 34, tinggi 1920). */
const PER_PX = (2 * Math.tan((17 * Math.PI) / 180)) / 1920;

type Bidik = {
  /** Tinggi puncak subjek di dunia dan letaknya di layar (px dari atas). */
  atas: number; px: number; jarak: number;
  x?: number; z?: number;
  /** Kamera bergeser mengelilingi subjek (radian): ke kanan, ke atas. */
  putar?: number; dongak?: number;
};

/** Kunci kamera yang menaruh puncak subjek tepat di `px`, sejauh apa pun kameranya, supaya teks di atasnya tidak tertutup. */
export const bidik = (t: number, {atas, px, jarak, x = 0, z = 0, putar = 0, dongak = 0}: Bidik): KunciKamera => {
  const y = atas - (960 - px) * jarak * PER_PX;
  return {
    t, fov: 34, lihat: [x, y, z],
    pos: [x + Math.sin(putar) * Math.cos(dongak) * jarak, y + Math.sin(dongak) * jarak, z + Math.cos(putar) * Math.cos(dongak) * jarak],
  };
};

/** Hentakan masuk (mundur → pas) lalu maju pelan sampai potongan berikutnya. */
export const maju = (dari: number, sampai: number, b: Bidik): KunciKamera[] => [
  bidik(dari, {...b, jarak: b.jarak * 1.1}),
  bidik(Math.min(dari + 0.2, (dari + sampai) / 2), b),
  bidik(sampai, {...b, jarak: b.jarak * 0.94, putar: (b.putar ?? 0) * 0.5}),
];

// ---------------------------------------------------------------- studio
/** Sinar berputar di belakang tokoh, warnanya turunan warna latar. */
const Sinar: React.FC<{dasar: string}> = ({dasar}) => {
  const t = useDetik();
  const isi = campur(dasar, WARNA.putih, 0.18);
  return (
    <group position={[0, 1.2, -4]} rotation={[0, 0, t * 0.21]}>
      {Array.from({length: 12}, (_, i) => (
        <mesh key={i}>
          <circleGeometry args={[9, 6, (i * Math.PI) / 6, Math.PI / 14]} />
          <meshBasicMaterial color={isi} toneMapped={false} />
        </mesh>
      ))}
    </group>
  );
};

/** Studio satu warna: lantai tak terlihat yang hanya menangkap bayangan. */
export const Studio: React.FC<{latar: string; kunci: KunciKamera[]; sinar?: boolean; children: React.ReactNode}> = ({latar, kunci, sinar, children}) => (
  <PanggungSakedap latar={warna(latar)}>
    <Kamera3D kunci={kunci} />
    {sinar ? <Sinar dasar={warna(latar)} /> : null}
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[30, 30]} />
      <shadowMaterial transparent opacity={0.3} />
    </mesh>
    {children}
  </PanggungSakedap>
);

// ---------------------------------------------------------------- kubus huruf
const HURUF = ['J', 'O', 'S', 'J', 'I', 'S'];
const SISI = 0.13, JARAK = 0.15;

const Kubus: React.FC<{huruf: string; isi: string}> = ({huruf, isi}) => (
  <group>
    <Gembul r={[SISI / 2, SISI / 2, SISI / 2]} n={9} warna={warna(isi)} />
    <group position={[0, 0, SISI / 2]} scale={SISI * 0.78}>
      <PapanTeks teks={huruf} lebar={1} tinggi={1} latar={warna(isi)} warna={TINTA} ukuranHuruf={0.82} />
    </group>
  </group>
);

const Meja: React.FC<{tinggi: number}> = ({tinggi}) => (
  <group>
    <Gembul r={[0.53, 0.028, 0.1]} n={10} warna={WARNA.krem} posisi={[0, tinggi - 0.028, 0]} />
    {[-0.44, 0.44].map((x) => [-0.05, 0.05].map((z) => (
      <Tabung key={`${x}${z}`} titik={[[x, tinggi - 0.04, z], [x * 1.04, 0.02, z * 1.3]]} jari={[0.02]} warna={WARNA.unguMuda} ruas={6} />
    )))}
  </group>
);

/**
 * Meja berisi enam kubus huruf. `buka` = detik tiap kubus melompat, berputar, dan menguning.
 * `panjang` = detik J-I-S keluar dari samping JOS. `jatuh` = detik kubus mulai meluncur jatuh dari meja.
 */
export const MejaHuruf: React.FC<{tinggi: number; posisi?: V3; mulai?: number; buka?: number[]; kuning?: number; panjang?: number; jatuh?: number}> = ({
  tinggi, posisi = [0, 0, 0.72], mulai = -9, buka, kuning = 0, panjang, jatuh,
}) => {
  const t = useDetik();
  const aktif = buka ? buka.filter((b) => t >= b).length - 1 : -1;
  return (
    <group position={posisi}>
      <Meja tinggi={tinggi} />
      {HURUF.map((h, i) => {
        const terbuka = i < kuning || i <= aktif;
        const p = buka ? Math.min(1, Math.max(0, (t - buka[i]) / 0.3)) : 0;
        let muncul = pop(t, mulai + i * 0.05);
        let x = (i - 2.5) * JARAK;
        if (panjang !== undefined && i > 2) {
          muncul = pop(t, panjang + (i - 3) * 0.12);
          x = lerp((i - 3.5) * JARAK, x, Math.min(1, muncul));
        }
        const skala = Math.max(0.001, muncul) * (i === aktif ? 1.14 : 1);
        const y0 = tinggi + (SISI * skala) / 2;
        let y = y0 + Math.sin(Math.PI * p) * 0.13, z = 0, putar = p * Math.PI * 2;
        if (jatuh !== undefined) {
          const d = Math.max(0, t - jatuh - i * 0.09);
          const lama = Math.sqrt((y0 - SISI / 2) / 4.9), turun = Math.min(lama, Math.max(0, d - 0.13));
          y = y0 - 4.9 * turun * turun;
          z = 1.2 * Math.min(d, 0.13 + lama);
          putar = (turun / lama) * Math.PI * 2;
        }
        return (
          <group key={i} position={[x, y, z]} rotation={[putar, 0, 0]} scale={skala}>
            <Kubus huruf={h} isi={terbuka ? 'kuning' : 'putih'} />
          </group>
        );
      })}
    </group>
  );
};

// ---------------------------------------------------------------- jemuran
export type Jemuran = 'kosong' | 'papan' | 'kaos' | 'celana' | 'handuk';

const POLA: Record<'kaos' | 'celana' | 'handuk', [number, number][]> = {
  kaos: [[-45, 0], [-22, 13], [0, 17], [22, 13], [45, 0], [98, 34], [74, 84], [52, 68], [52, 186], [-52, 186], [-52, 68], [-74, 84], [-98, 34]],
  celana: [[-52, 0], [52, 0], [64, 190], [14, 190], [0, 76], [-14, 190], [-64, 190]],
  handuk: [[-66, 0], [66, 0], [66, 176], [-66, 176]],
};
const S = 1 / 440;

/** Satu cucian dari kain tebal; (0, 0, 0) = titik yang dijepit. */
export const Cucian3D: React.FC<{jenis: 'kaos' | 'celana' | 'handuk'}> = ({jenis}) => {
  const geo = useMemo(() => {
    const bentuk = new THREE.Shape(POLA[jenis].map(([x, y]) => new THREE.Vector2(x * S, -y * S)));
    const g = new THREE.ExtrudeGeometry(bentuk, {depth: 0.016, bevelEnabled: true, bevelSize: 0.008, bevelThickness: 0.008, bevelSegments: 3});
    g.translate(0, 0, -0.008);
    return g;
  }, [jenis]);
  useEffect(() => () => geo.dispose(), [geo]);
  const strip = (y: number, lebar: number, w: string) => (
    <mesh key={y} position={[0, -y * S, 0]}><boxGeometry args={[lebar * S, 14 * S, 0.038]} /><Vinil warna={w} bahan="kain" /></mesh>
  );
  return (
    <group>
      <mesh geometry={geo} castShadow receiveShadow>
        <Vinil warna={{kaos: WARNA.putih, celana: WARNA.unguMuda, handuk: WARNA.krem}[jenis]} bahan="kain" duaSisi />
      </mesh>
      {jenis === 'kaos' ? [104, 138].map((y) => strip(y, 108, WARNA.unguMuda)) : null}
      {jenis === 'handuk' ? strip(136, 136, WARNA.merah) : null}
    </group>
  );
};

export const Jepit3D: React.FC<{posisi?: V3; rotasi?: V3; skala?: number}> = ({posisi, rotasi, skala = 1}) => (
  <group position={posisi} rotation={rotasi} scale={skala}>
    {[-1, 1].map((s) => <Gembul key={s} r={[0.013, 0.06, 0.017]} n={6} warna={WARNA.kuning} posisi={[s * 0.015, 0, 0.012]} rotasi={[0, 0, s * -0.08]} />)}
    <Gembul r={[0.032, 0.008, 0.021]} n={4} warna={TINTA} posisi={[0, 0.012, 0.012]} />
  </group>
);

const SLOT = [-0.88, -0.42, 0.42, 0.88];
const UJUNG = 1.3, LENDUT = 0.09;

/** Tali jemuran di antara dua tiang, empat tempat gantung; papan nama pemiliknya ikut bergantung. */
export const Tali3D: React.FC<{isi: Jemuran[]; y?: number; z?: number; ayun?: number; papanBesar?: number; /** Letak papan nama di tali; bawaan di tempat gantungnya. */ papanX?: number; bidikMulai?: number}> = ({
  isi, y = 1.95, z = -0.7, ayun = 0.06, papanBesar = 1, papanX, bidikMulai,
}) => {
  const t = useDetik();
  const di = (x: number) => y - LENDUT * (1 - (x / UJUNG) ** 2);
  const titik = Array.from({length: 9}, (_, i): V3 => { const x = -UJUNG + (i / 8) * UJUNG * 2; return [x, di(x), 0]; });
  const target = bidikMulai === undefined ? 0 : masuk(t, bidikMulai, 0.2);
  return (
    <group position={[0, 0, z]}>
      {[-1, 1].map((s) => <Tabung key={s} titik={[[s * UJUNG, 0, 0], [s * UJUNG, y + 0.06, 0]]} jari={[0.035]} warna={WARNA.hijau} ruas={6} />)}
      <Tabung titik={titik} jari={[0.011]} warna={TINTA} ruas={40} />
      {SLOT.map((slot, i) => {
        const benda = isi[i] ?? 'kosong';
        const x = benda === 'papan' ? papanX ?? slot : slot;
        return (
          <group key={x} position={[x, di(x), 0]} rotation={[goyang(t, ayun, 0.6, i * 0.31), 0, goyang(t, ayun, 0.7, i * 0.23)]}>
            {benda === 'papan' ? (
              <group scale={papanBesar}>
                {[-0.15, 0.15].map((a) => <Tabung key={a} titik={[[a, 0.01, 0], [a, -0.1, 0]]} jari={[0.008]} warna={TINTA} ruas={4} />)}
                <group position={[0, -0.2, 0]} scale={0.25}>
                  <PapanTeks teks="EUIS" lebar={1.9} tinggi={0.95} latar={WARNA.kuning} warna={TINTA} ukuranHuruf={0.8} />
                </group>
              </group>
            ) : (
              <>
                {benda === 'kosong' ? null : <Cucian3D jenis={benda} />}
                <Jepit3D />
              </>
            )}
          </group>
        );
      })}
      {target > 0 ? (
        <group position={[SLOT[3], di(SLOT[3]) - 0.21, 0.14]} rotation={[0, 0, (1 - target) * 1.5]} scale={2 - target}>
          <mesh><torusGeometry args={[0.25, 0.022, 14, 56]} /><Vinil warna={WARNA.merah} /></mesh>
          {[0, 1, 2, 3].map((i) => (
            <group key={i} rotation={[0, 0, (i * Math.PI) / 2]}><Gembul r={[0.075, 0.018, 0.018]} n={5} warna={WARNA.merah} posisi={[0.25, 0, 0]} /></group>
          ))}
        </group>
      ) : null}
    </group>
  );
};

// ---------------------------------------------------------------- pelengkap
export const TINGGI_EMBER = 0.3;

/** Ember terbalik, panggung Ujang. */
export const Ember3D: React.FC = () => (
  <group>
    <mesh position={[0, TINGGI_EMBER / 2, 0]} castShadow receiveShadow>
      <cylinderGeometry args={[0.27, 0.35, TINGGI_EMBER, 56]} />
      <Vinil warna={WARNA.hijau} />
    </mesh>
    <mesh position={[0, 0.03, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow><torusGeometry args={[0.355, 0.028, 14, 64]} /><Vinil warna={WARNA.hijau} /></mesh>
    <mesh position={[0, 0.17, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[0.313, 0.012, 10, 64]} /><Vinil warna={WARNA.putih} /></mesh>
  </group>
);

/** Air muncrat dari mulut galon, melengkung lalu jatuh ke lantai. */
export const Cipratan3D: React.FC<{mulai: number; y: number}> = ({mulai, y}) => {
  const t = useDetik();
  return (
    <group>
      {Array.from({length: 22}, (_, i) => {
        const d = t - mulai - (i % 5) * 0.05;
        if (d < 0) return null;
        const arah = i * 2.399, laju = 0.35 + ((i * 7) % 10) * 0.055, naik = 1.9 + ((i * 3) % 7) * 0.17;
        const tinggi = y + naik * d - 4.2 * d * d;
        if (tinggi < 0.02) return null;
        const r = 0.024 + (i % 4) * 0.009;
        return (
          <mesh key={i} position={[Math.cos(arah) * laju * d, tinggi, Math.sin(arah) * laju * d + 0.05]} scale={[r, r * 1.25, r]} castShadow>
            <sphereGeometry args={[1, 18, 14]} />
            <Vinil warna={WARNA.langit} bahan="keramik" />
          </mesh>
        );
      })}
    </group>
  );
};
