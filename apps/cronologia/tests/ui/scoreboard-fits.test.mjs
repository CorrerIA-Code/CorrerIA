// O placar completo, embaixo do Depois, fica grande quando cabe na coluna e fica com o mesmo duelo mais baixo (data-tight) quando não cabe. Quem
// mede é o time-column.js (o resto da coluna está no time-column.test.mjs), e as duas alturas do placar vêm da tela, sem guardar a do grande.
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";
import { PanelMixin } from "../../frontend/src/screens/now/wall-panel.js";

// um elemento de mentira: a altura, os atributos e a coluna em volta
function el(topEdge, style = {}, { id = "", classe: className = "" } = {}) {
  const at = new Set();
  return {
    id,
    offsetHeight: topEdge,
    estilo: { display: "block", overflowY: "visible", minHeight: "0px", flexShrink: "0", marginBottom: "0px", ...style },
    classList: { contains: (c) => className.split(" ").includes(c) },
    querySelector: () => null,
    hasAttribute: (n) => at.has(n),
    toggleAttribute: (n, v) => (v ? at.add(n) : at.delete(n)),
  };
}
/** O placar completo: 322 px grande, 204 px mais baixo. */
function scoreboard() {
  const p = el(0, {}, { id: "placar-agora", classe: "panel board now-board" });
  for (const k of ["offsetHeight", "clientHeight", "scrollHeight"]) Object.defineProperty(p, k, { get: () => (p.hasAttribute("data-tight") ? 204 : 322) });
  return p;
}
function column(topEdge, children) {
  return Object.assign(el(topEdge, { overflowY: "hidden" }, { classe: "wall-col wall-time" }), { clientHeight: topEdge, children: children });
}
const style = (c) => c.estilo;
/** O _scoreboardFits do app com esta coluna na tela: o placar ficou grande? */
function big(col, pl) {
  const App = PanelMixin(class {});
  const app = new App();
  app.renderRoot = { querySelectorAll: (s) => (s === ".wall-panel .wall-col" ? [col] : []) };
  const before = globalThis.getComputedStyle;
  globalThis.getComputedStyle = style;
  try {
    app._scoreboardFits();
  } finally {
    globalThis.getComputedStyle = before;
  }
  return !pl.hasAttribute("data-tight");
}
const SLACK = 2; // as alturas quebradas

describe("1.183.3: o placar completo da Tela cheia", () => {
  it("cabe grande: as listas que encolhem contam com a altura mínima, as margens de baixo contam", () => {
    const now = el(300, { flexShrink: "1", minHeight: "120px", marginBottom: "16px" });
    const follow = el(240, { marginBottom: "16px" });
    const after = el(200, { flexShrink: "1", minHeight: "64px" });
    const missingOne = el(500, { display: "none" });
    const pl = scoreboard();
    assert.equal(big(column(120 + 16 + 240 + 16 + 64 + 322 + SLACK, [now, follow, after, missingOne, pl]), pl), true);
  });

  it("não cabe: um pixel a menos e o placar fica mais baixo; a coluna cresce, e o grande volta", () => {
    const follow = el(240);
    const pl = scoreboard();
    const col = column(240 + 322 + SLACK - 1, [follow, pl]);
    assert.equal(big(col, pl), false);
    assert.equal(big(col, pl), false, "medido de novo com ele baixo: vale a altura do grande, e ele não fica trocando");
    col.clientHeight = 240 + 322 + SLACK;
    assert.equal(big(col, pl), true, "a coluna cresceu: volta o grande");
  });

  it("_scoreboardFits põe e tira o data-tight no placar da coluna da esquerda", () => {
    const App = PanelMixin(class {});
    const app = new App();
    app._scoreboardFits(); // antes do primeiro desenho, nada
    app.renderRoot = { querySelectorAll: () => [] };
    app._scoreboardFits(); // sem a Tela cheia, nada
    const follow = el(500);
    const pl = scoreboard();
    const col = column(700, [follow, pl]);
    assert.equal(big(col, pl), false, "500 + 322 passa de 700");
    assert.equal(big(col, pl), false, "continua: o grande não cabe");
    col.clientHeight = 900;
    assert.equal(big(col, pl), true, "com lugar, o grande de novo");
  });

  it("o duelo mais baixo: o avatar ao lado do nome e dos pontos, a barra e a linha de baixo ficam", () => {
    const p = readFileSync(new URL("../../frontend/src/screens/now/wall-panel.js", import.meta.url), "utf8").replace(/\s+/g, " ");
    assert.match(p, /\.wall-panel #placar-agora\[data-tight\] \.duel-side \{ display: grid; grid-template-columns: auto minmax\(0, 1fr\);/);
    assert.match(p, /\.wall-panel #placar-agora\[data-tight\] \.duel-side > \.avatar \{ grid-column: 1; grid-row: 1 \/ span 2; width: 44px; height: 44px;/);
    // «5 tarefas · 1 demérito» na largura do lado, numa linha, dos dois lados do duelo
    assert.match(p, /\.wall-panel #placar-agora\[data-tight\] \.duel-side > small, \.wall-panel #placar-agora\[data-tight\] \.duel-side\.right > small \{ grid-column: 1 \/ -1; grid-row: 3; font-size: 13px; \}/);
    assert.match(p, /\.wall-panel #placar-agora\[data-tight\] \.duel-pts \{ grid-row: 2; font-size: 36px; \}/);
    const a = readFileSync(new URL("../../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
    assert.match(a, /this\._arrows\(\);\s*this\._scoreboardFits\(\);/, "medido depois de desenhar e na largura nova");
  });
});
