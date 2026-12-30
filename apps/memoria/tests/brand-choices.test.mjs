// tests: MemorIA 1.75.0, do PADROES.md: as escolhas em botões e o ícone do app que leva ao início.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const css = read("frontend/src/styles/styles.js");
const app = read("frontend/src/core/memoria-app.js");
function ruleDef(sel) {
  const re = new RegExp(`^(\\s*)${sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\{([^}]*)\\}`, "m");
  const m = re.exec(css);
  assert.ok(m, `the rule ${sel}`);
  return m[2];
}

describe("1.75.0: the choices as buttons with a border", () => {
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
  it("the grids of choices stretch to the edge (auto-fit); the people two per line; the tabs fade into the page", () => {
    assert.match(ruleDef(".chip-row.grid"), /repeat\(auto-fit,/);
    assert.match(ruleDef(".time-list"), /flex-wrap: wrap;/); // Três por linha, e as que sobram dividem a última
    assert.match(ruleDef(".chip-row.grid.owner-pick"), /repeat\(2, minmax\(0, 1fr\)\)/);
    assert.match(ruleDef(".tabs-end.at-left"), /var\(--rv-bg\) 62%/);
  });
});

describe("1.75.0: the icon of the app goes to the Agora", () => {
  it("the top and the sidebar draw the icon and the name as the button", () => {
    // O Relatório usa o _renderHead, o alto de toda tela: um só; Mais o do bloco (o .dh-brand)
    assert.equal((app.match(/<p class="eyebrow">\$\{this\._brand\("brand"\)\}/g) || []).length, 2);
    assert.match(app, /class="head-row dh-brand">\s*<p class="eyebrow">\$\{this\._brand\("brand"\)\}/);
    assert.match(app, /\$\{this\._brand\("side-brand", this\._ladoCurto\)\}/);
    assert.doesNotMatch(app, /<div class="side-brand">/);
  });
  it("the button: out of the Tab, named for the screen reader, and the tap is the tab of the Agora", () => {
    const m = /_brand\(cls, so = false\) \{\s*return html`([^`]*)`/.exec(app);
    assert.ok(m, "the _brand");
    assert.match(m[1], /^<button type="button" class="\$\{cls\} brand-mark" tabindex="-1" aria-label="\$\{APP\.nome\}: ir para o Agora"/);
    assert.match(m[1], /@click=\$\{\(\) => this\._goTab\(""\)\}/);
    assert.match(css, /button\.brand-mark \{\s*background: none;\s*border: 0;\s*cursor: pointer;/);
  });
});
