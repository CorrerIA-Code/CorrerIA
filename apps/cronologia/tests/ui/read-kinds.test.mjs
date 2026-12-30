// tests/ui: o Trazer de mensagem ou foto no Novo › Tarefa, Remédio, Conta, Rotina e Manutenção, com a MockApi da prévia: a IA lê um item daquele
// tipo e ele preenche a janela de baixo; sem nada achado ou com a IA falhando, o que a pessoa lê.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { text, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(app._ready, true, app._bootError || "the app opened");
  app._path = "";
  return app;
}
const play = (app, re) => {
  const c = controls(app.render()).find((x) => re.test(x.text) || re.test(x.aria));
  assert.ok(c, `the button ${re}`);
  return c.on.click({ preventDefault() {}, stopPropagation() {}, target: {}, currentTarget: {} });
};
const until = async (cond, ms = 4000) => {
  for (let t = 0; t < ms && !cond(); t += 20) await new Promise((r) => setTimeout(r, 20));
  assert.ok(cond(), "in time");
};


const KINDS = ["tarefa", "remedio", "conta", "rotina", "manutencao"];
const newItem = (app, kind) => (kind === "tarefa" ? app._openTodoForm() : app._openKindForm({ kind: kind }));

describe("1.168.0: Trazer de mensagem ou foto em todos os tipos", () => {
  it("o Novo de cada tipo tem os quadrinhos, só com a IA ligada e só ao adicionar", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true, images: true };
    for (const kind of KINDS) {
      newItem(app, kind);
      const t = text(app.render());
      assert.match(t, /Trazer de mensagem ou foto/, kind);
      for (const r of [/^Colar mensagem$/, /^Escolher fotos ou PDF$/, /^Digitalizar com\s+IA/]) assert.ok(controls(app.render()).some((c) => r.test(c.text)), `${kind}: ${r}`);
      assert.equal(app._importKind(), kind);
      await app._closeSheet();
    }
    app._aiOn = () => false;
    app._openKindForm({ kind: "conta" });
    assert.doesNotMatch(text(app.render()), /Trazer de mensagem ou foto/, "sem a IA, nada");
    await app._closeSheet();
    delete app._aiOn;
    app._openKindForm({ kind: "conta", ev: null });
    app._setForm({ mode: "edit" });
    assert.doesNotMatch(text(app.render()), /Trazer de mensagem ou foto/, "ao editar, nada");
    assert.equal(app._importKind(), null);
    await app._closeSheet();
  });

  it("Colar mensagem no Novo › Conta: a IA lê uma conta e os campos ficam preenchidos na janela de baixo", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true, images: true };
    app._openKindForm({ kind: "conta" });
    const requests = [];
    const read = app.api.extract.bind(app.api);
    app.api.extract = (p) => (requests.push(p), read(p));
    play(app, /^Colar mensagem$/);
    assert.equal(app._sheet, "import");
    assert.equal(app._form.tipo, "conta");
    assert.ok(app._parentSheet && app._parentSheet.form.kind === "conta", "por cima do Novo › Conta");
    app._setForm({ text: "Internet da casa\nvence dia 10" });
    play(app, /^Ler a mensagem$/);
    assert.match(text(app.render()), /Lendo a mensagem com IA/);
    await until(() => app._sheet === "form");
    assert.equal(requests[0].tipo, "conta", "o servidor lê uma conta");
    const f = app._form;
    assert.equal(f.kind, "conta");
    assert.equal(f.title, "Internet da casa");
    assert.equal(f.value, "187,40");
    assert.equal(f.repeat, "mensal");
    assert.equal(app._parentSheet, null);
    assert.ok(app._hasChanged(), "preenchido conta como mudança (o X pergunta)");
  });

  it("as fotos no Novo › Manutenção, no Remédio, na Rotina e na Tarefa", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true, images: true };
    const photo = [{ data: "eA==", mime: "image/jpeg", url: "" }];
    const awaited = {
      manutencao: (f) => f.title === "Trocar o filtro de água" && f.every.n === 6 && f.every.unit === "meses" && f.notes === "Refil modelo X",
      remedio: (f) => f.title === "Amoxicilina 500 mg" && f.dose === "1 comprimido" && f.times.join() === "06:00,14:00,22:00" && f.dur === "dias" && f.days === 7,
      rotina: (f) => f.title === "Regar as plantas" && f.allDay && f.period === "manha" && f.freq === "semana" && f.byday.join() === "1,4",
      tarefa: (f) => f.title === "Levar o carro na revisão" && !f.noDue,
    };
    for (const [kind, ok] of Object.entries(awaited)) {
      newItem(app, kind);
      await app._importFromHere();
      assert.equal(app._form.tipo, kind);
      app._readImages(photo, false);
      await until(() => app._sheet === "form");
      assert.ok(ok(app._form), `${kind}: ${JSON.stringify(app._form)}`);
      await app._closeSheet();
    }
  });

  it("nada achado ou a IA falhando: na mensagem, o aviso fica com o texto; na foto, volta para o Novo com o aviso", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true, images: true };
    const notices = [];
    app._showToast = (m) => notices.push(m);
    app._openKindForm({ kind: "remedio" });
    app._openImport("text", { tipo: "remedio" }, true);
    app.api.extract = async () => ({ item: null });
    app._setForm({ text: "bom dia" });
    app._readText();
    await until(() => !!app._form.error);
    assert.equal(app._form.error, "Não encontrei um remédio nessa mensagem.");
    assert.equal(app._form.text, "bom dia");
    app._backToParent();
    assert.equal(app._sheet, "form", "a seta volta para o Novo");
    app._backToParent(); // sem a janela de cima, nada
    await app._importFromHere();
    app._readImages([{ data: "eA==", mime: "image/jpeg", url: "" }], false);
    await until(() => app._sheet === "form");
    assert.match(notices.at(-1), /^Não encontrei um remédio nessa foto/);
    await app._importFromHere();
    app.api.extract = async () => {
      throw new Error("A IA não respondeu");
    };
    app._readImages([{ data: "eA==", mime: "image/jpeg", url: "" }], false);
    await until(() => app._sheet === "form");
    assert.equal(notices.at(-1), "A IA não respondeu");
    assert.equal(app._form.kind, "remedio", "a janela de baixo continua");
  });

  it("o evento continua com o Trazer compromissos (sem tipo)", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true, images: true };
    app._openForm();
    assert.equal(app._importKind(), null);
    play(app, /^Colar mensagem$/);
    assert.equal(app._form.tipo, null);
    assert.ok(controls(app.render()).some((c) => /^Encontrar compromissos$/.test(c.text)));
  });
});
