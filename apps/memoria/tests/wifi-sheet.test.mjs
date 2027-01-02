// A folha A4 do Wi-Fi da visita (reports/wifi-pdf.js) medida no próprio PDF: o QR Code no meio, do maior tamanho que cabe, e o nome da rede embaixo dele;
// e o tema do Relatório pedido pela tela (routes/report.js). Uma rede inventada.
import { before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { wifiPdf } from "../rootfs/app/reports/wifi-pdf.js";
import { wifiQr } from "../rootfs/app/services/wifi.js";
import { home } from "./fixtures/home.mjs";
import { ask, openPieces } from "./_pieces.mjs";

const [WIDTH, HEIGHT] = [595.28, 841.89]; // a folha A4, em pontos
const QUIET = 4; // a margem clara que a norma do QR Code pede, em quadradinhos
const near = (a, b, why) => assert.ok(Math.abs(a - b) < 0.6, `${why}: ${a} e ${b}`);

/** O desenho: o quadrado branco, os quadradinhos pretos e os textos, de cima para baixo. */
function read(wifi) {
  const t = wifiPdf(wifi).toString("latin1");
  const rects = (color) => [...t.matchAll(new RegExp(`q ${color} ${color} ${color} rg  ([\\d.]+) ([\\d.]+) ([\\d.]+) ([\\d.]+) re f`, "g"))].map((m) => m.slice(1).map(Number)).map(([x, y, w, h]) => ({ x, top: HEIGHT - y - h, w, h }));
  const texts = [...t.matchAll(/\/F\d (\d+) Tf [\d. ]+ rg ([\d.]+) ([\d.]+) Td \(((?:[^()\\]|\\.)*)\) Tj/g)].map((m) => ({ size: Number(m[1]), x: Number(m[2]), y: HEIGHT - Number(m[3]), text: m[4] }));
  const icon = /q 2\.0000 0 0 -2\.0000 ([\d.]+) /.exec(t);
  return { white: rects("1")[0], dark: rects("0"), texts, icon: Number(icon[1]) };
}

describe("a folha do Wi-Fi", () => {
  for (const [name, wifi] of [["curta", { rede: "Visitas", senha: "praia-2027" }], ["comprida", { rede: "W".repeat(32), senha: "x".repeat(63) }]])
    it(`uma rede ${name}: o QR Code no meio da folha, do maior tamanho que cabe em 14 cm, com a margem clara em volta`, () => {
      const { white, dark, icon } = read(wifi);
      const squares = wifiQr(wifi).length + 2 * QUIET;
      const step = Math.floor(400 / squares);
      assert.deepEqual([white.w, white.h], [step * squares, step * squares]);
      near(white.x + white.w / 2, WIDTH / 2, "o meio do QR Code");
      near(icon + 24, WIDTH / 2, "o meio do desenho de cima");
      near(Math.min(...dark.map((d) => d.x)), white.x + QUIET * step, "a margem da esquerda");
      near(Math.max(...dark.map((d) => d.x + d.w)), white.x + white.w - QUIET * step, "a da direita");
      near(Math.min(...dark.map((d) => d.top)), white.top + QUIET * step, "a de cima");
      near(Math.max(...dark.map((d) => d.top + d.h)), white.top + white.h - QUIET * step, "a de baixo");
    });

  it("o nome da rede fica embaixo do QR Code, sem passar da margem, e a frase embaixo dele; a senha não é escrita", () => {
    for (const rede of ["Visitas", "W".repeat(32)]) {
      const { white, texts } = read({ rede, senha: "praia-2027" });
      const rows = texts.filter((t) => t.size === 26);
      assert.equal(rows.map((r) => r.text).join(""), rede);
      assert.equal(rows.length, rede.length > 20 ? 2 : 1);
      for (const r of rows) assert.ok(r.x >= 59 && r.y > white.top + white.h + 20 && r.y < HEIGHT - 60, JSON.stringify(r));
      const phrase = texts.find((t) => t.text.startsWith("Aponte"));
      assert.ok(phrase.y > rows.at(-1).y + 20, String(phrase.y));
      assert.equal(texts.some((t) => t.text.includes("praia-2027")), false);
    }
  });
});

describe("o Relatório", () => {
  let p;
  let route;
  before(async () => {
    p = await openPieces();
    p.store.replaceAll(home(Date.now()), "teste");
    route = (await import("../rootfs/app/routes/report.js")).handleReport;
  });

  it("sai no tema que a tela pediu; com outro qualquer, no do aparelho", async () => {
    const theme = async (q) => (/<html lang="pt-BR"( data-theme="\w+")?>/.exec((await ask((req, res) => route(new URL(`http://x/relatorio?${q}`), res, false, "u-ana"))).body) || [])[1];
    assert.deepEqual([await theme("tema=claro"), await theme("tema=escuro"), await theme("tema=azul"), await theme("")], [' data-theme="light"', ' data-theme="dark"', undefined, undefined]);
  });
});
