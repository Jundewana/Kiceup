// Satu-satunya skrip yang dipakai desain gambar.
// data-pas="900": ukuran huruf elemen disetel sampai teksnya pas selebar 900 px (seperti penata huruf menyetel judul).
// <body data-serat="0.08">: lapisan serat kertas. Sesudah selesai, body diberi data-siap="1".
;(async () => {
  await Promise.all([...document.fonts].map((f) => f.load().catch(() => {})))
  for (const e of document.querySelectorAll('[data-pas]')) {
    for (let i = 0; i < 3 && e.offsetWidth; i++) {
      const ukuran = parseFloat(getComputedStyle(e).fontSize)
      e.style.fontSize = `${(ukuran * Number(e.dataset.pas)) / e.offsetWidth}px`
    }
  }
  // huruf yang ditinggikan mengisi bidang: data-tinggi pada elemen di dalam wadah berukuran tetap
  for (const e of document.querySelectorAll('[data-tinggi]')) {
    e.style.display = 'inline-block'
    e.style.transformOrigin = 'top left'
    e.style.lineHeight = '1'
    const skala = Number(e.dataset.tinggi) / (e.offsetHeight * 0.82)
    e.style.transform = `scaleY(${skala})`
    e.style.marginTop = `-${Math.round(e.offsetHeight * skala * 0.11)}px`
  }
  const kuat = Number(document.body.dataset.serat || 0)
  if (kuat) {
    document.body.insertAdjacentHTML('beforeend', `<svg class="serat" style="opacity:${kuat}"><filter id="serat-kertas"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/></filter><rect width="1080" height="1350" filter="url(#serat-kertas)"/></svg>`)
  }
  document.body.dataset.siap = '1'
})()
