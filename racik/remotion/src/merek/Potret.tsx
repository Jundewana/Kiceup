// Potret satu tokoh untuk README dan halaman profil: latar satu warna, dada ke atas.
import {useVideoConfig} from 'remotion';
import {DataCtx, VideoData} from '../kit/data';
import {Euis3D, Kamera3D, MangGalon3D, PakDudung3D, PanggungSakedap, Ujang3D} from '../kit3d';

const DATA = {nama: 'potret', fps: 30, durasi: 1, kata: [], frasa: [], ucapan: []} as unknown as VideoData;
const LATAR = {ujang: '#FFC91F', euis: '#FF8FB1', galon: '#12B76A', dudung: '#A98BFF'};
/** Titik tengah (tinggi) dan tinggi bidang pandang, dalam satuan dunia. */
const BIDIK = {ujang: [1.2, 1.4], euis: [1.02, 1.4], galon: [0.68, 1.62], dudung: [1.06, 1.4]};

export type PotretProps = {siapa: keyof typeof LATAR};
export const Potret: React.FC<PotretProps> = ({siapa}) => {
  const {width, height} = useVideoConfig();
  const [y, tinggi] = BIDIK[siapa], jarak = 7;
  const fov = (2 * Math.atan(((tinggi * height) / width) / 2 / jarak) * 180) / Math.PI;
  return (
    <DataCtx.Provider value={DATA}>
      <PanggungSakedap suasana="siang" latar={LATAR[siapa]}>
        <Kamera3D kunci={[{t: 0, fov, pos: [0, y + 0.15, jarak], lihat: [0, y, 0]}]} />
        {siapa === 'ujang' ? <Ujang3D hadap={0.12} ekspresi="senang" aksi="jempol" bicara={[]} lirik={[0.1, 0]} /> : null}
        {siapa === 'euis' ? <Euis3D hadap={-0.1} ekspresi="capek" bicara={[]} lirik={[0, 0.1]} /> : null}
        {siapa === 'galon' ? <MangGalon3D hadap={0.15} ekspresi="biasa" bicara={[]} lirik={[0.1, 0]} /> : null}
        {siapa === 'dudung' ? <PakDudung3D hadap={-0.15} aksi="buku" bicara={[]} /> : null}
      </PanggungSakedap>
    </DataCtx.Provider>
  );
};
