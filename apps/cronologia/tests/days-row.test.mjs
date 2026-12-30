// CronologIA 1.183.0: a linha fina no título de cada dia, com dados inventados.
// - as Rotinas futuras: do nome do dia até quantas.
// - o Extrato desta semana e o de um período: do nome do dia e de quantas até a seta.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const css = readFileSync(new URL("../frontend/src/styles/cal-styles.js", import.meta.url), "utf8");
const ruleDef = (sel) => {
  const i = css.indexOf(`${sel} {`);
  assert.ok(i >= 0, `${sel} está no CSS`);
  return css.slice(i, css.indexOf("}", i));
};

describe("1.183.0: a linha fina no título de cada dia", () => {
  it("o ::after das Rotinas futuras e dos Extratos é a linha que estica no meio", () => {
    assert.match(css, /\.statement \.statement-day::after,\s*\.future-day::after \{\s*content: "";\s*flex: 1 1 24px;\s*min-width: 16px;\s*height: 1px;\s*background: var\(--rv-line\);\s*order: 1;/);
  });

  it("nas Rotinas futuras, quantas vem depois da linha, sem a margem que empurrava", () => {
    const r = ruleDef(".future-day small");
    assert.match(r, /order: 2;/);
    assert.doesNotMatch(r, /margin-left: auto/);
  });

  it("nos Extratos, a seta vem depois da linha, sem a margem que empurrava", () => {
    const r = ruleDef(".statement .statement-day .statement-arrow");
    assert.match(r, /order: 2;/);
    assert.doesNotMatch(r, /margin-left: auto/);
  });

  it("o título do dia continua em flex, com o ícone, o nome e quantas antes da linha", () => {
    for (const sel of [".future-day", ".statement .statement-day"]) {
      const r = ruleDef(sel);
      assert.match(r, /display: flex;/);
      assert.match(r, /align-items: center;/);
    }
    assert.doesNotMatch(ruleDef(".statement .statement-day .statement-n"), /order/);
  });
});
