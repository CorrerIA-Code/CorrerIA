// A casa nova, no Agora, tem só o «Vamos começar»: uma frase, a Nova rotina, o Novo compromisso e o
// Importar backup de quem administra. Some com o primeiro cadastro ou o primeiro compromisso, e quem já usa o app não o vê num dia vazio.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const name of ["pushState", "replaceState", "back", "forward", "go"]) if (typeof history[name] !== "function") history[name] = () => {};
const { render, text, click } = await import("../_lit.mjs");
const { beginning } = await import("../../frontend/src/shared/first-steps.js");
await import("../../frontend/src/core/cronologia-app.js");
const App = defs["cronologia-app"];

describe("1.224.0: o «Vamos começar»", () => {
  it("o cartão: a frase, o passo certo primeiro e as opções; sem botões, só a frase", () => {
    const done = [];
    const v = beginning("Crie a primeira.", [["plus", "Nova", () => done.push("nova"), "nova"], ["upload", "Importar backup", () => done.push("importar")]]);
    assert.equal(text(v), "Vamos começar Crie a primeira. Nova Importar backup");
    click(v, "Nova");
    click(v, "Importar backup");
    assert.deepEqual(done, ["nova", "importar"]);
    assert.equal(text(beginning("Só a frase.")), "Vamos começar Só a frase.");
  });

  it("a casa nova: nada cadastrado e nenhum evento em volta de hoje", () => {
    const newOne = ({ catalog = [], eventos: events = [], lendo: isReading = false, naoAbriu: didNotOpen = false } = {}) => {
      const a = Object.create(App.prototype);
      Object.assign(a, { _dataFailedToOpen: () => didNotOpen, _ix: () => ({ catalog }), _events: () => events, _store: { loading: () => isReading } });
      return a._newHome(new Date(2026, 11, 25));
    };
    assert.equal(newOne(), true);
    assert.equal(newOne({ catalog: [{ uid: "r1" }] }), false, "com uma rotina");
    assert.equal(newOne({ eventos: [{ uid: "e1" }] }), false, "com um evento por perto");
    assert.equal(newOne({ lendo: true }), false, "lendo os calendários");
    assert.equal(newOne({ naoAbriu: true }), false, "os dados que não abriram têm o cartão deles");
  });

  it("no Agora: os três botões abrem a Nova rotina, o Novo compromisso e a aba Dados; quem não administra não importa", () => {
    const didOpen = [];
    const screen = (manages) => Object.assign(Object.create(App.prototype), {
      _now: new Date(2026, 11, 25, 10).getTime(), _dataFailedToOpen: () => false, _manages: () => manages, _cals: () => [{ id: "calendar.casa" }], _visible: () => [],
      _ix: () => ({ catalog: [], meds: [] }), _events: () => [], _store: { loading: () => false }, _checkOf: () => null, _awayNow: () => null, _renderHead: (t) => t,
      _openKindForm: (x) => didOpen.push(x.kind), _openForm: (x) => didOpen.push(x.date.getDate()), _go: (x) => didOpen.push(x),
    });
    const v = screen(true)._renderNow();
    assert.equal(text(v), "Agora Vamos começar Cadastre a primeira rotina da casa ou o primeiro compromisso. Nova rotina Novo compromisso Importar backup");
    for (const b of ["Nova rotina", "Novo compromisso", "Importar backup"]) click(v, b);
    assert.deepEqual(didOpen, ["rotina", 25, "/config/dados"]);
    assert.doesNotMatch(text(screen(false)._renderNow()), /Importar/);
    const className = (t) => /<section class="([^"]*)"/.exec(render(t._renderNow()).html)[1].trim();
    assert.deepEqual([className(screen(true)), className(Object.assign(screen(true), { _fullOn: () => true }))], ["page", "page full-page wall-panel"], "na Tela cheia, o alto tem o desenho do painel");
  });
});
