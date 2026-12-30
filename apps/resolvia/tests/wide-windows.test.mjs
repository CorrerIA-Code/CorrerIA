// As janelas de adicionar e de editar com o dobro da largura no computador; as confirmações, as listas curtas e a Conversa como estão.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import "./_lit.mjs";
const { CameraMixin } = await import("../frontend/src/components/camera.js");
const { SpeakBase } = await import("../frontend/src/shared/speak.js");

const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");

describe("2.151.0: as janelas largas", () => {
  it("as de adicionar e de editar com o .larga; as outras, não", () => {
    const app = read("resolvia-panel.js");
    const itemList = app.match(/export const WIDE_DIALOGS = new Set\((\[[^\]]*\])\);/);
    const wideList = new Set(JSON.parse(itemList[1]));
    for (const s of ["item", "customize", "bulk", "lista", "import"]) assert.ok(wideList.has(s), s);
    for (const s of ["confirm", "backups", "versions", "who", "move", "chat", "cards"]) assert.ok(!wideList.has(s), s);
    assert.match(app, /<div class="sheet \$\{WIDE_DIALOGS\.has\(this\._sheet\) && !speak \? "is-wide" : ""\} \$\{speak \? "speak" : ""\}/);
  });
  it("no computador, até 1280 px com 24 px de folga; no celular, como antes", () => {
    const st = read("styles.js");
    const desk = st.slice(st.indexOf("the sheets become a window in the middle of the screen"));
    assert.match(desk, /\.sheet\.is-wide \{ max-width: min\(1280px, calc\(100vw - var\(--rv-side-w\) - 48px\)\); \}/);
    assert.match(st, /\.sheet \{ position: fixed; left: 0; right: 0; bottom: 0; z-index: 21; max-width: 640px;/);
  });
  it("o Falar (e o Transcrevendo… depois dele) numa janela pequena, até 440 px, sem o .larga; nos outros passos, a de sempre", () => {
    const app = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
    const src = (sheet, form) => Object.assign(new (CameraMixin(SpeakBase(class {})))(), { _sheet: sheet, _form: form })._stepSpeak();
    assert.equal(src("import", { step: "voice" }), true);
    assert.equal(src("import", { step: "loading", prevStep: "voice" }), true, "transcrevendo: ainda pequena");
    for (const f of [{ step: "pick" }, { step: "text" }, { step: "review" }, { step: "loading", prevStep: "text" }, undefined]) assert.equal(src("import", f), false, JSON.stringify(f));
    assert.equal(src("chat", { step: "voice" }), false, "outra janela");
    assert.match(app, /const speak = this\._stepSpeak\(\);\n    return html`/);
    assert.match(read("styles.js"), /\.sheet\.speak \{ max-width: 440px; \}/);
  });
});
