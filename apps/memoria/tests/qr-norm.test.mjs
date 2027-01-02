// O QR Code do Wi-Fi da visita (reports/qr.js) conferido pela norma (ISO/IEC 18004), com o desenho, a ordem dos dados e o castigo de cada máscara
// escritos aqui de novo, sem nada do programa: os cantos, a contagem, os alinhamentos, a versão, os bytes que sobram e a máscara de menor castigo. Um
// desenho errado é um Wi-Fi que o celular da visita não lê.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { alignments, bands, matrix } from "../rootfs/app/reports/qr.js";

// das tabelas da norma, para as versões 1 a 10 no nível M
const ALIGNED = [[], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50]];
const FIX = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26];
const BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5];
const VERSION_BITS = { 7: 0x07c94, 8: 0x085bc, 9: 0x09a99, 10: 0x0a4d3 };
const FORMATS = ["101010000010010", "101000100100101", "101111001111100", "101101101001011", "100010111111001", "100000011001110", "100111110010111", "100101010100000"];
const div = (a, b) => Math.floor(a / b);
const MASKS = [(r, c) => (r + c) % 2, (r) => r % 2, (r, c) => c % 3, (r, c) => (r + c) % 3, (r, c) => (div(r, 2) + div(c, 3)) % 2, (r, c) => ((r * c) % 2) + ((r * c) % 3), (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2, (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2];

/** O que não é dado: [linha][coluna] é true ou false (a cor que tem de ter), "formato" ou undefined (dado). */
function fixed(version) {
  const t = 17 + 4 * version;
  const m = Array.from({ length: t }, () => new Array(t).fill(undefined));
  for (let i = 8; i < t - 8; i++) m[6][i] = m[i][6] = i % 2 === 0;
  for (const r of ALIGNED[version - 1])
    for (const c of ALIGNED[version - 1]) {
      if ((r === 6 && c === 6) || (r === 6 && c === t - 7) || (r === t - 7 && c === 6)) continue;
      for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) m[r + y][c + x] = Math.max(Math.abs(y), Math.abs(x)) !== 1;
    }
  const finder = ["11111110", "10000010", "10111010", "10111010", "10111010", "10000010", "11111110", "00000000"];
  for (let y = 0; y < 8; y++)
    for (let x = 0; x < 8; x++) {
      const dark = finder[y][x] === "1";
      m[y][x] = m[y][t - 1 - x] = m[t - 1 - y][x] = dark;
    }
  for (let i = 0; i < 9; i++) for (const [r, c] of [[8, i], [i, 8]]) if (m[r][c] === undefined) m[r][c] = "formato";
  for (let i = 0; i < 8; i++) m[8][t - 1 - i] = m[t - 1 - i][8] = "formato";
  m[t - 8][8] = true;
  if (version >= 7) for (let i = 0; i < 18; i++) m[div(i, 3)][t - 11 + (i % 3)] = m[t - 11 + (i % 3)][div(i, 3)] = ((VERSION_BITS[version] >> i) & 1) === 1;
  return m;
}

/** Os lugares dos dados, na ordem: de duas em duas colunas a partir da direita, subindo e descendo, pulando a coluna da contagem. */
function route(mold) {
  const t = mold.length;
  const out = [];
  let up = true;
  for (let right = t - 1; right > 0; right -= 2, up = !up) {
    if (right === 6) right = 5;
    for (let i = 0; i < t; i++) for (const c of [right, right - 1]) if (mold[up ? t - 1 - i : i][c] === undefined) out.push([up ? t - 1 - i : i, c]);
  }
  return out;
}

/** As duas cópias dos 15 bits do formato, do primeiro ao último, como [linha, coluna]. */
const formatAt = (t) => [
  [...[0, 1, 2, 3, 4, 5, 7, 8].map((c) => [8, c]), ...[7, 5, 4, 3, 2, 1, 0].map((r) => [r, 8])],
  [...Array.from({ length: 7 }, (_, i) => [t - 1 - i, 8]), ...Array.from({ length: 8 }, (_, i) => [8, t - 8 + i])],
];

/** O castigo das quatro regras, com a margem clara em volta contando como claro. */
function penalty(m) {
  const t = m.length;
  let total = 0;
  const lines = [...m.map((l) => l.map(Number)), ...m.map((_, c) => m.map((l) => Number(l[c])))];
  for (const l of lines) {
    let run = 1;
    for (let i = 1; i <= t; i++) {
      if (i < t && l[i] === l[i - 1]) run++;
      else {
        if (run >= 5) total += 3 + (run - 5);
        run = 1;
      }
    }
    const wide = [0, 0, 0, 0, ...l, 0, 0, 0, 0].join("");
    for (let i = 0; i + 11 <= wide.length; i++) if (["00001011101", "10111010000"].includes(wide.slice(i, i + 11))) total += 40;
  }
  let dark = 0;
  for (let r = 0; r < t; r++)
    for (let c = 0; c < t; c++) {
      dark += Number(m[r][c]);
      if (r + 1 < t && c + 1 < t && new Set([m[r][c], m[r][c + 1], m[r + 1][c], m[r + 1][c + 1]]).size === 1) total += 3;
    }
  return total + 10 * Math.floor((Math.abs(dark / (t * t) - 0.5) * 100) / 5 + 1e-9);
}

/** Lê o desenho: confere o que é fixo e devolve {mask, text, rest (os bytes que só enchem), penalties}. */
function read(m, name) {
  const t = m.length;
  const version = (t - 17) / 4;
  const mold = fixed(version);
  for (const row of m) assert.equal(row.length, t, `${name}: o desenho é um quadrado`);
  for (let r = 0; r < t; r++) for (let c = 0; c < t; c++) if (typeof mold[r][c] === "boolean") assert.equal(m[r][c], mold[r][c], `${name}: o desenho fixo na linha ${r}, coluna ${c}`);
  const [one, two] = formatAt(t).map((l) => l.map(([r, c]) => Number(m[r][c])).join(""));
  assert.equal(one, two, `${name}: as duas cópias do formato`);
  const mask = FORMATS.indexOf(one);
  assert.ok(mask >= 0, `${name}: o formato ${one}`);
  const where = route(mold);
  const raw = where.map(([r, c]) => m[r][c] !== (MASKS[mask](r, c) === 0));

  const words = Array.from({ length: div(raw.length, 8) }, (_, i) => parseInt(raw.slice(i * 8, i * 8 + 8).map(Number).join(""), 2));
  assert.deepEqual(raw.slice(words.length * 8), new Array(raw.length % 8).fill(false), `${name}: os lugares que sobram`);
  const n = BLOCKS[version - 1];
  const size = words.length - n * FIX[version - 1];
  const short = div(size, n);
  const firstLong = n - (size % n);
  const blocks = Array.from({ length: n }, () => []);
  let at = 0;
  for (let j = 0; j <= short; j++) for (let k = 0; k < n; k++) if (j < short || k >= firstLong) blocks[k].push(words[at++]);
  const bits = blocks.flat().map((b) => b.toString(2).padStart(8, "0")).join("");
  const account = version < 10 ? 8 : 16;
  const length = parseInt(bits.slice(4, 4 + account), 2);
  const end = 4 + account + 8 * length;
  assert.equal(bits.slice(0, 4), "0100", `${name}: o modo`);
  const text = Buffer.from(bits.slice(4 + account, end).match(/.{8}/g) ? bits.slice(4 + account, end).match(/.{8}/g).map((b) => parseInt(b, 2)) : []).toString("utf8");
  // depois do texto: até quatro zeros, zeros até fechar o byte, e 236 e 17 em vez
  const filled = Math.ceil(Math.min(end + 4, bits.length) / 8) * 8;
  assert.equal(/1/.test(bits.slice(end, filled)), false, `${name}: o fim do texto`);
  const rest = (bits.slice(filled).match(/.{8}/g) || []).map((b) => parseInt(b, 2));

  const penalties = MASKS.map((rule, k) => {
    const other = m.map((l) => [...l]);
    where.forEach(([r, c], i) => (other[r][c] = raw[i] !== (rule(r, c) === 0)));
    for (const places of formatAt(t)) places.forEach(([r, c], i) => (other[r][c] = FORMATS[k][i] === "1"));
    return penalty(other);
  });
  return { mask, text, rest, penalties };
}

/** Textos de todo tamanho, sempre os mesmos. */
function texts() {
  let x = 11;
  const next = (n) => ((x = (x * 1103515245 + 12345) & 0x7fffffff) >> 8) % n;
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:;-";
  return Array.from({ length: 90 }, (_, i) => `WIFI:${Array.from({ length: (i * 7) % 208 }, () => letters[next(letters.length)]).join("")}`);
}

describe("o QR Code pela norma", () => {
  it("o desenho fixo, a ordem dos dados e os bytes que enchem, em cada tamanho; e a máscara é a de menor castigo", () => {
    const masks = new Set();
    const sizes = new Set();
    for (const text of texts()) {
      const m = matrix(text);
      const r = read(m, text.slice(0, 20));
      assert.equal(r.text, text);
      assert.deepEqual(r.rest, r.rest.map((_, i) => (i % 2 ? 17 : 236)), `${text.length}: os bytes que enchem`);
      assert.equal(r.mask, r.penalties.indexOf(Math.min(...r.penalties)), `${text.length}: os castigos ${r.penalties}`);
      masks.add(r.mask);
      sizes.add(m.length);
    }
    assert.deepEqual([...masks].sort(), [0, 1, 2, 3, 4, 5, 6, 7], "as oito máscaras apareceram");
    assert.equal(sizes.size, 10, "as versões de 1 a 10");
  });

  it("o texto que enche um tamanho até o último byte fica nele; um a mais passa para o próximo", () => {
    // as letras que cabem no nível M, da tabela da norma
    for (const [version, fits] of [[1, 14], [2, 26], [3, 42], [4, 62], [5, 84], [6, 106], [7, 122], [8, 152], [9, 180], [10, 213]]) {
      assert.deepEqual([matrix("x".repeat(fits)).length, matrix("x".repeat(fits + 1)).length], [17 + 4 * version, 21 + 4 * version], `versão ${version}`);
      assert.equal(read(matrix("x".repeat(fits)), `versão ${version}`).text, "x".repeat(fits));
    }
    assert.equal(matrix("x".repeat(2331)).length, 177);
    assert.throws(() => matrix("x".repeat(2332)), RangeError);
  });

  it("os alinhamentos dos tamanhos maiores, os da tabela da norma", () => {
    const table = { 11: [6, 30, 54], 13: [6, 34, 62], 15: [6, 26, 48, 70], 16: [6, 26, 50, 74], 19: [6, 30, 58, 86], 20: [6, 34, 62, 90], 22: [6, 26, 50, 74, 98], 36: [6, 24, 50, 76, 102, 128, 154], 39: [6, 26, 54, 82, 110, 138, 166] };
    for (const [v, want] of Object.entries(table)) assert.deepEqual(alignments(Number(v)), want, `versão ${v}`);
  });

  it("as tiras para desenhar cobrem o escuro, e nada fora do desenho", () => {
    for (const m of [matrix("WIFI:T:nopass;S:Visitas;;"), [[true]], [[false, true, true], [true, true, true], [false, false, false]]]) {
      const drawn = m.map((l) => l.map(() => false));
      for (const [x, y, width] of bands(m)) for (let i = 0; i < width; i++) drawn[y][x + i] = true;
      assert.deepEqual(drawn, m.map((l) => l.map(Boolean)));
    }
  });
});
