// O QR Code (o Wi-Fi da visita), o mesmo da etiqueta do InventarIA (o qr.py dele), sem biblioteca de fora: matrix(texto) devolve os quadradinhos
// (true = escuro), sem a margem. Vale para a tela e para o PDF. O texto vai em bytes (UTF-8), com a correção de nível M (lê com até 15% do desenho
// riscado), no menor tamanho que cabe, da versão 1 (21 x 21) à 40. Quem desenha deixa 4 quadradinhos de margem clara em volta. O desenho segue a
// ISO/IEC 18004.

/** A margem clara em volta do desenho, em quadradinhos. */
export const MARGIN = 4;

// a correção de erro do nível M, por versão: os bytes de correção de cada bloco e quantos blocos
const CORRECTION = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28];
const BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49];
const half = (n) => Math.floor(n / 2);
const thirdOf = (n) => Math.floor(n / 3);
const MASKS = [
  (x, y) => (x + y) % 2 === 0,
  (x, y) => y % 2 === 0,
  (x) => x % 3 === 0,
  (x, y) => (x + y) % 3 === 0,
  (x, y) => (thirdOf(x) + half(y)) % 2 === 0,
  (x, y) => ((x * y) % 2) + ((x * y) % 3) === 0,
  (x, y) => (((x * y) % 2) + ((x * y) % 3)) % 2 === 0,
  (x, y) => (((x + y) % 2) + ((x * y) % 3)) % 2 === 0,
];

const EXP = [1];
const LOG = new Array(256).fill(0);
for (let i = 1; i < 255; i++) {
  EXP[i] = (EXP[i - 1] * 2) ^ (EXP[i - 1] & 0x80 ? 0x11d : 0);
  LOG[EXP[i]] = i;
}
const times = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);

/** Os bytes de correção (Reed-Solomon) de um bloco. */
export function correction(data, howMany) {
  let generator = [1];
  // (x - 1)(x - 2)(x - 4)…, do maior grau para o menor
  for (let i = 0; i < howMany; i++) generator = [...generator, 0].map((a, k) => a ^ times(k ? generator[k - 1] : 0, EXP[i]));
  let rest = new Array(howMany).fill(0);
  for (const d of data) {
    const f = d ^ rest[0];
    rest = [...rest.slice(1), 0].map((a, k) => a ^ times(generator[k + 1], f));
  }
  return rest;
}

/** Onde ficam os quadros pequenos de alinhamento (o centro, nas linhas e nas colunas). */
export function alignments(version) {
  if (version === 1) return [];
  const n = Math.floor(version / 7) + 2;
  const step = version === 32 ? 26 : Math.floor((version * 4 + n * 2 + 1) / (n * 2 - 2)) * 2;
  return [6, ...Array.from({ length: n - 1 }, (_, i) => version * 4 + 10 - i * step).reverse()];
}

/** Quantos bytes de dados cabem na versão. */
export function dataOf(version) {
  let freeList = (16 * version + 128) * version + 64;
  if (version >= 2) {
    const n = Math.floor(version / 7) + 2;
    freeList -= (25 * n - 10) * n - 55 + (version >= 7 ? 36 : 0);
  }
  return Math.floor(freeList / 8) - CORRECTION[version - 1] * BLOCKS[version - 1];
}

const bits = (n, howMany) => n.toString(2).padStart(howMany, "0");

/** [versão, os bytes na ordem em que entram no desenho]. */
function encodes(text) {
  const b = new TextEncoder().encode(text);
  let version = 1;
  const account = () => (version < 10 ? 8 : 16);
  while (version <= 40 && 4 + account() + 8 * b.length > 8 * dataOf(version)) version++;
  if (version > 40) throw new RangeError("o texto não cabe num QR Code");
  const fits = 8 * dataOf(version);
  let s = "0100" + bits(b.length, account()) + [...b].map((c) => bits(c, 8)).join("");
  s += "0".repeat(Math.min(4, fits - s.length));
  s += "0".repeat((8 - (s.length % 8)) % 8);
  const data = s.match(/.{8}/g).map((o) => parseInt(o, 2));
  for (let i = 0; data.length < fits / 8; i++) data.push(i % 2 ? 0x11 : 0xec);
  // os blocos, os mais curtos primeiro; entram no desenho um byte de cada
  const n = BLOCKS[version - 1];
  const c = CORRECTION[version - 1];
  const short = Math.floor(data.length / n);
  const longItems = data.length % n;
  const blocks = [];
  for (let k = 0, i = 0; k < n; k++) {
    const t = short + (k >= n - longItems ? 1 : 0);
    blocks.push(data.slice(i, i + t));
    i += t;
  }
  const ofEach = (allLists, size) => Array.from({ length: size }, (_, j) => allLists.filter((x) => j < x.length).map((x) => x[j])).flat();
  return [version, [...ofEach(blocks, short + 1), ...ofEach(blocks.map((x) => correction(x, c)), c)]];
}

const dimension = (n) => n.toString(2).length;

/** O valor com os bits de conferência (BCH) no fim: o formato e a versão. */
export function bch(value, generator, howMany) {
  let r = value << howMany;
  while (dimension(r) > howMany) r ^= generator << (dimension(r) - dimension(generator));
  return (value << howMany) | r;
}

/** Os 15 bits do formato (o nível M é 00), já com a máscara fixa da norma. */
export const fmtKind = (mask) => bch(mask, 0x537, 10) ^ 0x5412;

/** O desenho fixo: os três cantos, os alinhamentos, as linhas de contagem e a versão. null = lugar dos dados. */
export function frame(version) {
  const t = version * 4 + 17;
  const m = Array.from({ length: t }, () => new Array(t).fill(null));
  const board = (cx, cy, radius, lightColors) => {
    for (let y = Math.max(0, cy - radius); y <= Math.min(t - 1, cy + radius); y++)
      for (let x = Math.max(0, cx - radius); x <= Math.min(t - 1, cx + radius); x++) m[y][x] = !lightColors.includes(Math.max(Math.abs(x - cx), Math.abs(y - cy)));
  };
  for (const [cx, cy] of [[3, 3], [t - 4, 3], [3, t - 4]]) board(cx, cy, 4, [2, 4]);
  for (let i = 8; i < t - 8; i++) m[6][i] = m[i][6] = i % 2 === 0;
  const pos = alignments(version);
  const corner = (x, y) => (x === 6 && (y === 6 || y === t - 7)) || (x === t - 7 && y === 6);
  for (const cy of pos) for (const cx of pos) if (!corner(cx, cy)) board(cx, cy, 2, [1]);
  if (version >= 7) {
    const v = bch(version, 0x1f25, 12);
    for (let i = 0; i < 18; i++) m[thirdOf(i)][t - 11 + (i % 3)] = m[t - 11 + (i % 3)][thirdOf(i)] = !!((v >> i) & 1);
  }
  putFormat(m, 0); // guarda o lugar
  return m;
}

function putFormat(m, mask) {
  const t = m.length;
  const f = fmtKind(mask);
  for (let i = 0; i < 15; i++) {
    const b = !!((f >> i) & 1);
    // em volta do canto de cima, pulando a linha de contagem; e de novo, metade em cada um dos outros cantos
    if (i < 8) {
      m[i + (i > 5 ? 1 : 0)][8] = b;
      m[8][t - 1 - i] = b;
    } else {
      m[8][15 - i - (i > 8 ? 1 : 0)] = b;
      m[t - 15 + i][8] = b;
    }
  }
  m[t - 8][8] = true;
}

/** Os [x, y] dos dados, na ordem: duas colunas por vez, da direita para a esquerda, subindo e descendo. */
export function places(mold) {
  const t = mold.length;
  const out = [];
  for (let n = 0, c = t - 1; c > 0; n++, c -= 2) {
    const right = c <= 6 ? c - 1 : c;
    for (let v = 0; v < t; v++) {
      const y = n % 2 ? v : t - 1 - v;
      for (const x of [right, right - 1]) if (mold[y][x] === null) out.push([x, y]);
    }
  }
  return out;
}

/** Quanto o desenho atrapalha a leitura (as quatro regras da norma): fica a máscara de menor castigo. */
function penalty(m) {
  const t = m.length;
  let total = 0;
  let darkTones = 0;
  for (const rows of [m, m.map((_, i) => m.map((l) => l[i]))])
    for (const lin of rows) {
      const s = lin.map((c) => (c ? "1" : "0")).join("");
      for (const isEqual of s.match(/0+|1+/g)) if (isEqual.length >= 5) total += isEqual.length - 2;
      const border = `0000${s}0000`;
      for (const p of ["00001011101", "10111010000"]) for (let i = border.indexOf(p); i >= 0; i = border.indexOf(p, i + 1)) total += 40;
    }
  for (let y = 0; y < t; y++)
    for (let x = 0; x < t; x++) {
      if (m[y][x]) darkTones++;
      if (x && y && m[y][x] === m[y][x - 1] && m[y][x] === m[y - 1][x] && m[y][x] === m[y - 1][x - 1]) total += 3;
    }
  return total + 10 * Math.floor(Math.abs(darkTones * 20 - t * t * 10) / (t * t));
}

/** Os quadradinhos do QR Code do texto: uma lista de linhas, true = escuro. */
export function matrix(text) {
  const [version, data] = encodes(text);
  const mold = frame(version);
  const where = places(mold);
  let best = null;
  MASKS.forEach((mask, n) => {
    const m = mold.map((l) => [...l]);
    // os lugares que sobram depois do último byte ficam em zero
    where.forEach(([x, y], i) => (m[y][x] = !!((data[i >> 3] >> (7 - (i & 7))) & 1) !== mask(x, y)));
    putFormat(m, n);
    const c = penalty(m);
    if (!best || c < best.c) best = { c, m };
  });
  return best.m;
}

/** [[x, y, largura]] das tiras escuras, linha por linha: menos retângulos para desenhar. */
export function bands(m) {
  const out = [];
  m.forEach((lin, y) => {
    for (let x = 0; x < lin.length; x++) {
      if (!lin[x]) continue;
      const src = x;
      while (lin[x + 1]) x++;
      out.push([src, y, x - src + 1]);
    }
  });
  return out;
}
