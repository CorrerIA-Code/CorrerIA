// O QR Code (o Wi-Fi da visita), o mesmo da etiqueta do InventarIA (o qr.py dele), sem biblioteca de fora: matriz(texto) devolve os quadradinhos
// (true = escuro), sem a margem. Vale para a tela e para o PDF. O texto vai em bytes (UTF-8), com a correção de nível M (lê com até 15% do desenho
// riscado), no menor tamanho que cabe, da versão 1 (21 x 21) à 40. Quem desenha deixa 4 quadradinhos de margem clara em volta. O desenho segue a
// ISO/IEC 18004.

/** A margem clara em volta do desenho, em quadradinhos. */
export const MARGEM = 4;

// a correção de erro do nível M, por versão: os bytes de correção de cada bloco e quantos blocos
const CORRECAO = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28];
const BLOCOS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49];
const metade = (n) => Math.floor(n / 2);
const terco = (n) => Math.floor(n / 3);
const MASCARAS = [
  (x, y) => (x + y) % 2 === 0,
  (x, y) => y % 2 === 0,
  (x) => x % 3 === 0,
  (x, y) => (x + y) % 3 === 0,
  (x, y) => (terco(x) + metade(y)) % 2 === 0,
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
const vezes = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);

/** Os bytes de correção (Reed-Solomon) de um bloco. */
export function correcao(dados, quantos) {
  let gerador = [1];
  // (x - 1)(x - 2)(x - 4)…, do maior grau para o menor
  for (let i = 0; i < quantos; i++) gerador = [...gerador, 0].map((a, k) => a ^ vezes(k ? gerador[k - 1] : 0, EXP[i]));
  let resto = new Array(quantos).fill(0);
  for (const d of dados) {
    const f = d ^ resto[0];
    resto = [...resto.slice(1), 0].map((a, k) => a ^ vezes(gerador[k + 1], f));
  }
  return resto;
}

/** Onde ficam os quadros pequenos de alinhamento (o centro, nas linhas e nas colunas). */
export function alinhamentos(versao) {
  if (versao === 1) return [];
  const n = Math.floor(versao / 7) + 2;
  const passo = versao === 32 ? 26 : Math.floor((versao * 4 + n * 2 + 1) / (n * 2 - 2)) * 2;
  return [6, ...Array.from({ length: n - 1 }, (_, i) => versao * 4 + 10 - i * passo).reverse()];
}

/** Quantos bytes de dados cabem na versão. */
export function dadosDa(versao) {
  let livres = (16 * versao + 128) * versao + 64;
  if (versao >= 2) {
    const n = Math.floor(versao / 7) + 2;
    livres -= (25 * n - 10) * n - 55 + (versao >= 7 ? 36 : 0);
  }
  return Math.floor(livres / 8) - CORRECAO[versao - 1] * BLOCOS[versao - 1];
}

const bits = (n, quantos) => n.toString(2).padStart(quantos, "0");

/** [versão, os bytes na ordem em que entram no desenho]. */
function codifica(texto) {
  const b = new TextEncoder().encode(texto);
  let versao = 1;
  const conta = () => (versao < 10 ? 8 : 16);
  while (versao <= 40 && 4 + conta() + 8 * b.length > 8 * dadosDa(versao)) versao++;
  if (versao > 40) throw new RangeError("o texto não cabe num QR Code");
  const cabe = 8 * dadosDa(versao);
  let s = "0100" + bits(b.length, conta()) + [...b].map((c) => bits(c, 8)).join("");
  s += "0".repeat(Math.min(4, cabe - s.length));
  s += "0".repeat((8 - (s.length % 8)) % 8);
  const dados = s.match(/.{8}/g).map((o) => parseInt(o, 2));
  for (let i = 0; dados.length < cabe / 8; i++) dados.push(i % 2 ? 0x11 : 0xec);
  // os blocos, os mais curtos primeiro; entram no desenho um byte de cada
  const n = BLOCOS[versao - 1];
  const c = CORRECAO[versao - 1];
  const curto = Math.floor(dados.length / n);
  const longos = dados.length % n;
  const blocos = [];
  for (let k = 0, i = 0; k < n; k++) {
    const t = curto + (k >= n - longos ? 1 : 0);
    blocos.push(dados.slice(i, i + t));
    i += t;
  }
  const deCada = (listas, tam) => Array.from({ length: tam }, (_, j) => listas.filter((x) => j < x.length).map((x) => x[j])).flat();
  return [versao, [...deCada(blocos, curto + 1), ...deCada(blocos.map((x) => correcao(x, c)), c)]];
}

const tamanho = (n) => n.toString(2).length;

/** O valor com os bits de conferência (BCH) no fim: o formato e a versão. */
export function bch(valor, gerador, quantos) {
  let r = valor << quantos;
  while (tamanho(r) > quantos) r ^= gerador << (tamanho(r) - tamanho(gerador));
  return (valor << quantos) | r;
}

/** Os 15 bits do formato (o nível M é 00), já com a máscara fixa da norma. */
export const formato = (mascara) => bch(mascara, 0x537, 10) ^ 0x5412;

/** O desenho fixo: os três cantos, os alinhamentos, as linhas de contagem e a versão. null = lugar dos dados. */
export function moldura(versao) {
  const t = versao * 4 + 17;
  const m = Array.from({ length: t }, () => new Array(t).fill(null));
  const quadro = (cx, cy, raio, claros) => {
    for (let y = Math.max(0, cy - raio); y <= Math.min(t - 1, cy + raio); y++)
      for (let x = Math.max(0, cx - raio); x <= Math.min(t - 1, cx + raio); x++) m[y][x] = !claros.includes(Math.max(Math.abs(x - cx), Math.abs(y - cy)));
  };
  for (const [cx, cy] of [[3, 3], [t - 4, 3], [3, t - 4]]) quadro(cx, cy, 4, [2, 4]);
  for (let i = 8; i < t - 8; i++) m[6][i] = m[i][6] = i % 2 === 0;
  const pos = alinhamentos(versao);
  const canto = (x, y) => (x === 6 && (y === 6 || y === t - 7)) || (x === t - 7 && y === 6);
  for (const cy of pos) for (const cx of pos) if (!canto(cx, cy)) quadro(cx, cy, 2, [1]);
  if (versao >= 7) {
    const v = bch(versao, 0x1f25, 12);
    for (let i = 0; i < 18; i++) m[terco(i)][t - 11 + (i % 3)] = m[t - 11 + (i % 3)][terco(i)] = !!((v >> i) & 1);
  }
  poeFormato(m, 0); // guarda o lugar
  return m;
}

function poeFormato(m, mascara) {
  const t = m.length;
  const f = formato(mascara);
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
export function lugares(mold) {
  const t = mold.length;
  const out = [];
  for (let n = 0, c = t - 1; c > 0; n++, c -= 2) {
    const direita = c <= 6 ? c - 1 : c;
    for (let v = 0; v < t; v++) {
      const y = n % 2 ? v : t - 1 - v;
      for (const x of [direita, direita - 1]) if (mold[y][x] === null) out.push([x, y]);
    }
  }
  return out;
}

/** Quanto o desenho atrapalha a leitura (as quatro regras da norma): fica a máscara de menor castigo. */
function castigo(m) {
  const t = m.length;
  let total = 0;
  let escuros = 0;
  for (const linhas of [m, m.map((_, i) => m.map((l) => l[i]))])
    for (const lin of linhas) {
      const s = lin.map((c) => (c ? "1" : "0")).join("");
      for (const igual of s.match(/0+|1+/g)) if (igual.length >= 5) total += igual.length - 2;
      const borda = `0000${s}0000`;
      for (const p of ["00001011101", "10111010000"]) for (let i = borda.indexOf(p); i >= 0; i = borda.indexOf(p, i + 1)) total += 40;
    }
  for (let y = 0; y < t; y++)
    for (let x = 0; x < t; x++) {
      if (m[y][x]) escuros++;
      if (x && y && m[y][x] === m[y][x - 1] && m[y][x] === m[y - 1][x] && m[y][x] === m[y - 1][x - 1]) total += 3;
    }
  return total + 10 * Math.floor(Math.abs(escuros * 20 - t * t * 10) / (t * t));
}

/** Os quadradinhos do QR Code do texto: uma lista de linhas, true = escuro. */
export function matriz(texto) {
  const [versao, dados] = codifica(texto);
  const mold = moldura(versao);
  const onde = lugares(mold);
  let melhor = null;
  MASCARAS.forEach((mascara, n) => {
    const m = mold.map((l) => [...l]);
    // os lugares que sobram depois do último byte ficam em zero
    onde.forEach(([x, y], i) => (m[y][x] = !!((dados[i >> 3] >> (7 - (i & 7))) & 1) !== mascara(x, y)));
    poeFormato(m, n);
    const c = castigo(m);
    if (!melhor || c < melhor.c) melhor = { c, m };
  });
  return melhor.m;
}

/** [[x, y, largura]] das tiras escuras, linha por linha: menos retângulos para desenhar. */
export function faixas(m) {
  const out = [];
  m.forEach((lin, y) => {
    for (let x = 0; x < lin.length; x++) {
      if (!lin[x]) continue;
      const de = x;
      while (lin[x + 1]) x++;
      out.push([de, y, x - de + 1]);
    }
  });
  return out;
}
