// Logo platform, digambar di pusat (0,0) dalam kotak s × s. Instagram, YouTube, dan Facebook vektor; Threads, X, dan TikTok PNG kecil
// yang diolah dari docs/aset/logo_sosmed (latar dibuang). Warna: Instagram bergradien (satu-satunya tujuan yang tersambung),
// lainnya mengikuti `color` CSS induknya supaya bisa diredupkan.
import React from 'react'
import threads from '../assets/logo/threads.png'
import tiktok from '../assets/logo/tiktok.png'
import x from '../assets/logo/x.png'

const PNG = { Threads: threads, TikTok: tiktok, X: x }

/** Gradien Instagram; ditaruh sekali di <defs> panggung. */
export const GradienInstagram = () => (
  <linearGradient id="grad-ig" x1="0" y1="1" x2="1" y2="0">
    <stop offset="0" stopColor="#fdc468" /><stop offset="0.35" stopColor="#f2603c" />
    <stop offset="0.65" stopColor="#d6249f" /><stop offset="1" stopColor="#6a4fd8" />
  </linearGradient>
)

// `polos`: satu warna (currentColor), untuk tempat di luar panggung yang tidak punya gradien Instagram.
export function Logo({ id, s = 18, polos = false }) {
  if (id === 'Instagram') {
    const warna = polos ? 'currentColor' : 'url(#grad-ig)'
    return (
      <g className="logo logo-ig" aria-hidden="true">
        <rect x={-s / 2} y={-s / 2} width={s} height={s} rx={s * 0.3} fill="none" stroke={warna} strokeWidth={s * 0.1} />
        <circle r={s * 0.22} fill="none" stroke={warna} strokeWidth={s * 0.1} />
        <circle cx={s * 0.26} cy={-s * 0.26} r={s * 0.065} fill={warna} />
      </g>
    )
  }
  if (id === 'YouTube') {
    const w = s * 1.25, h = s * 0.88
    return (
      <g className="logo logo-yt" aria-hidden="true">
        <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={h * 0.3} fill="none" stroke="currentColor" strokeWidth={s * 0.1} />
        <path d={`M${-s * 0.12} ${-s * 0.2} L${s * 0.22} 0 L${-s * 0.12} ${s * 0.2} Z`} fill="currentColor" />
      </g>
    )
  }
  if (id === 'Facebook') {
    return (
      <g className="logo logo-fb" aria-hidden="true">
        <circle r={s * 0.5} fill="none" stroke="currentColor" strokeWidth={s * 0.1} />
        <path transform={`scale(${s / 30})`} d="M4.6 -7.6 H2.4 C0.2 -7.6 -1 -6.2 -1 -4 V13 M-4.6 0.6 H4" fill="none" stroke="currentColor" strokeWidth="3.6" />
      </g>
    )
  }
  return PNG[id] ? <image className="logo" href={PNG[id]} x={-s / 2} y={-s / 2} width={s} height={s} aria-hidden="true" /> : null
}
