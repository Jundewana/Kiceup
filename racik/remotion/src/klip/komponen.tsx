// Komponen bersama klip orang bicara (`dalang klip`): video dasar + subtitle. Motion penjelas ditulis Nakula per video.
import {loadFont} from '@remotion/fonts';
import {Video} from '@remotion/media';
import React from 'react';
import {Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_ISI, FONT_JUDUL, GAYA} from '../kit/tema';

export {FONT_ISI, FONT_JUDUL};
export type DataKlip = {
  id: string;
  durasi: number;
  /** berkas video dasar (9:16, suara asli, jeda panjang sudah dibuang) di public/ */
  sumber: string;
  /** detik hasil tempat potongan (jump cut) terjadi */
  potongan: number[];
  /** kata berwaktu dalam detik HASIL, bahasa asli pembicara */
  kata: {t0: number; t1: number; teks: string}[];
};

export const muatFont = () => {
  loadFont({family: FONT_JUDUL, url: staticFile(`_brand/fonts/${GAYA.font.judul}`), weight: String(GAYA.huruf.berat)});
  loadFont({family: FONT_ISI, url: staticFile(`_brand/fonts/${GAYA.font.isi}`), weight: '600'});
};

/**
 * Video dasar beserta suaranya, mengisi kotak yang diberikan `style` (object-fit cover).
 * `posisi` = objectPosition, mis. "50% 20%" supaya kepala tidak terpotong di kotak yang lebih pendek dari 9:16.
 * Pasang SEKALI saja (suaranya ikut); ubah `style` per frame bila ingin memindah atau memperbesar.
 */
export const VideoDasar: React.FC<{data: DataKlip; style?: React.CSSProperties; posisi?: string}> = ({data, style, posisi = '50% 25%'}) => (
  <div style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 1920, overflow: 'hidden', ...style}}>
    <Video src={staticFile(data.sumber)} objectFit="cover" style={{width: '100%', height: '100%', objectPosition: posisi}} />
  </div>
);

export type Baris = [mulai: number, selesai: number, teks: string];

/** Subtitle per frasa (detik hasil). Kata di antara *bintang* diberi warna sorot. */
export const Subtitel: React.FC<{baris: Baris[]; atas?: number; ukuran?: number; sorot?: string}> = ({
  baris,
  atas = 1330,
  ukuran = 56,
  sorot = '#FFC83D',
}) => {
  const {fps} = useVideoConfig();
  return (
    <>
      {baris.map(([a, b, teks]) => (
        <Sequence key={a} from={Math.round(a * fps)} durationInFrames={Math.max(1, Math.round((b - a) * fps))} layout="none">
          <Frasa teks={teks} atas={atas} ukuran={ukuran} sorot={sorot} />
        </Sequence>
      ))}
    </>
  );
};

const Frasa: React.FC<{teks: string; atas: number; ukuran: number; sorot: string}> = ({teks, atas, ukuran, sorot}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const naik = spring({frame, fps, config: {damping: 14, mass: 0.5}, durationInFrames: 8});
  return (
    <div style={{position: 'absolute', top: atas, left: 70, right: 70, textAlign: 'center', translate: `0px ${interpolate(naik, [0, 1], [24, 0])}px`, opacity: naik}}>
      <span style={{fontFamily: FONT_ISI, fontWeight: 600, fontSize: ukuran, lineHeight: 1.45, color: '#fff', background: 'rgba(0,0,0,0.8)', padding: '6px 18px', borderRadius: 10, boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone'}}>
        {teks.split('*').map((bagian, i) => (
          <span key={i} style={i % 2 ? {color: sorot} : undefined}>
            {bagian}
          </span>
        ))}
      </span>
    </div>
  );
};
