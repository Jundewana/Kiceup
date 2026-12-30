// Alat bersama tokoh 3D Gang Sakedap: bentuk membulat, tabung melengkung, bahan "mainan vinil", wajah, dan lengan.
// Ukuran: 1 satuan = 1000 px gambar 2D, jadi titik di kit/sakedap (gerak tangan, langkah, wajah) dipakai ulang lewat `u` dan `v`.
// Semua gerak dihitung dari useDetik; useFrame dilarang (berkedip saat render).
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';
import {goyang, lerp} from '../../kit/gerak';
import {AksiDudung, AksiSakedap, EkspresiSakedap, Titik, Urut, Wajah, campurTitik, siku} from '../../kit/sakedap/rangka';
import type {V3} from '../dasar';

export const u = (x: number) => (x - 540) / 1000;
export const v = (y: number) => (1790 - y) / 1000;

export type PropsTokoh3D = {
  /** Telapak kaki di dunia 3D. */
  posisi?: V3;
  /** Putaran badan (radian); 0 = menghadap kamera, positif = menoleh ke kanan layar. */
  hadap?: number;
  skala?: number;
  ekspresi?: Urut<EkspresiSakedap>;
  /** Rentang detik tokoh ini bicara. Bawaan: otomatis dari dialog di narasi.txt; [] = mulut diam. */
  bicara?: [number, number][];
  /** Arah pandang mata [-1..1, -1..1]; kanan dan bawah layar positif. */
  lirik?: [number, number];
  fase?: number;
};

/** `gembul` = kepala besar, kaki pendek (±2,5 kepala). `ramping` = kepala lebih kecil, badan dan kaki lebih tinggi (±3 kepala); tinggi
 *  tubuh seluruhnya tetap, jadi bidikan kamera tidak perlu diubah. Pakai satu pilihan untuk semua tokoh dalam satu video. */
export type Proporsi = 'gembul' | 'ramping';
/** `naik` = badan terangkat sebanyak kaki memanjang, `kepala` = skala kepala, `y` = pusat kepala dari pinggang yang belum naik. */
export const ukurProporsi = (p: Proporsi, pusat: number, jari: number) => {
  const kepala = p === 'ramping' ? 0.8 : 1;
  return {naik: p === 'ramping' ? 0.115 : 0, kepala, y: pusat - jari * (1 - kepala)};
};

// ---------------------------------------------------------------- geometri
/** Geometri yang dibuat ulang tiap bingkai dibuang sesudah dipakai supaya memori render tidak menumpuk. */
export function useGeo<T extends THREE.BufferGeometry>(buat: () => T, kunci: React.DependencyList): T {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const g = useMemo(buat, kunci);
  useEffect(() => () => g.dispose(), [g]);
  return g;
}

/** Bola yang dikotakkan (superelipsoid): n = 2 bola biasa, makin besar makin kotak. */
export const geoGembul = (rx: number, ry: number, rz: number, n = 2.6, sudut = Math.PI): THREE.BufferGeometry => {
  const g = new THREE.SphereGeometry(1, 56, 40, 0, Math.PI * 2, 0, sudut);
  const p = g.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) {
    const [x, y, z] = [p.getX(i), p.getY(i), p.getZ(i)];
    const s = (Math.abs(x) ** n + Math.abs(y) ** n + Math.abs(z) ** n) ** (-1 / n);
    p.setXYZ(i, x * s * rx, y * s * ry, z * s * rz);
  }
  g.computeVertexNormals();
  // tepi kiri dan kanan kulit bola bertemu di satu garis: samakan normalnya supaya tidak tampak jahitan
  const nn = g.attributes.normal as THREE.BufferAttribute;
  for (let r = 0; r <= 40; r++) {
    const a = r * 57, b = a + 56;
    if (b >= nn.count) break;
    const m = new THREE.Vector3(nn.getX(a) + nn.getX(b), nn.getY(a) + nn.getY(b), nn.getZ(a) + nn.getZ(b)).normalize();
    nn.setXYZ(a, m.x, m.y, m.z);
    nn.setXYZ(b, m.x, m.y, m.z);
  }
  return g;
};

/** Tabung melengkung melewati titik-titik dengan jari-jari berbeda dan ujung membulat (rambut, kumis, lengan). */
export const geoTabung = (titik: V3[], jari: number[], ruas = 28, sisi = 18): THREE.BufferGeometry => {
  const kurva = new THREE.CatmullRomCurve3(titik.map((p) => new THREE.Vector3(...p)), false, 'catmullrom', 0.5);
  const bingkai = kurva.computeFrenetFrames(ruas, false);
  const jariDi = (p: number) => {
    const x = p * (jari.length - 1), i = Math.min(jari.length - 2, Math.floor(x)), q = x - i, s = q * q * (3 - 2 * q);
    return jari.length === 1 ? jari[0] : lerp(jari[i], jari[i + 1], s);
  };
  const cincin: {c: THREE.Vector3; r: number; k: number}[] = [];
  const T0 = bingkai.tangents[0], T1 = bingkai.tangents[ruas];
  for (let i = 6; i > 0; i--) {
    const a = (i / 6) * (Math.PI / 2);
    cincin.push({c: kurva.getPoint(0).addScaledVector(T0, -jariDi(0) * Math.sin(a)), r: jariDi(0) * Math.cos(a), k: 0});
  }
  for (let i = 0; i <= ruas; i++) cincin.push({c: kurva.getPoint(i / ruas), r: jariDi(i / ruas), k: i});
  for (let i = 1; i <= 6; i++) {
    const a = (i / 6) * (Math.PI / 2);
    cincin.push({c: kurva.getPoint(1).addScaledVector(T1, jariDi(1) * Math.sin(a)), r: jariDi(1) * Math.cos(a), k: ruas});
  }
  const pos: number[] = [], idx: number[] = [];
  for (const {c, r, k} of cincin) {
    for (let j = 0; j < sisi; j++) {
      const a = (j / sisi) * Math.PI * 2;
      const d = bingkai.normals[k].clone().multiplyScalar(Math.cos(a)).addScaledVector(bingkai.binormals[k], Math.sin(a));
      pos.push(c.x + d.x * r, c.y + d.y * r, c.z + d.z * r);
    }
  }
  for (let i = 0; i < cincin.length - 1; i++) {
    for (let j = 0; j < sisi; j++) {
      const a = i * sisi + j, b = i * sisi + ((j + 1) % sisi), c = a + sisi, d = b + sisi;
      idx.push(a, b, d, a, d, c);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
};

// ---------------------------------------------------------------- bahan
export type Bahan = 'kulit' | 'kain' | 'plastik' | 'rambut' | 'keramik';
const SIFAT: Record<Bahan, Partial<THREE.MeshPhysicalMaterialParameters>> = {
  kulit: {roughness: 0.52, clearcoat: 0.18, clearcoatRoughness: 0.5, sheen: 0.25, sheenRoughness: 0.5, sheenColor: '#ff7a55'},
  kain: {roughness: 0.82, sheen: 0.18, sheenRoughness: 0.4, sheenColor: '#ffffff'},
  plastik: {roughness: 0.28, clearcoat: 0.8, clearcoatRoughness: 0.18},
  rambut: {roughness: 0.38, clearcoat: 0.45, clearcoatRoughness: 0.3, sheen: 0.4, sheenColor: '#a98be0'},
  keramik: {roughness: 0.16, clearcoat: 1, clearcoatRoughness: 0.08},
};
export const Vinil: React.FC<{warna: string; bahan?: Bahan; duaSisi?: boolean}> = ({warna, bahan = 'plastik', duaSisi}) => (
  <meshPhysicalMaterial color={warna} {...(SIFAT[bahan] as object)} side={duaSisi ? THREE.DoubleSide : THREE.FrontSide} />
);

/** Satu bentuk berbahan vinil. */
export const Isi: React.FC<{geo: THREE.BufferGeometry; warna: string; bahan?: Bahan; posisi?: V3; rotasi?: V3; skala?: V3 | number; bayangan?: boolean; duaSisi?: boolean}> = ({geo, warna, bahan, posisi, rotasi, skala, bayangan = true, duaSisi}) => (
  <mesh geometry={geo} position={posisi} rotation={rotasi} scale={skala} castShadow={bayangan} receiveShadow>
    <Vinil warna={warna} bahan={bahan} duaSisi={duaSisi} />
  </mesh>
);

export const Gembul: React.FC<{r: V3; n?: number; sudut?: number; warna: string; bahan?: Bahan; posisi?: V3; rotasi?: V3; skala?: V3 | number; bayangan?: boolean; duaSisi?: boolean}> = ({r, n = 2.6, sudut, ...p}) => {
  const geo = useGeo(() => geoGembul(r[0], r[1], r[2], n, sudut), [r[0], r[1], r[2], n, sudut]);
  return <Isi geo={geo} {...p} />;
};

export const Tabung: React.FC<{titik: V3[]; jari: number[]; warna: string; bahan?: Bahan; posisi?: V3; rotasi?: V3; skala?: V3 | number; bayangan?: boolean; ruas?: number}> = ({titik, jari, ruas, ...p}) => {
  const geo = useGeo(() => geoTabung(titik, jari, ruas), [JSON.stringify(titik), JSON.stringify(jari), ruas]);
  return <Isi geo={geo} {...p} />;
};

// ---------------------------------------------------------------- wajah
/** Permukaan tempat wajah menempel: kedalaman z di (x, y), semuanya relatif ke pusat kepala. */
export type Muka3D = (x: number, y: number) => number;
export const mukaGembul = (rx: number, ry: number, rz: number, n = 2.6): Muka3D => (x, y) =>
  rz * Math.max(0.02, 1 - Math.min(1, Math.abs(x / rx)) ** n - Math.min(1, Math.abs(y / ry)) ** n) ** (1 / n);

export type Letak3D = {
  /** Jarak mata dari tengah, tinggi mata, jari-jari mata. */
  mata: [number, number]; rx: number; ry: number; kelopak: string;
  alis: number; panjangAlis: number; tebalAlis: number; warnaAlis: string;
  mulut: [number, number];
};

const asin = (x: number) => Math.asin(Math.min(1, Math.max(-1, x)));

const Mata3D: React.FC<{x: number; l: Letak3D; muka: Muka3D; w: Wajah; tutup: [number, number]; kedip: boolean; lirik: [number, number]}> = ({x, l, muka, w, tutup, kedip, lirik}) => {
  const [rx, ry] = [l.rx * w.mata, l.ry * w.mata];
  const y = l.mata[1];
  const p = kedip ? 0.96 : (tutup[0] + tutup[1]) / 2;
  const miring = kedip ? 0 : Math.atan((-(tutup[1] - tutup[0]) * ry) / rx);
  const pupil = 0.47 * w.pupil;
  const bola = useGeo(() => new THREE.SphereGeometry(1, 36, 28), []);
  const topiAtas = useGeo(() => new THREE.SphereGeometry(1.07, 40, 20, 0, Math.PI * 2, 0, Math.PI / 2), []);
  const titik = useGeo(() => new THREE.SphereGeometry(1.012, 32, 12, 0, Math.PI * 2, 0, pupil), [pupil]);
  return (
    <group position={[x, y, muka(x, y) - rx * 0.32]} scale={[rx, ry, rx * 0.82]}>
      <mesh geometry={bola} receiveShadow><meshPhysicalMaterial color="#ffffff" roughness={0.12} clearcoat={1} clearcoatRoughness={0.05} /></mesh>
      <group rotation={[lirik[1] * 0.5 + 0.06, lirik[0] * 0.6, 0]}>
        <mesh geometry={titik} rotation={[Math.PI / 2, 0, 0]}><meshPhysicalMaterial color="#120a1c" roughness={0.08} clearcoat={1} /></mesh>
        <mesh position={[-0.17 * w.pupil, 0.2 * w.pupil, 0.99]} scale={0.1 + 0.03 * w.pupil}><sphereGeometry args={[1, 16, 12]} /><meshBasicMaterial color="#ffffff" toneMapped={false} /></mesh>
      </group>
      {p > 0.02 ? (
        <group rotation={[0, 0, miring]}>
          <mesh geometry={topiAtas} rotation={[asin(2 * p - 1), 0, 0]} castShadow><Vinil warna={l.kelopak} bahan="kulit" duaSisi /></mesh>
        </group>
      ) : null}
      {w.bawah > 0.03 && !kedip ? (
        <mesh geometry={topiAtas} rotation={[Math.PI - asin(2 * w.bawah - 1), 0, 0]}><Vinil warna={l.kelopak} bahan="kulit" duaSisi /></mesh>
      ) : null}
    </group>
  );
};

const bez = (a: number, b: number, c: number, d: number, t: number) => (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d;

/** Mulut yang menempel di lengkung wajah. Angka bentuknya sama dengan kit 2D (px), jadi ekspresinya juga sama. */
export const Mulut3D: React.FC<{c: [number, number]; w: Wajah; suara: number; muka: Muka3D; bibir?: string}> = ({c, w, suara, muka, bibir = '#5b1c2a'}) => {
  const bicara = suara > 0;
  const o = bicara ? 14 + 62 * suara : w.buka;
  const lebar = bicara ? lerp(w.lebar, 88, 0.55) : w.lebar;
  const bulat = bicara ? 0.5 : w.bulat, gigi = bicara ? 0.3 : w.gigi;
  const kunci = [o, lebar, bulat, gigi, w.lengkung, c[0], c[1]].map((n) => n.toFixed(3)).join();
  const terbuka = o > 3;
  const bagian = useMemo(() => {
    const atas = w.lengkung * 0.6 - bulat * o, bawah = w.lengkung * 0.6 + o * 1.7, ujung = -w.lengkung * 0.6;
    const N = 30;
    const tepi = (t: number): [number, number, number] => [
      bez(-lebar, -lebar * 0.75, lebar * 0.75, lebar, t), bez(ujung, atas, atas, ujung, t), bez(ujung, bawah, bawah, ujung, t)];
    const di = (x: number, y: number, maju: number): V3 => {                // px (y ke bawah) → titik di permukaan wajah
      const X = c[0] + x / 1000, Y = c[1] - y / 1000;
      return [X, Y, muka(X, Y) + maju];
    };
    const pita = (dari: number, sampai: number, maju: number, sempit = 1) => {   // bagian mulut antara dua pecahan tinggi
      const g = new THREE.BufferGeometry(), pos: number[] = [], idx: number[] = [], M = 6;
      for (let i = 0; i <= N; i++) {
        const [x, a, b] = tepi(0.5 + (i / N - 0.5) * sempit);
        for (let j = 0; j <= M; j++) pos.push(...di(x, lerp(a, b, lerp(dari, sampai, j / M)), maju));
      }
      for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
        const a = i * (M + 1) + j, b = a + M + 1;
        idx.push(a, a + 1, b, b, a + 1, b + 1);
      }
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx);
      g.computeVertexNormals();
      return g;
    };
    const garis = (sisi: 1 | 2) => Array.from({length: 13}, (_, i) => { const e = tepi(i / 12); return di(e[0], e[sisi], 0.004); });
    const tabung = (g: V3[]) => geoTabung(g, [0.0085, 0.011, 0.0085], 26, 10);
    return {
      dalam: terbuka ? pita(0, 1, 0.003) : null,
      gigi: terbuka && gigi > 0.05 ? pita(0, Math.min(0.94, gigi), 0.0065, 0.94) : null,
      sela: terbuka && gigi > 0.9 ? geoTabung(Array.from({length: 9}, (_, i) => { const e = tepi(0.06 + (i / 8) * 0.88); return di(e[0], lerp(e[1], e[2], 0.5), 0.0065); }), [0.0022], 20, 6) : null,
      lidah: terbuka && gigi <= 0.9 ? pita(0.62, 0.97, 0.005, 0.62) : null,
      bibirAtas: tabung(garis(1)), bibirBawah: terbuka ? tabung(garis(2)) : null,
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kunci, muka]);
  useEffect(() => () => Object.values(bagian).forEach((g) => g?.dispose()), [bagian]);
  return (
    <group>
      {bagian.dalam ? <mesh geometry={bagian.dalam}><meshStandardMaterial color="#5a1024" roughness={0.9} side={THREE.DoubleSide} /></mesh> : null}
      {bagian.lidah ? <Isi geo={bagian.lidah} warna="#ff5c5c" bahan="kulit" duaSisi bayangan={false} /> : null}
      {bagian.gigi ? <Isi geo={bagian.gigi} warna="#ffffff" bahan="keramik" duaSisi bayangan={false} /> : null}
      {bagian.sela ? <mesh geometry={bagian.sela}><meshStandardMaterial color="#b9b3c4" /></mesh> : null}
      <Isi geo={bagian.bibirAtas} warna={bibir} bahan="kulit" bayangan={false} />
      {bagian.bibirBawah ? <Isi geo={bagian.bibirBawah} warna={bibir} bahan="kulit" bayangan={false} /> : null}
    </group>
  );
};

export const Wajah3D: React.FC<{l: Letak3D; w: Wajah; muka: Muka3D; t: number; fase: number; suara: number; lirik?: [number, number]; tanpaMulut?: boolean}> = ({l, w, muka, t, fase, suara, lirik = [0, 0], tanpaMulut}) => {
  const kedip = (t + fase * 1.7 + 0.9) % 3.3 < 0.12;
  const n = l.panjangAlis / 2;
  const alis = (sisi: -1 | 1, [dy, putar]: [number, number]) => {
    const x = sisi * l.mata[0] * 1.03, y = l.alis;
    const z = (dx: number) => muka(x + dx, y) - muka(x, y);
    return (
      <Tabung titik={[[-n, -0.012, z(-n)], [0, 0.014, 0.004], [n, -0.012, z(n)]]} jari={[l.tebalAlis * 0.36, l.tebalAlis * 0.55, l.tebalAlis * 0.36]} warna={l.warnaAlis} bahan="rambut"
        posisi={[x, y - dy / 1000 + suara * 0.008, muka(x, y) + l.tebalAlis * 0.45]} rotasi={[0, 0, (-putar * Math.PI) / 180]} />
    );
  };
  return (
    <group>
      <Mata3D x={-l.mata[0]} l={l} muka={muka} w={w} tutup={w.kelopakL} kedip={kedip} lirik={lirik} />
      <Mata3D x={l.mata[0]} l={l} muka={muka} w={w} tutup={w.kelopakR} kedip={kedip} lirik={lirik} />
      {alis(-1, w.alisL)}
      {alis(1, w.alisR)}
      {tanpaMulut ? null : <Mulut3D c={l.mulut} w={w} suara={suara} muka={muka} />}
    </group>
  );
};

// ---------------------------------------------------------------- lengan dan kaki
/** Seberapa jauh tangan maju ke arah kamera untuk tiap aksi: [kiri layar, kanan layar]. */
export const majuTangan = (aksi: AksiSakedap | AksiDudung, t: number, fase: number, suara: number): [number, number] => {
  switch (aksi) {
    case 'gestur': return [0.26, 0.28];
    case 'lambai': return [0.06, 0.14];
    case 'tunjuk': return [0.06, 0.3];
    case 'jempol': return [0.06, 0.34];
    case 'pinggang': return [0.12, 0.12];
    case 'angkat': return [0.08, 0.08];
    case 'jalan': return [0.04 + goyang(t, 0.16, 1.6, fase), 0.04 - goyang(t, 0.16, 1.6, fase)];
    case 'tepok': return [0.33, 0.06];
    case 'sandal': return [0.06, 0.16];
    case 'buku': return [0.26, 0.26];
    default: return [0.06, suara > 0 ? 0.24 : 0.06];
  }
};

export const Lengan3D: React.FC<{bahu: Titik; tangan: Titik; maju: number; sisi: number; lengan: string; kulit: string; jempol?: boolean; telunjuk?: boolean; panjang?: boolean; /** 0..1: telapak terbuka menempel di dahi (`tepok`); sikunya keluar ke samping supaya mata tetap terlihat. */ telapak?: number; bahan?: Bahan}> = ({bahu, tangan, maju, sisi, lengan, kulit, jempol, telunjuk, panjang, telapak = 0, bahan = 'kain'}) => {
  const s0 = siku(bahu, tangan, sisi), s = campurTitik(s0, [540 + Math.sign(bahu[0] - 540) * 425, 760], telapak);
  const B: V3 = [u(bahu[0]), v(bahu[1]), 0], S: V3 = [u(s[0]), v(s[1]), maju * lerp(0.35, 0.6, telapak)], T: V3 = [u(tangan[0]), v(tangan[1]) - 0.055 * telapak, maju];
  const arah = new THREE.Vector3(T[0] - S[0], T[1] - S[1], T[2] - S[2]).normalize();
  const tengah = (a: V3, b: V3, p: number): V3 => [lerp(a[0], b[0], p), lerp(a[1], b[1], p), lerp(a[2], b[2], p)];
  const luar = Math.sign(B[0]) || 1;
  const jari = (dx: number, dy: number, dz: number): V3 => [T[0] + dx, T[1] + dy, T[2] + dz];
  const ujungLengan = panjang ? tengah(S, T, 0.72) : S;
  return (
    <group>
      <Tabung titik={[S, tengah(S, T, 0.5), T]} jari={[0.044, 0.04, 0.036]} warna={kulit} bahan="kulit" />
      <Tabung titik={panjang ? [B, tengah(B, S, 0.55), S, ujungLengan] : [B, tengah(B, S, 0.5), tengah(B, S, 0.94)]} jari={panjang ? [0.072, 0.066, 0.06, 0.066] : [0.07, 0.066, 0.068]} warna={lengan} bahan={bahan} />
      <Gembul r={[0.056, 0.06, 0.05]} n={2.3} warna={kulit} bahan="kulit" posisi={T} />
      {telapak > 0.4 ? (
        <group position={T} rotation={[0, -luar * 0.18, -luar * 0.3]} scale={[-luar, 1, 1]}>
          <Gembul r={[0.07, 0.072, 0.034]} n={2.5} warna={kulit} bahan="kulit" posisi={[0.03, 0, 0]} />
          {[0.054, 0.02, -0.015, -0.049].map((y, i) => <Tabung key={y} titik={[[0.07, y * 0.9, 0], [0.13, y * 1.15, 0.004], [[0.185, 0.2, 0.192, 0.165][i], y * 1.35, -0.012]]} jari={[0.02, 0.0195, 0.017]} warna={kulit} bahan="kulit" ruas={10} />)}
          <Tabung titik={[[0.01, 0.05, 0], [0.05, 0.105, 0.004], [0.085, 0.125, 0]]} jari={[0.024, 0.021, 0.018]} warna={kulit} bahan="kulit" ruas={10} />
        </group>
      ) : jempol ? <Tabung titik={[T, jari(-luar * 0.006, 0.055, 0.01), jari(-luar * 0.002, 0.1, 0.004)]} jari={[0.026, 0.024, 0.022]} warna={kulit} bahan="kulit" />
        : <Tabung titik={[T, jari(-luar * 0.045, 0.028, 0.03)]} jari={[0.022, 0.019]} warna={kulit} bahan="kulit" ruas={8} />}
      {telunjuk ? <Tabung titik={[T, jari(arah.x * 0.07, arah.y * 0.07 + 0.012, arah.z * 0.07), jari(arah.x * 0.125, arah.y * 0.125 + 0.014, arah.z * 0.125)]} jari={[0.024, 0.021, 0.019]} warna={kulit} bahan="kulit" /> : null}
    </group>
  );
};

/** Sandal jepit; ujung depan ke arah +z. `jepit` = geser tiang tali ke samping, supaya jatuh di sela jempol saat dipakai. */
export const Sandal3D: React.FC<{alas?: string; tali: string; posisi?: V3; rotasi?: V3; skala?: number; jepit?: number}> = ({alas = '#ffffff', tali, posisi, rotasi, skala = 1, jepit = 0}) => (
  <group position={posisi} rotation={rotasi} scale={skala}>
    <Gembul r={[0.078, 0.02, 0.135]} n={3} warna={alas} posisi={[0, 0.02, 0.02]} />
    {[-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.068, 0.03, -0.012], [s * 0.052, 0.094, 0.04], [jepit, 0.093, 0.103]]} jari={[0.013, 0.013, 0.01]} warna={tali} />)}
    <Tabung titik={[[jepit, 0.093, 0.103], [jepit, 0.068, 0.119], [jepit, 0.034, 0.121]]} jari={[0.009, 0.0065, 0.0065]} warna={tali} />
  </group>
);

/** Tiang tali sandal lewat di sela jempol dan jari kedua; jari-jari di bawah ini memberi celah selebar tiang itu. */
const SELA_JEMPOL = -0.014;
/** Jari kaki dari jempol (sisi dalam) ke kelingking: [geser ke luar, jari-jari, maju]. */
const JARI_KAKI = [[-0.042, 0.0205, 0.092], [0.008, 0.015, 0.096], [0.029, 0.0138, 0.09], [0.047, 0.0128, 0.079], [0.061, 0.0118, 0.063]] as const;

/** Kaki kiri dan kanan layar. `ayun` = maju mundur saat berjalan, `angkat` = tinggi telapak. */
export const Kaki3D: React.FC<{x: number; dari: number; celana?: {warna: string; sampai: number; jari: number}; kulit: string; sandal: {alas: string; tali: string}; ayun?: number; angkat?: number}> = ({x, dari, celana, kulit, sandal, ayun = 0, angkat = 0}) => {
  const kaki: V3 = [x * 1.02, 0.075 + angkat, ayun];
  const lutut: V3 = [x, lerp(dari, kaki[1], 0.5), ayun * 0.45 + angkat * 0.6];
  const p = celana ? (dari - celana.sampai) / (dari - 0.075) : 0;
  return (
    <group>
      <Tabung titik={[[x * 0.92, dari, 0], lutut, kaki]} jari={[0.05, 0.04, 0.036]} warna={kulit} bahan="kulit" />
      {celana ? <Tabung titik={[[x * 0.9, dari, 0], [lerp(x * 0.9, kaki[0], p * 0.5), lerp(dari, kaki[1], p * 0.5), ayun * p * 0.4], [lerp(x * 0.9, kaki[0], p), lerp(dari, kaki[1], p), ayun * p]]} jari={[celana.jari, celana.jari * 1.02, celana.jari]} warna={celana.warna} bahan="kain" /> : null}
      <Gembul r={[0.056, 0.04, 0.095]} n={2.3} warna={kulit} bahan="kulit" posisi={[kaki[0], angkat + 0.062, ayun + 0.035]} />
      <group position={[kaki[0], angkat + 0.056, ayun + 0.035]} rotation={[0, Math.sign(x) * 0.12, 0]}>
        {JARI_KAKI.map(([dx, r, z]) => <Gembul key={dx} r={[r, r * 0.95, r * 1.6]} n={2.2} warna={kulit} bahan="kulit" posisi={[Math.sign(x) * dx, r - 0.016, z]} />)}
      </group>
      <Sandal3D alas={sandal.alas} tali={sandal.tali} posisi={[kaki[0], angkat, ayun + 0.02]} rotasi={[0, Math.sign(x) * 0.12, 0]} jepit={Math.sign(x) * SELA_JEMPOL} />
    </group>
  );
};

/** Wadah tokoh: posisi, arah, lentur saat ganti ekspresi (melebar bila memendek). */
export const Wadah3D: React.FC<{posisi?: V3; hadap?: number; skala?: number; tegak?: number; naik?: number; miring?: number; children: React.ReactNode}> = ({posisi = [0, 0, 0], hadap = 0, skala = 1, tegak = 1, naik = 0, miring = 0, children}) => (
  <group position={[posisi[0], posisi[1] + naik * skala, posisi[2]]} rotation={[0, hadap, 0]} scale={skala}>
    <group rotation={[0, 0, miring]} scale={[2 - tegak, tegak, 2 - tegak]}>{children}</group>
  </group>
);
