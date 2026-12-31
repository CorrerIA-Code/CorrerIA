// CronologIA 1.236.0: a Etiqueta de encostar no Opções da rotina e do remédio e o Levar para o médico. Tudo inventado (a prévia).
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
const { render, click, text, noSite } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { Api } = await import("../../frontend/src/api/api.js");
const { tagOfThe } = await import("../../rootfs/app/services/touch-tag.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  return app;
}
const row = (app) => app._renderTag(app._form);
const spoken = (app) => text(row(app));
/** Uma leitura que a gente responde: ler() devolve a promessa; chega(r) a cumpre. */
const reader = (app) => {
  const l = { pedidos: [], parou: [] };
  app.api.readLabel = (request) => (l.pedidos.push(request), new Promise((ok, no) => Object.assign(l, { chega: ok, cai: no })));
  app.api.stopTag = async (request) => l.parou.push(request);
  return l;
};
/** Um remédio ou uma rotina da casa da prévia, aberto no Editar. */
const edits = (app, kind) => {
  const cat = app._ix().catalog.find((c) => c.kind === kind && !c.off);
  const raw = app.api.model.calendars[cat.cal].events.find((e) => e.uid === cat.uid) || app.api.model.calendars[cat.cal].events.find((e) => e.summary === cat.title);
  app._openKindForm({ ev: toEvent(cat.cal, raw) });
  return { raw, cal: cat.cal };
};

describe("a Etiqueta de encostar", () => {
  it("no Adicionar: Ler agora, Cancelar, ligada e Tirar; vai junto ao salvar", async () => {
    const app = await newApp();
    const l = reader(app);
    app._openKindForm({ kind: "rotina" });
    app._setForm({ title: "Molhar a horta" });
    assert.match(spoken(app), /para marcar Feito\. Ler agora$/);
    click(row(app), "Ler agora");
    assert.match(spoken(app), /Encoste o celular na etiqueta\..*Cancelar$/);
    click(row(app), "Cancelar");
    assert.deepEqual([l.parou, /Ler agora$/.test(spoken(app))], [l.pedidos, true]);
    l.chega({});
    await waits(0);
    assert.equal(app._toast, null, "quem cancelou não ouve mais nada");
    click(row(app), "Ler agora");
    assert.notEqual(l.pedidos[0], l.pedidos[1]);
    l.chega({ tag: "t1", de: "Dipirona" });
    await waits(5);
    assert.equal(app._toast.text, "Etiqueta ligada; antes era de Dipirona");
    assert.match(spoken(app), /marca Feito em nome de quem encostou\. Tirar$/);
    let wasDone;
    app.api.createEvent = async (cal, ev, extra) => (wasDone = extra);
    await app._saveKindForm();
    assert.equal(wasDone.etiqueta, "t1");
  });
  it("no Editar vale na hora; o Tirar tem Desfazer; ninguém encostou e a falha são ditos", async () => {
    const app = await newApp();
    const { raw } = edits(app, "remedio");
    const l = reader(app);
    assert.match(spoken(app), /para marcar a dose\. Ler agora$/);
    click(row(app), "Ler agora");
    l.chega({ tag: "t7" });
    await waits(30);
    assert.deepEqual(app.api.etiquetas, { [tagOfThe(raw)]: "t7" });
    assert.deepEqual([app._toast.text, app._toast.action], ["Etiqueta ligada", null]);
    assert.match(spoken(app), /marca a dose em nome de quem encostou\. Tirar$/);
    assert.equal(app._hasChanged(), false, "não pergunta ao fechar: já está guardada");
    click(row(app), "Tirar");
    await waits(30);
    assert.deepEqual([app.api.etiquetas, app._toast.text], [{}, "Etiqueta tirada"]);
    app._toast.action.run();
    await waits(30);
    assert.deepEqual(Object.values(app.api.etiquetas), ["t7"]);
    app.api.storeTag = async () => Promise.reject(new Error("sem rede"));
    click(row(app), "Tirar");
    await waits(5);
    assert.match(app._toast.text, /^Não consegui guardar a etiqueta/);
  });
  it("no site: sem o Home Assistant, num navegador, diz que precisa do aplicativo; só com os aparelhos dele, quem fez é o do item", async (t) => {
    const app = await newApp();
    const { raw, cal } = edits(app, "remedio");
    await app.api.storeTag(cal, raw.uid, "t7");
    await waits(30);
    const s = { base: "site" };
    t.after(noSite(s));
    assert.match(spoken(app), /marca a dose em nome de quem encostou\. Tirar$/);
    assert.match(text(app._renderStockForm(app._form)), /^Opções · .*com etiqueta/);
    await app.api.storeTag(cal, raw.uid, "");
    await waits(30);
    assert.match(spoken(app), /^Etiqueta de encostar Encostar o celular numa etiqueta NFC marca a dose\. Para usar, abra no aplicativo CorrerIA do Android\.$/);
    await app.api.storeTag(cal, raw.uid, "t7");
    await waits(30);
    s.aparelhos = true;
    assert.match(spoken(app), /marca a dose em nome de quem toma\. Tirar$/);
    app._closeSheet();
    app._openKindForm({ kind: "rotina" });
    assert.match(text(app._renderKindForm()), /Opções Pular feriados .*Etiqueta de encostar .*Aparelho /);
    s.aparelhos = false;
    assert.match(text(app._renderKindForm()), /Opções Pular feriados No feriado nacional, não fica pendente nem atrasada\./);
    assert.match(text(app._renderKindForm()), /marca Feito\. Para usar, abra no aplicativo CorrerIA do Android\./);
    assert.doesNotMatch(text(app._renderKindForm()), /Aparelho /);
    app._saveAppPrefs({ feriados: false });
    await waits(0);
    assert.match(text(app._renderKindForm()), /Opções Etiqueta de encostar/);
  });
  it("no aplicativo do Android: ele lê e grava, sem passar pelo Home Assistant; diz de quem era, pergunta antes de gravar por cima e para ao fechar", async (t) => {
    const app = await newApp();
    const { raw } = edits(app, "remedio");
    const asked = [];
    let answer;
    window.CorreriaNfc = { read: (d) => (asked.push(d), new Promise((ok) => (answer = (r) => (ok(r), waits(30))))), cancel: () => asked.push("cancel"), openSettings: () => asked.push("settings") };
    t.after(noSite({ base: "site" }));
    t.after(() => delete window.CorreriaNfc);
    const l = reader(app);
    assert.match(spoken(app), /Encoste o celular numa etiqueta NFC para marcar a dose\. Ler agora$/);
    click(row(app), "Ler agora");
    assert.match(spoken(app), /Encoste o celular na etiqueta e segure um instante\. Cancelar$/);
    await answer({ estado: "outra" });
    assert.match(spoken(app), /já tem outra coisa gravada\..* Gravar por cima Cancelar$/);
    click(row(app), "Gravar por cima");
    assert.deepEqual(asked, [{ known: [], replace: false }, { known: [], replace: true }]);
    await answer({ codigo: "etiqueta-de-teste-000a" });
    assert.deepEqual([app.api.etiquetas, app._toast.text], [{ [tagOfThe(raw)]: "etiqueta-de-teste-000a" }, "Etiqueta ligada"]);
    assert.match(spoken(app), /em nome de quem encostou\. Tirar$/);
    app._closeSheet();

    app._openKindForm({ kind: "rotina" });
    app._setForm({ title: "Molhar a horta" });
    click(row(app), "Ler agora");
    assert.deepEqual(asked.at(-1).known, ["etiqueta-de-teste-000a"]);
    await answer({ codigo: "etiqueta-de-teste-000a" });
    assert.equal(app._toast.text, `Etiqueta ligada; antes era de ${raw.summary}`);
    app._setForm({ etiqueta: "" });
    click(row(app), "Ler agora");
    await answer({ erro: "A etiqueta saiu antes da hora." });
    assert.equal(app._toast.text, "A etiqueta saiu antes da hora.");
    click(row(app), "Ler agora");
    await answer({});
    assert.equal(app._toast.text, "Nenhuma etiqueta encostada em 1 minuto");
    click(row(app), "Ler agora");
    app._closeSheet();
    assert.equal(asked.at(-1), "cancel", "fechar a janela para a leitura");
    await answer({ codigo: "etiqueta-de-teste-000b" });
    assert.deepEqual([app._etq, Object.values(app.api.etiquetas), l.pedidos], [null, ["etiqueta-de-teste-000a"], []], "o que chega depois não liga nada");
  });
  it("sem ninguém encostar, e com a conexão que caiu no meio", async () => {
    const app = await newApp();
    app._openKindForm({ kind: "remedio" });
    const l = reader(app);
    click(row(app), "Ler agora");
    l.cai(new Error("caiu"));
    await waits(1050);
    assert.deepEqual([l.pedidos.length, l.pedidos[0] === l.pedidos[1]], [2, true], "o mesmo pedido, de novo");
    l.chega({});
    await waits(5);
    assert.equal(app._toast.text, "Nenhuma etiqueta encostada em 1 minuto");
    click(row(app), "Ler agora");
    app._etq.ate = 0;
    l.cai(new Error("sem rede"));
    await waits(5);
    assert.match(app._toast.text, /^Não consegui ler a etiqueta/);
    click(row(app), "Ler agora");
    app._closeSheet();
    assert.equal(l.parou.length, 1, "fechar a janela para a leitura");
  });
});

describe("a Etiqueta de encostar e o Voltar do celular", () => {
  /** O Voltar: o navegador tira a entrada da janela e avisa o app. */
  const back = (app) => {
    history.state = {};
    app._onPopState();
  };
  it("para a leitura, como o X; o remédio aberto depois não recebe a etiqueta", async () => {
    const app = await newApp();
    edits(app, "remedio");
    const l = reader(app);
    click(row(app), "Ler agora");
    back(app);
    assert.deepEqual([app._sheet, app._etq, l.parou], [null, null, l.pedidos]);
    app._openKindForm({ kind: "rotina" });
    l.chega({ tag: "t7" });
    await waits(30);
    assert.deepEqual([Object.values(app.api.etiquetas || {}), app._form.etiqueta], [[], ""]);
  });
  it("com outra janela por cima, a etiqueta não vai para ela", async () => {
    const app = await newApp();
    app._openKindForm({ kind: "rotina" });
    const l = reader(app);
    click(row(app), "Ler agora");
    app._openSubSheet("aparelho", { modo: "marca", id: "" });
    l.chega({ tag: "t7" });
    await waits(5);
    assert.equal("etiqueta" in app._form, false);
  });
  it("os anexos são lidos de novo na próxima janela, como no X", async () => {
    const app = await newApp();
    edits(app, "remedio");
    app._anxSt = { chave: "x", lista: [] };
    back(app);
    assert.equal(app._anxSt, null);
  });
});

describe("Levar para o médico", () => {
  const dialog = (app) => app._renderPageSheet();
  const file = (name, mime = "application/pdf") => ({ hash: "h", id: name, nome: name, mime, tamanho: 2048, em: "2026-12-01T10:00:00.000Z", rotulo: "receita" });
  it("o botão fica nos Remédios; a pessoa, o período com Outro, as receitas e o PDF", async () => {
    const app = await newApp();
    app.api.medicalSheet = async () => ({ pessoas: [{ nome: "Ana", receitas: [file("receita.pdf"), file("foto.jpg", "image/jpeg")] }, { nome: "Mimi", receitas: [] }], fora: ["Casa"] });
    const requests = [];
    app.api.sheetPdfUrl = (q) => (requests.push(q), "http://x/folha.pdf");
    click(app._renderSheetButton(), "Levar para o médico");
    assert.equal(app._sheet, "medico");
    assert.match(text(dialog(app)), /Lendo…/);
    await waits(5);
    assert.match(text(dialog(app)), /Falta o que está em Casa: o calendário não respondeu\./);
    assert.equal(requests.length, 0, "sem pessoa, sem PDF");
    click(dialog(app), /Ana$/);
    assert.match(text(dialog(app)), /receita\.pdf PDF · 2 KB · 01\/12\/2026 Baixar foto\.jpg JPG/);
    assert.deepEqual([requests.at(-1).quem, requests.at(-1).dias], ["Ana", 30]);
    click(dialog(app), "1 ano");
    dialog(app);
    assert.equal(requests.at(-1).dias, 365);
    click(dialog(app), "Outro");
    dialog(app);
    assert.equal(requests.at(-1).dias, 42, "6 semanas");
    const before = requests.length;
    app._setForm({ outro: { n: "600", unit: "semanas" } });
    dialog(app);
    assert.equal(requests.length, before, "mais de 10 anos: sem PDF");
    assert.match(render(dialog(app)).html, /<button[^>]*disabled[^>]*>(?:<svg.*?<\/svg>)?Baixar PDF/s);
    click(dialog(app), /Mimi$/);
    assert.doesNotMatch(text(dialog(app)), /Receitas/);
  });
  it("uma pessoa só já vem marcada; ninguém com remédio; e o erro com o Tentar de novo", async () => {
    const app = await newApp();
    app.api.medicalSheet = async () => ({ pessoas: [{ nome: "Ana", receitas: [] }], fora: [] });
    app._openDoctorSheet();
    await waits(5);
    assert.equal(app._form.quem, "Ana");
    app.api.medicalSheet = async () => ({ pessoas: [], fora: [] });
    app._openDoctorSheet();
    await waits(5);
    assert.match(text(dialog(app)), /Nenhum remédio no último ano\./);
    app.api.medicalSheet = async () => Promise.reject(new Error("Sem resposta do Home Assistant"));
    app._openDoctorSheet();
    await waits(5);
    assert.match(text(dialog(app)), /Sem resposta do Home Assistant/);
    app.api.medicalSheet = async () => ({ pessoas: [{ nome: "Ana", receitas: [] }], fora: [] });
    click(dialog(app), "Tentar de novo");
    await waits(5);
    assert.match(text(dialog(app)), /Quem A Ana Período/);
  });
  it("os pedidos ao servidor", async () => {
    const api = Object.create(Api.prototype);
    const trips = [];
    api.conn = { sendMessagePromise: async (m) => trips.push(m) };
    await api.readLabel("abc123");
    await api.stopTag("abc123");
    await api.storeTag("calendar.casa", "u1", "t1");
    await api.createEvent("calendar.casa", {}, { etiqueta: "t1" });
    await api.createEvent("calendar.casa", {}, { etiqueta: "" });
    assert.deepEqual(trips.map((m) => [m.type.split("/").slice(-1)[0], m.etiqueta]), [["ler", undefined], ["parar", undefined], ["guardar", "t1"], ["create", "t1"], ["create", undefined]]);
    assert.equal(api.sheetPdfUrl({ quem: "Ana Júlia", dias: 60, cor: "#62B5FF" }), "http://localhost:8099/api/folha-medica.pdf?quem=Ana+J%C3%BAlia&dias=60&cor=%2362B5FF");
    const was = globalThis.fetch;
    globalThis.fetch = async () => ({ ok: true, json: async () => ({ pessoas: [] }) });
    assert.deepEqual(await api.medicalSheet(), { pessoas: [] });
    globalThis.fetch = async () => ({ ok: false, status: 502, json: async () => Promise.reject(new Error()) });
    await assert.rejects(api.medicalSheet(), /Erro 502/);
    globalThis.fetch = was;
  });
});
