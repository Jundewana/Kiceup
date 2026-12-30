// Benda 3D khusus T53-02: meja bertaplak dengan sandal yang mengintip, setangkai anggur, kalender, dan kembang api di jendela.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import {FONT_JUDUL, TINTA, WARNA, goyang, lerp, masuk, useDetik} from '../../kit';
import {Gembul, Kaki3D, KipasMaket, KotakMaket, LemariMaket, Tabung, V3} from '../../kit3d';

export const MEJA = {x: 0.2, z: -0.25, lebar: 2.5, dalam: 1.6, atas: 1.24};
const DEPAN = MEJA.z + MEJA.dalam / 2, KAIN = {kiri: 0.3, kanan: MEJA.x + MEJA.lebar / 2 + 0.02};

/** Taplak yang menjuntai di separuh kanan depan meja; `buka` 0 = menutup sampai dekat lantai, 1 = tersingkap ke atas. */
const Taplak: React.FC<{buka: number}> = ({buka}) => {
  const t = useDetik();
  const tx = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d')!;
    g.fillStyle = '#FF5A43'; g.fillRect(0, 0, 256, 256); g.fillStyle = '#FFB9A8'; g.fillRect(0, 0, 128, 256); g.fillRect(0, 0, 256, 128); g.fillStyle = '#FFF1E6'; g.fillRect(0, 0, 128, 128);
    const x = new THREE.CanvasTexture(c);
    x.colorSpace = THREE.SRGBColorSpace; x.wrapS = x.wrapT = THREE.RepeatWrapping; x.repeat.set(5, 5); x.anisotropy = 8;
    return x;
  }, []);
  const geo = useMemo(() => {
    const n = 48, m = 12, g = new THREE.PlaneGeometry(1, 1, n, m), p = g.attributes.position as THREE.BufferAttribute;
    const tinggi = lerp(MEJA.atas - 0.13, 0.2, buka), lebar = KAIN.kanan - KAIN.kiri;
    for (let i = 0; i < p.count; i++) {
      const a = p.getX(i) + 0.5, b = 0.5 - p.getY(i);
      p.setXYZ(i, KAIN.kiri + a * lebar, MEJA.atas - b * tinggi, DEPAN + 0.03 + Math.sin(a * 26) * 0.028 * b + buka * b * 0.1 + goyang(t, 0.006 * b, 0.4, a));
    }
    g.computeVertexNormals();
    return g;
  }, [buka, t]);
  return <mesh geometry={geo} castShadow receiveShadow><meshStandardMaterial map={tx} roughness={0.85} side={THREE.DoubleSide} /></mesh>;
};

export const Meja: React.FC<{buka: number; /** Sandal di bawah taplak bergerak sedikit. */ gerakSandal?: number}> = ({buka, gerakSandal = 0}) => (
  <group>
    <KotakMaket u={[MEJA.lebar, 0.09, MEJA.dalam]} p={[MEJA.x, MEJA.atas - 0.05, MEJA.z]} warna="#B06238" n={20} />
    {[-1, 1].map((sx) => [-1, 1].map((sz) => <KotakMaket key={`${sx}${sz}`} u={[0.12, MEJA.atas - 0.08, 0.12]} p={[MEJA.x + sx * (MEJA.lebar / 2 - 0.1), (MEJA.atas - 0.08) / 2, MEJA.z + sz * (MEJA.dalam / 2 - 0.1)]} warna="#8A4526" />))}
    <Taplak buka={buka} />
    {/* kaki dan sandal Pak Dudung: kelihatan sejak detik nol */}
    <group position={[0.88, 0, DEPAN - 0.06]} rotation={[0, gerakSandal * 0.25, 0]} scale={1.15}>
      {[-1, 1].map((s) => <Kaki3D key={s} x={s * 0.115} dari={0.24} kulit="#0D0620" sandal={{alas: '#ffffff', tali: '#12B76A'}} />)}
    </group>
    <Gembul r={[0.28, 0.2, 0.25]} n={2.6} warna="#120A24" bahan="kain" posisi={[0.88, 0.24, 0.27]} />
    {/* di atas meja: piring sisa bakaran dan terompet */}
    <Gembul r={[0.24, 0.025, 0.24]} n={3} warna="#ffffff" bahan="keramik" posisi={[0.75, MEJA.atas + 0.025, -0.2]} />
    {[-0.09, 0, 0.09].map((z) => <Tabung key={z} titik={[[0.62, MEJA.atas + 0.075, -0.2 + z], [0.9, MEJA.atas + 0.075, -0.2 + z]]} jari={[0.035, 0.04, 0.035]} warna="#FFC91F" />)}
    <Tabung titik={[[-0.55, MEJA.atas + 0.05, -0.1], [-0.2, MEJA.atas + 0.1, -0.02], [-0.08, MEJA.atas + 0.12, 0.01]]} jari={[0.02, 0.05, 0.12]} warna={WARNA.ungu} />
  </group>
);

/** Setangkai anggur di tangan kanan layar tokoh yang tengkurap dengan `aksi="angkat"` (koordinat tokoh berdiri; atas dunia = -z). */
export const Anggur: React.FC = () => {
  const t = useDetik();
  const butir: V3[] = [[0, 0, 0], [0.07, 0, -0.01], [-0.07, 0, -0.01], [0.035, 0.045, -0.03], [-0.035, 0.045, -0.03], [0.035, -0.045, -0.03], [-0.035, -0.045, -0.03], [0.05, 0.01, -0.075], [-0.05, 0.01, -0.075], [0, 0.045, -0.085], [0, -0.04, -0.085], [0.022, 0.01, -0.135], [-0.024, 0.012, -0.13], [0, 0.01, -0.185]];
  return (
    <group position={[0.42 + goyang(t, 0.022, 3.1, 0.5), 1.185 - goyang(t, 0.026, 3.3), 0.08]}>
      <Tabung titik={[[0, 0.03, 0.075], [0.004, 0.035, 0], [0, 0.01, -0.13]]} jari={[0.013]} warna="#5E9E3A" ruas={8} />
      <group position={[0, 0.02, -0.115]}>{butir.map((p, i) => <Gembul key={i} r={[0.043, 0.043, 0.043]} n={2} warna={i % 3 ? '#7B3FC4' : '#9155DA'} bahan="keramik" posisi={p} />)}</group>
      <Gembul r={[0.062, 0.045, 0.058]} n={2.3} warna="#F2AE7A" bahan="kulit" />
      {[-0.034, -0.002, 0.03].map((z) => <Tabung key={z} titik={[[0.056, 0.012, z], [0.034, 0.056, z], [-0.03, 0.054, z]]} jari={[0.018, 0.018, 0.015]} warna="#F2AE7A" bahan="kulit" ruas={8} />)}
    </group>
  );
};

const lembar = (bulan: string, angka: string, merah: boolean) => {
  const c = document.createElement('canvas');
  c.width = 320; c.height = 380;
  const g = c.getContext('2d')!;
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, 320, 380); g.fillStyle = WARNA.merah; g.fillRect(0, 0, 320, 104);
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#ffffff'; g.font = `74px ${FONT_JUDUL}`; g.fillText(bulan, 160, 56);
  g.fillStyle = merah ? '#D3261A' : TINTA; g.font = `220px ${FONT_JUDUL}`; g.fillText(angka, 160, 250);
  const x = new THREE.CanvasTexture(c);
  x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 16;
  return x;
};
/** Kalender sobek: lembar 31 Desember lepas dan jatuh di detik `sobek`. */
export const Kalender: React.FC<{posisi: V3; sobek: number}> = ({posisi, sobek}) => {
  const d = Math.max(0, useDetik() - sobek);
  const [lama, baru] = useMemo(() => [lembar('DES', '31', false), lembar('JAN', '1', true)], []);
  return (
    <group position={posisi}>
      <KotakMaket u={[0.42, 0.5, 0.03]} p={[0, 0, 0]} warna="#5B2EFF" n={16} />
      <mesh position={[0, -0.01, 0.018]}><planeGeometry args={[0.36, 0.4275]} /><meshBasicMaterial map={baru} toneMapped={false} /></mesh>
      {d < 1.2 ? <mesh position={[d * 0.25, -0.01 - 2.6 * Math.max(0, d - 0.12) ** 2, 0.022 + Math.min(0.35, d * 0.6)]} rotation={[-d * 1.6, 0, -d * 1.1]}><planeGeometry args={[0.36, 0.4275]} /><meshBasicMaterial map={lama} toneMapped={false} side={THREE.DoubleSide} /></mesh> : null}
    </group>
  );
};

/** Kembang api di balik kaca jendela (0,84 x 0,72, titik nol di tengah); percikan yang keluar kaca tidak digambar. */
export const KembangApi: React.FC<{letus: number[]}> = ({letus}) => {
  const t = useDetik();
  const warna = ['#FFC91F', '#FF6B9A', '#6CF0C2', '#FFFFFF', '#A98BFF'], pusat = [[-0.17, 0.1], [0.19, 0.13], [0.02, -0.02], [-0.22, -0.05], [0.24, -0.02]];
  return (
    <group>
      {letus.map((l, i) => {
        const d = t - l, [x, y] = pusat[i % 5];
        if (d < -0.3 || d > 1.3) return null;
        if (d < 0) return <mesh key={l} position={[x, lerp(-0.34, y, 1 + d / 0.3), 0.004]}><circleGeometry args={[0.009, 12]} /><meshBasicMaterial color="#ffffff" toneMapped={false} /></mesh>;
        const p = d / 1.3, r = 0.23 * (1 - (1 - p) ** 3);
        return Array.from({length: 39}, (_, k) => {
          const a = (k / 13) * Math.PI * 2, rr = r * (k < 13 ? 1 : k < 26 ? 0.66 : 0.32), X = x + Math.cos(a) * rr, Y = y + Math.sin(a) * rr - 0.09 * p * p;
          return Math.abs(X) > 0.41 || Math.abs(Y) > 0.35 ? null : <mesh key={`${l}${k}`} position={[X, Y, 0.004]}><circleGeometry args={[0.022 * (1 - p) + 0.003, 12]} /><meshBasicMaterial color={warna[(i + (k < 13 ? 0 : 2)) % 5]} toneMapped={false} /></mesh>;
        });
      })}
    </group>
  );
};
/** Kilat warna kembang api yang masuk ke kamar. */
export const Kilat: React.FC<{letus: number[]}> = ({letus}) => {
  const t = useDetik(), warna = ['#FFC91F', '#FF6B9A', '#6CF0C2', '#BFD8FF', '#A98BFF'];
  return <>{letus.map((l, i) => (t >= l && t < l + 0.7 ? <pointLight key={l} position={[-0.9, 1.8, 0.4]} intensity={9 * (1 - masuk(t, l, 0.7))} color={warna[i % 5]} distance={6} /> : null))}</>;
};

/** Isi kamar supaya hidup: lemari, kipas, kasur gulung, kardus, galon, buku, lampu hias, poster, karpet, dan teh Pak Dudung (sudah di sana dari sore). */
export const IsiKamar: React.FC = () => {
  const t = useDetik();
  const kabel = (a: number): V3 => [-0.32 + a * 2, 2.12 - Math.sin(a * Math.PI * 3) ** 2 * 0.1, -1.43];
  return (
    <group>
      <LemariMaket posisi={[1.2, 0, -1.24]} /><KipasMaket posisi={[-1.5, 0, -1.1]} hadap={0.35} />
      {/* karpet */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0.1, 0.008, 0.62]} scale={[1, 0.52, 1]} receiveShadow><circleGeometry args={[1.35, 64]} /><meshStandardMaterial color="#5B2EFF" roughness={0.95} /></mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0.1, 0.013, 0.62]} scale={[1, 0.52, 1]} receiveShadow><ringGeometry args={[1.12, 1.22, 64]} /><meshStandardMaterial color="#FFC91F" roughness={0.95} /></mesh>
      {/* di belakang kolong: kasur gulung, bantal, kardus, galon, buku */}
      <Tabung titik={[[-1.12, 0.24, -1.24], [-0.52, 0.24, -1.24]]} jari={[0.22, 0.225, 0.22]} warna="#6FB7F0" bahan="kain" />
      {[-0.98, -0.66].map((x) => <mesh key={x} position={[x, 0.24, -1.24]} rotation={[0, Math.PI / 2, 0]}><torusGeometry args={[0.226, 0.016, 8, 40]} /><meshStandardMaterial color="#ffffff" /></mesh>)}
      <Gembul r={[0.27, 0.08, 0.17]} n={3} warna="#FFF1E6" bahan="kain" posisi={[-0.82, 0.53, -1.24]} rotasi={[0, 0.1, 0.04]} />
      <KotakMaket u={[0.46, 0.4, 0.36]} p={[-0.16, 0.2, -1.24]} warna="#D79A5B" /><KotakMaket u={[0.09, 0.404, 0.364]} p={[-0.16, 0.2, -1.24]} warna="#F2C98F" />
      <KotakMaket u={[0.36, 0.3, 0.3]} p={[-0.13, 0.55, -1.25]} warna="#C98547" r={[0, 0.18, 0]} />
      <Gembul r={[0.17, 0.23, 0.17]} n={3.2} warna="#3FA9F5" posisi={[0.3, 0.24, -1.23]} /><Tabung titik={[[0.3, 0.45, -1.23], [0.3, 0.56, -1.23]]} jari={[0.075, 0.06]} warna="#ffffff" />
      {(['#FF5A43', '#FFC91F', '#5B2EFF', '#12B76A'] as const).map((w, i) => <KotakMaket key={w} u={[0.3, 0.07, 0.22]} p={[0.57 + (i % 2) * 0.03, 0.04 + i * 0.075, -1.2]} warna={w} r={[0, i * 0.12 - 0.15, 0]} />)}
      {/* dinding: lampu hias dan poster */}
      <Tabung titik={Array.from({length: 25}, (_, i) => kabel(i / 24))} jari={[0.008]} warna="#33204E" />
      {Array.from({length: 13}, (_, i) => { const [x, y, z] = kabel((i + 0.5) / 13), nyala = Math.sin(t * 2.4 + i * 2) > -0.3; return <mesh key={i} position={[x, y - 0.04, z + 0.02]}><sphereGeometry args={[0.034, 14, 14]} /><meshBasicMaterial color={nyala ? ['#FFD75A', '#FF8FB1', '#7CF0CF'][i % 3] : '#6A5A80'} toneMapped={false} /></mesh>; })}
      <KotakMaket u={[0.4, 0.54, 0.02]} p={[0.51, 1.66, -1.46]} warna="#FF5A43" n={24} r={[0, 0, -0.04]} />
      <mesh position={[0.51, 1.7, -1.44]}><circleGeometry args={[0.12, 32]} /><meshBasicMaterial color="#FFC91F" /></mesh>
      <mesh position={[0.51, 1.5, -1.438]} rotation={[0, 0, -0.04]}><planeGeometry args={[0.26, 0.04]} /><meshBasicMaterial color="#FFF1E6" /></mesh>
      {/* teh dan termos Pak Dudung, tertutup taplak sampai tersingkap */}
      <mesh position={[0.47, 0.085, 0.36]} castShadow><cylinderGeometry args={[0.064, 0.048, 0.17, 32]} /><meshStandardMaterial color="#F3E3D3" roughness={0.2} /></mesh>
      <mesh position={[0.47, 0.172, 0.36]} rotation={[-Math.PI / 2, 0, 0]}><circleGeometry args={[0.056, 32]} /><meshStandardMaterial color="#B4501C" roughness={0.3} /></mesh>
      <Tabung titik={[[1.25, 0.01, 0.28], [1.25, 0.34, 0.28], [1.25, 0.42, 0.28]]} jari={[0.09, 0.09, 0.055]} warna="#12B76A" /><Gembul r={[0.06, 0.05, 0.06]} n={3} warna="#ffffff" posisi={[1.25, 0.45, 0.28]} />
    </group>
  );
};

/** Balon hati bertulisan: muncul di dekat Ujang (`dari`), terbang melengkung ke Pak Dudung (`ke`) dan mendarat 0,38 detik kemudian, lalu pecah. */
export const Hati: React.FC<{isi: string; dari: V3; ke: V3; mulai: number; pindah: number; pecah: number}> = ({isi, dari, ke, mulai, pindah, pecah}) => {
  const t = useDetik();
  const [geo, tx] = useMemo(() => {
    const h = new THREE.Shape();
    h.moveTo(0, -0.2); h.bezierCurveTo(-0.1, -0.12, -0.23, -0.03, -0.23, 0.08); h.bezierCurveTo(-0.23, 0.2, -0.06, 0.23, 0, 0.11); h.bezierCurveTo(0.06, 0.23, 0.23, 0.2, 0.23, 0.08); h.bezierCurveTo(0.23, -0.03, 0.1, -0.12, 0, -0.2);
    const g = new THREE.ExtrudeGeometry(h, {depth: 0.03, bevelEnabled: true, bevelThickness: 0.035, bevelSize: 0.025, bevelSegments: 8, curveSegments: 24});
    const c = document.createElement('canvas');
    c.width = 512; c.height = 160;
    const k = c.getContext('2d')!;
    k.textAlign = 'center'; k.textBaseline = 'middle'; k.fillStyle = '#ffffff'; k.font = `118px ${FONT_JUDUL}`; k.fillText(isi, 256, 84);
    const x = new THREE.CanvasTexture(c);
    x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 16;
    return [g, x] as const;
  }, [isi]);
  if (t < mulai || t > pecah + 0.14) return null;
  const p = t < pindah ? 0 : Math.min(1, (t - pindah) / 0.38), q = p * p * (3 - 2 * p), darat = p >= 1 ? Math.exp(-(t - pindah - 0.38) * 9) * Math.sin((t - pindah - 0.38) * 26) : 0;
  const besar = masuk(t, mulai, 0.32) * (1 + darat * 0.22) * (t > pecah ? 1 + (t - pecah) * 5 : 1) * 0.74;
  return (
    <group position={[lerp(dari[0], ke[0], q), lerp(dari[1], ke[1], q) + Math.sin(p * Math.PI) * 0.12 + goyang(t, 0.018, 0.6, dari[0]) * (1 - q), lerp(dari[2], ke[2], q)]} rotation={[0, 0, goyang(t, 0.05, 0.5, dari[0])]} scale={besar}>
      <mesh geometry={geo} castShadow><meshPhysicalMaterial color="#FF3F6E" roughness={0.3} clearcoat={0.6} transparent opacity={t > pecah ? 0.5 : 1} /></mesh>
      <mesh position={[0, 0.04, 0.072]}><planeGeometry args={[0.36, 0.1125]} /><meshBasicMaterial map={tx} transparent toneMapped={false} /></mesh>
    </group>
  );
};

/** Kamar utuh: lantai ubin sampai ke depan kamera, dinding di belakang dan kedua sisi, lampu gantung. Menutupi tepi `RuangMaket`. */
export const KamarPenuh: React.FC<{/** Detik jarum jam sampai di 00.00. */ tengahMalam: number}> = ({tengahMalam}) => {
  const t = useDetik();
  const ubin = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d')!;
    g.fillStyle = '#A9623A'; g.fillRect(0, 0, 256, 256);
    ['#E4935C', '#DC8A54', '#D9864F', '#E79A64'].forEach((w, i) => { g.fillStyle = w; g.fillRect((i % 2) * 128 + 2, Math.floor(i / 2) * 128 + 2, 124, 124); });
    const x = new THREE.CanvasTexture(c);
    x.colorSpace = THREE.SRGBColorSpace; x.wrapS = x.wrapT = THREE.RepeatWrapping; x.repeat.set(5, 16); x.anisotropy = 16;
    return x;
  }, []);
  const L = 2.02, TINGGI = 3.55;
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.002, 4.9]} receiveShadow><planeGeometry args={[2 * L, 12.8]} /><meshStandardMaterial map={ubin} roughness={0.6} /></mesh>
      <mesh position={[0, TINGGI / 2, -1.476]} receiveShadow><planeGeometry args={[2 * L, TINGGI]} /><meshStandardMaterial color="#FFDDA6" roughness={0.9} /></mesh>
      {[-1, 1].map((s) => <mesh key={s} position={[s * L, TINGGI / 2, 4.9]} rotation={[0, -s * Math.PI / 2, 0]} receiveShadow><planeGeometry args={[12.8, TINGGI]} /><meshStandardMaterial color="#F7CB8A" roughness={0.9} /></mesh>)}
      <mesh position={[0, 0.25, -1.44]} receiveShadow><boxGeometry args={[2 * L, 0.5, 0.06]} /><meshStandardMaterial color="#8FD3AD" roughness={0.6} /></mesh>
      {[-1, 1].map((s) => <mesh key={s} position={[s * (L - 0.01), 0.25, 4.9]} rotation={[0, -s * Math.PI / 2, 0]} receiveShadow><planeGeometry args={[12.8, 0.5]} /><meshStandardMaterial color="#8FD3AD" roughness={0.6} /></mesh>)}
      <mesh position={[0, TINGGI, 4.9]} rotation={[Math.PI / 2, 0, 0]}><planeGeometry args={[2 * L, 12.8]} /><meshStandardMaterial color="#FFF1DC" roughness={0.9} /></mesh>
      <PerabotKamar tengahMalam={tengahMalam} />
      {/* sisa konfeti tahun baru di lantai */}
      {Array.from({length: 110}, (_, i) => { const x = ((i * 0.618) % 1) * 3.8 - 1.9, z = 1.45 + ((i * 0.377 + 0.2) % 1) * 4.2; return <mesh key={i} position={[x, 0.012 + (i % 7) * 0.0006, z]} rotation={[-Math.PI / 2, 0, i * 1.9]}>{i % 3 ? <planeGeometry args={[0.075, 0.035]} /> : <circleGeometry args={[0.03, 16]} />}<meshStandardMaterial color={[WARNA.kuning, WARNA.ungu, '#FF6B9A', '#12B76A', '#ffffff'][i % 5]} roughness={0.7} /></mesh>; })}
      {/* lampu gantung */}
      <group position={[0.2, 6, -0.3]} rotation={[0, 0, goyang(t, 0.012, 0.25)]}>
        <Tabung titik={[[0, 0, 0], [0, -2.95, 0]]} jari={[0.014]} warna="#33204E" />
        <mesh position={[0, -3.02, 0]}><coneGeometry args={[0.34, 0.26, 40, 1, true]} /><meshStandardMaterial color="#FF5A43" side={THREE.DoubleSide} roughness={0.4} /></mesh>
        <mesh position={[0, -3.13, 0]}><sphereGeometry args={[0.11, 24, 24]} /><meshBasicMaterial color="#FFF3C4" toneMapped={false} /></mesh>
      </group>
    </group>
  );
};

/** Perabot dan barang berserakan: kasur dan meja lipat di depan, rak, baju gantung, dan jam di dinding. */
const PerabotKamar: React.FC<{tengahMalam: number}> = ({tengahMalam}) => {
  const t = useDetik();
  const buku = ['#FF5A43', '#5B2EFF', '#FFC91F', '#12B76A', '#3FA9F5', '#FF6B9A', '#ffffff'];
  return (
    <group>
      {/* kasur lantai dengan selimut kusut */}
      <group position={[1.28, 0, 3.1]} rotation={[0, -0.06, 0]}>
        <KotakMaket u={[1.2, 0.2, 2.1]} p={[0, 0.1, 0]} warna="#6FB7F0" bahan="kain" n={8} />
        <KotakMaket u={[1.1, 0.12, 1.1]} p={[0.04, 0.23, 0.42]} warna="#FF8FB1" bahan="kain" n={4} r={[0, 0.12, 0.02]} />
        <Tabung titik={[[-0.52, 0.27, -0.1], [-0.1, 0.31, -0.2], [0.3, 0.29, -0.08], [0.55, 0.27, -0.16]]} jari={[0.07, 0.1, 0.09, 0.06]} warna="#FF7AA2" bahan="kain" />
        <Gembul r={[0.36, 0.1, 0.2]} n={3} warna="#ffffff" bahan="kain" posisi={[0.05, 0.28, -0.78]} rotasi={[0, 0.15, 0]} />
      </group>
      {/* meja lipat: laptop, mi cup, gelas */}
      <group position={[-1.36, 0, 2.35]} rotation={[0, 0.16, 0]}>
        <KotakMaket u={[0.9, 0.05, 0.6]} p={[0, 0.3, 0]} warna="#FFC91F" n={16} />
        {[-0.36, 0.36].map((x) => <Tabung key={x} titik={[[x, 0.29, -0.2], [x, 0.02, -0.24], [x, 0.02, 0.24], [x, 0.29, 0.2]]} jari={[0.018]} warna="#ffffff" />)}
        <KotakMaket u={[0.42, 0.025, 0.28]} p={[-0.08, 0.34, 0.06]} warna="#33204E" n={20} /><KotakMaket u={[0.42, 0.28, 0.02]} p={[-0.08, 0.48, -0.12]} warna="#33204E" n={20} r={[-0.22, 0, 0]} />
        <mesh position={[-0.08, 0.485, -0.105]} rotation={[-0.22, 0, 0]}><planeGeometry args={[0.37, 0.23]} /><meshBasicMaterial color={Math.floor(t * 1.5) % 2 ? '#9BE7FF' : '#B9F0FF'} toneMapped={false} /></mesh>
        <mesh position={[0.29, 0.41, 0.08]} castShadow><cylinderGeometry args={[0.085, 0.065, 0.17, 28]} /><meshStandardMaterial color="#FF5A43" roughness={0.5} /></mesh>
        <mesh position={[0.29, 0.41, 0.08]}><cylinderGeometry args={[0.0805, 0.0735, 0.05, 28]} /><meshStandardMaterial color="#ffffff" /></mesh>
        <mesh position={[0.29, 0.497, 0.08]} rotation={[-Math.PI / 2, 0, 0]}><circleGeometry args={[0.078, 28]} /><meshStandardMaterial color="#FFE08A" /></mesh>
        <Tabung titik={[[0.3, 0.48, 0.07], [0.38, 0.66, 0.02]]} jari={[0.009]} warna="#ffffff" />
      </group>
      {/* berserakan di lantai tengah */}
      <Gembul r={[0.11, 0.11, 0.11]} n={2} warna="#12B76A" posisi={[0.12, 0.11, 2.05]} />
      <group position={[0.22, 0.05, 2.75]} rotation={[0, 0.4, 0]}>
        <Gembul r={[0.19, 0.045, 0.1]} n={3} warna="#5B2EFF" />{[-1, 1].map((s) => <React.Fragment key={s}><Gembul r={[0.07, 0.045, 0.12]} n={2.2} warna="#5B2EFF" posisi={[s * 0.15, 0, 0.05]} /><Gembul r={[0.028, 0.02, 0.028]} n={2} warna={s > 0 ? '#FFC91F' : '#ffffff'} posisi={[s * 0.1, 0.05, 0]} /></React.Fragment>)}
      </group>
      <group position={[-0.35, 0, 3.25]} rotation={[0, -0.35, 0]}>
        <Gembul r={[0.2, 0.05, 0.27]} n={4} warna="#FF7A3D" posisi={[0, 0.05, 0]} /><Gembul r={[0.12, 0.012, 0.09]} n={2.2} warna="#FFF1E6" posisi={[0, 0.098, 0]} />
        {[[0.02, 0.33], [0.12, 0.4], [-0.1, 0.38], [0.2, 0.31]].map(([x, z]) => <Gembul key={x} r={[0.04, 0.012, 0.032]} n={2.2} warna="#FFC91F" posisi={[x, 0.014, z]} />)}
      </group>
      {[0, 1, 2].map((i) => <KotakMaket key={i} u={[0.36, 0.06, 0.27]} p={[-1.15, 0.03 + i * 0.062, 3.5]} warna={buku[i]} r={[0, 0.3 + i * 0.25, 0]} n={14} />)}
      {/* rak dinding */}
      <KotakMaket u={[1.5, 0.06, 0.26]} p={[1.02, 2.5, -1.33]} warna="#A35A35" />
      {buku.map((w, i) => <KotakMaket key={w} u={[0.075, 0.3 + (i % 3) * 0.05, 0.2]} p={[0.4 + i * 0.085, 2.69 + (i % 3) * 0.025, -1.33]} warna={w} n={14} r={[0, 0, i === 6 ? -0.18 : 0]} />)}
      <mesh position={[1.24, 2.62, -1.33]} castShadow><cylinderGeometry args={[0.1, 0.075, 0.18, 28]} /><meshStandardMaterial color="#FF7A3D" roughness={0.6} /></mesh>
      {[-0.5, -0.15, 0.2, 0.55].map((a, i) => <Tabung key={a} titik={[[1.24, 2.7, -1.33], [1.24 + a * 0.18, 2.88, -1.31], [1.24 + a * 0.42, 2.94 + (i % 2) * 0.08, -1.28]]} jari={[0.02, 0.045, 0.01]} warna="#12B76A" />)}
      <KotakMaket u={[0.26, 0.2, 0.2]} p={[1.58, 2.63, -1.33]} warna="#A98BFF" n={12} />
      {/* baju gantung di kiri */}
      <Tabung titik={[[-1.95, 2.62, -1.36], [-0.75, 2.62, -1.36]]} jari={[0.018]} warna="#8A4526" />
      {(['#FF5A43', '#3FA9F5', '#FFC91F'] as const).map((w, i) => {
        const x = -1.72 + i * 0.36;
        return <group key={w} position={[x, 2.6, -1.33]} rotation={[0, 0, goyang(t, 0.02, 0.3, i)]}><Gembul r={[0.14, 0.2, 0.04]} n={3} warna={w} bahan="kain" posisi={[0, -0.24, 0]} />{[-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.1, -0.1, 0], [s * 0.19, -0.24, 0]]} jari={[0.05, 0.055]} warna={w} bahan="kain" />)}</group>;
      })}
      {/* jam dinding */}
      <group position={[-0.12, 2.62, -1.44]}>
        <mesh rotation={[Math.PI / 2, 0, 0]}><cylinderGeometry args={[0.24, 0.24, 0.05, 48]} /><meshStandardMaterial color="#5B2EFF" roughness={0.4} /></mesh>
        <mesh position={[0, 0, 0.028]}><circleGeometry args={[0.2, 48]} /><meshBasicMaterial color="#ffffff" /></mesh>
        {[-0.5, -0.05].map((a0, i) => { const a = a0 * (1 - masuk(t, tengahMalam - 0.3, 0.3)); return <mesh key={i} position={[Math.sin(a) * (0.075 - i * 0.025), Math.cos(a) * (0.075 - i * 0.025), 0.032 + i * 0.002]} rotation={[0, 0, -a]}><planeGeometry args={[0.018 + i * 0.012, 0.15 - i * 0.05]} /><meshBasicMaterial color={TINTA} /></mesh>; })}
      </group>
    </group>
  );
};
