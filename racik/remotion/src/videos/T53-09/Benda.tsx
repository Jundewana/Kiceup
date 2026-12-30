// Benda 3D khusus T53-09: tablet formulir yang digenggam Ujang, angka 0 yang copot, dua batang cokelat, dan balok nama beserta gelarnya.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import {FONT_ISI, FONT_JUDUL, TINTA, WARNA, goyang, lerp, masuk, pop, useDetik} from '../../kit';
import {Euis3D, Gembul, KunciKamera, Tabung, Ujang3D, V3, Vinil} from '../../kit3d';

// ---------------------------------------------------------------- kamera
const PER_PX = (2 * Math.tan((17 * Math.PI) / 180)) / 1920;
/** `y` = tinggi titik acuan di dunia, `px` = letaknya di layar (px dari atas). */
export type Bidik = {y: number; px: number; jarak: number; x?: number; z?: number; putar?: number; dongak?: number};
const kunci = (t: number, b: Bidik): KunciKamera => {
  const {y, px, jarak, x = 0, z = 0, putar = 0, dongak = 0} = b, cy = y - (960 - px) * jarak * PER_PX;
  return {t, fov: 34, lihat: [x, cy, z], pos: [x + Math.sin(putar) * Math.cos(dongak) * jarak, cy + Math.sin(dongak) * jarak, z + Math.cos(putar) * Math.cos(dongak) * jarak]};
};
export const pelan = (dari: number, sampai: number, a: Bidik, b: Partial<Bidik> = {jarak: a.jarak * 0.93}): KunciKamera[] => [kunci(dari, a), kunci(Math.max(sampai, dari + 0.1), {...a, ...b})];

// ---------------------------------------------------------------- tokoh
export const Ujang: React.FC<React.ComponentProps<typeof Ujang3D>> = (p) => <Ujang3D {...p} proporsi="ramping" />;
export const Euis: React.FC<React.ComponentProps<typeof Euis3D>> = (p) => <Euis3D {...p} proporsi="ramping" />;

const kanvas = (w: number, h: number, gambar: (g: CanvasRenderingContext2D) => void) => {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d')!;
  g.textAlign = 'center'; g.textBaseline = 'middle';
  gambar(g);
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 16;
  return tx;
};

// ---------------------------------------------------------------- tablet
export type Layar = 'utuh' | 'copot' | 'terkirim';
const L = 0.66, T = 0.5, PUSAT: V3 = [0, 0.73, 0.36];
/** Letak angka 0 di layar, relatif ke pusat tablet. */
const NOL_X = 0.163, NOL_Y = -0.075;
const gambarLayar = (isi: Layar) => kanvas(1056, 800, (g) => {
  g.fillStyle = isi === 'terkirim' ? WARNA.hijau : '#ffffff'; g.fillRect(0, 0, 1056, 800);
  if (isi === 'terkirim') {
    g.strokeStyle = '#ffffff'; g.lineWidth = 64; g.lineCap = 'round'; g.lineJoin = 'round';
    g.beginPath(); g.moveTo(400, 290); g.lineTo(500, 390); g.lineTo(670, 190); g.stroke();
    g.fillStyle = '#ffffff'; g.font = `190px ${FONT_JUDUL}`; g.fillText('TERKIRIM', 528, 590);
    return;
  }
  g.fillStyle = WARNA.ungu; g.fillRect(0, 0, 1056, 190);
  g.fillStyle = '#ffffff'; g.font = `120px ${FONT_JUDUL}`; g.fillText('FORMULIR', 528, 102);
  g.fillStyle = TINTA; g.font = `800 78px ${FONT_ISI}`; g.textAlign = 'left'; g.fillText('IPK', 110, 268);
  g.strokeStyle = TINTA; g.lineWidth = 10; g.beginPath(); g.roundRect(100, 326, 856, 390, 36); g.stroke();
  g.font = `330px ${FONT_JUDUL}`; g.textAlign = 'right'; g.fillText('3,7', 706, 534);
  if (isi === 'copot') {
    g.strokeStyle = WARNA.merah; g.lineWidth = 9; g.setLineDash([24, 18]); g.beginPath(); g.roundRect(722, 392, 134, 270, 60); g.stroke();
  }
});

/** Angka 0 merah: cincin lonjong setebal hurufnya. */
export const Nol: React.FC<{posisi: V3; rotasi?: V3; skala?: V3 | number}> = ({posisi, rotasi, skala = 1}) => {
  const titik = useMemo(() => Array.from({length: 33}, (_, i): V3 => { const a = (i / 32) * Math.PI * 2; return [Math.sin(a) * 0.032, Math.cos(a) * 0.07, 0]; }), []);
  return <group position={posisi} rotation={rotasi} scale={skala}><Tabung titik={titik} jari={[0.0165]} warna={WARNA.merah} ruas={60} /></group>;
};

/** Tablet dan kedua tangan yang mencengkeram sisinya; jari menutup di depan bingkai. */
export const Tablet: React.FC<{layar: Layar; /** Detik angka 0 lepas dan jatuh ke lantai. */ copot?: number; numpang?: boolean}> = ({layar, copot, numpang}) => {
  const t = useDetik(), d = copot === undefined ? -1 : t - copot;
  const isi: Layar = copot !== undefined && d < 0 ? 'utuh' : layar;
  const tx = useMemo(() => gambarLayar(isi), [isi]);
  // jatuh, memantul dua kali, lalu rebah di lantai depan kaki
  const y0 = PUSAT[1] + NOL_Y, lantai = 0.02, G = 5.2, t1 = Math.sqrt((2 * (y0 - 0.09)) / G);
  const v1 = 1.25, t2 = (2 * v1) / G;
  const jatuh = (): [number, number, number] => {
    if (d < t1) return [y0 - (G * d * d) / 2, (d / t1) * 0.04, d * 3];
    if (d < t1 + t2) { const e = d - t1; return [0.09 + v1 * e - (G * e * e) / 2, 0.04 + (e / t2) * 0.07, t1 * 3 + e * 4]; }
    const e = Math.min(1, (d - t1 - t2) / 0.22);
    return [lerp(0.09, lantai, e * e), 0.11 + e * 0.02, lerp(t1 * 3 + t2 * 4, Math.PI / 2 + Math.PI, e)];
  };
  const [ny, nz, putar] = d >= 0 ? jatuh() : [y0, 0, 0];
  return (
    <group>
      <group position={PUSAT}>
        <Gembul r={[L / 2 + 0.03, T / 2 + 0.03, 0.022]} n={9} warna={TINTA} posisi={[0, 0, -0.012]} />
        <mesh position={[0, 0, 0.0125]}><planeGeometry args={[L, T]} /><meshBasicMaterial map={tx} toneMapped={false} /></mesh>
        {[-1, 1].map((s) => (
          <group key={s} position={[s * (L / 2 + 0.035), -0.05, 0]}>
            <Gembul r={[0.05, 0.075, 0.05]} n={2.3} warna="#F2AE7A" bahan="kulit" posisi={[s * 0.014, 0, -0.02]} />
            {[0.045, 0.012, -0.021, -0.052].map((dy) => <Tabung key={dy} titik={[[s * 0.045, dy, 0.006], [s * 0.012, dy, 0.036], [-s * 0.034, dy, 0.03]]} jari={[0.018, 0.018, 0.015]} warna="#F2AE7A" bahan="kulit" ruas={8} />)}
          </group>
        ))}
      </group>
      {copot !== undefined ? <Nol posisi={[NOL_X, ny, PUSAT[2] + 0.03 + nz]} rotasi={[putar, 0, 0]} /> : null}
      {numpang ? <Nol posisi={[0.2, PUSAT[1] + T / 2 + 0.03 + 0.0865 + Math.abs(goyang(t, 0.012, 1.2)), PUSAT[2] - 0.012]} rotasi={[0, 0, goyang(t, 0.1, 1.2)]} /> : null}
    </group>
  );
};

// ---------------------------------------------------------------- cokelat
const PANJANG = 1, TEBAL = 0.3, COKELAT = '#6B3A1E';
/** Satu batang cokelat menghadap kamera. `iris` = detik dipotong, `ambil` = detik 7/10 bagiannya diambil (sisanya memucat). */
export const Cokelat: React.FC<{y: number; kolom: number; baris: number; iris: number; ambil: number}> = ({y, kolom, baris, iris, ambil}) => {
  const t = useDetik(), w = PANJANG / kolom, h = TEBAL / baris;
  const buka = masuk(t, iris, 0.25), celah = lerp(0, Math.min(0.016, w * 0.14), buka);
  return (
    <group position={[0, y, 0]}>
      <Gembul r={[PANJANG / 2 + 0.035, TEBAL / 2 + 0.035, 0.02]} n={12} warna={WARNA.putih} posisi={[0, 0, -0.04]} />
      {Array.from({length: kolom * baris}, (_, i) => {
        const k = i % kolom, b = Math.floor(i / kolom), diambil = k < kolom * 0.7;
        const p = masuk(t, ambil + k * (0.45 / kolom), 0.2);
        return (
          <mesh key={i} position={[-PANJANG / 2 + (k + 0.5) * w, TEBAL / 2 - (b + 0.5) * h, diambil ? p * 0.05 : 0]} castShadow receiveShadow>
            <boxGeometry args={[w - celah, h - (baris > 1 ? celah : 0), 0.05]} />
            <Vinil warna={diambil ? '#' + new THREE.Color(COKELAT).lerp(new THREE.Color('#8A4B22'), p).getHexString() : '#' + new THREE.Color(COKELAT).lerp(new THREE.Color('#EBD9C2'), p).getHexString()} />
          </mesh>
        );
      })}
    </group>
  );
};

/** Garis tegak yang menunjukkan ujung bagian yang diambil jatuh di titik yang sama. */
export const GarisSama: React.FC<{mulai: number; atas: number; bawah: number}> = ({mulai, atas, bawah}) => {
  const p = masuk(useDetik(), mulai, 0.35);
  return p <= 0.02 ? null : <Tabung titik={[[PANJANG * 0.2, atas, 0.09], [PANJANG * 0.2, lerp(atas, bawah, p), 0.09]]} jari={[0.012]} warna={WARNA.hijau} ruas={8} bayangan={false} />;
};

// ---------------------------------------------------------------- balok nama
export const TINGGI_BALOK = 0.34;
const MEJA = 0.76;
const Balok: React.FC<{teks: string; lebar: number; warna: string; tinta?: string; posisi: V3; rotasi?: V3; skala?: V3}> = ({teks, lebar, warna, tinta = TINTA, posisi, rotasi, skala}) => {
  const tx = useMemo(() => kanvas(Math.round(lebar * 1500), 510, (g) => {
    g.fillStyle = tinta; g.font = `360px ${FONT_JUDUL}`; g.fillText(teks, (lebar * 1500) / 2, 262, lebar * 1500 * 0.92);
  }), [teks, lebar, tinta]);
  return (
    <group position={posisi} rotation={rotasi} scale={skala}>
      <Gembul r={[lebar / 2, TINGGI_BALOK / 2, 0.075]} n={9} warna={warna} posisi={[0, TINGGI_BALOK / 2, 0]} />
      <mesh position={[0, TINGGI_BALOK / 2, 0.0765]}><planeGeometry args={[lebar * 0.98, TINGGI_BALOK * 0.98]} /><meshBasicMaterial map={tx} transparent toneMapped={false} /></mesh>
    </group>
  );
};

/** S. | UDIN | E. → S. melompat ke belakang nama → UDIN, S.E. → nama yang tidak diapit lagi roboh ke belakang. */
export const BalokNama: React.FC<{s?: number; e?: number; satu?: number; lompat?: number; roboh?: number}> = ({s = -9, e = -9, satu = 999, lompat = 999, roboh = 999}) => {
  const t = useDetik(), Z = 0.85;
  const p = Math.min(1, Math.max(0, (t - lompat) / 0.55)), q = p * p * (3 - 2 * p);
  const nama = lerp(0, -0.22, q), sx = lerp(-0.42, 0.2, q), ex = lerp(0.42, 0.44, q);
  const muncul = (m: number): V3 => { const k = Math.max(0.001, pop(t, m, 230, 11)); return [k, k, k]; };
  const angguk = Math.max(0, Math.sin((t - satu) * 14)) * (t > satu && t < satu + 0.67 ? 0.05 : 0);
  const d = t - roboh, goyah = d > -0.45 && d < 0 ? Math.sin(d * 26) * 0.07 : 0;
  const rebah = d <= 0 ? goyah : d < 0.32 ? -(Math.PI / 2) * (d / 0.32) ** 2 : -(Math.PI / 2) + Math.max(0, Math.sin((d - 0.32) * 18)) * 0.09 * Math.max(0, 1 - (d - 0.32) / 0.18);
  return (
    <group position={[-0.02, MEJA, Z]} scale={0.9}>
      {/* meja lipat: balok berdiri di atasnya */}
      <Gembul r={[0.68, 0.03, 0.29]} n={10} warna="#2FB7A6" posisi={[0.02, -0.03, -0.13]} />
      {[-1, 1].map((a) => [-0.34, 0.08].map((z) => <Tabung key={`${a}${z}`} titik={[[0.02 + a * 0.58, -0.05, z], [0.02 + a * 0.6, -MEJA / 0.9 + 0.02, z]]} jari={[0.026, 0.022]} warna={TINTA} ruas={6} />))}
      {/* poros di tepi bawah belakang, supaya robohnya bertumpu di lantai */}
      <group position={[nama, 0, -0.075]} rotation={[rebah, 0, 0]}><Balok teks={p > 0.9 ? 'UDIN,' : 'UDIN'} lebar={0.56} warna={WARNA.putih} posisi={[0, 0, 0.075]} /></group>
      <Balok teks="S." lebar={0.22} warna={WARNA.kuning} posisi={[sx, Math.sin(p * Math.PI) * 0.62 + angguk, 0]} rotasi={[0, 0, -q * Math.PI * 2]} skala={muncul(s)} />
      <Balok teks="E." lebar={0.22} warna={WARNA.kuning} posisi={[ex, angguk, 0]} skala={muncul(e)} />
    </group>
  );
};
