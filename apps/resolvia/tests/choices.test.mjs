// tests: ResolvIA 2.129.0, as escolhas em botões do PADROES.md: a barra .seg feita de botões com a borda do .pick, a marcada cheia na cor do app, e
// as grades de escolhas esticando até a borda (auto-fit).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const css = read("frontend/src/styles/styles.js");
function ruleDef(sel) {
  const re = new RegExp(`^(\\s*)${sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\{([^}]*)\\}`, "m");
  const m = re.exec(css);
  assert.ok(m, `the rule ${sel}`);
  return m[2];
}

describe("2.129.0: the choices as buttons with a border", () => {
  it("the bar has no grey background nor padding: the buttons side by side, 8 px apart", () => {
    const sec = ruleDef(".seg");
    assert.doesNotMatch(sec, /background|padding/);
    assert.match(sec, /gap: 8px/);
  });
  it("each button with the border of the .pick; the marked one filled in the colour of the app", () => {
    assert.match(ruleDef(".pick"), /border: 1\.5px solid var\(--rv-line-strong\)/);
    assert.match(ruleDef(".seg button"), /border: 1\.5px solid var\(--rv-line-strong\)/);
    const on = ruleDef(".seg button.on");
    assert.match(on, /background: var\(--rv-accent\)/);
    assert.match(on, /color: var\(--rv-on-accent\)/);
    assert.doesNotMatch(css, /:host\(\[dark\]\) \.seg button\.on \{/);
  });
  it("the Tema: the icon of the marked one follows the text", () => {
    assert.match(read("frontend/src/shared/look.js"), /\.seg\.themes button\.on \.i \{ color: inherit; \}/);
  });
  it("the grids of choices stretch to the edge (auto-fit) and the tabs fade into the page", () => {
    assert.doesNotMatch(css, /\.chip-row[^{]*\{[^}]*repeat\(auto-fill/);
    assert.match(ruleDef(".chip-row.grid"), /repeat\(auto-fit, minmax\(min\(100%, 9\.5em\), 1fr\)\)/);
    assert.match(ruleDef(".chip-row.grid.pts-row"), /repeat\(auto-fit/);
    assert.match(ruleDef(".tabs-end.at-right"), /var\(--rv-bg\) 62%/);
  });
});
