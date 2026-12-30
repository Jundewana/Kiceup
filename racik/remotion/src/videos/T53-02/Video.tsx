// T53-02: malam tahun baru Ujang menunggu jodoh di bawah meja. Tiap syaratnya jadi balon hati, dan satu per satu hati itu pindah ke Pak Dudung.
// Yang ditanam: kaki dan sandal di bawah taplak, dan kalender 31 Desember, keduanya terlihat sejak detik nol.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, CaptionKata, KartuIkuti, getar, lerp, masuk, useData, useDetik} from '../../kit';
import {BidikMaket, Euis3D, Kamera3D, PakDudung3D, PanggungSakedap, Rebah3D, RuangMaket, Ujang3D, bidikMaket} from '../../kit3d';
import {Anggur, Hati, IsiKamar, KamarPenuh, Kalender, KembangApi, Kilat, Meja} from './Benda';

const MALAM = '#2B2F78';
const UJANG = {x: -0.4, z: -0.82}, DUDUNG = {x: 0.88, z: 0.02};
const WAJAH: BidikMaket = {pusat: [UJANG.x, 0.5, 0.85], px: 830, jarak: 4.2, putar: -0.08, dongak: 0.1};
const BERDUA: BidikMaket = {pusat: [0.25, 0.5, 0.5], px: 820, jarak: 7.3, putar: 0.02, dongak: 0.14};
const MUKA_EUIS: BidikMaket = {pusat: [-1.32, 1.5, 0.85], px: 630, jarak: 4.1, putar: 0.12, dongak: 0.05};

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const [, nunggu, gimana, satu, dua, tiga, saya, , sore, tanggal, bayar, tanya] = data.ucapan ?? [];
  const tBuka = saya.end + 0.35;
  const centang = [tBuka + 0.95, tBuka + 1.5, tBuka + 2.05], tCocok = tBuka + 2.65;
  const letus = [sore.end + 0.75, sore.end + 1.3, sore.end + 1.95, sore.end + 2.5, tanggal.end - 0.5, tanggal.end + 0.4], tSobek = sore.end + 1.65;
  const tLemas = bayar.end + 0.12;
  const akhir = data.durasi + 1;

  const buka = t < tBuka ? 0 : masuk(t, tBuka, 0.4);
  const lemas = masuk(t, tLemas, 0.32);

  const hati = (
    <>
      {[satu, dua, tiga].map((x, i) => <Hati key={i} isi={(['SETIA', 'HAFAL', 'NYARIIN'] as const)[i]} dari={[-0.8 + i * 0.42, 0.99 + (i === 1 ? 0.05 : 0), 0.95]} ke={[[0.68, 0.6, 0.72], [0.9, 0.42, 0.76], [1.1, 0.62, 0.72]][i] as [number, number, number]} mulai={x.start + 0.25} pindah={centang[i] - 0.38} pecah={tLemas + 0.1 + i * 0.13} />)}
    </>
  );
  const kamar = (
    <>
      <KamarPenuh tengahMalam={tSobek} /><RuangMaket malam dindingKanan={false} diJendela={<KembangApi letus={letus} />} />
      <IsiKamar /><Kalender posisi={[0.02, 1.7, -1.45]} sobek={tSobek} /><Kilat letus={letus} />
      {hati}<Meja buka={buka} gerakSandal={getar(t, saya.start - 0.35, 1, 0.45)} />
      <pointLight position={[UJANG.x, 1, 2.3]} intensity={2.6} color="#FFD9A0" distance={4.5} />
    </>
  );
  const ujang = (ekspresi: React.ComponentProps<typeof Ujang3D>['ekspresi'], lirik: [number, number]) => (
    <Rebah3D posisi={[UJANG.x, 0.055, UJANG.z]} cara="tengkurap">
      <Ujang3D proporsi="ramping" ekspresi={ekspresi} aksi="angkat" lirik={lirik} tunduk={lerp(-1.35, -0.55, lemas)} /><Anggur />
    </Rebah3D>
  );
  const dudung = <>{buka > 0.02 ? <PakDudung3D posisi={[DUDUNG.x, -0.52, DUDUNG.z]} hadap={-0.35} /> : null}<pointLight position={[1.3, 0.9, 1.6]} intensity={buka * 2.2} color="#A98BFF" distance={3} /></>;
  const euis = (ekspresi: React.ComponentProps<typeof Euis3D>['ekspresi'], lirik: [number, number], hadap = 0.5, aksi: React.ComponentProps<typeof Euis3D>['aksi'] = 'diam') => (
    <Euis3D proporsi="ramping" posisi={[-1.32, 0, 0.85]} hadap={hadap} ekspresi={ekspresi} aksi={aksi} lirik={lirik} />
  );

  return (
    <AbsoluteFill>
      {/* 1. ada kaki orang di bawah meja */}
      <Adegan dari={0} sampai={nunggu.start - 0.1}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(0, nunggu.start, {pusat: [0.02, 0.85, 0.2], px: 790, jarak: 10.4, putar: -0.14, dongak: 0.24}, {jarak: 9.4})} />
          {kamar}{ujang('senang', [-0.7, -0.3])}{euis('biasa', [0.6, 0.8])}
        </PanggungSakedap>
      </Adegan>

      {/* 2. niatnya */}
      <Adegan dari={nunggu.start - 0.1} sampai={gimana.start - 0.05}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(nunggu.start, gimana.start, WAJAH, {jarak: 3.8})} />
          {kamar}{ujang('senang', [-0.4, -0.2])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={gimana.start - 0.05} sampai={satu.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(gimana.start, satu.start, MUKA_EUIS)} />
          {kamar}{euis('biasa', [0.4, 0.8], 0.3)}
        </PanggungSakedap>
      </Adegan>

      {/* 3. tiga syarat, tiga sudut */}
      <Adegan dari={satu.start - 0.08} sampai={dua.start - 0.06}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(satu.start, dua.start, {...WAJAH, px: 830, jarak: 4.9}, {jarak: 4.6})} />
          {kamar}{ujang('senang', [0, -0.4])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={dua.start - 0.06} sampai={tiga.start - 0.06}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(dua.start, tiga.start, {...WAJAH, pusat: [-0.05, 0.5, 0.75], px: 830, jarak: 5.4, putar: 0.3, dongak: 0.16})} />
          {kamar}{ujang('senang', [-0.5, -0.3])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={tiga.start - 0.06} sampai={tiga.end + 0.1}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(tiga.start, tiga.end, {...WAJAH, px: 830, jarak: 4.6}, {jarak: 4.2})} />
          {kamar}{ujang('senang', [0, -0.5])}
        </PanggungSakedap>
      </Adegan>

      {/* 4. hening, lalu ada yang menjawab dari balik taplak */}
      <Adegan dari={tiga.end + 0.1} sampai={tCocok + 1.35}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(tiga.end, tBuka, BERDUA, {jarak: 7})} />
          {kamar}{dudung}{ujang([[0, 'senang'], [saya.start + 0.35, 'biasa'], [tBuka + 0.18, 'kaget']], t < saya.start + 0.3 ? [0, -0.4] : [0.95, 0])}
        </PanggungSakedap>
      </Adegan>

      {/* 5. "Dari kapan?" */}
      <Adegan dari={tCocok + 1.35} sampai={sore.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(tCocok + 1.35, sore.start, {...WAJAH, px: 740, jarak: 3.9}, {jarak: 3.6})} />
          {kamar}{ujang('kaget', [0.95, 0.1])}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={sore.start - 0.08} sampai={sore.end + 0.4}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(sore.start, sore.end, {pusat: [0.72, 0.6, 0.2], px: 800, jarak: 4.6, putar: -0.12, dongak: 0.17}, {jarak: 4.1})} />
          {kamar}{dudung}{ujang('capek', [0.95, 0])}
        </PanggungSakedap>
      </Adegan>

      {/* 6. tahun berganti */}
      <Adegan dari={sore.end + 0.4} sampai={tanggal.start - 0.12}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(sore.end + 0.4, tanggal.start, {pusat: [-0.56, 1.6, -1.4], px: 760, jarak: 5.7, putar: 0.06, dongak: 0.12}, {jarak: 5.1})} />
          {kamar}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={tanggal.start - 0.12} sampai={bayar.start - 0.1}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(tanggal.start, bayar.start, {...BERDUA, jarak: 5.6}, {jarak: 5.1})} />
          {kamar}{dudung}{ujang([[0, 'kaget'], [tanggal.end + 0.1, 'capek']], [t < tanggal.end + 0.1 ? 0.95 : 0, 0])}
        </PanggungSakedap>
      </Adegan>

      {/* 7. jawabannya, lalu Ujang lemas */}
      <Adegan dari={bayar.start - 0.1} sampai={bayar.end + 0.06}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(bayar.start, bayar.end, MUKA_EUIS, {jarak: 3.6})} />
          {kamar}{euis('biasa', [0.4, 0.8], 0.3)}
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={bayar.end + 0.06} sampai={tanya.start - 0.08}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(bayar.end, tanya.start, {...BERDUA, jarak: 5.4}, {jarak: 5.2})} />
          {kamar}{dudung}{ujang('capek', [0, 0.3])}
        </PanggungSakedap>
      </Adegan>

      {/* 8. ajakan */}
      <Adegan dari={tanya.start - 0.08} sampai={akhir}>
        <PanggungSakedap suasana="malam" latar={MALAM}>
          <Kamera3D kunci={bidikMaket(tanya.start, data.durasi, {pusat: [-0.35, 0.9, 0.5], px: 1130, jarak: 9, putar: -0.04, dongak: 0.16}, {jarak: 8.6})} />
          {kamar}{dudung}{ujang('capek', [0, 0.3])}{euis('biasa', [0, 0], 0.1, 'gestur')}
        </PanggungSakedap>
        <KartuIkuti mulai={tanya.start - 0.05} judul="Syarat jodohmu apa?" y={470} />
      </Adegan>

      {t < tanya.start - 0.08 ? <CaptionKata kata={data.kata} ucapan={data.ucapan} posisi={1190} maksKata={3} ukuran={104} /> : null}
    </AbsoluteFill>
  );
};
