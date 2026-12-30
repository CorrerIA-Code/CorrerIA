// A coluna do tempo da Tela cheia em linhas inteiras, na ordem do que importa (frontend/src/screens/now/time-column.js).
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";
import { distribute, measureColumn, tidyColumn, AFTER_BEFORE } from "../../frontend/src/screens/now/time-column.js";

const itemList = (hdr, ...rows) => ({ cab: hdr, linhas: rows });
const SCOREBOARD = { grande: 320, baixo: 200 };
const total = (r, l) => (r == null ? l.cab + l.linhas.reduce((a, h) => a + h, 0) : r);

describe("repartir: quanto cada cartão da coluna do tempo ganha", () => {
  it("cabe tudo: todas as linhas à vista e o placar grande", () => {
    const l = { agora: itemList(24, 60), seguir: itemList(100, 90), depois: itemList(70, 50, 50) };
    assert.deepEqual(distribute({ livre: 24 + 60 + 100 + 90 + 70 + 100 + 320, ...l, placar: SCOREBOARD }), { agora: null, seguir: null, depois: null, grande: true });
    // um pixel a menos: quem cede é o placar, que fica mais baixo, e não as linhas
    assert.deepEqual(distribute({ livre: 24 + 60 + 100 + 90 + 70 + 100 + 319, ...l, placar: SCOREBOARD }), { agora: null, seguir: null, depois: null, grande: false });
  });

  it("dois compromissos ao mesmo tempo aparecem inteiros antes de qualquer linha do Depois", () => {
    const l = { agora: itemList(24, 65, 65), seguir: itemList(100, 110), depois: itemList(70, 90, 90, 50) };
    const free = 24 + 130 + 210 + 70 + 200 + 95; // sobra lugar para uma linha do Depois
    const r = distribute({ livre: free, ...l, placar: SCOREBOARD });
    assert.deepEqual(r, { agora: null, seguir: null, depois: 70 + 90, grande: false });
    assert.ok(total(r.agora, l.agora) + total(r.seguir, l.seguir) + r.depois + SCOREBOARD.baixo <= free);
  });

  it("o Depois só mostra linhas inteiras; sem lugar para uma, só o título", () => {
    const l = { seguir: itemList(100, 110), depois: itemList(70, 90, 90) };
    for (const [leftover, height] of [[0, 70], [89, 70], [90, 160], [179, 160], [180, null]])
      assert.equal(distribute({ livre: 280 + 200 + leftover, ...l, placar: { grande: 900, baixo: 200 } }).depois, height, `sobra ${leftover}`);
  });

  it(`${AFTER_BEFORE} linhas do Depois vêm antes do placar grande; o resto delas, depois dele`, () => {
    const after = itemList(70, 50, 50, 50, 50, 50);
    const with_ = (free) => distribute({ livre: free, depois: after, placar: SCOREBOARD });
    assert.deepEqual(with_(70 + 150 + 320), { agora: null, seguir: null, depois: 220, grande: true }, "três linhas e o placar grande");
    assert.deepEqual(with_(70 + 150 + 319), { agora: null, seguir: null, depois: null, grande: false }, "sem lugar para o grande, o resto do Depois aproveita");
    assert.deepEqual(with_(70 + 149 + 200), { agora: null, seguir: null, depois: 170, grande: false }, "duas linhas: o placar mais baixo, e nada cortado");
    assert.deepEqual(with_(70 + 200 + 320), { agora: null, seguir: null, depois: 270, grande: true }, "sobrou: a quarta linha");
  });

  it("muitos no A seguir na mesma hora (1.194.1): a primeira linha sempre, as outras depois de três do Depois", () => {
    const l = { seguir: itemList(100, 80, 80, 80), depois: itemList(70, 50, 50, 50, 50) };
    const r = distribute({ livre: 100 + 80 + 70 + 150 + 80 + 200, ...l, placar: SCOREBOARD });
    assert.deepEqual(r, { agora: null, seguir: 260, depois: 220, grande: false });
  });

  it("a tela mais baixa que o mínimo: a primeira linha do que acontece agora e a do A seguir aparecem assim mesmo", () => {
    const r = distribute({ livre: 100, agora: itemList(24, 65, 65), seguir: itemList(100, 110, 110), depois: itemList(70, 50), placar: SCOREBOARD });
    assert.deepEqual(r, { agora: 89, seguir: 210, depois: 70, grande: false });
  });

  it("sem o placar (os blocos do CorrerIA) e sem uma das listas", () => {
    assert.deepEqual(distribute({ livre: 170, depois: itemList(70, 50, 50, 50) }), { agora: null, seguir: null, depois: 170, grande: false });
    assert.deepEqual(distribute({ livre: 10, depois: itemList(70) }), { agora: null, seguir: null, depois: null, grande: false }, "sem linhas: nada a cortar");
  });
});

// ---- os cartões de mentira: a altura vem das linhas; a lista rola dentro do cartão
const style = (x) => ({ display: "block", overflowY: "visible", minHeight: "auto", flexShrink: "0", marginTop: "0px", marginBottom: "0px", ...(x.estilo || {}) });
function el(className, topEdge, { id = "", ...est } = {}) {
  const at = new Set();
  return {
    id,
    offsetHeight: topEdge,
    children: [],
    estilo: est,
    classList: { contains: (c) => className.split(" ").includes(c) },
    toggleAttribute: (n, v) => (v ? at.add(n) : at.delete(n)),
    hasAttribute: (n) => at.has(n),
    querySelector: () => null,
    style: { setProperty(k, v) { this[k] = v; }, removeProperty(k) { delete this[k]; } },
  };
}
/** Um cartão com a lista dentro: `cab` é o que ele tem além das linhas; cortado em `max`, a lista mostra menos (e rola). */
function card(className, inside, hdr, rows, est = {}) {
  const c = el(className, 0, est);
  const ln = rows.map((l) => (typeof l === "number" ? el("wall-line", l) : l));
  const whole = Math.round(ln.reduce((a, x) => a + (x.classList.contains("wall-now-head") ? 0 : (x.exata || x.offsetHeight) + (parseFloat(x.estilo.marginTop) || 0) + (parseFloat(x.estilo.marginBottom) || 0)), 0));
  const lst = el(inside, 0);
  lst.children = ln;
  // onde cada linha começa, com as margens dela (e com as frações, como o navegador as arredonda)
  let y = 0;
  for (const x of ln) {
    y += parseFloat(x.estilo.marginTop) || 0;
    x.offsetTop = Math.round(y);
    y += (x.exata || x.offsetHeight) + (parseFloat(x.estilo.marginBottom) || 0);
  }
  const max = () => (c.style["--wall-max"] ? parseFloat(c.style["--wall-max"]) : hdr + whole);
  Object.defineProperty(c, "offsetHeight", { get: () => Math.min(max(), hdr + whole) });
  Object.defineProperty(lst, "offsetHeight", { get: () => c.offsetHeight - hdr });
  Object.defineProperty(lst, "scrollHeight", { get: () => whole });
  c.querySelector = (s) => (s === `.${inside}` ? lst : null);
  return c;
}
const now = (hdr, rows, est) => card("wall-now", "wall-now-body", hdr, rows, est);
const follow = (hdr, rows, est) => card("hero-ev ticket many", "tk-list", hdr, rows, est);
const after = (hdr, rows, est) => card("panel wall-later", "wall-tl", hdr, rows, est);
function scoreboard(className = "panel board now-board") {
  const p = el(className, 0, { id: "placar-agora" });
  Object.defineProperty(p, "offsetHeight", { get: () => (p.fixa ? p.fixa : p.hasAttribute("data-tight") ? 200 : 320) });
  Object.defineProperty(p, "clientHeight", { get: () => p.offsetHeight - 2 });
  Object.defineProperty(p, "scrollHeight", { get: () => Math.max(p.clientHeight, (p.hasAttribute("data-tight") ? 200 : 320) - 2) });
  return p;
}
function column(topEdge, children, { classe: className = "wall-col wall-time", overflowY = "hidden" } = {}) {
  const c = el(className, topEdge, { overflowY });
  c.clientHeight = topEdge;
  c.children = children;
  return c;
}

describe("medeColuna: o que a coluna tem agora", () => {
  it("as linhas, com o traço «Amanhã cedo» junto da de baixo; o resto do cartão; o que não é lista sai do lugar livre", () => {
    const dash = el("wall-sep", 18, { marginTop: "8px", marginBottom: "2px" });
    const d = after(70, [90, 51, dash, 51, el("wall-line", 0)]);
    const board = el("panel wall-board", 150, { marginBottom: "20px" });
    const missingOne = el("panel", 400, { display: "none" });
    const sheet = el("full-memo", 500, { flexShrink: "1", minHeight: "220px" });
    const m = measureColumn(column(900, [d, missingOne, sheet, board]), null, style);
    assert.deepEqual([m.listas.depois.cab, m.listas.depois.linhas], [70, [90, 51, 79]], "a linha sem altura não conta");
    assert.equal(m.livre, 900 - 220 - 150 - 20, "a folha encolhe: conta com a altura mínima");
    assert.deepEqual([m.listas.agora, m.listas.seguir], [null, null]);
  });

  it("linhas de 50,75 px: o erro de arredondar não se soma (o título do cartão saía 5 px mais baixo com vinte linhas)", () => {
    const rows = Array.from({ length: 20 }, () => Object.assign(el("wall-line", 51), { exata: 50.75 }));
    const c = after(70, rows);
    c.style.setProperty("--wall-max", "300px");
    const { cab: hdr, linhas: ls } = measureColumn(column(900, [c]), null, style).listas.depois;
    assert.ok(Math.abs(hdr - 70) <= 1, `o título: ${hdr}`);
    for (const n of [1, 3, 12, 20]) assert.ok(Math.abs(ls.slice(0, n).reduce((a, h) => a + h, 0) - 50.75 * n) <= 1, `${n} linhas`);
  });

  it("um cartão já cortado é medido inteiro; o título do Acontecendo agora não é uma linha", () => {
    const a = now(30, [el("wall-now-head", 22), 65, 65]);
    a.style.setProperty("--wall-max", "95px");
    const m = measureColumn(column(600, [a]), null, style);
    assert.deepEqual([m.listas.agora.cab, m.listas.agora.linhas], [30, [65, 65]]);
  });

  it("um cartão fechado não é lista: conta com a altura dele", () => {
    const f = el("panel wall-later fold folded", 78);
    const m = measureColumn(column(600, [f, el("hero-ev ticket", 180, { marginBottom: "16px" })]), null, style);
    assert.equal(m.livre, 600 - 78 - 180 - 16, "o A seguir de um só compromisso também é fixo");
    assert.deepEqual(m.listas, { agora: null, seguir: null, depois: null });
  });
});

describe("arrumaColuna: o que fica na tela", () => {
  it("três ao mesmo tempo: o que acontece agora inteiro, o Depois em linhas inteiras e o placar mais baixo", () => {
    const a = now(24, [65, 89, 65], { marginBottom: "16px" });
    const s = follow(100, [110], { marginBottom: "16px" });
    const d = after(70, [90, 90, 50]);
    const pl = scoreboard();
    const col = column(860, [a, s, d, el("wall-split", 20), pl]);
    tidyColumn(col, style);
    assert.equal(a.style["--wall-max"], undefined, "inteiro");
    assert.equal(s.style["--wall-max"], undefined);
    assert.equal(d.style["--wall-max"], "70px", "não cabe uma linha inteira: só o título, e não um pedaço");
    assert.ok(pl.hasAttribute("data-tight") && col.hasAttribute("data-measure"));
    // uma tela mais alta: as linhas voltam, e o Depois mostra as que cabem
    col.clientHeight = 1000;
    tidyColumn(col, style);
    assert.equal(d.style["--wall-max"], "250px", "duas inteiras");
    col.clientHeight = 1300;
    tidyColumn(col, style);
    assert.equal(d.style["--wall-max"], undefined, "coube tudo");
    assert.equal(pl.hasAttribute("data-tight"), false, "e o placar grande de volta");
  });

  it("a altura escolhida na divisória vale: o duelo grande só se couber nela, e as listas ficam com o resto", () => {
    const d = after(70, [90, 90, 90]);
    const pl = scoreboard();
    pl.fixa = 330;
    const col = column(640, [d, el("wall-split", 20), pl], { classe: "wall-col wall-time upper" });
    tidyColumn(col, style);
    assert.equal(pl.hasAttribute("data-tight"), false, "330 px: o grande cabe, mesmo sem três linhas do Depois");
    assert.equal(d.style["--wall-max"], "250px");
    pl.fixa = 240;
    tidyColumn(col, style);
    assert.equal(pl.hasAttribute("data-tight"), true, "240 px: o mais baixo");
  });

  it("nos blocos do CorrerIA: o placar compacto não muda; a coluna sem as listas ou com as Tarefas do dia fica com o CSS", () => {
    const comp = scoreboard("panel board now-board is-compact");
    const d = after(70, [90, 90]);
    const col = column(420, [d, comp], { classe: "wall-col nine-cols wall-time" });
    tidyColumn(col, style);
    assert.equal(comp.hasAttribute("data-tight"), false);
    assert.equal(d.style["--wall-max"], "70px");
    const so = column(500, [el("panel wall-board", 200)], { classe: "wall-col nine-cols" });
    tidyColumn(so, style);
    assert.equal(so.hasAttribute("data-measure"), false);
    // com as Tarefas do dia: as duas dividem o lugar (a altura mínima de cada uma), e o placar completo ainda se ajusta
    const enc = { flexShrink: "1", minHeight: "120px" };
    const d2 = after(70, [90, 90, 90], enc);
    const pl = scoreboard();
    const together = column(120 + 120 + 321, [d2, el("panel wall-tasks", 600, enc), pl], { classe: "wall-col nine-cols wall-time" });
    tidyColumn(together, style);
    assert.equal(together.hasAttribute("data-measure"), false);
    assert.equal(d2.style["--wall-max"], undefined);
    assert.equal(pl.hasAttribute("data-tight"), true, "um pixel a menos");
    together.clientHeight = 120 + 120 + 320 + 2;
    tidyColumn(together, style);
    assert.equal(pl.hasAttribute("data-tight"), false);
  });

  it("empilhadas (a tela estreita): nada é cortado, e o placar fica grande", () => {
    const d = after(70, [90, 90]);
    const pl = scoreboard();
    pl.toggleAttribute("data-tight", true);
    const col = column(200, [d, pl], { overflowY: "visible" });
    col.toggleAttribute("data-measure", true);
    tidyColumn(col, style);
    assert.deepEqual([col.hasAttribute("data-measure"), pl.hasAttribute("data-tight"), d.style["--wall-max"]], [false, false, undefined]);
  });
});

describe("a coluna do tempo no desenho", () => {
  const p = readFileSync(new URL("../../frontend/src/screens/now/wall-panel.js", import.meta.url), "utf8").replace(/\s+/g, " ");
  const narrow = p.slice(p.indexOf("@container pn-col (max-width: 380px)"), p.indexOf("@media (min-width: 1100px) and (max-height: 960px)"));

  it("a coluna medida: cada lista com a altura dela, rolando dentro do cartão, com o título parado", () => {
    assert.match(p, /\.wall-panel \.wall-col\[data-measure\] > \.panel\.wall-later \{ flex: none; min-height: 0; max-height: var\(--wall-max, none\); overflow: hidden; \}/);
    assert.match(p, /\.wall-panel \.wall-col\[data-measure\] > \.wall-later > \.wall-tl \{ overflow-y: auto; overscroll-behavior: contain; \}/);
  });

  it("CO-T22: na coluna estreita, o «1 de 3» sai de cima do título, e quem fez desce para a linha de baixo", () => {
    assert.match(p, /\.wall-cols > \.wall-col \{ container: pn-col \/ inline-size; \} @media \(min-width: 1100px\)/, "também empilhadas, no celular");
    assert.match(narrow, /\.wall-now-badge, \.wall-nav small \{ display: none; \}/);
    assert.match(narrow, /\.wall-tl \.wall-act \{ flex: 1 0 100%; \}[^@]*\.wall-act \.qwho \{ margin-left: 0; \}/, "numa linha só, com os pontos junto");
    assert.match(p, /\.wall-big small \{ font-size: 19px; color: var\(--rv-text-2\); white-space: nowrap; \}/, "«1 remédio» não quebra no meio");
  });

  it("o nome do que acontece agora em até duas linhas; dois ou mais, cada um numa linha mais baixa", () => {
    assert.match(p, /\.wall-line\.big \.wall-tx b \{ display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; white-space: normal;/);
    assert.match(p, /\.wall-now\.several \.wall-line\.big \.wall-tx b \{ font-size: 21px; \}/);
  });

  it("CO-T32: a chuva com o azul mais escuro no claro e o de antes no escuro", () => {
    assert.match(p, /\.wall-panel \{ --wall-rain: #1d6aa8; \} :host\(\[dark\]\) \.wall-panel \{ --wall-rain: #4a9fe0; \}/);
    assert.equal((p.match(/#4a9fe0/g) || []).length, 1);
    assert.equal((p.match(/color: var\(--wall-rain\)/g) || []).length, 2);
  });
});
