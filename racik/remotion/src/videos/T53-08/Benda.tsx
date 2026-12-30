// Benda 3D khusus T53-08: gulungan resolusi yang terulur dari tangan Ujang sampai ke lantai, dan bidikan kamera.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import {FONT_ISI, FONT_JUDUL, TINTA, WARNA, goyang, useDetik} from '../../kit';
import {Euis3D, Gembul, KunciKamera, Sandal3D, Tabung, Ujang3D, V3} from '../../kit3d';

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

// ---------------------------------------------------------------- gulungan
const LEBAR = 0.68, LEMBAR = 0.36, BANYAK = 10;
export const PANJANG = LEMBAR * BANYAK;
const ATAS = 0.99, Z = 0.36, TEKUK = 0.07;
const LURUS = ATAS - TEKUK - 0.014, BUSUR = (TEKUK * Math.PI) / 2;

/** Titik gulungan sejauh `s` dari tepi atasnya: turun di depan badan, menekuk di lantai, lalu lurus ke arah kamera. */
export const titikKertas = (s: number): [number, number] => {
  if (s < LURUS) return [ATAS - s, Z];
  if (s < LURUS + BUSUR) {
    const a = (s - LURUS) / TEKUK;
    return [0.014 + TEKUK * (1 - Math.sin(a)), Z + TEKUK * (1 - Math.cos(a))];
  }
  return [0.014, Z + TEKUK + s - LURUS - BUSUR];
};

const PX = 768, TINGGI = Math.round((PX * LEMBAR) / LEBAR);
const LEMBARAN = ['#FFF6D8', '#FFE3EC', '#DDF3FF', '#E6F9E4'];
const gambar = () => {
  const c = document.createElement('canvas');
  c.width = PX; c.height = TINGGI * BANYAK;
  const g = c.getContext('2d')!;
  g.textAlign = 'center'; g.textBaseline = 'middle';
  for (let i = 0; i < BANYAK; i++) {
    const y = i * TINGGI, tahun = 2027 - i, akhir = i === BANYAK - 1;
    g.fillStyle = akhir ? WARNA.kuning : LEMBARAN[i % 4]; g.fillRect(0, y, PX, TINGGI);
    g.fillStyle = [WARNA.merah, WARNA.ungu][i % 2]; g.font = `150px ${FONT_JUDUL}`; g.fillText(`RESOLUSI ${tahun}`, PX / 2, y + TINGGI * 0.31, PX * 0.9);
    g.fillStyle = TINTA; g.font = `600 58px ${FONT_ISI}`;
    g.fillText(akhir ? 'Beli sandal' : 'Nyelesaiin', PX / 2, y + TINGGI * 0.64); g.fillText(akhir ? 'yang sepasang' : `resolusi ${tahun - 1}`, PX / 2, y + TINGGI * 0.82);
    g.strokeStyle = 'rgba(51,32,78,.35)'; g.lineWidth = 5; g.setLineDash([22, 16]); g.beginPath(); g.moveTo(0, y); g.lineTo(PX, y); g.stroke();
  }
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 16;
  return tx;
};

/** `ulur` = panjang yang sudah terbuka (0..PANJANG); sisanya masih tergulung di ujungnya. */
export const Gulungan: React.FC<{ulur: number; posisi?: V3; jari?: boolean}> = ({ulur, posisi, jari = true}) => {
  const L = Math.min(PANJANG, Math.max(0.1, ulur));
  const tx = useMemo(gambar, []);
  const geo = useMemo(() => {
    const n = 90, pos: number[] = [], uv: number[] = [], idx: number[] = [];
    for (let i = 0; i <= n; i++) {
      const s = (i / n) * L, [y, z] = titikKertas(s);
      pos.push(-LEBAR / 2, y, z, LEBAR / 2, y, z); uv.push(0, 1 - s / PANJANG, 1, 1 - s / PANJANG);
      if (i < n) idx.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx); g.computeVertexNormals();
    return g;
  }, [L]);
  const sisa = 1 - L / PANJANG, r = 0.022 + 0.05 * Math.sqrt(sisa), [y, z] = titikKertas(L);
  const rebah = L > LURUS;
  return (
    <group position={posisi}>
      <mesh geometry={geo} castShadow receiveShadow><meshStandardMaterial map={tx} roughness={0.9} side={THREE.DoubleSide} /></mesh>
      {sisa > 0.004 ? (
        <mesh position={[0, rebah ? Math.max(y, r) : y, rebah ? z : z + r]} rotation={[L / r, 0, Math.PI / 2]} castShadow><cylinderGeometry args={[r, r, LEBAR + 0.02, 28]} /><meshStandardMaterial color="#FFF6D8" roughness={0.85} /></mesh>
      ) : null}
      {jari ? [-1, 1].map((s) => (
        <group key={s} position={[s * (LEBAR / 2 - 0.02), ATAS - 0.03, Z]}>
          <Gembul r={[0.056, 0.06, 0.05]} n={2.3} warna="#F2AE7A" bahan="kulit" posisi={[s * 0.02, 0, -0.03]} />
          {[0.024, -0.008, -0.04].map((dy) => <Tabung key={dy} titik={[[s * 0.05, dy, 0.012], [-s * 0.03, dy, 0.03]]} jari={[0.018, 0.016]} warna="#F2AE7A" bahan="kulit" ruas={6} />)}
        </group>
      )) : null}
    </group>
  );
};

/** Sandal baru yang digenggam tangan kanan layar saat `aksi="angkat"` (Ujang ramping di titik nol). Titiknya mengikuti goyangan tangannya. */
export const SandalDigenggam: React.FC<{besar: number}> = ({besar}) => {
  const t = useDetik();
  return (
    <group position={[0.42 + goyang(t, 0.022, 3.1, 0.5), 1.185 - goyang(t, 0.026, 3.3), 0.08]} rotation={[0, 0, -0.12]}>
      <group position={[0, 0.135 * besar, -0.02]} rotation={[0, 0, Math.PI]}><Sandal3D alas={WARNA.langit} tali={WARNA.merah} rotasi={[Math.PI / 2, 0, 0]} skala={1.45 * besar} /></group>
      <Gembul r={[0.062, 0.058, 0.045]} n={2.3} warna="#F2AE7A" bahan="kulit" posisi={[0, -0.035, 0.035]} />
      {[0.026, -0.006, -0.038].map((y) => <Tabung key={y} titik={[[0.062, y - 0.02, 0.05], [0, y - 0.018, 0.088], [-0.05, y - 0.02, 0.066]]} jari={[0.018, 0.019, 0.016]} warna="#F2AE7A" bahan="kulit" ruas={10} />)}
    </group>
  );
};

/** Bayangan sentuh di bawah kedua sandal, supaya telapaknya terlihat menapak lantai di bidikan dekat. */
export const TapakGelap: React.FC = () => {
  const tx = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d')!, r = g.createRadialGradient(128, 128, 60, 128, 128, 128);
    r.addColorStop(0, 'rgba(70,28,12,.75)'); r.addColorStop(1, 'rgba(70,28,12,0)');
    g.fillStyle = r; g.fillRect(0, 0, 256, 256);
    return new THREE.CanvasTexture(c);
  }, []);
  return (
    <group>
      {[-1, 1].map((s) => <mesh key={s} position={[s * 0.105, 0.003, 0.045]} rotation={[-Math.PI / 2, 0, s * 0.12]}><planeGeometry args={[0.25, 0.37]} /><meshBasicMaterial map={tx} transparent depthWrite={false} toneMapped={false} /></mesh>)}
    </group>
  );
};

/** Lingkaran spidol yang tergambar mengitari satu benda, menghadap kamera. */
export const Lingkar3D: React.FC<{mulai: number; posisi: V3; r: [number, number]; warna?: string}> = ({mulai, posisi, r, warna = WARNA.merah}) => {
  const p = Math.min(1, Math.max(0, (useDetik() - mulai) / 0.22));
  if (p <= 0.02) return null;
  const titik = Array.from({length: 25}, (_, i): V3 => {
    const a = 2 + (i / 24) * p * Math.PI * 2.08, k = 1 + (i / 24) * 0.05;
    return [Math.cos(a) * r[0] * k, Math.sin(a) * r[1] * k, 0];
  });
  return <group position={posisi}><Tabung titik={titik} jari={[0.011]} warna={warna} ruas={60} bayangan={false} /></group>;
};

/** Kilau yang memancar dari barang yang dipamerkan. */
export const Kilau3D: React.FC<{mulai: number; posisi: V3}> = ({mulai, posisi}) => {
  const d = useDetik() - mulai;
  if (d < 0 || d > 0.7) return null;
  const p = d / 0.7, jauh = 0.24 + 0.1 * (1 - (1 - p) ** 3);
  return (
    <group position={posisi}>
      {Array.from({length: 10}, (_, i) => (i / 10) * Math.PI * 2).map((a) => (
        <Tabung key={a} titik={[[Math.cos(a) * jauh, Math.sin(a) * jauh, 0], [Math.cos(a) * (jauh + 0.08), Math.sin(a) * (jauh + 0.08), 0]]} jari={[0.013 * (1 - p) + 0.002]} warna={WARNA.kuning} ruas={6} bayangan={false} />
      ))}
    </group>
  );
};
