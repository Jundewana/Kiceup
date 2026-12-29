// Kata tebal 3D yang jatuh memantul: dipakai untuk kata tren, angka, atau teriakan di dalam adegan.
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';
import {Font, FontData} from 'three/examples/jsm/loaders/FontLoader.js';
import {TextGeometry} from 'three/examples/jsm/geometries/TextGeometry.js';
import {useDetik} from '../../kit/data';
import {goyang, pop} from '../../kit/gerak';
import type {JagaBingkai, V3} from '../dasar';
import anton from './anton.json';                                   // huruf besar, angka, dan tanda baca Anton (lisensi OFL)

const FONT = new Font(anton as unknown as FontData);

/** Bagian layar yang boleh diisi kata: kiri dan kanan 8%, atas 11% (di atasnya antarmuka Reels), bawah 8%. */
const BATAS = {x: 0.84, atas: 0.78, bawah: -0.84};

/** Kecilkan dan geser isi grup supaya seluruh kata ada di bingkai, sedekat apa pun kameranya. Dipanggil Kamera3D tiap frame. */
const jagaKata = (lebar: number, tinggi: number): JagaBingkai => (cam, isi) => {
  const luar = isi.parent!;
  luar.updateWorldMatrix(true, false);
  const c = luar.getWorldPosition(new THREE.Vector3()).applyMatrix4(cam.matrixWorldInverse), s = luar.getWorldScale(new THREE.Vector3()).x;
  isi.scale.setScalar(1);
  isi.position.set(0, 0, 0);
  if (c.z > -0.1) return;
  const h = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) * -c.z, w = h * cam.aspect;
  const k = Math.min(1, (2 * BATAS.x * w) / (lebar * s), (0.5 * h) / (tinggi * s));
  const a = Math.max(0, BATAS.x * w - (lebar * s * k) / 2), b = (tinggi * s * k) / 2;
  c.set(Math.max(-a, Math.min(a, c.x)), Math.max(BATAS.bawah * h + b, Math.min(BATAS.atas * h - b, c.y)), c.z);
  isi.scale.setScalar(k);
  isi.position.copy(luar.worldToLocal(c.applyMatrix4(cam.matrixWorld)));
};

/** Ukuran dan letaknya dijaga: kata tidak pernah terpotong tepi layar saat kamera maju. */
export const Kata3D: React.FC<{teks: string; posisi?: V3; hadap?: number; /** Detik muncul. */ mulai?: number; /** Detik hilang. */ sampai?: number; /** Tinggi huruf. */ ukuran?: number; /** Lebar paling besar; kata panjang mengecil sendiri. */ maksLebar?: number; warna?: string; sisi?: string}> = ({teks, posisi = [0, 1.9, 0], hadap = 0, mulai = 0, sampai = Infinity, ukuran = 0.3, maksLebar = 1.7, warna = '#FFC91F', sisi = '#FF4530'}) => {
  const t = useDetik();
  const geo = useMemo(() => [...teks.toUpperCase()].map((h) => {
    if (h === ' ') return {g: null, lebar: ukuran * 0.35};
    const g = new TextGeometry(h, {font: FONT, size: ukuran, depth: ukuran * 0.32, curveSegments: 10, bevelEnabled: true, bevelThickness: ukuran * 0.05, bevelSize: ukuran * 0.035, bevelSegments: 4});
    g.computeBoundingBox();
    const b = g.boundingBox!;
    g.translate(-(b.min.x + b.max.x) / 2, -ukuran / 2, -ukuran * 0.16);
    return {g, lebar: b.max.x - b.min.x + ukuran * 0.08};
  }), [teks, ukuran]);
  useEffect(() => () => geo.forEach((h) => h.g?.dispose()), [geo]);
  const total = geo.reduce((s, h) => s + h.lebar, 0);
  const jaga = useMemo(() => ({jaga: jagaKata(total * 1.06, ukuran * 1.15)}), [total, ukuran]);
  if (t < mulai || t >= sampai) return null;
  const kecil = Math.min(1, maksLebar / total);
  let x = -total / 2;
  return (
    <group position={posisi} rotation={[0, hadap + goyang(t, 0.06, 0.35), 0]} scale={kecil}>
      <group userData={jaga}>
      {geo.map((h, i) => {
        const tengah = x + h.lebar / 2, p = pop(t, mulai + i * 0.04);
        x += h.lebar;
        return h.g && (
          <mesh key={i} geometry={h.g} position={[tengah, (1 - p) * 0.5 + goyang(t, 0.012, 0.8, i * 0.12), 0]} rotation={[0, 0, (1 - p) * 0.8]} scale={Math.max(0.001, p)} castShadow>
            <meshBasicMaterial attach="material-0" color={warna} toneMapped={false} />
            <meshPhysicalMaterial attach="material-1" color={sisi} roughness={0.45} clearcoat={0.4} envMapIntensity={0.5} />
          </mesh>
        );
      })}
      </group>
    </group>
  );
};
