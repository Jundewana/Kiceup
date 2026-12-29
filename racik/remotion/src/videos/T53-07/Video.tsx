// T53-07: jambul Ujang pecah kongsi. Resep skit-kartun diterjemahkan ke 3D, gaya kertas.
// Benang gambarnya: dua belahan jambul berperan sebagai dua sahabat yang musuhan. Sisir yang ditolak di awal menyatukan mereka di akhir.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, Sapuan, Ucapan, VideoData, WARNA, goyang, lerp, masuk, useData, useDetik, waktuKata} from '../../kit';
import {Gang3D, Kamera3D, Kata3D, PanggungSakedap, V3} from '../../kit3d';
import {
  Bidik, Cermin3D, Euis, FotoDuo, JambulUjang, Kamar, Kesal3D, Kilau3D, Not3D, Pisah, Rak3D, Sejengkal3D, Sisir3D, SisirDipegang, Walkie3D, lempar, pelan,
} from './Benda';
import {Balon} from './Teks';

/** Ucapan ke-n (mulai 0) milik tokoh. */
const ucapan = (data: VideoData, tokoh: string, n: number): Ucapan => {
  const u = (data.ucapan ?? []).filter((x) => x.tokoh === tokoh)[n];
  if (!u) throw new Error(`Ucapan ke-${n + 1} dari "${tokoh}" tidak ada di narasi.`);
  return u;
};

const CERMIN_AWAL: Bidik = {y: 1.74, px: 660, jarak: 3.6};
/** Kepala Ujang menempel lantai: badannya rebah ke kiri layar. */
const REBAH = 1.5;
/** Letak sisir saat digenggam ujung jambul yang sudah menyatu. */
const GENGGAM: V3 = [-0.2, 1.52, 0.3];

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const U = (n: number) => ucapan(data, 'ujang', n);
  const E = (n: number) => ucapan(data, 'euis', n);

  const [, sensitif, dulu, mau, eh, waa, lewat, kataKiri, jawab, puji, favorit, nunduk, juga, rujuk, kompak, musuhin] = Array.from({length: 16}, (_, i) => U(i));
  const [rambut, satuKepala, muntah, jengkal, berantem, sisir, tuh, cape, tim] = Array.from({length: 9}, (_, i) => E(i));

  const tDisisir = waktuKata(data, 'disisir', rambut.start);
  const tMereka = waktuKata(data, 'mereka', sensitif.start);
  const tSekarang = waktuKata(data, 'sekarang', dulu.start);
  const tKanan = waktuKata(data, 'kanan', mau.start);
  const tCuma = waktuKata(data, 'cuma', nunduk.start);
  const tDua = waktuKata(data, 'dua', juga.start);
  const tSini = waktuKata(data, 'sini', sisir.start);
  const tRebutSisir = waktuKata(data, 'mereka', kompak.start);
  const tLempar = waktuKata(data, 'kamu', musuhin.start) - 0.05;
  const akhir = data.durasi + 1;
  const tFoto = dulu.end + 0.15;

  // batas bidikan yang jatuh di jeda, bukan di kata
  const tJatuh = favorit.end + 0.02;
  const tSisiran = sisir.end + 0.1;
  const tSatu = rujuk.start - 0.45;
  const tRebut = lerp(lewat.start, lewat.end, 0.5);

  // ---- perilaku jambul
  const buangMuka: Pisah = {buka: 1, kiri: 0.3 + goyang(t, 0.07, 0.9), kanan: 0.3 + goyang(t, 0.07, 0.9, 0.5)};
  const tegang = goyang(t, 0.07, 3);
  // sisir ditepis: kanan → kiri → kanan, lalu terpental
  const tepis = Math.min(1, Math.max(0, (t - tMereka) / Math.max(0.3, dulu.start - tMereka)));
  const ayunSisir = Math.cos(tepis * Math.PI * 3);
  // berputar di tempat, makin kencang; sudutnya menyambung di antara dua bidikan
  const putar = Math.max(0, t - (eh.start - 0.45));
  const sudutPutar = 2.2 * putar + 1.9 * putar * putar;
  // walkie-talkie dilempar kanan → kiri, dibalas
  const lamaJawab = Math.max(0.6, berantem.start - jawab.start);
  const lemparan = Math.min(1, Math.max(0, (t - jawab.start - lamaJawab * 0.3) / (lamaJawab * 0.6)));
  const bolak = lemparan < 0.5 ? lemparan * 2 : 2 - lemparan * 2;
  // terseret sampai pipi menempel lantai
  const roboh = Math.min(1, Math.max(0, (t - tJatuh) / 0.45)) ** 2;
  // dua sapuan sisir merapatkan belahan kanan, lalu kiri; sesudah `tSatu` jambulnya utuh sampai video selesai
  const bangun = masuk(t, juga.start + 0.1, 0.45);
  const sapu = Math.min(1.999, Math.max(0, ((t - tSisiran) / Math.max(0.6, tSatu - tSisiran)) * 2));
  const sapu1 = Math.min(1, sapu), sapu2 = Math.max(0, sapu - 1), jalanSisir = sapu % 1;
  const satu = (condong = 0): Pisah => ({buka: 0, kiri: 0, kanan: 0, condong: condong + goyang(t, 0.05, 1.1), besar: 1 + 0.15 * masuk(t, tSatu, 0.3) + 0.25 * Math.max(0, Math.sin(Math.min(1, Math.max(0, (t - tSatu) / 0.35)) * Math.PI))});
  // jambul merebut sisir dari tangan Euis, mengambil ancang-ancang, lalu melemparnya ke cepol
  const rebut = masuk(t, tRebutSisir, 0.35);
  const terbang = Math.min(1, Math.max(0, (t - tLempar) / 0.3));
  const tanganAngkat = (s: -1 | 1): V3 => s === -1
    ? [-0.42 + goyang(t, 0.022, 3.4), 1.235 - goyang(t, 0.026, 2.9, 0.2), 0.14]
    : [0.42 + goyang(t, 0.022, 3.1, 0.5), 1.235 - goyang(t, 0.026, 3.3), 0.14];
  const walkieKiri = <Walkie3D warna={WARNA.kuning} rotasi={[0, 0, 0.15]} />;
  const walkieKanan = <Walkie3D warna={WARNA.langit} rotasi={[0, 0, -0.15]} />;

  return (
    <AbsoluteFill>
      {/* 1. pembuka: dari dalam cermin, dua belahan saling buang muka */}
      <Adegan dari={0} sampai={rambut.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(0, rambut.start, CERMIN_AWAL, {jarak: 3.55})} />
          <Kamar />
          <JambulUjang pisah={{...buangMuka, kiri: buangMuka.kiri + 0.12, kanan: buangMuka.kanan + 0.12}} ekspresi="kaget" aksi="gestur" lirik={[goyang(t, 0.5, 0.8), -0.8]} />
          <Cermin3D bidik={CERMIN_AWAL} />
        </PanggungSakedap>
        <Balon teks="Jambul saya musuhan!" siapa="ujang" mulai={0} sampai={rambut.start} />
      </Adegan>

      {/* 2. Euis menyodorkan sisir; kedua belahan mundur serentak */}
      <Adegan dari={rambut.start} sampai={tDisisir}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(rambut.start, tDisisir, {y: 1.7, px: 640, jarak: 3.7, x: -0.08, putar: 0.14}, {jarak: 3.35, putar: 0.05})} />
          <Kamar />
          <Euis ekspresi="biasa" lirik={[-0.5, 0]} />
        </PanggungSakedap>
        <Balon teks="Itu rambut, Jang." siapa="euis" mulai={rambut.start} sampai={tDisisir} />
      </Adegan>
      <Adegan dari={tDisisir} sampai={sensitif.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tDisisir, sensitif.start, {y: 1.76, px: 640, jarak: 5.1, putar: -0.1}, {jarak: 4.85, putar: -0.04})} />
          <Kamar />
          <JambulUjang posisi={[-0.44, 0, 0]} hadap={0.25} pisah={{buka: 1, kiri: lerp(0.2, 0.75, masuk(t, tDisisir + 0.2, 0.3)), kanan: lerp(0.2, -0.6, masuk(t, tDisisir + 0.2, 0.3))}} ekspresi="kaget" lirik={[0.9, -0.3]} />
          <group position={[0.46, 0, 0.05]} rotation={[0, -0.2, 0]}>
            <Euis ekspresi="biasa" aksi="lambai" lirik={[-0.8, -0.1]} />
            <Sisir3D posisi={[-0.45 - goyang(t, 0.055, 2, 0.4), 1.06, 0.17]} rotasi={[0, 0, 0.12]} />
          </group>
        </PanggungSakedap>
        <Balon teks="Disisir." siapa="euis" mulai={tDisisir} sampai={sensitif.start} ekor={0.85} />
      </Adegan>

      {/* 3. sisir ditepis bolak-balik */}
      <Adegan dari={sensitif.start} sampai={dulu.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(sensitif.start, dulu.start, {y: 1.74, px: 640, jarak: 3.45, putar: 0.08}, {jarak: 3.15, putar: -0.08})} hentak={[tMereka + (dulu.start - tMereka) / 3]} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.35 - 0.6 * Math.max(0, -ayunSisir) * Math.min(1, tepis * 6), kanan: 0.35 - 0.6 * Math.max(0, ayunSisir) * Math.min(1, tepis * 6)}} ekspresi="marah" lirik={[t < tMereka ? 0.8 : ayunSisir, -0.9]} />
          {t >= tMereka ? <Sisir3D posisi={[0.4 * ayunSisir, 1.55 + 0.16 * Math.abs(Math.sin(tepis * Math.PI * 3)), 0.3]} rotasi={[0, 0, tepis * 14]} skala={0.75} /> : null}
        </PanggungSakedap>
        <Balon teks="Disisir?" siapa="ujang" mulai={sensitif.start} sampai={tMereka} />
        <Balon teks="Mereka lagi sensitif!" siapa="ujang" mulai={tMereka} sampai={dulu.start} />
      </Adegan>

      {/* 4. dulu akur di gang senja, sekarang tidak saling sapa */}
      <Adegan dari={dulu.start} sampai={tSekarang}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(dulu.start, tSekarang, {y: 1.78, px: 660, jarak: 4.3, putar: -0.2}, {jarak: 4.1, putar: 0.05})} />
          <Gang3D suasana="senja" />
          <JambulUjang pisah={{buka: 0.4, kiri: -0.42 + goyang(t, 0.09, 1.2), kanan: -0.42 + goyang(t, 0.09, 1.2, 0.5)}} ekspresi="senang" aksi="jalan" lirik={[0, -0.6]} />
        </PanggungSakedap>
        <Balon teks="Dulu mereka sahabatan." siapa="ujang" mulai={dulu.start} sampai={tSekarang} />
      </Adegan>
      <Adegan dari={tSekarang} sampai={tFoto}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tSekarang, tFoto, {y: 1.72, px: 640, jarak: 2.75, putar: 0.12}, {jarak: 2.55, putar: 0.02})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: lerp(-0.2, 0.62, masuk(t, tSekarang, 0.35)), kanan: lerp(-0.2, 0.62, masuk(t, tSekarang, 0.35))}} ekspresi="capek" lirik={[goyang(t, 0.7, 0.6), -0.7]} />
        </PanggungSakedap>
        <Balon teks="Sekarang nggak saling sapa." siapa="ujang" mulai={tSekarang} sampai={tFoto} />
      </Adegan>
      {/* foto studio kenangan: dua belahan jadi dua orang; yang kanan memudar mengikuti lagu, tiap muncul makin jauh */}
      <Adegan dari={tFoto} sampai={satuKepala.start}>
        <FotoDuo mulai={tFoto} sampai={satuKepala.start} />
      </Adegan>
      <Adegan dari={satuKepala.start} sampai={mau.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(satuKepala.start, mau.start, {y: 1.7, px: 590, jarak: 3.2, putar: -0.12}, {jarak: 2.9, putar: -0.02})} />
          <Kamar />
          <Euis ekspresi="biasa" aksi="pinggang" lirik={[-0.5, 0]} />
        </PanggungSakedap>
        <Balon teks="Mereka satu kepala, Jang." siapa="euis" mulai={satuKepala.start} sampai={mau.start} />
      </Adegan>

      {/* 5. kiri menarik ke pintu, kanan menarik ke kasur */}
      <Adegan dari={mau.start} sampai={tKanan}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(mau.start, tKanan, {y: 1.8, px: 650, jarak: 5.4, x: -0.25, putar: 0.1}, {jarak: 5.1, x: -0.35})} />
          <Kamar pintu={masuk(t, mau.start, 0.5) * 0.7} />
          <JambulUjang posisi={[lerp(0.05, -0.32, masuk(t, mau.start, 0.6)), 0, 0]} condong={0.2 * masuk(t, mau.start, 0.5) + goyang(t, 0.03, 2)} pisah={{buka: 1, kiri: 0.95 + tegang, kanan: 0.1}} ekspresi="kaget" aksi="jalan" lirik={[-1, -0.3]} />
        </PanggungSakedap>
        <Balon teks="Kiri mau keluar." siapa="ujang" mulai={mau.start} sampai={tKanan} ekor={0.35} />
      </Adegan>
      <Adegan dari={tKanan} sampai={eh.start - 0.3}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tKanan, eh.start - 0.3, {y: 1.8, px: 650, jarak: 4.8, x: 0.3, putar: -0.24, dongak: 0.1}, {jarak: 4.5, x: 0.38})} />
          <Kamar />
          <JambulUjang posisi={[lerp(-0.2, 0.36, masuk(t, tKanan, 0.6)), 0, 0]} condong={-0.2 * masuk(t, tKanan, 0.5) + goyang(t, 0.03, 2)} pisah={{buka: 1, kiri: 0.1, kanan: 0.95 + tegang}} ekspresi="kaget" aksi="jalan" lirik={[1, 0.2]} />
        </PanggungSakedap>
        <Balon teks="Kanan mau rebahan." siapa="ujang" mulai={tKanan} sampai={eh.start - 0.3} ekor={0.6} />
      </Adegan>

      {/* 6. jeda lagu pertama: berputar di tempat, tanpa balon */}
      <Adegan dari={eh.start - 0.3} sampai={waa.start - 0.3}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(eh.start - 0.3, waa.start - 0.3, {y: 1.8, px: 560, jarak: 4.9, dongak: 0.06}, {jarak: 4.3, putar: 0.12})} />
          <Kamar />
          <JambulUjang hadap={sudutPutar} condong={goyang(t, 0.08, 1.4)} pisah={{buka: 1, kiri: 1 + tegang, kanan: 1 - tegang}} ekspresi="kaget" aksi="angkat" />
          <Not3D mulai={eh.start - 0.2} posisi={[-0.55, 1.65, 0.2]} warna={WARNA.ungu} />
          <Not3D mulai={eh.start - 0.2} posisi={[0.55, 1.5, 0.2]} warna={WARNA.merah} fase={1} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={waa.start - 0.3} sampai={muntah.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(waa.start - 0.3, muntah.start, {y: 1.2, px: 900, jarak: 4.6, dongak: 0.6}, {jarak: 3.9, putar: 0.45})} />
          <Kamar />
          <JambulUjang hadap={sudutPutar} condong={goyang(t, 0.12, 1.8)} pisah={{buka: 1, kiri: 1.15, kanan: 1.15}} ekspresi="kaget" aksi="angkat" />
          <Not3D mulai={waa.start - 0.2} posisi={[-0.5, 1.2, 0.5]} warna={WARNA.hijau} />
          <Not3D mulai={waa.start - 0.2} posisi={[0.5, 1.3, 0.4]} warna={WARNA.ungu} fase={1} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={muntah.start} sampai={lewat.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(muntah.start, lewat.start, {y: 1.76, px: 650, jarak: 5, x: -0.06, putar: 0.16}, {jarak: 4.7, putar: 0.05})} />
          <Kamar />
          <JambulUjang posisi={[-0.42 + goyang(t, 0.05, 0.7), 0, -0.25]} condong={goyang(t, 0.13, 0.7)} hadap={0.2} pisah={{buka: 1, kiri: 0.8 + goyang(t, 0.2, 0.7), kanan: 0.8 - goyang(t, 0.2, 0.7)}} ekspresi="capek" lirik={[goyang(t, 0.9, 1.3), goyang(t, 0.9, 1.3, 0.25)]} />
          <Euis posisi={[0.4, 0, 0.2]} hadap={-0.2} ekspresi={[[0, 'biasa'], [muntah.start + 0.2, 'kaget']]} lirik={[-0.9, 0]} />
        </PanggungSakedap>
        <Balon teks="Jangan muntah ke mug aku." siapa="euis" mulai={muntah.start} sampai={lewat.start} ekor={0.8} />
      </Adegan>

      {/* 7. walkie-talkie: direbut tiap belahan, padahal jaraknya sejengkal */}
      <Adegan dari={lewat.start} sampai={jengkal.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(lewat.start, jengkal.start, {y: 1.76, px: 640, jarak: 3.9, putar: -0.1}, {jarak: 3.6})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: t < tRebut ? 0.75 : buangMuka.kiri, kanan: t < tRebut ? 0.75 : buangMuka.kanan}} ekspresi="senang" aksi="angkat" lirik={[0, -0.4]} diKiri={t < tRebut ? null : walkieKiri} diKanan={t < tRebut ? null : walkieKanan} />
          {t < tRebut ? <><Walkie3D warna={WARNA.kuning} posisi={tanganAngkat(-1)} /><Walkie3D warna={WARNA.langit} posisi={tanganAngkat(1)} /></> : null}
        </PanggungSakedap>
        <Balon teks="Sekarang cuma mau ngomong lewat ini." siapa="ujang" mulai={lewat.start} sampai={jengkal.start} />
      </Adegan>
      <Adegan dari={jengkal.start} sampai={kataKiri.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(jengkal.start, kataKiri.start, {y: 1.6, px: 860, jarak: 2.3, putar: 0.1}, {jarak: 2.1, putar: -0.05})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.08 + goyang(t, 0.03, 0.8), kanan: 0.08 + goyang(t, 0.03, 0.8, 0.5)}} ekspresi="senang" lirik={[0, -0.9]} diKiri={walkieKiri} diKanan={walkieKanan} />
          <Sejengkal3D mulai={jengkal.start + 0.4} posisi={[0, 1.62, 0.3]} lebar={0.42} />
        </PanggungSakedap>
        <Balon teks="Jaraknya cuma sejengkal, Jang." siapa="euis" mulai={jengkal.start} sampai={kataKiri.start} ekor={0.95} />
      </Adegan>
      <Adegan dari={kataKiri.start} sampai={jawab.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(kataKiri.start, jawab.start, {y: 1.76, px: 690, jarak: 4.1, putar: -0.28}, {jarak: 3.9, putar: -0.18})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: -0.12 + goyang(t, 0.2, 3), kanan: 0.6}} ekspresi="senang" aksi="gestur" lirik={[-0.6, -0.7]} diKiri={<><Kesal3D mulai={kataKiri.start + 0.1} posisi={[-0.05, 0.32, 0]} />{walkieKiri}</>} diKanan={walkieKanan} />
          <Kata3D teks="KRESEK!" posisi={[-0.05, 0.78, 0.45]} mulai={kataKiri.start} ukuran={0.2} maksLebar={0.8} warna={WARNA.kuning} sisi={WARNA.merah} />
        </PanggungSakedap>
        <Balon teks="Kata kiri, dia kangen." siapa="ujang" mulai={kataKiri.start} sampai={jawab.start} />
      </Adegan>
      <Adegan dari={jawab.start} sampai={berantem.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(jawab.start, berantem.start, {y: 1.76, px: 720, jarak: 3.7, putar: 0.24}, {jarak: 3.45, putar: 0.12})} hentak={[jawab.start + lamaJawab * 0.6]} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.45 - 0.5 * Math.max(0, bolak - 0.7), kanan: 0.6 - 1.1 * masuk(t, jawab.start + lamaJawab * 0.2, 0.2) + 0.7 * bolak}} ekspresi="senang" aksi="angkat" lirik={[lerp(0.8, -0.8, bolak), -0.8]} diKiri={walkieKiri} diKanan={lemparan > 0 && lemparan < 1 ? null : walkieKanan} />
          {lemparan > 0 && lemparan < 1 ? <Walkie3D warna={WARNA.langit} posisi={lempar([0.36, 1.66, 0.25], [-0.38, 1.6, 0.25], bolak, 0.12)} rotasi={[0, 0, lemparan * 12]} /> : null}
        </PanggungSakedap>
        <Balon teks="Kanan jawab, kangen juga!" siapa="ujang" mulai={jawab.start} sampai={berantem.start} />
      </Adegan>
      <Adegan dari={berantem.start} sampai={puji.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(berantem.start, puji.start, {y: 1.7, px: 590, jarak: 3}, {jarak: 2.75})} />
          <Kamar />
          <Euis ekspresi="capek" lirik={[-0.4, 0]} />
        </PanggungSakedap>
        <Balon teks="Itu lagi berantem, Jang." siapa="euis" mulai={berantem.start} sampai={puji.start} />
      </Adegan>

      {/* 8. akal Ujang: dipuji satu-satu. Kanan bangga, kiri menyeret kepalanya ke lantai */}
      <Adegan dari={puji.start} sampai={favorit.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(puji.start, favorit.start, {y: 1.74, px: 640, jarak: 3.6, putar: -0.14}, {jarak: 3.35, putar: -0.04})} />
          <Kamar />
          <JambulUjang pisah={buangMuka} ekspresi="senang" aksi="jempol" />
        </PanggungSakedap>
        <Balon teks="Tenang. Tinggal saya puji." siapa="ujang" mulai={puji.start} sampai={favorit.start} />
      </Adegan>
      <Adegan dari={favorit.start} sampai={tJatuh}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(favorit.start, tJatuh, {y: 1.74, px: 650, jarak: 3, putar: 0.16}, {jarak: 2.75, putar: 0.02})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.35 + goyang(t, 0.1, 4), kanan: -0.1 + Math.abs(goyang(t, 0.16, 1.3))}} ekspresi="senang" lirik={[0.7, -0.9]} diKiri={<Kesal3D mulai={favorit.start + 0.5} />} />
        </PanggungSakedap>
        <Balon teks="Kanan, kamu belahan favorit saya!" siapa="ujang" mulai={favorit.start} sampai={tJatuh} />
      </Adegan>
      <Adegan dari={tJatuh} sampai={nunduk.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tJatuh, nunduk.start, {y: 1.8, px: 560, jarak: 5.6, putar: -0.06}, {jarak: 5.2})} hentak={[tJatuh + 0.45]} />
          <Kamar />
          <JambulUjang posisi={[0.75, 0.27 * roboh, 0.4]} condong={REBAH * roboh} pisah={{buka: 1, kiri: 0.9, kanan: 0.2}} ekspresi="kaget" aksi="angkat" />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={nunduk.start} sampai={juga.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(nunduk.start, juga.start, {y: 0.32, px: 1000, jarak: 3.1, x: -0.42, z: 0.4, dongak: 0.06}, {jarak: 2.8, putar: 0.1})} />
          <Kamar />
          <JambulUjang posisi={[0.75, 0.27, 0.4]} condong={REBAH} pisah={{buka: 1, kiri: 0.25 + tegang, kanan: 0.4}} ekspresi="senang" aksi="jempol" lirik={[-0.3, 0]} diKiri={<Kesal3D mulai={nunduk.start} />} />
        </PanggungSakedap>
        <Balon teks="Kiri nggak marah." siapa="ujang" mulai={nunduk.start} sampai={tCuma} />
        <Balon teks="Cuma nunduk dikit." siapa="ujang" mulai={tCuma} sampai={juga.start} />
      </Adegan>

      {/* 9. kiri dipuji: kepala Ujang diangkat lagi, lalu dua-duanya berebut */}
      <Adegan dari={juga.start} sampai={tDua}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(juga.start, tDua, {y: 1.76, px: 600, jarak: 5.3, putar: -0.06}, {jarak: 5})} />
          <Kamar />
          <JambulUjang posisi={[0.75 * (1 - bangun), 0.27 * (1 - bangun), 0.4]} condong={REBAH * (1 - bangun)} pisah={{buka: 1, kiri: 0.05 + Math.abs(goyang(t, 0.15, 1.3)), kanan: 0.4 + goyang(t, 0.1, 4)}} ekspresi="senang" lirik={[-0.8, -0.9]} diKanan={<Kesal3D mulai={juga.start + 0.4} />} />
        </PanggungSakedap>
        <Balon teks="Kiri juga favorit!" siapa="ujang" mulai={juga.start} sampai={tDua} />
      </Adegan>
      <Adegan dari={tDua} sampai={sisir.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tDua, sisir.start, {y: 1.76, px: 650, jarak: 5.3, x: 0.1, putar: 0.1}, {jarak: 4.9, x: 0.15})} hentak={[tDua + 0.7]} />
          <Kamar />
          <JambulUjang posisi={[-0.1 + goyang(t, 0.1, 1.9), 0, 0.1]} condong={goyang(t, 0.16, 1.9, 0.2)} pisah={{buka: 1, kiri: 1.05 + tegang, kanan: 1.05 - tegang}} ekspresi={[[0, 'senang'], [juga.end, 'kaget']]} aksi="angkat" diKiri={<Kesal3D mulai={tDua} />} diKanan={<Kesal3D mulai={tDua} />} />
          <Rak3D posisi={[0.82, 0, 0.35]} jatuh={tDua + 0.3} />
        </PanggungSakedap>
        <Balon teks="Dua-duanya nomor satu!" siapa="ujang" mulai={tDua} sampai={sisir.start} ekor={0.45} />
      </Adegan>

      {/* 10. Euis turun tangan: dua sapuan sisir, dua belahan menyatu di depan mata penonton */}
      <Adegan dari={sisir.start} sampai={tSisiran}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(sisir.start, tSisiran, {y: 1.76, px: 640, jarak: 5, putar: -0.08}, {jarak: 4.7})} />
          <Kamar />
          <JambulUjang posisi={[-0.44, 0, 0]} hadap={0.25} pisah={{buka: 1, kiri: 0.3 + tegang, kanan: 0.3 - tegang}} ekspresi="kaget" lirik={[0.9, -0.3]} />
          <group position={[lerp(0.75, 0.46, masuk(t, sisir.start, 0.5)), 0, 0.05]} rotation={[0, -0.2, 0]}>
            <Euis ekspresi="marah" aksi="lambai" lirik={[-0.8, -0.1]} />
            <Sisir3D posisi={[-0.45 - goyang(t, 0.055, 2, 0.4), 1.17, 0.17]} rotasi={[0, 0, 0.12]} />
          </group>
        </PanggungSakedap>
        <Balon teks="Udah." siapa="euis" mulai={sisir.start} sampai={tSini} ekor={0.8} />
        <Balon teks="Sini, aku sisir." siapa="euis" mulai={tSini} sampai={tSisiran} ekor={0.8} />
      </Adegan>
      <Adegan dari={tSisiran} sampai={tuh.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tSisiran, tuh.start, {y: 1.6, px: 760, jarak: 3.1, putar: 0.05}, {jarak: 2.85, putar: -0.03})} hentak={[tSatu]} />
          <Kamar />
          <JambulUjang pisah={t < tSatu ? {buka: 1 - 0.4 * sapu1 - 0.45 * sapu2, kiri: lerp(0.35, -0.42, sapu2), kanan: lerp(0.35, -0.42, sapu1)} : satu()} ekspresi={[[0, 'kaget'], [tSatu, 'senang']]} aksi={[[0, 'diam'], [rujuk.start, 'angkat']]} lirik={[t < tSatu ? lerp(0.6, -0.6, jalanSisir) : 0, -0.9]} />
          {t < tSatu ? <SisirDipegang posisi={[lerp(0.62, -0.02, jalanSisir), 1.53 + 0.1 * Math.sin(jalanSisir * Math.PI), 0.3]} /> : null}
          <Kilau3D mulai={tSatu} posisi={[0.02, 1.52, 0.1]} />
        </PanggungSakedap>
        <Balon teks="Nggak ada kiri tanpa kanan!" siapa="ujang" mulai={rujuk.start} sampai={tuh.start} />
      </Adegan>
      <Adegan dari={tuh.start} sampai={kompak.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tuh.start, kompak.start, {y: 1.76, px: 640, jarak: 4.9, putar: 0.08}, {jarak: 4.7})} />
          <Kamar />
          <JambulUjang posisi={[-0.44, 0, 0]} hadap={0.25} pisah={satu()} ekspresi="senang" lirik={[0.5, -0.6]} />
          <group position={[0.46, 0, 0.05]} rotation={[0, -0.2, 0]}>
            <Euis ekspresi="biasa" aksi="lambai" lirik={[-0.6, 0]} />
            <Sisir3D posisi={[-0.45 - goyang(t, 0.055, 2, 0.4), 1.17, 0.17]} rotasi={[0, 0, 0.12]} />
          </group>
        </PanggungSakedap>
        <Balon teks="Tuh, kan. Tinggal disisir." siapa="euis" mulai={tuh.start} sampai={kompak.start} ekor={0.8} />
      </Adegan>

      {/* 11. kompak: jambul yang sudah satu merebut sisir, lalu melemparnya ke cepol Euis */}
      <Adegan dari={kompak.start} sampai={musuhin.start - 0.3}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(kompak.start, musuhin.start - 0.3, {y: 1.76, px: 640, jarak: 4.7, putar: -0.06}, {jarak: 4.4})} hentak={[tRebutSisir + 0.2]} />
          <Kamar />
          <JambulUjang posisi={[-0.44, 0, 0]} hadap={0.1} pisah={satu(0.6 * masuk(t, tRebutSisir - 0.25, 0.25) - 0.75 * rebut)} ekspresi="senang" aksi="gestur" lirik={[0.3, -0.7]} />
          <Euis posisi={[0.46, 0, 0.05]} hadap={-0.2} ekspresi={[[0, 'biasa'], [tRebutSisir + 0.1, 'kaget']]} aksi={[[0, 'lambai'], [tRebutSisir + 0.2, 'diam']]} lirik={[-0.8, -0.3]} />
          <Sisir3D posisi={lempar([0.05, 1.2, 0.3], GENGGAM, rebut, 0.1)} rotasi={[0, 0, 0.12 + 0.85 * rebut]} skala={0.9} />
        </PanggungSakedap>
        <Balon teks="Iya. Sekarang mereka kompak." siapa="ujang" mulai={kompak.start} sampai={musuhin.start - 0.3} ekor={0.2} />
      </Adegan>
      <Adegan dari={musuhin.start - 0.3} sampai={cape.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(musuhin.start - 0.3, cape.start, {y: 1.76, px: 660, jarak: 4.3, putar: 0.05}, {jarak: 4.1})} hentak={[tLempar + 0.3]} />
          <Kamar />
          <JambulUjang posisi={[-0.44, 0, 0]} hadap={0.1} pisah={satu(-0.15 - 0.35 * masuk(t, tLempar - 0.35, 0.3) + 1.15 * terbang)} ekspresi="senang" lirik={[0.8, -0.2]} />
          <Euis posisi={[0.46, 0, 0.05]} hadap={-0.2} ekspresi="kaget" lirik={[-0.8, -0.6]} />
          <Sisir3D posisi={lempar(GENGGAM, [0.4, 1.5, 0.12], terbang, 0.12)} rotasi={[0, 0, 0.97 + terbang * (Math.PI * 2 - 1.47)]} skala={0.9} />
        </PanggungSakedap>
        <Balon teks="Kompak musuhin kamu." siapa="ujang" mulai={musuhin.start} sampai={cape.start} ekor={0.2} />
      </Adegan>
      <Adegan dari={cape.start} sampai={tim.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(cape.start, tim.start, {y: 1.7, px: 640, jarak: 3}, {jarak: 2.6})} />
          <Kamar />
          <Euis ekspresi="capek" lirik={[0, 0.2]} />
          <Sisir3D posisi={[-0.04, 1.5, 0.08]} rotasi={[0, 0, -0.5]} skala={0.9} />
        </PanggungSakedap>
        <Balon teks="Cape, ih." siapa="euis" mulai={cape.start} sampai={tim.start} />
      </Adegan>

      {/* 12. ajakan memilih; jambul tetap satu, sisir tetap menancap */}
      <Adegan dari={tim.start} sampai={akhir}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tim.start, data.durasi, {y: 1.76, px: 860, jarak: 5}, {jarak: 4.8})} />
          <Kamar />
          <JambulUjang posisi={[-0.42, 0, 0]} hadap={0.15} pisah={satu(goyang(t, 0.25, 1.2))} ekspresi="senang" aksi="jempol" lirik={[0.2, -0.3]} />
          <Euis posisi={[0.42, 0, 0.05]} hadap={-0.1} ekspresi="biasa" />
          <Sisir3D posisi={[0.38, 1.5, 0.13]} rotasi={[0, 0, -0.5]} skala={0.9} />
        </PanggungSakedap>
        <KartuIkuti mulai={tim.start - 0.1} judul="Tim kiri atau kanan?" y={530} />
      </Adegan>

      {/* sobekan kertas hanya saat tempat atau babaknya berganti */}
      <Sapuan pada={dulu.start} durasi={0.5} />
    </AbsoluteFill>
  );
};
