// CronologIA: nas janelas de adicionar (o evento, os cadastros e a tarefa), o Adicionar e abrir outro adiciona e deixa a mesma janela aberta, limpa:
// o mesmo calendário e o mesmo dia (o evento), o mesmo tipo e calendário (os cadastros), a mesma lista e o mesmo dia (a tarefa). Sem fechar, nenhuma
// entrada nova no histórico. Editando, e na janela aberta por outro app, não. No app inteiro, com a MockApi da prévia; tudo inventado.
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
const { text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  const notices = [];
  app._showToast = (t) => notices.push(t);
  const createdList = [];
  const orig = app.api.createEvent.bind(app.api);
  app.api.createEvent = async (cal, ev) => (createdList.push([cal, ev.summary]), orig(cal, ev));
  let inputs = 0;
  const push = history.pushState;
  history.pushState = (...a) => ((inputs++), push.apply(history, a));
  return { app, avisos: notices, criados: createdList, inputs: () => inputs };
}

describe("1.187.0: Adicionar e abrir outro", () => {
  it("o evento: adiciona e a janela fica, limpa, no mesmo calendário e no mesmo dia, sem entrada nova no histórico", async () => {
    const { app, avisos: notices, criados: createdList, inputs } = await open();
    app._openForm({ date: new Date(2026, 11, 20) });
    await waits(0);
    const cal = app._form.cal, n = inputs();
    assert.match(text(app._renderFormSheet()), /Adicionar e abrir outro Adicionar$/);
    app._setForm({ title: "Feira de bairro" });
    await app._saveForm(true);
    assert.deepEqual(createdList, [[cal, "Feira de bairro"]]);
    assert.deepEqual([app._sheet, app._form.mode, app._form.title, app._form.cal, app._form.date], ["form", "add", "", cal, "2026-12-20"]);
    assert.equal(inputs(), n, "a janela não fechou: nenhuma entrada nova");
    assert.equal(notices.at(-1), "Adicionado. Pode adicionar o próximo.");
  });

  it("os cadastros: o mesmo tipo e o mesmo calendário", async () => {
    const { app, avisos: notices, criados: createdList } = await open();
    app._openKindForm({ kind: "rotina" });
    await waits(0);
    const other = app._writable().find((c) => c.id !== app._form.cal);
    if (other) app._setForm({ cal: other.id });
    const cal = app._form.cal;
    app._setForm({ title: "Regar as plantas" });
    await app._saveKindForm(true);
    assert.equal(createdList.length >= 1 && createdList[0][1].startsWith("Regar as plantas"), true, JSON.stringify(createdList));
    assert.deepEqual([app._sheet, app._form.kind, app._form.title, app._form.cal], ["form", "rotina", "", cal]);
    assert.equal(app._hasChanged(), false, "a janela nova sem mudança: fecha sem perguntar");
    assert.equal(notices.at(-1), "Adicionado. Pode adicionar o próximo.");
  });

  it("editando e no Duplicar, sem o botão; 1.188.0: na janela aberta por outro app, com ele", async () => {
    const { app } = await open();
    app._openForm({});
    await waits(0);
    app._form = { ...app._form, mode: "edit" };
    assert.doesNotMatch(text(app._renderFormSheet()), /abrir outro/);
    app._form = { ...app._form, mode: "add" };
    app._dialog = { tipo: "evento" };
    assert.match(text(app._renderFormSheet()), /Adicionar e abrir outro Adicionar$/);
    app._form = { ...app._form, dup: true };
    assert.doesNotMatch(text(app._renderFormSheet()), /abrir outro/, "o Duplicar cria, mas sem o abrir outro");
    app._dialog = null;
    app._openKindForm({ kind: "rotina" });
    await waits(0);
    assert.match(text(app._renderKindForm()), /Adicionar e abrir outro Adicionar$/);
    app._dialog = { tipo: "rotina" };
    assert.match(text(app._renderKindForm()), /Adicionar e abrir outro Adicionar$/);
    app._form = { ...app._form, dup: true };
    assert.doesNotMatch(text(app._renderKindForm()), /abrir outro/);
    app._dialog = null;
    // a tarefa: o mesmo botão, fora da janela de outro app
    const { readFileSync } = await import("node:fs");
    const tasks = readFileSync(new URL("../../frontend/src/screens/routines/tasks.js", import.meta.url), "utf8");
    assert.match(tasks, /\$\{html`<button class="btn outline other" \?disabled=\$\{f\.saving \|\| !l\} @click=\$\{\(\) => this\._saveTodoForm\(true\)\}>/);
  });
});

describe("1.188.0: Adicionar e abrir outro também no Duplicar (não), na Nova pessoa, no Novo demérito e na janela do CorrerIA", () => {
  it("o Duplicar de um evento e de um cadastro abre com o dup, sem o botão", async () => {
    const { app } = await open();
    const ev = { uid: "u1", cal: app._writable()[0].id, summary: "Feira de bairro", start: new Date(2026, 11, 20, 9), end: new Date(2026, 11, 20, 10), allDay: false };
    app._openForm({ ev, copy: true });
    await waits(0);
    assert.deepEqual([app._form.mode, app._form.dup], ["add", true]);
    assert.doesNotMatch(text(app._renderFormSheet()), /abrir outro/);
  });

  it("a Nova pessoa: adiciona e a janela fica, limpa, com o mesmo tipo", async () => {
    const { app, avisos: notices } = await open();
    app._openPerson();
    await waits(0);
    assert.match(text(app._renderPersonSheet()), /Adicionar e abrir outro Adicionar$/);
    app._setForm({ name: "Mimi", pet: true });
    await app._savePerson(true);
    assert.deepEqual((app._app("people", null) || {}).Mimi, { pet: true, cor: "turquesa" }, "a Mimi na lista, como pet, com a cor menos usada (1.213.0)");
    assert.deepEqual([app._sheet, app._form.name, app._form.pet], ["pessoa", "", true]);
    assert.equal(notices.at(-1), "Adicionado. Pode adicionar o próximo.");
  });

  it("o Novo demérito: adiciona e a janela fica, limpa, com os mesmos pontos; editando, sem o botão", async () => {
    const { app, avisos: notices } = await open();
    app._openDemeritForm();
    await waits(0);
    assert.match(text(app._renderDemeritSheet()), /Adicionar e abrir outro Adicionar$/);
    app._setForm({ title: "Deixar a toalha no chão", points: 3 });
    await app._saveDemeritForm(true);
    assert.ok(app._demerits().some((d) => d.title === "Deixar a toalha no chão"));
    assert.deepEqual([app._sheet, app._form.title, app._form.points, app._form.mode], ["demerit", "", 3, "add"]);
    assert.equal(notices.at(-1), "Adicionado. Pode adicionar o próximo.");
    app._openDemeritForm(app._demerits()[0]);
    await waits(0);
    assert.doesNotMatch(text(app._renderDemeritSheet()), /abrir outro/);
  });

  it("na janela do CorrerIA, cada um adicionado avisa o adicionado com o nome, e a janela fica", async () => {
    const { app } = await open();
    const spokenList = [];
    app._tellDialog = (action, extra) => spokenList.push([action, extra]);
    app._dialog = { tipo: "evento" };
    app._openForm({ date: new Date(2026, 11, 21) });
    await waits(0);
    app._setForm({ title: "Aula de violão" });
    await app._saveForm(true);
    assert.deepEqual(spokenList, [["adicionado", { nome: "Aula de violão" }]]);
    assert.equal(app._sheet, "form");
    app._dialog = null;
  });
});

