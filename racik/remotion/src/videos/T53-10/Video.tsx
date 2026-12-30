// T53-10 (CONTOH): kamar kos Ujang dilihat seperti gim simulasi kehidupan. Satu aturan: tiap ia memilih "Gengsi", satu barang lenyap.
// Satu bunyi khas (`hilang`) untuk satu akibat; hening sebelum tembok dan lantai lenyap. Gaya layarnya buatan sendiri, bukan tiruan gim mana pun.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Adegan, KartuIkuti, lerp, masuk, useData, useDetik, waktuKata} from '../../kit';
import {Kamera3D, PanggungSakedap} from '../../kit3d';
import {Asap, Awan, Bidik, Euis, KASUR, Kamar, KamarEuis, Penanda, PonselDigenggam, Rebahan, Ujang, bidik} from './Benda';
import {Balon, Batang, Menu, NaikTingkat} from './Layar';

const LANGIT = '#9ADCF5';
const MAKET: Bidik = {pusat: [0.1, 0.75, -0.1], px: 890, jarak: 13.2, putar: -0.62, dongak: 0.5};
const ATAS: Bidik = {pusat: [KASUR.x + 0.1, 0.6, -0.55], px: 690, jarak: 4.4, putar: 0, dongak: 1.22};

export const Video: React.FC = () => {
  const data = useData();
  const t = useDetik();
  const [aturan, diMana, kafe, berapa, murah, bayar, traktir, bunyi, jazz, sebelah, konsep, lantai, renov, tanya] = data.ucapan ?? [];
  const tGengsi = waktuKata(data, 'gengsi', aturan.start), tHilang = waktuKata(data, 'hilang', aturan.start);
  const j = {tv: tHilang + 0.05, kipas: kafe.end + 0.2, lemari: murah.end + 0.2, kasur: traktir.end + 0.2, tembok: jazz.end + 0.25, lantai: konsep.end + 0.3};
  const tDarat = j.kasur + 0.62;                              // sempat melayang 0,3 detik, lalu jatuh ke lantai
  const tTerjun = j.lantai + 0.75, tLevel = tTerjun + 0.85;
  const tAwan = renov.end + 0.15;
  const akhir = data.durasi + 1;

  // berbaring: di kasur, melayang sekejap, lalu di lantai
  const jatuhKasur = Math.min(1, Math.max(0, (t - j.kasur - 0.3) / (tDarat - j.kasur - 0.3))) ** 2;
  const alas = lerp(KASUR.atas, 0, jatuhKasur);
  const terjun = Math.max(0, t - tTerjun), yUjang = -7.5 * terjun ** 2;
  const pilih = [tGengsi + 0.12, kafe.start - 0.06, murah.start - 0.06, traktir.start - 0.06, jazz.start - 0.06, konsep.start - 0.02];
  const gengsi = pilih.reduce((s, k) => s + masuk(t, k, 0.3) / pilih.length, 0);
  const barang = 6 - Object.values(j).filter((d) => t >= d).length;
  const dompet = 0.34 - 0.13 * masuk(t, murah.start, 0.5) - 0.17 * masuk(t, traktir.start, 0.5);
  const awan = <><Awan posisi={[-4.6, -2.6, -5]} besar={1.5} /><Awan posisi={[4.4, 2.6, -8]} besar={1.3} /><Awan posisi={[2.6, -4.4, -4]} besar={1.2} /></>;
  const berbaring = (ekspresi: React.ComponentProps<typeof Ujang>['ekspresi'], lirik: [number, number] = [0.6, -0.3]) => (
    <Rebahan alas={alas}><Ujang ekspresi={ekspresi} aksi="angkat" lirik={lirik} /><PonselDigenggam /></Rebahan>
  );

  return (
    <AbsoluteFill>
      {/* 1. aturan dan buktinya: pilih Gengsi, televisi lenyap */}
      <Adegan dari={0} sampai={diMana.start - 0.1}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(0, diMana.start, MAKET, {jarak: 11.6, putar: -0.5})} />
          {awan}<Kamar j={j} />
          <Ujang posisi={[0.5, 0, 0.45]} hadap={-0.45} ekspresi={[[0, 'senang'], [j.tv + 0.12, 'kaget']]} aksi={[[0, 'pinggang'], [tGengsi, 'gestur'], [j.tv + 0.1, 'diam']]} lirik={t > j.tv ? [0.9, 0.1] : [0, 0]} />
          <Penanda posisi={[0.5, 2.26, 0.45]} gengsi={gengsi} besar={1.25} />
        </PanggungSakedap>
        <Balon teks="Di kos ini, tiap saya gengsi..." siapa="ujang" mulai={0} sampai={waktuKata(data, 'barang', aturan.start)} />
        <Balon teks="...barang saya hilang satu." siapa="ujang" mulai={waktuKata(data, 'barang', aturan.start)} sampai={diMana.start - 0.1} />
        <Menu mulai={0.5} klik={pilih[0]} atas={['JUJUR', 'Apa adanya']} bawah={['GENGSI', 'Pura-pura kaya']} />
      </Adegan>

      {/* 2. "Lagi di mana?" padahal rebahan */}
      <Adegan dari={diMana.start - 0.1} sampai={kafe.end + 0.02}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(diMana.start, kafe.end, ATAS)} />
          <Kamar j={j} />{berbaring([[0, 'biasa'], [kafe.start, 'senang']])}
        </PanggungSakedap>
        <Balon teks="Jang, lagi di mana?" siapa="euis" mulai={diMana.start - 0.05} sampai={kafe.start - 0.05} />
        <Balon teks="Di kafe." siapa="ujang" mulai={kafe.start - 0.05} sampai={kafe.end + 0.02} />
        <Menu mulai={diMana.start + 0.75} klik={pilih[1]} atas={['JUJUR', 'Di kasur']} bawah={['GENGSI', 'Di kafe']} />
      </Adegan>
      <Adegan dari={kafe.end + 0.02} sampai={berapa.start - 0.05}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(kafe.end, berapa.start, {pusat: [-0.35, 0.75, -0.7], px: 800, jarak: 7.4, putar: -0.35, dongak: 0.55})} />
          {awan}<Kamar j={j} />{berbaring([[0, 'senang'], [j.kipas + 0.15, 'kaget']], t > j.kipas ? [0.95, 0] : [0.3, -0.2])}<Penanda posisi={[KASUR.x, alas + 0.95, -0.75]} gengsi={gengsi} besar={1.1} />
        </PanggungSakedap>
      </Adegan>

      {/* 3. "Kopinya berapa?" */}
      <Adegan dari={berapa.start - 0.05} sampai={murah.end + 0.02}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(berapa.start, murah.end, {...ATAS, jarak: 4.1}, {jarak: 3.8})} />
          <Kamar j={j} />{berbaring([[0, 'biasa'], [murah.start, 'senang']])}
        </PanggungSakedap>
        <Balon teks="Kopinya berapa?" siapa="euis" mulai={berapa.start - 0.05} sampai={murah.start - 0.05} />
        <Balon teks="Murah. 50 ribu doang!" siapa="ujang" mulai={murah.start - 0.05} sampai={murah.end + 0.02} />
        <Menu mulai={berapa.start + 0.5} klik={pilih[2]} atas={['JUJUR', 'Kopi saset']} bawah={['GENGSI', 'Kopi mahal']} />
      </Adegan>
      <Adegan dari={murah.end + 0.02} sampai={bayar.start - 0.05}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(murah.end, bayar.start, {pusat: [0.2, 0.85, -0.6], px: 800, jarak: 8.6, putar: -0.45, dongak: 0.5})} />
          {awan}<Kamar j={j} />{berbaring([[0, 'senang'], [j.lemari + 0.15, 'kaget']], t > j.lemari ? [0.95, 0] : [0.3, -0.2])}<Penanda posisi={[KASUR.x, alas + 0.95, -0.75]} gengsi={gengsi} besar={1.1} />
        </PanggungSakedap>
      </Adegan>

      {/* 4. "Siapa yang bayar?" lalu kasurnya */}
      <Adegan dari={bayar.start - 0.05} sampai={traktir.end + 0.02}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(bayar.start, traktir.end, {...ATAS, jarak: 3.8}, {jarak: 3.5})} />
          <Kamar j={j} />{berbaring([[0, 'biasa'], [traktir.start, 'senang']])}
        </PanggungSakedap>
        <Balon teks="Siapa yang bayar?" siapa="euis" mulai={bayar.start - 0.05} sampai={traktir.start - 0.05} />
        <Balon teks="Saya traktir semua!" siapa="ujang" mulai={traktir.start - 0.05} sampai={traktir.end + 0.02} />
        <Menu mulai={bayar.start + 0.3} klik={pilih[3]} atas={['JUJUR', 'Numpang']} bawah={['GENGSI', 'Traktir semua']} />
      </Adegan>
      <Adegan dari={traktir.end + 0.02} sampai={bunyi.start - 0.05}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(traktir.end, bunyi.start, {pusat: [KASUR.x + 0.25, 0.4, -0.2], px: 800, jarak: 7.2, putar: -0.75, dongak: 0.36}, {jarak: 7})} hentak={[tDarat]} />
          {awan}<Kamar j={j} />{berbaring([[0, 'senang'], [j.kasur + 0.06, 'kaget']], [0, 0])}<Penanda posisi={[KASUR.x, alas + 0.95, -0.75]} gengsi={gengsi} besar={1.1} />
        </PanggungSakedap>
      </Adegan>

      {/* 5. "Itu bunyi apa?" "Musik jazz." */}
      <Adegan dari={bunyi.start - 0.05} sampai={jazz.end + 0.05}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(bunyi.start, jazz.end, {...ATAS, pusat: [KASUR.x + 0.1, 0.2, -0.55], jarak: 3.8}, {jarak: 3.5})} />
          <Kamar j={j} />{berbaring([[0, 'capek'], [jazz.start, 'senang']])}
        </PanggungSakedap>
        <Balon teks="Itu bunyi apa?" siapa="euis" mulai={bunyi.start - 0.05} sampai={jazz.start - 0.05} />
        <Balon teks="Musik jazz." siapa="ujang" mulai={jazz.start - 0.05} sampai={jazz.end + 0.05} />
        <Menu mulai={bunyi.start + 0.3} klik={pilih[4]} atas={['JUJUR', 'Saya jatuh']} bawah={['GENGSI', 'Musik jazz']} />
      </Adegan>

      {/* 6. temboknya lenyap: Euis dari tadi di sebelah */}
      <Adegan dari={jazz.end + 0.05} sampai={sebelah.start - 0.55}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(jazz.end, sebelah.start, {pusat: [0.78, 0.8, -0.1], px: 830, jarak: 13.9, putar: -0.42, dongak: 0.46}, {jarak: 13.4})} />
          {awan}<Kamar j={j} />
          {t >= j.tembok ? <><KamarEuis /><Euis posisi={[2.6, 0, 0.35]} hadap={-0.75} ekspresi="biasa" bicara={[]} lirik={[-0.8, 0.3]} /></> : null}
          {berbaring([[0, 'senang'], [j.tembok + 0.2, 'kaget']], t > j.tembok ? [0.95, 0.2] : [0, 0])}<Penanda posisi={[KASUR.x, alas + 0.95, -0.75]} gengsi={gengsi} besar={1.1} />
        </PanggungSakedap>
      </Adegan>
      <Adegan dari={sebelah.start - 0.55} sampai={sebelah.end + 0.04}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(sebelah.start - 0.5, sebelah.end, {pusat: [2.6, 1.55, 0.35], px: 800, jarak: 4, putar: -0.3, dongak: 0.08}, {jarak: 3.5})} />
          <Kamar j={j} /><KamarEuis /><Euis posisi={[2.6, 0, 0.35]} hadap={-0.42} ekspresi="biasa" lirik={[-0.5, 0.35]} />
        </PanggungSakedap>
        <Balon teks="Jang." siapa="euis" mulai={sebelah.start - 0.05} sampai={waktuKata(data, 'kita', sebelah.start)} ekor={0.5} />
        <Balon teks="Kita sebelahan." siapa="euis" mulai={waktuKata(data, 'kita', sebelah.start)} sampai={sebelah.end + 0.04} ekor={0.5} />
      </Adegan>

      {/* 7. pilihannya tinggal gengsi; lantainya ikut lenyap */}
      <Adegan dari={sebelah.end + 0.04} sampai={lantai.start - 0.05}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(sebelah.end, konsep.end, {pusat: [1.45, 0.8, 0.1], px: 800, jarak: 11.2, putar: -0.3, dongak: 0.36}, {jarak: 10.6})} />
          {awan}<Kamar j={j} /><KamarEuis />
          <Ujang posisi={[0.55, yUjang, 0.5]} hadap={t < j.lantai ? 0.35 : 0} ekspresi={[[0, 'senang'], [j.lantai + 0.32, 'kaget']]} aksi={[[0, 'gestur'], [j.lantai, 'diam'], [tTerjun - 0.05, 'angkat']]} lirik={t < j.lantai ? [0.7, 0] : [0, t < j.lantai + 0.4 ? 0 : 0.9]} />
          <Penanda posisi={[0.55, 2.42 + yUjang, 0.5]} gengsi={gengsi} besar={1.25} />
          <Euis posisi={[2.6, 0, 0.5]} hadap={-0.6} ekspresi={[[0, 'biasa'], [j.lantai + 0.1, 'kaget'], [tLevel, 'capek']]} bicara={[]} lirik={[-0.8, t > tTerjun ? 0.9 : 0]} />
        </PanggungSakedap>
        <Balon teks="Kafenya konsep terbuka." siapa="ujang" mulai={konsep.start - 0.05} sampai={j.lantai - 0.02} ekor={0.25} />
        <Menu mulai={sebelah.end + 0.06} klik={pilih[5] + 0.3} atas={['GENGSI', '']} bawah={['GENGSI BANGET', '']} />
        <NaikTingkat mulai={tLevel} sampai={lantai.start - 0.05} />
      </Adegan>

      {/* 8. Euis menengok ke bawah; Ujang masih gengsi di atas awan */}
      <Adegan dari={lantai.start - 0.05} sampai={renov.start - 0.08}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(lantai.start, renov.start, {pusat: [2.35, 1.35, 0.5], px: 800, jarak: 5.4, putar: -0.35, dongak: 0.12})} />
          {awan}<KamarEuis /><Euis posisi={[2.35, 0, 0.6]} hadap={-0.5} ekspresi="biasa" aksi="pinggang" lirik={[-0.6, 0.95]} />
        </PanggungSakedap>
        <Balon teks="Lantainya mana?" siapa="euis" mulai={lantai.start - 0.05} sampai={renov.start - 0.08} ekor={0.5} />
      </Adegan>
      <Adegan dari={renov.start - 0.08} sampai={tanya.start - 0.05}>
        <PanggungSakedap latar="#7CCDF0">
          <Kamera3D kunci={bidik(renov.start, tanya.start, {pusat: [0, 0.7, 0], px: 830, jarak: 9.5, putar: 0.2, dongak: 0.72}, {jarak: 9})} />
          {t < tAwan ? <Awan posisi={[0, -0.3, 0]} besar={1.25} /> : null}<Asap mulai={tAwan} posisi={[0, -0.2, 0]} besar={1.1} />
          <Ujang posisi={[0, -9 * Math.max(0, t - tAwan - 0.3) ** 2, 0.05]} ekspresi={[[0, 'senang'], [tAwan + 0.1, 'kaget']]} aksi={[[0, 'jempol'], [tAwan + 0.2, 'angkat']]} lirik={[0, -0.7]} tunduk={-0.35} />
        </PanggungSakedap>
        <Balon teks="Lagi direnovasi!" siapa="ujang" mulai={renov.start - 0.05} sampai={tAwan} ekor={0.5} />
      </Adegan>

      {/* 9. ajakan */}
      <Adegan dari={tanya.start - 0.05} sampai={akhir}>
        <PanggungSakedap latar={LANGIT}>
          <Kamera3D kunci={bidik(tanya.start, data.durasi, {pusat: [2.6, 0.9, 0.35], px: 1190, jarak: 6.6, putar: -0.12, dongak: 0.14}, {jarak: 6.3})} />
          {awan}<KamarEuis /><Euis posisi={[2.6, 0, 0.35]} hadap={-0.1} ekspresi={[[0, 'capek'], [tanya.start + 0.5, 'biasa']]} aksi={[[0, 'tepok'], [tanya.start + 0.7, 'gestur'], [tanya.end, 'pinggang']]} lirik={[0, 0]} />
        </PanggungSakedap>
        <KartuIkuti mulai={tanya.start} judul="Kamu gengsi soal apa?" y={470} />
      </Adegan>

      {t < tanya.start - 0.05 ? <Batang gengsi={gengsi} dompet={dompet} barang={barang} maks={6} /> : null}
    </AbsoluteFill>
  );
};
