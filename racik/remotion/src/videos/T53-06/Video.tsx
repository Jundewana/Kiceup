// T53-06: perkenalan Gang Sakedap. Resep stickman diterjemahkan ke 3D, gaya garis-tipis.
// Benang gambarnya: papan SAKEDAP = SEBENTAR yang copot, gelas yang tidak pernah terisi, dan jam menunggu yang makin keterlaluan.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, Sapuan, Ucapan, VideoData, WARNA, goyang, lerp, masuk, useData, useDetik, waktuKata} from '../../kit';
import {Euis3D, Gang3D, Kamera3D, Kosan3D, MangGalon3D, PakDudung3D, PanggungSakedap, Sandal3D, Ujang3D, V3} from '../../kit3d';
import {Bendera3D, DUDUK, Dudukan3D, Gelas3D, Papan3D, pelan} from './Benda';
import {Hitungan, NamaTokoh, Ucap} from './Teks';

/** y kartu ucapan saat dasar zona dipakai nama tokoh: tepat di bawah jam menunggu. */
const BAWAH_JAM = 408;
const DISPENSER: V3 = [-0.58, 0, 0.25];
const PAPAN: V3 = [-0.46, 0, -0.1];
const PEMANDU: V3 = [0.34, 0, 0];

/** Ucapan ke-n (mulai 0) milik tokoh. */
const ucapan = (data: VideoData, tokoh: string, n: number): Ucapan => {
  const u = (data.ucapan ?? []).filter((x) => x.tokoh === tokoh)[n];
  if (!u) throw new Error(`Ucapan ke-${n + 1} dari "${tokoh}" tidak ada di narasi.`);
  return u;
};

/** Mulut gang dengan papan dan Ujang si pemandu; dipakai bidikan pembuka dan penutup supaya videonya menyambung. */
const MulutGang: React.FC<{jatuh?: number; lirik?: [number, number]; ekspresi?: 'senang' | 'kaget'}> = ({jatuh, lirik = [0.05, 0], ekspresi = 'senang'}) => (
  <>
    <Gang3D suasana="siang" />
    <Papan3D posisi={PAPAN} jatuh={jatuh} />
    <Ujang3D posisi={PEMANDU} ekspresi={ekspresi} aksi="jempol" lirik={lirik} />
    <Bendera3D posisi={PEMANDU} />
  </>
);

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();

  const hook = ucapan(data, 'ujang', 0);
  const saya = ucapan(data, 'ujang', 1);
  const ini = ucapan(data, 'ujang', 2);
  const santai = ucapan(data, 'euis', 0);
  const cuma = ucapan(data, 'ujang', 3);
  const galon = ucapan(data, 'galon', 0);
  const cape = ucapan(data, 'euis', 1);
  const nah = ucapan(data, 'ujang', 4);
  const pak = ucapan(data, 'ujang', 5);
  const ikut = ucapan(data, 'ujang', 6);

  const tNggak = waktuKata(data, 'nggak', hook.start);
  const tOrangnya = waktuKata(data, 'orangnya', ini.start);
  const tAku = waktuKata(data, 'aku', santai.start);
  const tDari = waktuKata(data, 'dari', tAku);
  const tDispenser = waktuKata(data, 'dispenser', cuma.start);
  const tTenang = waktuKata(data, 'tenang', cuma.start);
  const tTunggu = waktuKata(data, 'tunggu', galon.start);
  const tCape = waktuKata(data, 'cape', cape.start);
  const tSuara = waktuKata(data, 'suara', nah.start);
  const tEpisode = waktuKata(data, 'episode', ikut.start);
  const akhir = data.durasi + 1;

  const tKabur = pak.end;
  const tSantai = waktuKata(data, 'santai', tOrangnya);
  const dibilangSantai = masuk(t, tSantai + 0.2, 0.4);
  const noleh = masuk(t, santai.start + 0.1, 0.7);
  const lihatUjang = masuk(t, (cape.start + tCape) / 2, 0.5);
  const lari = Math.max(0, t - tKabur);
  const nongol = masuk(t, ikut.start - 0.1, 0.45);
  // tangan kanan layar pada aksi `angkat`: gelasnya ikut titik yang sama
  const tanganAngkat: V3 = [0.42 + goyang(t, 0.022, 3.1, 0.5), 1.11 - goyang(t, 0.026, 3.3), 0.14];

  return (
    <AbsoluteFill>
      {/* 1. aturan gang: papan masih utuh, lalu SEBENTAR copot */}
      <Adegan dari={0} sampai={tNggak}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(0, tNggak, {y: 1.78, px: 560, jarak: 6.2, putar: -0.05}, {jarak: 5.9, putar: 0.03})} />
          <MulutGang />
        </PanggungSakedap>
        <Ucap teks="Di gang ini, semua orang bilang sakedap." sorot="sakedap" mulai={-1} sampai={tNggak} atas={285} />
      </Adegan>
      <Adegan dari={tNggak} sampai={saya.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tNggak, saya.start, {y: 1.25, px: 890, jarak: 4.7, x: -0.2, putar: -0.1}, {jarak: 4.5, putar: -0.03})} />
          <MulutGang jatuh={tNggak + 0.15} lirik={[-0.9, 0.35]} ekspresi="kaget" />
        </PanggungSakedap>
        <Ucap teks="Nggak ada yang sebentar." sorot="sebentar" mulai={tNggak} sampai={saya.start} atas={BAWAH_JAM} />
      </Adegan>

      {/* 2. Ujang Yakin */}
      <Adegan dari={saya.start} sampai={ini.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(saya.start, ini.start, {y: 1.78, px: 505, jarak: 4.9, x: 0.08, putar: 0.16}, {jarak: 4.65, putar: 0.06})} />
          <Gang3D suasana="siang" />
          <Ujang3D ekspresi="senang" aksi="jempol" lirik={[0.1, 0]} />
          <Bendera3D posisi={[0, 0, 0]} />
        </PanggungSakedap>
        <Ucap teks="Saya Ujang, pemandunya." sorot="ujang" mulai={saya.start} sampai={ini.start} atas={BAWAH_JAM} />
        <NamaTokoh judul="UJANG YAKIN" mulai={saya.start + 0.15} sampai={ini.start} />
      </Adegan>

      {/* 3. Euis Cape: katanya santai, padahal menunggu air */}
      <Adegan dari={ini.start} sampai={santai.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(ini.start, santai.start, {y: 1.72, px: 535, jarak: 6, x: 0.12, putar: -0.08}, {jarak: 5.7, putar: 0.04})} />
          <Kosan3D />
          <Dudukan3D posisi={DISPENSER}><MangGalon3D posisi={[0, DUDUK, 0]} skala={0.55} ekspresi="capek" /></Dudukan3D>
          {/* begitu disebut santai, Euis menoleh kesal; Ujang malah bertolak pinggang, bangga */}
          <Euis3D posisi={[0.15, 0, 0.1]} hadap={lerp(0, 0.35, dibilangSantai)} ekspresi={[[0, 'capek'], [tSantai + 0.25, 'marah']]} lirik={[lerp(-0.4, 0.9, dibilangSantai), lerp(0.5, 0, dibilangSantai)]} />
          <Ujang3D posisi={[0.86, 0, 0]} hadap={lerp(-0.35, -0.1, dibilangSantai)} ekspresi="senang" aksi={[[0, 'gestur'], [tSantai + 0.2, 'pinggang']]} lirik={[lerp(-0.6, 0, dibilangSantai), 0]} />
        </PanggungSakedap>
        <Ucap teks="Ini Euis." sorot="euis" mulai={ini.start} sampai={tOrangnya} atas={BAWAH_JAM} />
        <Ucap teks="Orangnya paling santai." sorot="santai" mulai={tOrangnya} sampai={santai.start} atas={BAWAH_JAM} />
        <NamaTokoh judul="EUIS CAPE" mulai={ini.start + 0.3} sampai={santai.start} />
      </Adegan>
      <Adegan dari={santai.start} sampai={tAku}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(santai.start, tAku, {y: 0.9, px: 1085, jarak: 2.25, x: 0.15, z: 0.1}, {jarak: 2.05})} />
          <Kosan3D />
          <Euis3D posisi={[0.15, 0, 0.1]} hadap={lerp(0.35, 0, noleh)} ekspresi="biasa" lirik={[lerp(0.9, 0, noleh), 0.05]} />
        </PanggungSakedap>
        <Ucap teks="Santai?" sorot="santai" mulai={santai.start} sampai={tAku} />
      </Adegan>
      <Adegan dari={tAku} sampai={tDari}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tAku, tDari, {y: 1.72, px: 440, jarak: 4.7, x: -0.12, putar: 0.12}, {jarak: 4.5, putar: 0.05})} />
          <Kosan3D />
          <Dudukan3D posisi={DISPENSER}><MangGalon3D posisi={[0, DUDUK, 0]} skala={0.55} ekspresi="capek" /></Dudukan3D>
          <Euis3D posisi={[0.32, 0, 0.1]} hadap={-0.1} ekspresi="biasa" aksi="tunjuk" lirik={[-0.6, 0.5]} />
        </PanggungSakedap>
      </Adegan>
      {/* keran diputar: yang keluar debu, gelasnya sudah bersarang laba-laba */}
      <Adegan dari={tDari} sampai={cuma.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tDari, cuma.start, {y: 0.5, px: 560, jarak: 2.1, x: DISPENSER[0], z: 0.59, putar: 0.2, dongak: 0.1}, {jarak: 1.95, putar: 0.08})} />
          <Kosan3D />
          <Dudukan3D posisi={DISPENSER} debu={tDari + 0.3}><MangGalon3D posisi={[0, DUDUK, 0]} skala={0.55} ekspresi="capek" /></Dudukan3D>
        </PanggungSakedap>
      </Adegan>
      <Ucap teks="Aku nunggu air dari kemarin." sorot="kemarin" mulai={tAku} sampai={cuma.start} />

      {/* 4. Mang Galon: disebut dispenser, tersinggung, lalu memberi nasihat */}
      <Adegan dari={cuma.start} sampai={tTenang}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(cuma.start, tTenang, {y: 1.12, px: 560, jarak: 3.15, x: -0.5, z: 0.25, putar: -0.12}, {jarak: 2.95, putar: -0.03})} />
          <Kosan3D />
          <Dudukan3D posisi={DISPENSER}>
            <MangGalon3D posisi={[0, DUDUK, 0]} skala={0.55} ekspresi={[[0, 'capek'], [cuma.start + 0.25, 'kaget'], [tDispenser + 0.45, 'marah']]} lirik={[0.7, -0.4]} />
          </Dudukan3D>
          <Ujang3D posisi={[0.02, 0, 0]} hadap={0} ekspresi="senang" aksi="gestur" lirik={[-0.7, 0.4]} />
        </PanggungSakedap>
        <Ucap teks="Itu cuma dispenser." sorot="dispenser" mulai={cuma.start} sampai={tTenang} atas={BAWAH_JAM} />
        <NamaTokoh judul="MANG GALON" mulai={cuma.start + 0.2} sampai={tTenang} />
      </Adegan>
      <Adegan dari={tTenang} sampai={galon.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tTenang, galon.start, {y: 0.86, px: 1090, jarak: 3.1, z: 0.8}, {jarak: 2.9})} />
          <Kosan3D />
          <Dudukan3D posisi={[-0.36, 0, 0]} tanpaGelas><MangGalon3D posisi={[0, DUDUK, 0]} skala={0.55} hadap={0.25} ekspresi="marah" lirik={[0.9, -0.5]} /></Dudukan3D>
          <Ujang3D posisi={[0.14, 0, 0.8]} hadap={-0.08} ekspresi="senang" aksi="jempol" lirik={[-0.1, 0]} />
        </PanggungSakedap>
        <Ucap teks="Tenang, saya yakin." sorot="yakin" mulai={tTenang} sampai={galon.start} />
      </Adegan>
      <Adegan dari={galon.start} sampai={tTunggu}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(galon.start, tTunggu, {y: 0.86, px: 680, jarak: 2.25, x: DISPENSER[0], z: 0.25, putar: 0.16}, {jarak: 1.95, putar: -0.06})} />
          <Kosan3D />
          <Dudukan3D posisi={DISPENSER}>
            <MangGalon3D posisi={[0, DUDUK, 0]} skala={0.55} ekspresi="senang" aksi="condong" lirik={[0.1, -0.5]} />
          </Dudukan3D>
        </PanggungSakedap>
        <Ucap teks="Hidup mah isi ulang." sorot="ulang" mulai={galon.start} sampai={tTunggu} />
      </Adegan>

      {/* 5. hanya Ujang yang menurut: menadah hujan di langit cerah */}
      <Adegan dari={tTunggu} sampai={cape.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tTunggu, cape.start, {y: 1.78, px: 470, jarak: 4.7, x: 0.08, putar: -0.22, dongak: -0.14}, {px: 440, jarak: 5.1, putar: 0.2, dongak: 0.2})} />
          <Gang3D suasana="siang" bendera={false} />
          <Ujang3D ekspresi="senang" aksi="angkat" lirik={[0.35, -0.9]} />
          <Gelas3D posisi={tanganAngkat} />
        </PanggungSakedap>
        <Ucap teks="Tunggu hujan." sorot="hujan" mulai={tTunggu} sampai={cape.start} />
      </Adegan>
      <Adegan dari={cape.start} sampai={nah.start}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(cape.start, nah.start, {y: 0.9, px: 1085, jarak: 2.4}, {jarak: 1.95})} />
          <Gang3D suasana="siang" bendera={false} />
          <Euis3D hadap={lerp(0, 0.25, lihatUjang)} ekspresi={[[0, 'biasa'], [tCape - 0.1, 'capek']]} lirik={[lerp(0, 0.9, lihatUjang), lerp(-0.9, 0.1, lihatUjang)]} />
        </PanggungSakedap>
        <Ucap teks="Cape, ih." sorot="cape" mulai={tCape - 0.05} sampai={nah.start} />
      </Adegan>

      {/* 6. suara sandal disangka hujan: Pak Dudung, hanya bayangan */}
      <Adegan dari={nah.start} sampai={tSuara}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(nah.start, tSuara, {y: 0.3, px: 640, jarak: 2.5, z: 0.1, putar: 0.3, dongak: 0.06}, {putar: 0.18})} />
          <Gang3D suasana="senja" bendera={false} />
          <PakDudung3D posisi={[0, 0, lerp(-0.5, 0.15, Math.min(1, (t - nah.start) / Math.max(0.1, tSuara - nah.start)))]} aksi="jalan" />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={tSuara} sampai={pak.start}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tSuara, pak.start, {y: 1.78, px: 535, jarak: 6.6, putar: 0.04}, {jarak: 6.3})} />
          <Gang3D suasana="senja" bendera={false} />
          <PakDudung3D posisi={[-0.42, 0, -1]} skala={1.4} aksi="buku" />
          <Ujang3D posisi={[0.24, 0, 0]} ekspresi="senang" aksi="angkat" lirik={[0.2, -0.9]} />
          <Gelas3D posisi={[tanganAngkat[0] + 0.24, tanganAngkat[1], tanganAngkat[2]]} />
        </PanggungSakedap>
      </Adegan>
      <Ucap teks="Nah, itu suara hujan!" sorot="hujan" mulai={nah.start} sampai={pak.start} atas={BAWAH_JAM} />
      <NamaTokoh judul="PAK DUDUNG" label="PENAGIH KOS" mulai={nah.start + 0.1} sampai={pak.start} />
      <Adegan dari={pak.start} sampai={tKabur}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(pak.start, tKabur, {y: 0.86, px: 1090, jarak: 2.7, x: 0.05}, {jarak: 2.45})} />
          <Gang3D suasana="senja" bendera={false} />
          <PakDudung3D posisi={[-0.5, 0, -0.9]} skala={1.4} aksi="buku" />
          <Ujang3D posisi={[0.14, 0, 0]} hadap={-0.15} ekspresi={[[0, 'senang'], [pak.start + 0.05, 'kaget']]} aksi="angkat" lirik={[-0.9, 0]} />
        </PanggungSakedap>
        <Ucap teks="Sakedap, Pak!" sorot="sakedap" mulai={pak.start} sampai={tKabur} />
      </Adegan>

      {/* 7. Ujang kabur, sandalnya tertinggal; kepalanya nongol lagi untuk mengajak ikut */}
      <Adegan dari={tKabur} sampai={tEpisode}>
        <PanggungSakedap suasana="senja">
          <Kamera3D kunci={pelan(tKabur, tEpisode, {y: 1.55, px: 560, jarak: 5.6, z: -0.2, putar: -0.06}, {jarak: 5.3, putar: 0.04})} />
          <Gang3D suasana="senja" bendera={false} />
          <PakDudung3D posisi={[-0.2, 0, -0.5]} aksi="sandal" />
          <Sandal3D alas={WARNA.putih} tali={WARNA.hijau} posisi={[0.12, 0, 0.55]} rotasi={[0, 0.9, 0]} skala={1.3} />
          {lari < 0.8 ? <Ujang3D posisi={[0.14 + lari * 2.6, 0, 0.3]} hadap={1.1} ekspresi="kaget" aksi="jalan" />
            : <Ujang3D posisi={[lerp(1.5, 0.56, nongol), 0, 1]} hadap={-0.3} ekspresi="senang" lirik={[-0.2, 0]} />}
        </PanggungSakedap>
        <Hitungan label="PAK DUDUNG MENUNGGU" kunci={[{t: tKabur - 1, teks: '1 MINGGU'}, {t: tKabur + 0.3, teks: '7 BULAN'}]} skala={0.96} />
        <Ucap teks="Follow dulu." sorot="follow" mulai={ikut.start} sampai={tEpisode} />
      </Adegan>

      {/* 8. kembali ke bidikan pembuka: papan utuh lagi, jamnya mulai dari satu menit */}
      <Adegan dari={tEpisode} sampai={akhir}>
        <PanggungSakedap suasana="siang">
          <Kamera3D kunci={pelan(tEpisode, data.durasi, {y: 1.78, px: 815, jarak: 6.7, x: -0.08, putar: 0.05}, {jarak: 6.5, putar: -0.05})} />
          <MulutGang />
        </PanggungSakedap>
        <Hitungan label="MENUNGGU" kunci={[{t: tEpisode, teks: '1 MENIT'}]} y={1150} skala={0.97} />
        <KartuIkuti mulai={tEpisode + 0.1} judul="Episode dua sakedap lagi!" y={530} />
      </Adegan>

      {/* jam menunggu: satu jam yang sama sejak papan copot sampai Pak Dudung datang */}
      <Adegan dari={tNggak} sampai={pak.start}>
        <Hitungan label="MENUNGGU" kunci={[{t: tNggak + 0.2, teks: '1 MENIT'}, {t: ini.start + 0.4, teks: '5 MENIT'}, {t: tDari + 0.1, teks: '1 HARI'}, {t: tTunggu + 0.5, teks: '1 MINGGU'}]} />
      </Adegan>

      {/* geser lembut hanya saat tempatnya berganti */}
      <Sapuan pada={ini.start} durasi={0.5} />
      <Sapuan pada={tTunggu} durasi={0.5} />
      <Sapuan pada={tEpisode} durasi={0.5} />
    </AbsoluteFill>
  );
};
