// O QR Code do Wi-Fi da visita (reports/qr.js). Os números conhecidos da norma (ISO/IEC 18004) e a leitura de volta, feita aqui por um leitor à
// parte, que confere a correção de erro de cada bloco. O mesmo teste do InventarIA (test_u_qr.py).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { alignments, bch, correction, dataOf, bands, fmtKind, places, matrix, frame, MARGIN } from "../rootfs/app/reports/qr.js";

const FORMATS_M = ["101010000010010", "101000100100101", "101111001111100", "101101101001011", "100010111111001", "100000011001110", "100111110010111", "100101010100000"];
// as máscaras da norma, escritas aqui de novo: um engano no desenho não se esconde na leitura
const MASKS = [
  (x, y) => (x + y) % 2 === 0,
  (x, y) => y % 2 === 0,
  (x) => x % 3 === 0,
  (x, y) => (x + y) % 3 === 0,
  (x, y) => (Math.floor(y / 2) + Math.floor(x / 3)) % 2 === 0,
  (x, y) => ((x * y) % 2) + ((x * y) % 3) === 0,
  (x, y) => (((x * y) % 2) + ((x * y) % 3)) % 2 === 0,
  (x, y) => (((x + y) % 2) + ((x * y) % 3)) % 2 === 0,
];
// a correção por bloco e quantos blocos, no nível M, das versões 1 a 10 (a tabela 9 da norma)
const CORRECTION = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26];
const BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5];
/** O produto no corpo de Galois da norma (o polinômio 0x11d), feito bit a bit. */
function times(a, b) {
  let r = 0;
  for (; b; b >>= 1, a = (a << 1) ^ (a & 0x80 ? 0x11d : 0)) if (b & 1) r ^= a;
  return r;
}

/** O texto de volta: o formato, a máscara, os bytes na ordem, os blocos, a correção (tem de dar zero) e o texto. */
function le(m) {
  const t = m.length;
  const version = (t - 17) / 4;
  const one = (itemList) => itemList.map(([x, y]) => (m[y][x] ? "1" : "0")).join("");
  const f = one([...[0, 1, 2, 3, 4, 5, 7, 8].map((x) => [x, 8]), ...[7, 5, 4, 3, 2, 1, 0].map((y) => [8, y])]);
  const f2 = one([...Array.from({ length: 7 }, (_, i) => [8, t - 1 - i]), ...Array.from({ length: 8 }, (_, i) => [t - 8 + i, 8])]);
  assert.equal(f, f2, "as duas cópias do formato");
  assert.ok(m[t - 8][8], "o quadradinho sempre escuro");
  const mask = MASKS[FORMATS_M.indexOf(f)];
  const bits = places(frame(version)).map(([x, y]) => m[y][x] !== mask(x, y));
  const everything = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) everything.push(bits.slice(i, i + 8).reduce((n, b) => n * 2 + (b ? 1 : 0), 0));
  const [n, c] = [BLOCKS[version - 1], CORRECTION[version - 1]];
  const data = everything.length - n * c;
  const short = Math.floor(data / n), longItems = data % n;
  const blocks = Array.from({ length: n }, () => []), fixed = Array.from({ length: n }, () => []);
  let i = 0;
  for (let j = 0; j <= short; j++) for (let k = 0; k < n; k++) if (j < short + (k >= n - longItems ? 1 : 0)) blocks[k].push(everything[i++]);
  for (let j = 0; j < c; j++) for (let k = 0; k < n; k++) fixed[k].push(everything[i++]);
  blocks.forEach((d, k) => {
    let root = 1;
    for (let r = 0; r < c; r++, root = times(root, 2)) assert.equal([...d, ...fixed[k]].reduce((v, x) => times(v, root) ^ x, 0), 0, "a correção não fecha");
  });
  const s = blocks.flat().map((x) => x.toString(2).padStart(8, "0")).join("");
  const account = version < 10 ? 8 : 16;
  assert.equal(s.slice(0, 4), "0100", "o modo dos bytes");
  const size = parseInt(s.slice(4, 4 + account), 2);
  return new TextDecoder().decode(Uint8Array.from({ length: size }, (_, k) => parseInt(s.slice(4 + account + 8 * k, 12 + account + 8 * k), 2)));
}

describe("os números da norma", () => {
  it("a correção dos dois exemplos conhecidos", () => {
    const fillsUp = [236, 17, 236, 17, 236, 17, 236, 17, 236, 17];
    assert.deepEqual([...correction([16, 32, 12, 86, 97, 128, ...fillsUp], 10)], [165, 36, 212, 193, 237, 54, 199, 135, 44, 85]);
    assert.deepEqual([...correction([32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17], 10)], [196, 35, 39, 119, 235, 215, 231, 226, 93, 23]);
  });

  it("o formato de cada máscara e a versão", () => {
    assert.deepEqual(MASKS.map((_, i) => fmtKind(i).toString(2).padStart(15, "0")), FORMATS_M);
    assert.equal(bch(7, 0x1f25, 12).toString(2).padStart(18, "0"), "000111110010010100");
  });

  it("os alinhamentos e quanto cabe em cada tamanho", () => {
    const correct = { 1: [], 2: [6, 18], 7: [6, 22, 38], 10: [6, 28, 50], 14: [6, 26, 46, 66], 32: [6, 34, 60, 86, 112, 138], 40: [6, 30, 58, 86, 114, 142, 170] };
    for (const [v, c] of Object.entries(correct)) assert.deepEqual([...alignments(+v)], c, `versão ${v}`);
    assert.deepEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 40].map(dataOf), [16, 28, 44, 64, 86, 108, 124, 154, 182, 216, 2334]);
  });
});

describe("a leitura de volta", () => {
  it("o texto volta igual em cada tamanho", () => {
    assert.deepEqual([1, 14, 15, 26, 27, 213, 214].map((n) => matrix("x".repeat(n)).length), [21, 21, 25, 25, 29, 57, 61]);
    const base = "WIFI:T:WPA;S:Casa Aurora Visitas;P:cafe-quente;;".repeat(5);
    for (const n of [0, 1, 14, 15, 48, 62, 106, 107, 122, 152, 180, 181, 213]) assert.equal(le(matrix(base.slice(0, n))), base.slice(0, n), String(n));
  });

  it("os acentos, em UTF-8", () => {
    assert.equal(le(matrix("Visita do Sítio São João")), "Visita do Sítio São João");
  });

  it("o que não cabe é recusado", () => {
    assert.equal(matrix("y".repeat(2331)).length, 177);
    assert.throws(() => matrix("y".repeat(2332)), RangeError);
  });

  it("as faixas cobrem só o escuro, uma vez cada quadradinho", () => {
    const m = matrix("WIFI:T:nopass;S:Casa Aurora Visitas;;");
    const rendered = m.map((l) => [...l].map(() => false));
    for (const [x, y, width] of bands(m))
      for (let k = 0; k < width; k++) {
        assert.equal(rendered[y][x + k], false);
        rendered[y][x + k] = true;
      }
    assert.deepEqual(rendered, m.map((l) => [...l].map(Boolean)));
    assert.equal(MARGIN, 4, "a margem da norma");
  });

  it("os três cantos e a contagem de quadradinhos", () => {
    const m = matrix("oi"), t = m.length;
    const corner = (x0, y0) => Array.from({ length: 7 }, (_, y) => Array.from({ length: 7 }, (_, x) => (m[y0 + y][x0 + x] ? "#" : ".")).join("")).join("\n");
    const correct = "#######\n#.....#\n#.###.#\n#.###.#\n#.###.#\n#.....#\n#######";
    assert.deepEqual([corner(0, 0), corner(t - 7, 0), corner(0, t - 7)], [correct, correct, correct]);
    for (let i = 8; i < t - 8; i++) assert.deepEqual([!!m[6][i], !!m[i][6]], [i % 2 === 0, i % 2 === 0]);
  });
});
