// As janelas de adicionar e de editar com o dobro da largura no computador; as confirmações, os menus e a Conversa como estão.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import "./_lit.mjs";
const { AddScreen } = await import("../frontend/src/screens/add.js");

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");

describe("1.99.0: as janelas largas", () => {
  it("as de adicionar e de editar com o .larga; as outras, não", () => {
    const app = read("memoria-app.js");
    const itemList = app.match(/export const WIDE_DIALOGS = new Set\((\[[^\]]*\])\);/);
    const wideList = new Set(JSON.parse(itemList[1]));
    for (const s of ["new", "block", "category", "bulk", "pagemenu"]) assert.ok(wideList.has(s), s);  // A da folha também
    for (const s of ["confirm", "backups", "versions", "link", "chat"]) assert.ok(!wideList.has(s), s);
    assert.match(app, /<div class="sheet \$\{WIDE_DIALOGS\.has\(this\._sheet\) && !speak \? "is-wide" : ""\} \$\{speak \? "speak" : ""\}/);
  });
  it("no computador, até 1280 px com 24 px de folga; no celular, como antes", () => {
    const st = read("styles.js");
    assert.match(st, /:host\(:not\(\[full\]\)\) \.sheet\.is-wide \{ max-width: min\(1280px, calc\(100vw - var\(--rv-side-w\) - 48px\)\); \}/);
    assert.match(st, /\.sheet \{ position: fixed;[^}]*max-width: 640px;/);
  });
  it("1.99.1: na janela larga, o Colar, o Como está e o Organizar numa linha, do mesmo tamanho", () => {
    const st = read("styles.js");
    assert.match(st, /:host\(:not\(\[full\]\)\) \.sheet\.is-wide \.sheet-actions\.tri \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); \}/);
    assert.match(st, /\.sheet\.is-wide \.sheet-actions\.tri > \.btn\.primary \{ grid-column: auto; \}/);
  });
  it("o Falar (e o Transcrevendo… depois dele) numa janela pequena, até 440 px, sem o .larga; nos outros passos, a de sempre", () => {
    const app = readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
    const src = (sheet, form) => Object.assign(new (AddScreen(class {}))(), { _sheet: sheet, _form: form })._stepSpeak();
    assert.equal(src("new", { step: "voice" }), true);
    assert.equal(src("new", { step: "loading", prevStep: "voice" }), true, "transcrevendo: ainda pequena");
    for (const f of [{ step: "pick" }, { step: "text" }, { step: "review" }, { step: "loading", prevStep: "text" }, undefined]) assert.equal(src("new", f), false, JSON.stringify(f));
    assert.equal(src("chat", { step: "voice" }), false, "outra janela");
    assert.match(app, /const speak = this\._stepSpeak\(\);\n    return html`/);
    assert.match(read("styles.js"), /\.sheet\.speak \{ max-width: 440px; \}/);
  });
});
