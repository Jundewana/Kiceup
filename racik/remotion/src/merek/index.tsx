// Gambar merek (bukan video). Render dari racik/remotion:
//   npx remotion still src/merek/index.tsx youtube ../../logo/banner/youtube.png --gl=vulkan
import {Still, registerRoot} from 'remotion';
import {Banner} from './Banner';
import {Potret} from './Potret';

registerRoot(() => (
  <>
    {/* YouTube: 2560×1440 (TV); laptop 2560×423; HP dan zona aman 1546×423 di tengah */}
    <Still id="youtube" component={Banner} width={2560} height={1440} defaultProps={{skala: 470, tengah: [0, 1.17]}} />
    <Still id="youtube-zona" component={Banner} width={2560} height={1440} defaultProps={{skala: 470, tengah: [0, 1.17], zona: [[2556, 423], [1546, 423]]}} />
    {/* Halaman Facebook: 1640×924; laptop memotong ke 1640×624, HP ke 1110×624 di tengah */}
    <Still id="facebook" component={Banner} width={1640} height={924} defaultProps={{skala: 310, tengah: [0, 1.2], larangan: false}} />
    {(['ujang', 'euis', 'galon', 'dudung'] as const).map((siapa) => <Still key={siapa} id={`potret-${siapa}`} component={Potret} width={640} height={640} defaultProps={{siapa}} />)}
  </>
));
