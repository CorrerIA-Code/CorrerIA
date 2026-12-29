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
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { click, controls, fire, render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const ABRE = "/app/a1b2c3d4_memoria/folha/";

async function novoApp(app0 = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { folhas_on: true, away: null, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app.avisos = [];
  app._showToast = (frase, acao) => app.avisos.push([frase, acao]);
  app.abertas = [];
  app.env = { openInHA: (p) => app.abertas.push(p) };
  // o que a janela faz sozinha ao desenhar: ler onde o MemorIA abre
  app._folhasVe();
  await espera(150);
  app.pediu = [];
  for (const nome of ["createEvent", "updateEvent", "folhaGuarda"]) {
    const era = app.api[nome].bind(app.api);
    app.api[nome] = (...a) => (app.pediu.push([nome, ...a]), era(...a));
  }
  app.do = (kind, ok = () => true) => {
    const ix = app._ix();
    return { rotina: ix.routines, manutencao: ix.maint, remedio: ix.meds }[kind].find((x) => x.uid && !x.taken && !x.done && ok(x));
  };
  app.escolhe = async (x, folha) => {
    await app.api.folhaGuarda(x.cal, x.uid, folha);
    await espera(130);
    app.pediu.length = 0;
    return x;
  };
  app.ficha = (x) => {
    app._openIndexItem(x);
    return app._form.ev;
  };
  app.salvou = async () => {
    const n = app.avisos.length;
    await app._saveKindForm();
    for (let i = 0; i < 60 && app.avisos.length === n; i++) await espera(20);
    return app.avisos.at(-1)[0];
  };
  return app;
}
const botao = (v) => controls(v).filter((c) => /^Como se faz: /.test(c.aria));
const PLANTAS = { id: "f2", titulo: "Regar as plantas da varanda" };

describe("Como se faz", () => {
  it("a chave no cartão MemorIA, desligada de início e com os trechos ligados ou não; sem ela, nada", async () => {
    const app = await novoApp({ folhas_on: null, memoria_on: null });
    assert.equal(app._folhasViu, undefined, "desligado, o MemorIA não é perguntado");
    await app._loadFolhas();
    const mudou = [];
    app._saveAppPrefs = (p) => mudou.push(p);
    const cartao = () => app._renderMemoriaSettings();
    assert.match(text(cartao()), /Trechos no Agora .* Como se faz Na rotina, na manutenção e no remédio, escolha a folha que explica o passo a passo\. Um toque abre a folha na hora de fazer\.$/);
    fire(cartao(), "Como se faz", "change", { target: { checked: true } });
    fire(cartao(), "Como se faz", "change", { target: { checked: false } });
    assert.deepEqual(mudou, [{ folhas_on: true }, { folhas_on: null }]);
    app._folhas = { tem: false, abre: null };
    assert.match(text(cartao()), /Instale ou atualize o MemorIA \(1\.140\.0 ou mais novo\)\.$/);
    const r = app.do("rotina");
    app.api.folhasDe = { [`${r.cal}|${r.uid}`]: PLANTAS };
    app._folhas = { tem: true, abre: ABRE };
    app.api._pushHome();
    await espera(110);
    assert.deepEqual([app._folhaDe(r), app._renderComoLinha(r), botao(app._choreRow(r)).length], [null, nothing, 0]);
    app._openKindForm({ ev: app.ficha(r) });
    assert.equal(app._renderFolhaForm(app._form), nothing);
  });
  it("o botão nas linhas do Agora, na ficha e na Tela cheia: abre a folha, e só", async () => {
    const app = await novoApp();
    const linhas = { rotina: (x) => app._choreRow(x), manutencao: (x) => app._renderMaintRow(x), remedio: (x) => app._renderDose(x) };
    for (const [kind, linha] of Object.entries(linhas)) {
      const x = await app.escolhe(app.do(kind), PLANTAS);
      const l = linha(x);
      assert.equal(botao(l).length, 1, kind);
      assert.match(render(l).html, /<span class="como-linha"><button type="button" class="tag como" aria-label="Como se faz: Regar as plantas da varanda"/, kind);
      let parou = 0;
      botao(l)[0].on.click({ stopPropagation: () => parou++ });
      botao(l)[0].on.keydown({ stopPropagation: () => parou++ });
      assert.deepEqual([app.abertas.splice(0), parou], [[`${ABRE}f2`], 2], kind);
      const pn = app._pnLine({ kind, ref: x, at: new Date() }, new Date());
      assert.equal(botao(pn).length, 1, `${kind}: na Tela cheia`);
      const ev = app.ficha(x);
      const [b] = botao(app._renderEventSheet());
      assert.match(b.attrs, /class="btn outline como-btn"/, `${kind}: na ficha`);
      b.on.click({ stopPropagation() {} });
      assert.deepEqual(app.abertas.splice(0), [`${ABRE}f2`]);
      assert.ok(ev.uid);
    }
    const feita = { ...app.do("rotina", (x) => app._folhaDe(x)), done: true };
    assert.equal(botao(app._choreRow(feita)).length, 0, "a feita não precisa mais");
    app._folhas = { tem: true, abre: null };
    assert.equal(app._renderComoLinha(feita), nothing, "fora do Home Assistant");
  });
  it("o campo: a lista do MemorIA, a procura, o Ver mais, a escolhida e o X", async () => {
    const app = await novoApp();
    app._openKindForm({ ev: app.ficha(app.do("rotina")) });
    const campo = () => app._renderFolhaForm(app._form);
    assert.match(text(campo()), /^Como se faz Lendo as folhas…$/);
    await espera(200);
    assert.match(text(campo()), /^Como se faz Limpar o filtro do ar Casa .* Arrumar o quarto Crianças Ver mais \(2\)$/);
    click(campo(), "Ver mais (2)");
    assert.match(text(campo()), /Limpar a geladeira por dentro Cozinha$/);
    fire(campo(), "Procurar folha", "input", { target: { value: "varanda" } });
    assert.match(text(campo()), /^Como se faz Regar as plantas da varanda Casa$/);
    click(campo(), /^Regar as plantas da varanda/);
    assert.match(text(campo()), /^Como se faz Regar as plantas da varanda Folha do MemorIA$/);
    assert.deepEqual(app._folhaDoForm(app._form), { folha: PLANTAS });
    click(campo(), "Tirar Regar as plantas da varanda");
    assert.deepEqual([app._form.folha, app._folhaDoForm(app._form)], [null, {}]);
    for (const kind of ["conta", "evento"]) assert.equal(app._renderFolhaForm({ kind, mode: "add" }), nothing);
    assert.equal(app._renderFolhaForm({ kind: "rotina", mode: "edit", uid: "" }), nothing);
  });
  it("só a folha mudou: grava sem mexer na agenda; com outra mudança, vai junto; o X tira", async () => {
    const app = await novoApp();
    const x = app.do("rotina");
    app._openKindForm({ ev: app.ficha(x) });
    assert.equal(app._soFolha(app._form), false, "sem mudança nenhuma");
    app._setForm({ folha: PLANTAS });
    assert.equal(app._soFolha(app._form), true);
    assert.equal(await app.salvou(), "Rotina salva");
    assert.deepEqual(app.pediu.splice(0), [["folhaGuarda", x.cal, x.uid, PLANTAS]]);
    await espera(130);
    assert.deepEqual(app._folhaDe(x), PLANTAS);

    app._openKindForm({ ev: app.ficha(x) });
    assert.deepEqual([app._form.folha, app._form.folhaEra], [PLANTAS, PLANTAS]);
    app._setForm({ folha: null, notes: "devagar" });
    assert.deepEqual([app._soFolha(app._form), app._folhaDoForm(app._form)], [false, { folha: null }]);
    app._setForm({ notes: app._form.raw && app._form.notes === "devagar" ? "" : app._form.notes });
    assert.equal(await app.salvou(), "Rotina salva");
    assert.deepEqual(app.pediu.splice(0), [["folhaGuarda", x.cal, x.uid, null]]);
    await espera(130);
    assert.equal(app._folhaDe(x), null);
  });
  it("sem conseguir gravar, a janela fica aberta com a frase; no remédio, o Tenho em casa vai junto", async () => {
    const app = await novoApp({ estoque_on: true });
    const x = app.do("remedio");
    app._openKindForm({ ev: app.ficha(x) });
    app._setForm({ folha: { id: "f5", titulo: "Dar o remédio da Mimi" }, tem: "12" });
    assert.equal(app._soFolha(app._form), true);
    const guarda = app.api.folhaGuarda;
    app.api.folhaGuarda = async () => Promise.reject(new Error("Sem resposta."));
    assert.match(await app.salvou(), /^Não consegui salvar/);
    assert.deepEqual([app._sheet, app._form.saving], ["form", false]);
    app.api.folhaGuarda = guarda;
    const estoque = [];
    app.api.estoqueSave = async (e) => estoque.push(e);
    assert.equal(await app.salvou(), "Remédio salvo");
    assert.deepEqual([app.pediu.map((p) => p[0]), estoque.length], [["folhaGuarda"], 1]);
  });
  it("um novo já com a folha, e o Duplicar traz a do outro; «só este dia» manda a folha", async () => {
    const app = await novoApp();
    app._openKindForm({ kind: "rotina" });
    app._setForm({ title: "Arrumar a sala", folha: PLANTAS });
    await app.salvou();
    assert.deepEqual(app.pediu.filter((p) => p[0] === "createEvent").map((p) => p[3].folha), [PLANTAS]);
    app.pediu.length = 0;
    await espera(130);
    const x = app.do("rotina", (r) => r.summary === "Arrumar a sala");
    app._openKindForm({ ev: app.ficha(x), copy: true });
    assert.deepEqual([app._form.mode, app._form.folha], ["add", PLANTAS]);
    const ev = app.ficha(x);
    Object.assign(app, { _sheet: "scope", _form: { action: "edit", kind: "rotina", cal: ev.cal, uid: ev.uid, rid: ev.rid, raw: ev.raw, event: { ...ev.raw }, folha: null, folhaEra: PLANTAS } });
    await app._applyScope("future");
    assert.equal(app.pediu.find((p) => p[0] === "updateEvent")[4].folha, null);
  });
  it("onde o MemorIA abre é perguntado uma vez, e de novo ao voltar para o app; ao editar, a lista vem nova", async () => {
    const app = await novoApp();
    const pediu = [];
    app.api.folhas = async (lista) => (pediu.push(lista), { tem: true, abre: ABRE, erro: "", ...(lista ? { folhas: [] } : {}) });
    app._folhasVe();
    assert.deepEqual(pediu, []);
    document.visibilityState = "visible";
    app._onVisible();
    await espera(5);
    assert.deepEqual(pediu, [false]);
    await app._loadFolhas(true);
    app._openKindForm({ kind: "remedio" });
    await espera(5);
    assert.deepEqual(pediu, [false, true, true]);
    assert.match(text(app._renderFolhaForm(app._form)), /Nenhuma folha no MemorIA\. Escreva lá o passo a passo e escolha a folha aqui\.$/);
    app.api.folhas = async () => Promise.reject(new Error("caiu"));
    await app._loadFolhas(true);
    assert.match(text(app._renderFolhaForm(app._form)), /O MemorIA não respondeu\. Confira se ele está ligado\. Tentar de novo$/);
  });
});
