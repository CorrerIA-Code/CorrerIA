// CronologIA: o Mês, a Semana, o Dia e a Lista do Calendário são abas, com o mesmo desenho das Configurações (a barra cinza com a borda fina; a
// escolhida um tom acima, sem a cor do app), e não escolhas em botões.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const app = readFileSync(new URL("../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
const css = ["styles", "cal-styles"].map((f) => readFileSync(new URL(`../frontend/src/styles/${f}.js`, import.meta.url), "utf8")).join("\n");
const ruleDef = (sel) => {
  const i = css.indexOf(sel + " {");
  assert.ok(i >= 0, sel);
  return css.slice(i, css.indexOf("}", i));
};

describe("1.174.0: as vistas do Calendário em abas", () => {
  it("a barra é um tablist com a classe das abas", () => {
    assert.match(app, /<div class="seg compact cal-mode" role="tablist" aria-label="Modo">/);
    assert.match(app, /role="tab" aria-selected=/);
  });
  it("o desenho das abas das Configurações", () => {
    const bar = ruleDef(".cal-tools > .seg.compact.cal-mode");
    const config = ruleDef(".tabs-wrap > .seg.compact.more-tabs");
    for (const p of ["border: 1px solid var(--rv-line)", "background: var(--rv-surface-2)", "border-radius: 14px", "min-height: 50px"]) {
      assert.ok(bar.includes(p), p);
      assert.ok(config.includes(p), p);
    }
    const bt = ruleDef(".cal-tools > .seg.compact.cal-mode > button");
    assert.ok(bt.includes("border: 0") && bt.includes("background: none"), "a aba sem borda nem fundo");
    const on = ruleDef(".cal-tools > .seg.compact.cal-mode > button.on");
    assert.ok(on.includes("background: var(--rv-surface)") && !on.includes("--rv-accent"), "a escolhida um tom acima, sem a cor do app");
  });
});
