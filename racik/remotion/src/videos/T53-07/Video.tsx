// T53-07: jambul Ujang pecah kongsi. Resep skit-kartun diterjemahkan ke 3D, gaya kertas.
// Benang gambarnya: dua belahan jambul berperan sebagai dua sahabat yang musuhan; dibuka dan ditutup dari dalam cermin yang sama.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, Sapuan, Ucapan, VideoData, WARNA, goyang, lerp, masuk, useData, useDetik, waktuKata} from '../../kit';
import {Euis3D, Gang3D, Kamera3D, Kata3D, Konfeti3D, MangGalon3D, PakDudung3D, PanggungSakedap, V3} from '../../kit3d';
import {
  AMBANG, Bangku3D, Bidik, FotoDuo, Cermin3D, Gorden3D, JambulUjang, Kamar, Kesal3D, Not3D, Pisah, Polos, REL, Rak3D, Sejengkal3D, Sisir3D, TigaBulan3D, Walkie3D, lempar, pelan,
} from './Benda';
import {Balon} from './Teks';

/** Ucapan ke-n (mulai 0) milik tokoh. */
const ucapan = (data: VideoData, tokoh: string, n: number): Ucapan => {
  const u = (data.ucapan ?? []).filter((x) => x.tokoh === tokoh)[n];
  if (!u) throw new Error(`Ucapan ke-${n + 1} dari "${tokoh}" tidak ada di narasi.`);
  return u;
};

const CERMIN_AWAL: Bidik = {y: 1.74, px: 660, jarak: 3.6};
const CERMIN_AKHIR: Bidik = {y: 1.74, px: 830, jarak: 5};
/** Kepala Ujang menempel lantai: badannya rebah ke kiri layar. */
const REBAH = 1.5;
const GORDEN: V3 = [0.42, 0, 0.15];

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const U = (n: number) => ucapan(data, 'ujang', n);
  const E = (n: number) => ucapan(data, 'euis', n);

  const [, sensitif, dulu, mau, eh, waa, lewat, kataKiri, jawab, favorit, nunduk, juga, glek, hiks, rujuk, tenang, antre, hidung] = Array.from({length: 18}, (_, i) => U(i));
  const [rambut, satuKepala, muntah, jengkal, cape, sst, nagih, ngumpet, tinggi, tim] = Array.from({length: 10}, (_, i) => E(i));
  const cemburu = ucapan(data, 'galon', 0), ulang = ucapan(data, 'galon', 1);

  const tDisisir = waktuKata(data, 'disisir', rambut.start);
  const tMereka = waktuKata(data, 'mereka', sensitif.start);
  const tSekarang = waktuKata(data, 'sekarang', dulu.start);
  const tKanan = waktuKata(data, 'kanan', mau.start);
  const tCape = waktuKata(data, 'cape', cape.start);
  const tPuji = waktuKata(data, 'puji', cemburu.start);
  const tCuma = waktuKata(data, 'cuma', nunduk.start);
  const tPujiKiri = waktuKata(data, 'puji', ulang.start);
  const tDua = waktuKata(data, 'dua', juga.start);
  const tItu = waktuKata(data, 'itu', sst.start);
  const tKamu = waktuKata(data, 'kamu', nagih.start);
  const tTiga = waktuKata(data, 'tiga', tKamu);
  const tNgumpet = waktuKata(data, 'ngumpet', ngumpet.start);
  const tNggak = waktuKata(data, 'nggak', tenang.start);
  const tDari = waktuKata(data, 'dari', tinggi.start);
  const akhir = data.durasi + 1;
  const tFoto = dulu.end + 0.15;

  // batas bidikan yang jatuh di jeda, bukan di kata
  const tJatuh = favorit.end + 0.02;
  const tKaget = nagih.end + 0.12;
  const tPeluk = (glek.end + hiks.start) / 2;
  const tSeret = tinggi.end + 0.2;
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
  const lamaJawab = Math.max(0.6, cape.start - jawab.start);
  const lemparan = Math.min(1, Math.max(0, (t - jawab.start - lamaJawab * 0.3) / (lamaJawab * 0.6)));
  const bolak = lemparan < 0.5 ? lemparan * 2 : 2 - lemparan * 2;
  // terseret sampai pipi menempel lantai
  const roboh = Math.min(1, Math.max(0, (t - tJatuh) / 0.45)) ** 2;
  const melar = 1.22 + goyang(t, 0.2, 1.9);
  const pelukan = masuk(t, tPeluk + 0.15, 0.9);
  const tunduk = masuk(t, tNggak - 0.05, 0.35);
  const naikJambul = masuk(t, tinggi.start + 0.1, Math.max(0.6, tDari - tinggi.start));
  const noleh = masuk(t, tDari + 0.45, 0.4);
  const seret = Math.min(1, Math.max(0, (t - tSeret) / Math.max(0.5, hidung.start - tSeret)));
  const sikut = goyang(t, 0.42, 1.7);
  const tanganAngkat = (s: -1 | 1): V3 => s === -1
    ? [-0.42 + goyang(t, 0.022, 3.4), 1.12 - goyang(t, 0.026, 2.9, 0.2), 0.14]
    : [0.42 + goyang(t, 0.022, 3.1, 0.5), 1.12 - goyang(t, 0.026, 3.3), 0.14];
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
          <Euis3D ekspresi="biasa" lirik={[-0.5, 0]} />
        </PanggungSakedap>
        <Balon teks="Itu rambut, Jang." siapa="euis" mulai={rambut.start} sampai={tDisisir} />
      </Adegan>
      <Adegan dari={tDisisir} sampai={sensitif.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tDisisir, sensitif.start, {y: 1.76, px: 640, jarak: 5.1, putar: -0.1}, {jarak: 4.85, putar: -0.04})} />
          <Kamar />
          <JambulUjang posisi={[-0.44, 0, 0]} hadap={0.25} pisah={{buka: 1, kiri: lerp(0.2, 0.75, masuk(t, tDisisir + 0.2, 0.3)), kanan: lerp(0.2, -0.6, masuk(t, tDisisir + 0.2, 0.3))}} ekspresi="kaget" lirik={[0.9, -0.3]} />
          <group position={[0.46, 0, 0.05]} rotation={[0, -0.2, 0]}>
            <Euis3D ekspresi="biasa" aksi="lambai" lirik={[-0.8, -0.1]} />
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
          <Euis3D ekspresi="biasa" aksi="pinggang" lirik={[-0.5, 0]} />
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
          <Euis3D posisi={[0.4, 0, 0.2]} hadap={-0.2} ekspresi={[[0, 'biasa'], [muntah.start + 0.2, 'kaget']]} lirik={[-0.9, 0]} />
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
      <Adegan dari={jawab.start} sampai={cape.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(jawab.start, cape.start, {y: 1.76, px: 720, jarak: 3.7, putar: 0.24}, {jarak: 3.45, putar: 0.12})} hentak={[jawab.start + lamaJawab * 0.6]} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.45 - 0.5 * Math.max(0, bolak - 0.7), kanan: 0.6 - 1.1 * masuk(t, jawab.start + lamaJawab * 0.2, 0.2) + 0.7 * bolak}} ekspresi="senang" aksi="angkat" lirik={[lerp(0.8, -0.8, bolak), -0.8]} diKiri={walkieKiri} diKanan={lemparan > 0 && lemparan < 1 ? null : walkieKanan} />
          {lemparan > 0 && lemparan < 1 ? <Walkie3D warna={WARNA.langit} posisi={lempar([0.36, 1.66, 0.25], [-0.38, 1.6, 0.25], bolak, 0.12)} rotasi={[0, 0, lemparan * 12]} /> : null}
        </PanggungSakedap>
        <Balon teks="Kanan jawab, kangen juga!" siapa="ujang" mulai={jawab.start} sampai={cape.start} />
      </Adegan>
      <Adegan dari={cape.start} sampai={cemburu.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(cape.start, cemburu.start, {y: 1.7, px: 530, jarak: 3}, {jarak: 2.6})} />
          <Kamar />
          <Euis3D ekspresi="capek" aksi={[[0, 'diam'], [cape.end - 0.2, 'minum']]} lirik={[0, 0.2]} />
        </PanggungSakedap>
        <Balon teks="Cape, ih." siapa="euis" mulai={tCape - 0.05} sampai={cemburu.start} />
      </Adegan>

      {/* 8. nasihat Mang Galon; sisir tadi masih tersangkut di tutupnya */}
      <Adegan dari={cemburu.start} sampai={favorit.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(cemburu.start, favorit.start, {y: 1.12, px: 690, jarak: 2.6, x: 0.1, putar: 0.2, dongak: 0.05}, {jarak: 2.2, putar: -0.02})} />
          <Kamar />
          <Bangku3D posisi={[0.1, 0, 0.2]}>
            <MangGalon3D skala={0.55} ekspresi={[[0, 'biasa'], [tPuji, 'senang']]} aksi={[[0, 'diam'], [tPuji, 'condong']]} air={lerp(0.35, 0.8, masuk(t, cemburu.start, 2))} />
            <Sisir3D posisi={[0.12, 0.6, 0]} rotasi={[0, 0, 0.7]} skala={0.6} />
          </Bangku3D>
        </PanggungSakedap>
        <Balon teks="Bikin cemburu, Jang." siapa="galon" mulai={cemburu.start} sampai={tPuji} />
        <Balon teks="Puji satu." siapa="galon" mulai={tPuji} sampai={favorit.start} />
      </Adegan>

      {/* 9. kanan bangga, kiri menyeret kepala Ujang ke lantai */}
      <Adegan dari={favorit.start} sampai={tJatuh}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(favorit.start, tJatuh, {y: 1.74, px: 650, jarak: 3, putar: 0.16}, {jarak: 2.75, putar: 0.02})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.35 + goyang(t, 0.1, 4), kanan: -0.1 + Math.abs(goyang(t, 0.16, 1.3))}} ekspresi="senang" aksi="jempol" lirik={[0.7, -0.9]} diKiri={<Kesal3D mulai={favorit.start + 0.5} />} />
        </PanggungSakedap>
        <Balon teks="Kanan, kamu belahan favorit saya!" siapa="ujang" mulai={favorit.start} sampai={tJatuh} />
      </Adegan>
      <Adegan dari={tJatuh} sampai={nunduk.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tJatuh, nunduk.start, {y: 1.8, px: 560, jarak: 5.6, putar: -0.06}, {jarak: 5.2})} hentak={[tJatuh + 0.45]} />
          <Kamar />
          <JambulUjang posisi={[0.75, 0.32 * roboh, 0.4]} condong={REBAH * roboh} pisah={{buka: 1, kiri: 0.9, kanan: 0.2}} ekspresi="kaget" aksi="angkat" />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={nunduk.start} sampai={ulang.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(nunduk.start, ulang.start, {y: 0.32, px: 1000, jarak: 3.1, x: -0.42, z: 0.4, dongak: 0.06}, {jarak: 2.8, putar: 0.1})} />
          <Kamar />
          <JambulUjang posisi={[0.75, 0.32, 0.4]} condong={REBAH} pisah={{buka: 1, kiri: 0.25 + tegang, kanan: 0.4}} ekspresi="senang" aksi="jempol" lirik={[-0.3, 0]} diKiri={<Kesal3D mulai={nunduk.start} />} />
        </PanggungSakedap>
        <Balon teks="Kiri nggak marah." siapa="ujang" mulai={nunduk.start} sampai={tCuma} />
        <Balon teks="Cuma nunduk dikit." siapa="ujang" mulai={tCuma} sampai={ulang.start} />
      </Adegan>
      <Adegan dari={ulang.start} sampai={tPujiKiri}>
        <Polos latar={WARNA.hijauMuda}>
          <Kamera3D kunci={pelan(ulang.start, tPujiKiri, {y: 1.12, px: 680, jarak: 2.5, putar: -0.24, dongak: -0.02}, {jarak: 2.15, putar: 0.04})} />
          <Bangku3D posisi={[0, 0, 0]}><MangGalon3D skala={0.55} ekspresi="senang" lirik={[0, -0.5]} air={lerp(0.3, 0.98, masuk(t, ulang.start, 2.2))} /></Bangku3D>
        </Polos>
        <Balon teks="Hidup mah isi ulang." siapa="galon" mulai={ulang.start} sampai={tPujiKiri} />
      </Adegan>
      <Adegan dari={tPujiKiri} sampai={juga.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tPujiKiri, juga.start, {y: 1.12, px: 700, jarak: 4.7, x: -0.1, putar: 0.12, dongak: 0.1}, {jarak: 4.3, putar: -0.04})} />
          <Kamar />
          <Bangku3D posisi={[-0.1, 0, -0.4]}><MangGalon3D skala={0.55} ekspresi="senang" aksi={[[0, 'diam'], [ulang.end, 'lompat']]} air={0.95} /></Bangku3D>
          <JambulUjang posisi={[0.95, 0.32, 0.45]} condong={REBAH} pisah={{buka: 1, kiri: 0.25 + tegang, kanan: 0.35}} ekspresi="senang" aksi="jempol" lirik={[-0.6, -0.6]} />
        </PanggungSakedap>
        <Balon teks="Puji kiri." siapa="galon" mulai={tPujiKiri} sampai={juga.start} ekor={0.45} />
      </Adegan>

      {/* 10. dua-duanya dipuji: badan Ujang melar, rak sepatu roboh */}
      <Adegan dari={juga.start} sampai={tDua}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(juga.start, tDua, {y: 1.74, px: 650, jarak: 2.95, putar: -0.18}, {jarak: 2.7, putar: -0.08})} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: 0.05 + Math.abs(goyang(t, 0.15, 1.3)), kanan: 0.4 + goyang(t, 0.1, 4)}} ekspresi="senang" aksi="gestur" lirik={[-0.8, -0.9]} diKanan={<Kesal3D mulai={juga.start + 0.4} />} />
        </PanggungSakedap>
        <Balon teks="Kiri juga favorit!" siapa="ujang" mulai={juga.start} sampai={tDua} />
      </Adegan>
      <Adegan dari={tDua} sampai={sst.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tDua, sst.start, {y: 1.76, px: 650, jarak: 5.3, x: 0.1, putar: 0.1}, {jarak: 4.9, x: 0.15})} hentak={[tDua + 0.7]} />
          <Kamar />
          <JambulUjang posisi={[-0.1, 0, 0.1]} melar={melar} condong={goyang(t, 0.1, 1.9, 0.2)} pisah={{buka: 1, kiri: 1.05 + tegang, kanan: 1.05 - tegang}} ekspresi={[[0, 'senang'], [juga.end, 'kaget']]} aksi="angkat" diKiri={<Kesal3D mulai={tDua} />} diKanan={<Kesal3D mulai={tDua} />} />
          <Rak3D posisi={[0.82, 0, 0.35]} jatuh={tDua + 0.3} />
        </PanggungSakedap>
        <Balon teks="Dua-duanya nomor satu!" siapa="ujang" mulai={tDua} sampai={sst.start} ekor={0.45} />
      </Adegan>

      {/* 11. bunyi sandal: Pak Dudung, hanya bayangan */}
      <Adegan dari={sst.start} sampai={nagih.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(sst.start, nagih.start, {y: 0.3, px: 1080, jarak: 2.6, putar: 0.28, dongak: 0.05}, {jarak: 2.4, putar: 0.12})} />
          <Gang3D suasana="senja" bendera={false} />
          <PakDudung3D posisi={[0, 0, lerp(-0.9, 0.1, Math.min(1, (t - sst.start) / Math.max(0.5, nagih.start - sst.start)))]} aksi="jalan" />
          <Kata3D teks="SREK!" posisi={[0, 0.66, 0.35]} mulai={sst.start + 0.15} ukuran={0.2} maksLebar={0.6} warna={WARNA.kuning} sisi={WARNA.merah} />
        </PanggungSakedap>
        <Balon teks="Sst." siapa="euis" mulai={sst.start} sampai={tItu} ekor={0.1} />
        <Balon teks="Itu suara sandal." siapa="euis" mulai={tItu} sampai={nagih.start} ekor={0.1} />
      </Adegan>
      <Adegan dari={nagih.start} sampai={tKamu}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(nagih.start, tKamu, {y: 1.72, px: 650, jarak: 4.6, x: -0.08, putar: 0.1}, {jarak: 4.2})} hentak={[nagih.start]} />
          <Kamar pintu={1} />
          <PakDudung3D posisi={AMBANG} aksi="buku" />
          <Euis3D posisi={[0.32, 0, 0.3]} hadap={-0.1} ekspresi="kaget" aksi="tunjuk" lirik={[-0.6, 0]} />
        </PanggungSakedap>
        <Balon teks="Pak Dudung nagih!" siapa="euis" mulai={nagih.start} sampai={tKamu} ekor={0.75} />
      </Adegan>
      <Adegan dari={tKamu} sampai={tKaget}>
        <Polos latar={WARNA.unguMuda}>
          <Kamera3D kunci={pelan(tKamu, tKaget, {y: 1.76, px: 640, jarak: 4.3, putar: -0.08}, {jarak: 4})} />
          <mesh position={[0, 2, -0.5]} receiveShadow><planeGeometry args={[12, 8]} /><meshStandardMaterial color={WARNA.unguMuda} roughness={0.95} /></mesh>
          <TigaBulan3D posisi={[0, 1.5, -0.42]} silang={[tTiga - 0.3, tTiga, tTiga + 0.3]} />
          <Euis3D posisi={[0.05, 0, 0.2]} skala={0.7} ekspresi="marah" aksi="tunjuk" lirik={[-0.2, -0.5]} />
        </Polos>
        <Balon teks="Kamu nunggak tiga bulan!" siapa="euis" mulai={tKamu} sampai={tKaget} />
      </Adegan>

      {/* 12. jeda lagu kedua, tanpa balon: kaget, saling tatap, lalu berpelukan */}
      <Adegan dari={tKaget} sampai={tPeluk}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tKaget, tPeluk, {y: 1.76, px: 560, jarak: 2.6}, {jarak: 2.3})} hentak={[tKaget]} />
          <Kamar />
          <JambulUjang pisah={{buka: 1, kiri: -0.12 + goyang(t, 0.035, 6), kanan: -0.12 - goyang(t, 0.035, 6)}} ekspresi="kaget" lirik={[-0.7, 0]} />
          {([-1, 1] as const).map((s) => {
            const d = Math.max(0, t - tKaget - 0.1);
            return <Walkie3D key={s} warna={s === -1 ? WARNA.kuning : WARNA.langit} posisi={[s * (0.36 + d * 0.12), 1.68 - 3 * d * d, 0.32]} rotasi={[0, 0, s * d * 6]} />;
          })}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={tPeluk} sampai={rujuk.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tPeluk, rujuk.start, {y: 1.76, px: 640, jarak: 4.5, x: -0.14, putar: -0.14, dongak: -0.04}, {jarak: 4, putar: 0.04})} />
          <Kamar />
          <PakDudung3D posisi={[-0.5, 0, lerp(-1.05, -0.7, pelukan)]} skala={1.35} aksi="sandal" />
          <JambulUjang posisi={[0.12, 0, 0.1]} pisah={{buka: lerp(1, 0.3, pelukan), kiri: lerp(0, -0.5, pelukan) + goyang(t, 0.04, 1.2), kanan: lerp(0, -0.5, pelukan) - goyang(t, 0.04, 1.2)}} ekspresi="capek" lirik={[0, -0.8]} />
          <Not3D mulai={tPeluk + 0.2} posisi={[0.5, 1.45, 0.2]} warna={WARNA.merah} />
          <Not3D mulai={tPeluk + 0.2} posisi={[-0.28, 1.6, 0.3]} warna={WARNA.kuning} fase={1} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={rujuk.start} sampai={ngumpet.start}>
        <Polos latar={WARNA.merah}>
          <Kamera3D kunci={pelan(rujuk.start, ngumpet.start, {y: 1.8, px: 650, jarak: 3.9, dongak: -0.03}, {jarak: 3.4})} hentak={[rujuk.start + 0.05]} />
          <JambulUjang ekspresi="senang" aksi="angkat" lirik={[0, -0.6]} />
          <Konfeti3D mulai={rujuk.start - 1} lebar={2.4} />
        </Polos>
        <Balon teks="Nggak ada kiri tanpa kanan!" siapa="ujang" mulai={rujuk.start} sampai={ngumpet.start} />
      </Adegan>

      {/* 13. sembunyi di balik gorden yang kependekan */}
      <Adegan dari={ngumpet.start} sampai={tenang.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(ngumpet.start, tenang.start, {y: 1.7, px: 640, jarak: 2.9, putar: 0.16}, {jarak: 2.6, putar: 0.04})} />
          <Kamar />
          <Euis3D ekspresi={[[0, 'capek'], [tNgumpet, 'marah']]} aksi={[[0, 'diam'], [tNgumpet - 0.05, 'tunjuk']]} lirik={[-0.6, 0]} />
        </PanggungSakedap>
        <Balon teks="Terharunya nanti." siapa="euis" mulai={ngumpet.start} sampai={tNgumpet} />
        <Balon teks="Ngumpet dulu!" siapa="euis" mulai={tNgumpet} sampai={tenang.start} />
      </Adegan>
      <Adegan dari={tenang.start} sampai={tinggi.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tenang.start, tinggi.start, {y: REL, px: 1130, jarak: 4.5, x: GORDEN[0], putar: -0.08}, {jarak: 4.1})} />
          <Kamar />
          {/* mengintip dari atas rel, lalu merunduk sampai hilang; kakinya tertutup kain */}
          <JambulUjang posisi={[GORDEN[0], lerp(0.46, -0.14, tunduk), GORDEN[2] - 0.42]} ekspresi="senang" lirik={[-0.5, 0]} />
          <Gorden3D posisi={GORDEN} />
        </PanggungSakedap>
        <Balon teks="Tenang, saya yakin nggak kelihatan." siapa="ujang" mulai={tenang.start} sampai={tinggi.start} />
      </Adegan>
      <Adegan dari={tinggi.start} sampai={tDari}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tinggi.start, tDari, {y: REL, px: 1120, jarak: 4.9, x: GORDEN[0] - 0.2, putar: 0.06}, {jarak: 4.7})} />
          <Kamar />
          {/* di balik kain skalanya bertambah: yang terlihat hanya jambul yang menjulang */}
          <JambulUjang posisi={[GORDEN[0] + 0.1, REL - 1.3 * lerp(1, 1.5, naikJambul) - 0.24 * (1 - naikJambul), GORDEN[2] - 0.7]} skala={lerp(1, 1.5, naikJambul)} bicara={[]} />
          <Gorden3D posisi={GORDEN} />
          <Euis3D posisi={[GORDEN[0] - 0.78, 0, 0.55]} hadap={0.35} ekspresi="biasa" lirik={[0.9, -0.7]} />
        </PanggungSakedap>
        <Balon teks="Jambulmu lebih tinggi" siapa="euis" mulai={tinggi.start} sampai={tDari} ekor={0.12} />
      </Adegan>
      <Adegan dari={tDari} sampai={tSeret}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tDari, tSeret, {y: REL, px: 1040, jarak: 6.1, x: 0, putar: 0.06}, {jarak: 5.7})} />
          <Kamar pintu={1} />
          <PakDudung3D posisi={AMBANG} hadap={lerp(-0.3, 0.75, noleh)} aksi="buku" />
          <JambulUjang posisi={[GORDEN[0] + 0.1, REL - 1.95, GORDEN[2] - 0.7]} skala={1.5} hadap={goyang(t, 0.12, 0.8)} condong={goyang(t, 0.04, 1.2)} bicara={[]} />
          <Gorden3D posisi={GORDEN} />
        </PanggungSakedap>
        <Balon teks="dari gorden, Jang." siapa="euis" mulai={tDari} sampai={tSeret} ekor={0.05} />
      </Adegan>

      {/* 14. ribut lagi soal siapa di depan: Ujang terseret melewati Pak Dudung */}
      <Adegan dari={tSeret} sampai={hidung.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tSeret, hidung.start, {y: 1.78, px: 680, jarak: 4.7, x: 0.2, putar: -0.12}, {jarak: 4.5, x: -0.2, putar: 0.06})} />
          <Kamar />
          <PakDudung3D posisi={[-0.55, 0, -0.85]} skala={1.25} hadap={0.4} aksi="sandal" />
          <JambulUjang posisi={[lerp(0.62, -0.2, seret), 0, 0.35]} hadap={-0.25} condong={0.12} pisah={{buka: 1, kiri: 0.45 + sikut, kanan: -0.05 - sikut}} ekspresi="senang" aksi="jalan" lirik={[-0.3, -0.7]} />
          <Kata3D teks="KRESEK!" posisi={[0, 0.5, 0.95]} mulai={tSeret + 0.1} ukuran={0.2} maksLebar={0.9} warna={WARNA.kuning} sisi={WARNA.merah} />
        </PanggungSakedap>
        <Balon teks="Wah, mereka lagi antre sopan." siapa="ujang" mulai={antre.start} sampai={hidung.start} />
      </Adegan>

      {/* 15. kembali ke cermin; di pantulannya Pak Dudung sudah menunggu */}
      <Adegan dari={hidung.start} sampai={tim.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(hidung.start, tim.start, CERMIN_AWAL, {jarak: 3.55})} hentak={[hidung.end - 0.35]} />
          <Kamar />
          <PakDudung3D posisi={[-0.42, 0, -1]} skala={1.2} />
          <JambulUjang pisah={{buka: 1, kiri: lerp(-0.35, 0.42, masuk(t, hidung.end - 0.1, 0.3)), kanan: lerp(-0.35, 0.42, masuk(t, hidung.end - 0.1, 0.3))}} ekspresi="senang" aksi="jempol" lirik={[0, 0.4]} />
          <Cermin3D bidik={CERMIN_AWAL} />
        </PanggungSakedap>
        <Balon teks="Yang paling depan tetap hidung saya!" siapa="ujang" mulai={hidung.start} sampai={tim.start} />
      </Adegan>
      <Adegan dari={tim.start} sampai={akhir}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tim.start, data.durasi, CERMIN_AKHIR, {jarak: 4.95})} />
          <Kamar />
          <PakDudung3D posisi={[-0.5, 0, lerp(-1, -0.45, masuk(t, tim.start + 0.4, 1.6))]} skala={1.2} aksi="sandal" />
          <JambulUjang posisi={[0.1, 0, 0]} pisah={{...buangMuka, kiri: buangMuka.kiri + 0.12, kanan: buangMuka.kanan + 0.12}} ekspresi={[[0, 'senang'], [tim.end - 0.2, 'kaget']]} aksi="angkat" lirik={[0, -0.8]} />
          <Cermin3D bidik={CERMIN_AKHIR} />
        </PanggungSakedap>
        <KartuIkuti mulai={tim.start - 0.1} judul="Tim kiri atau kanan?" y={530} />
      </Adegan>

      {/* sobekan kertas hanya saat tempat atau babaknya berganti */}
      <Sapuan pada={dulu.start} durasi={0.5} />
      <Sapuan pada={sst.start} durasi={0.5} />
      <Sapuan pada={hidung.start} durasi={0.5} />
    </AbsoluteFill>
  );
};
