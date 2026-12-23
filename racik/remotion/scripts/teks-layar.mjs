// Kumpulkan teks yang tampil di layar dari kode video (src/videos/<ID>/*.tsx) → JSON array di stdout, untuk agen QA.
// Pakai: node scripts/teks-layar.mjs <folder video>. Memakai parser (@babel/parser, ikut terpasang bersama Remotion)
// bukan regex, supaya tidak salah tangkap.
// Yang diambil: teks di JSX, atribut/properti teks|judul|label|papan, isi `baris={[...]}`, dan nilai bawaan parameter bernama sama.
// Subtitle karaoke tidak perlu di sini (berasal dari narasi). Handle IG dari data akun juga tidak.
import {readdirSync, readFileSync} from 'node:fs';
import path from 'node:path';
import {parse} from '@babel/parser';

const NAMA = new Set(['teks', 'judul', 'label', 'papan']);
// Objek kit3d yang menulis `nama` di papan 3D. Pada komponen lain `nama` bukan teks layar (mis. nama ikon).
const PAPAN_3D = new Set(['Bangunan', 'Pin3D', 'Garasi']);
const folder = process.argv[2];
const hasil = [];
const tambah = (s) => {
  const t = s.replace(/\s+/g, ' ').trim();
  if (/\p{L}/u.test(t) && !hasil.includes(t)) hasil.push(t);
};
const kunci = (p) => p.key?.name ?? p.key?.value;
// Semua string di dalam sebuah ekspresi teks; properti objek selain nama teks (mis. warna: 'kuning') dilewati.
const ambil = (n) => {
  if (!n) return;
  if (n.type === 'StringLiteral') tambah(n.value);
  else if (n.type === 'TemplateLiteral') tambah(n.quasis.map((q) => q.value.cooked).join(' '));
  else if (n.type === 'ObjectExpression') {
    for (const p of n.properties) if (p.type === 'ObjectProperty' && NAMA.has(kunci(p))) ambil(p.value);
  } else if (n.type === 'ConditionalExpression') { ambil(n.consequent); ambil(n.alternate); }
  else if (n.type === 'LogicalExpression') { ambil(n.left); ambil(n.right); }
  else if (n.type === 'ArrayExpression') n.elements.forEach(ambil);
  else if (n.type === 'JSXExpressionContainer' || n.type === 'ParenthesizedExpression') ambil(n.expression);
};
const jalan = (n, induk) => {
  if (!n || typeof n.type !== 'string') return;
  if (n.type === 'JSXText') tambah(n.value);
  else if (n.type === 'JSXAttribute' && (NAMA.has(n.name.name) || n.name.name === 'baris')) ambil(n.value);
  else if (n.type === 'JSXAttribute' && n.name.name === 'nama' && PAPAN_3D.has(induk?.name?.name)) ambil(n.value);
  else if (n.type === 'ObjectProperty' && NAMA.has(kunci(n)) && induk?.type === 'ObjectExpression') ambil(n.value);
  else if (n.type === 'AssignmentPattern' && NAMA.has(n.left.name)) ambil(n.right);
  else if (n.type === 'JSXExpressionContainer' && induk?.type === 'JSXElement') ambil(n.expression);
  for (const [k, v] of Object.entries(n)) {
    if (k === 'loc' || k.endsWith('Comments')) continue;
    for (const anak of Array.isArray(v) ? v : [v]) if (anak && typeof anak === 'object') jalan(anak, n);
  }
};

for (const f of readdirSync(folder).filter((x) => x.endsWith('.tsx')).sort()) {
  jalan(parse(readFileSync(path.join(folder, f), 'utf-8'), {sourceType: 'module', plugins: ['typescript', 'jsx']}).program);
}
process.stdout.write(JSON.stringify(hasil));
