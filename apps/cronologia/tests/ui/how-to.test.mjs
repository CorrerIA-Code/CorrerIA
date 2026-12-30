// CronologIA: Como se faz, na tela: a chave no cartão MemorIA, o campo da janela, o botão nas linhas do Agora, na ficha e na Tela cheia, e o Salvar
// que não mexe na agenda quando só a folha mudou. Tudo inventado (a prévia).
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
const { click, controls, fire, render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const OPENS = "/app/a1b2c3d4_memoria/folha/";

async function newApp(app0 = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { folhas_on: true, away: null, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, action) => app.avisos.push([sentence, action]);
  app.abertas = [];
  app.env = { openInHA: (p) => app.abertas.push(p) };
  // o que a janela faz sozinha ao desenhar: ler onde o MemorIA abre
  app._sheetsSee();
  await waits(150);
  app.pediu = [];
  for (const name of ["createEvent", "updateEvent", "folhaGuarda"]) {
    const was = app.api[name].bind(app.api);
    app.api[name] = (...a) => (app.pediu.push([name, ...a]), was(...a));
  }
  app.do = (kind, ok = () => true) => {
    const ix = app._ix();
    return { rotina: ix.routines, manutencao: ix.maint, remedio: ix.meds }[kind].find((x) => x.uid && !x.taken && !x.done && ok(x));
  };
  app.escolhe = async (x, sheet) => {
    await app.api.folhaGuarda(x.cal, x.uid, sheet);
    await waits(130);
    app.pediu.length = 0;
    return x;
  };
  app.infoCard = (x) => {
    app._openIndexItem(x);
    return app._form.ev;
  };
  app.salvou = async () => {
    const n = app.avisos.length;
    await app._saveKindForm();
    for (let i = 0; i < 60 && app.avisos.length === n; i++) await waits(20);
    return app.avisos.at(-1)[0];
  };
  return app;
}
const button = (v) => controls(v).filter((c) => /^Como se faz: /.test(c.aria));
const PLANTS = { id: "f2", titulo: "Regar as plantas da varanda" };

describe("Como se faz", () => {
  it("a chave no cartão MemorIA, desligada de início e com os trechos ligados ou não; sem ela, nada", async () => {
    const app = await newApp({ folhas_on: null, memoria_on: null });
    assert.equal(app._folhasViu, undefined, "desligado, o MemorIA não é perguntado");
    await app._loadSheets();
    const changed = [];
    app._saveAppPrefs = (p) => changed.push(p);
    const card = () => app._renderMemorySettings();
    assert.match(text(card()), /Trechos no Agora .* Como se faz Na rotina, na manutenção e no remédio, escolha a folha que explica o passo a passo\. Um toque abre a folha na hora de fazer\.$/);
    fire(card(), "Como se faz", "change", { target: { checked: true } });
    fire(card(), "Como se faz", "change", { target: { checked: false } });
    assert.deepEqual(changed, [{ folhas_on: true }, { folhas_on: null }]);
    app._folhas = { tem: false, abre: null };
    assert.match(text(card()), /Instale ou atualize o MemorIA \(1\.140\.0 ou mais novo\)\.$/);
    const r = app.do("rotina");
    app.api.folhasDe = { [`${r.cal}|${r.uid}`]: PLANTS };
    app._folhas = { tem: true, abre: OPENS };
    app.api._pushHome();
    await waits(110);
    assert.deepEqual([app._sheetFor(r), app._renderAsRow(r), button(app._choreRow(r)).length], [null, nothing, 0]);
    app._openKindForm({ ev: app.infoCard(r) });
    assert.equal(app._renderSheetForm(app._form), nothing);
  });
  it("o botão nas linhas do Agora, na ficha e na Tela cheia: abre a folha, e só", async () => {
    const app = await newApp();
    const rows = { rotina: (x) => app._choreRow(x), manutencao: (x) => app._renderMaintRow(x), remedio: (x) => app._renderDose(x) };
    for (const [kind, row] of Object.entries(rows)) {
      const x = await app.escolhe(app.do(kind), PLANTS);
      const l = row(x);
      assert.equal(button(l).length, 1, kind);
      assert.match(render(l).html, /<span class="how-to-line"><button type="button" class="tag how-to" aria-label="Como se faz: Regar as plantas da varanda"/, kind);
      let hasStopped = 0;
      button(l)[0].on.click({ stopPropagation: () => hasStopped++ });
      button(l)[0].on.keydown({ stopPropagation: () => hasStopped++ });
      assert.deepEqual([app.abertas.splice(0), hasStopped], [[`${OPENS}f2`], 2], kind);
      const pn = app._pnLine({ kind, ref: x, at: new Date() }, new Date());
      assert.equal(button(pn).length, 1, `${kind}: na Tela cheia`);
      const ev = app.infoCard(x);
      const [b] = button(app._renderEventSheet());
      assert.match(b.attrs, /class="btn outline how-to-btn"/, `${kind}: na ficha`);
      b.on.click({ stopPropagation() {} });
      assert.deepEqual(app.abertas.splice(0), [`${OPENS}f2`]);
      assert.ok(ev.uid);
    }
    const done = { ...app.do("rotina", (x) => app._sheetFor(x)), done: true };
    assert.equal(button(app._choreRow(done)).length, 0, "a feita não precisa mais");
    app._folhas = { tem: true, abre: null };
    assert.equal(app._renderAsRow(done), nothing, "fora do Home Assistant");
  });
  it("o campo: a lista do MemorIA, a procura, o Ver mais, a escolhida e o X", async () => {
    const app = await newApp();
    app._openKindForm({ ev: app.infoCard(app.do("rotina")) });
    const field = () => app._renderSheetForm(app._form);
    assert.match(text(field()), /^Como se faz Lendo as folhas…$/);
    await waits(200);
    assert.match(text(field()), /^Como se faz Limpar o filtro do ar Casa .* Arrumar o quarto Crianças Ver mais \(2\)$/);
    click(field(), "Ver mais (2)");
    assert.match(text(field()), /Limpar a geladeira por dentro Cozinha$/);
    fire(field(), "Procurar folha", "input", { target: { value: "varanda" } });
    assert.match(text(field()), /^Como se faz Regar as plantas da varanda Casa$/);
    click(field(), /^Regar as plantas da varanda/);
    assert.match(text(field()), /^Como se faz Regar as plantas da varanda Folha do MemorIA$/);
    assert.deepEqual(app._formSheet(app._form), { folha: PLANTS });
    click(field(), "Tirar Regar as plantas da varanda");
    assert.deepEqual([app._form.folha, app._formSheet(app._form)], [null, {}]);
    for (const kind of ["conta", "evento"]) assert.equal(app._renderSheetForm({ kind, mode: "add" }), nothing);
    assert.equal(app._renderSheetForm({ kind: "rotina", mode: "edit", uid: "" }), nothing);
  });
  it("só a folha mudou: grava sem mexer na agenda; com outra mudança, vai junto; o X tira", async () => {
    const app = await newApp();
    const x = app.do("rotina");
    app._openKindForm({ ev: app.infoCard(x) });
    assert.equal(app._sheetOnly(app._form), false, "sem mudança nenhuma");
    app._setForm({ folha: PLANTS });
    assert.equal(app._sheetOnly(app._form), true);
    assert.equal(await app.salvou(), "Rotina salva");
    assert.deepEqual(app.pediu.splice(0), [["folhaGuarda", x.cal, x.uid, PLANTS]]);
    await waits(130);
    assert.deepEqual(app._sheetFor(x), PLANTS);

    app._openKindForm({ ev: app.infoCard(x) });
    assert.deepEqual([app._form.folha, app._form.folhaEra], [PLANTS, PLANTS]);
    app._setForm({ folha: null, notes: "devagar" });
    assert.deepEqual([app._sheetOnly(app._form), app._formSheet(app._form)], [false, { folha: null }]);
    app._setForm({ notes: app._form.raw && app._form.notes === "devagar" ? "" : app._form.notes });
    assert.equal(await app.salvou(), "Rotina salva");
    assert.deepEqual(app.pediu.splice(0), [["folhaGuarda", x.cal, x.uid, null]]);
    await waits(130);
    assert.equal(app._sheetFor(x), null);
  });
  it("sem conseguir gravar, a janela fica aberta com a frase; no remédio, o Tenho em casa vai junto", async () => {
    const app = await newApp({ estoque_on: true });
    const x = app.do("remedio");
    app._openKindForm({ ev: app.infoCard(x) });
    app._setForm({ folha: { id: "f5", titulo: "Dar o remédio da Mimi" }, tem: "12" });
    assert.equal(app._sheetOnly(app._form), true);
    const stashes = app.api.folhaGuarda;
    app.api.folhaGuarda = async () => Promise.reject(new Error("Sem resposta."));
    assert.match(await app.salvou(), /^Não consegui salvar/);
    assert.deepEqual([app._sheet, app._form.saving], ["form", false]);
    app.api.folhaGuarda = stashes;
    const stock = [];
    app.api.estoqueSave = async (e) => stock.push(e);
    assert.equal(await app.salvou(), "Remédio salvo");
    assert.deepEqual([app.pediu.map((p) => p[0]), stock.length], [["folhaGuarda"], 1]);
  });
  it("um novo já com a folha, e o Duplicar traz a do outro; «só este dia» manda a folha", async () => {
    const app = await newApp();
    app._openKindForm({ kind: "rotina" });
    app._setForm({ title: "Arrumar a sala", folha: PLANTS });
    await app.salvou();
    assert.deepEqual(app.pediu.filter((p) => p[0] === "createEvent").map((p) => p[3].folha), [PLANTS]);
    app.pediu.length = 0;
    await waits(130);
    const x = app.do("rotina", (r) => r.summary === "Arrumar a sala");
    app._openKindForm({ ev: app.infoCard(x), copy: true });
    assert.deepEqual([app._form.mode, app._form.folha], ["add", PLANTS]);
    const ev = app.infoCard(x);
    Object.assign(app, { _sheet: "scope", _form: { action: "edit", kind: "rotina", cal: ev.cal, uid: ev.uid, rid: ev.rid, raw: ev.raw, event: { ...ev.raw }, folha: null, folhaEra: PLANTS } });
    await app._applyScope("future");
    assert.equal(app.pediu.find((p) => p[0] === "updateEvent")[4].folha, null);
  });
  it("onde o MemorIA abre é perguntado uma vez, e de novo ao voltar para o app; ao editar, a lista vem nova", async () => {
    const app = await newApp();
    const asked = [];
    app.api.folhas = async (itemList) => (asked.push(itemList), { tem: true, abre: OPENS, erro: "", ...(itemList ? { folhas: [] } : {}) });
    app._sheetsSee();
    assert.deepEqual(asked, []);
    document.visibilityState = "visible";
    app._onVisible();
    await waits(5);
    assert.deepEqual(asked, [false]);
    await app._loadSheets(true);
    app._openKindForm({ kind: "remedio" });
    await waits(5);
    assert.deepEqual(asked, [false, true, true]);
    assert.match(text(app._renderSheetForm(app._form)), /Nenhuma folha no MemorIA\. Escreva lá o passo a passo e escolha a folha aqui\.$/);
    app.api.folhas = async () => Promise.reject(new Error("caiu"));
    await app._loadSheets(true);
    assert.match(text(app._renderSheetForm(app._form)), /O MemorIA não respondeu\. Confira se ele está ligado\. Tentar de novo$/);
  });
});
