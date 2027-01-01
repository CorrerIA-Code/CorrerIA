// tests/ui: «Quanto resta do remédio» na tela (stock-ui.js): o Tenho em casa do cadastro, a ficha, o Comprei mais e os Remédios acabando do Agora,
// no app inteiro com a MockApi da prévia, e as Informações médicas quando o nome ou quem toma muda. A casa é a inventada (Aurora, Davi e Mimi).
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
const { remainingText, quantityOnly } = await import("../../frontend/src/screens/routines/stock-ui.js");
const { nowAttention } = await import("../../frontend/src/screens/routines/labels.js");
const { numberOf } = await import("../../rootfs/app/services/medicine-stock.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const t = (v) => text(v).replace(/\s+/g, " ").trim();
const OMEGA = { nome: "Ômega 3", quem: "Davi" };
const CALCIUM = { nome: "Cálcio", quem: "Aurora" };

/** O app da prévia; `casa`, o que há em casa de cada remédio. */
async function open(home = []) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "o CronologIA abriu");
  await when(app, () => (app._ix().meds || []).length, "o índice da casa");
  for (const e of home) await app.api.estoqueSave(e);
  if (home.length) await when(app, () => (app._ix().estoque || []).length === home.length, "o que há em casa");
  app._avisos = [];
  app._showToast = (msg, action) => app._avisos.push(action ? [msg, action] : [msg]);
  return app;
}
async function when(app, fn, o) {
  for (let i = 0; i < 200; i++) {
    if (fn()) return;
    await waits(10);
  }
  assert.fail(`não chegou: ${o}`);
}
const button = (v, name) => controls(v).find((c) => c.text === name || c.aria === name);
const field = (v, name) => controls(v).find((c) => c.aria === name && /inputmode="decimal"/.test(c.attrs));
const writesText = (c, value) => {
  const target = { value };
  c.on.input({ target });
  return target.value;
};
const dose = (app, x) => app._ix().meds.find((m) => m.summary === x.nome);
/** O evento da ficha de um remédio da prévia. */
const infoCard = (app, x) => {
  app._openIndexItem(dose(app, x));
  return app._form.ev;
};
/** A janela do Editar aberta num remédio da prévia. */
async function edit(app, x) {
  app._openKindForm({ ev: infoCard(app, x) });
  await when(app, () => app._sheet === "form", "o Editar");
  app._storeOpened();
  return app._form;
}

describe("as frases e o campo", () => {
  it("quanto há e quando acaba; com as doses que acabam antes, só o número", () => {
    assert.equal(remainingText({ tem: 12, un: "comprimido", uns: "comprimidos", dias: 12 }), "12 comprimidos, acaba em 12 dias");
    assert.equal(remainingText({ tem: 0, un: "gota", uns: "gotas", dias: 0 }), "0 gotas, acabou");
    assert.equal(remainingText({ tem: 7.5, dias: null }), "7,5");
  });
  it("só entram números, uma vírgula e o ponto, que é o dos milhares («1.200») ou o das casas («7.5»)", () => {
    for (const [src, stays, n] of [["12", "12", 12], ["7.5", "7.5", 7.5], ["7,5,3", "7,53", 7.53], ["3 caixas", "3", 3], ["-4", "4", 4], ["1.200", "1.200", 1200], ["1.200,5", "1.200,5", 1200.5], ["0.125", "0.125", 0.125], ["7,5.3", "7,53", 7.53], ["", "", null]]) {
      const target = { value: src };
      assert.equal(quantityOnly({ target }), stays);
      assert.equal(target.value, stays, src);
      assert.equal(numberOf(target.value), n, src);
    }
  });
  it("o frasco de 1.200 gotas, digitado letra por letra, é de 1200", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    app._openSheet("comprei", { chave: app._stockFor("Ômega 3", "Davi").chave, ...OMEGA, n: "" });
    const c = () => controls(app._renderBoughtSheet()).find((x) => /inputmode="decimal"/.test(x.attrs));
    let written = "";
    for (const letter of "1.200") written = writesText(c(), written + letter);
    assert.match(t(app._renderBoughtSheet()), /fica com 1\.203 cápsulas/);
  });
});

describe("o cadastro: Opções › Tenho em casa", () => {
  it("vem vazio; a dose que diz a quantidade não pergunta quanto sai", async () => {
    const app = await open();
    const f = await edit(app, OMEGA);
    assert.equal(t(app._renderStockForm(f)), "Opções Tocar no silencioso Se ninguém marcar Tomei, o segundo aviso toca como um despertador. Tenho em casa O Agora avisa 5 dias antes de acabar. Cada dose tomada desconta daqui. Etiqueta de encostar Encoste o celular numa etiqueta NFC para marcar a dose. Ler agora");
    assert.equal(writesText(field(app._renderStockForm(f), "Tenho em casa"), "3x"), "3");
    assert.match(t(app._renderStockForm(app._form)), /^Opções · 3 cápsulas em casa Tocar no silencioso .* Tenho em casa/);
    assert.equal(field(app._renderStockForm(app._form), "Quantos vão em cada dose"), undefined);
    assert.match(t(app._renderStockForm({ ...app._form, dose: "15 gotas" })), /1 ml tem cerca de 20 gotas\./);
  });
  it("1.235.0: o Tocar no silencioso: grava no remédio, a linha fechada diz, e some com os avisos desligados", async () => {
    const app = await open();
    const f = await edit(app, OMEGA);
    const key = controls(app._renderStockForm(f)).find((c) => c.aria === "Tocar no silencioso");
    key.on.change({ target: { checked: true } });
    assert.equal(app._form.alto, true);
    assert.match(t(app._renderStockForm(app._form)), /^Opções · Toca no silencioso Tocar/);
    assert.match(app._kindEvents(app._form)[0].description, /\nTocar no silencioso: sim/);
    app._setForm({ tem: "3" });
    assert.match(t(app._renderStockForm(app._form)), /^Opções · Toca no silencioso, 3 cápsulas em casa Tocar/);
    assert.equal(app._stockOnly(app._form), false, "com a chave mudada, o remédio também muda na agenda");
    assert.doesNotMatch(t(app._renderStockForm({ ...app._form, alert: false })), /Tocar no silencioso/, "sem o aviso no celular, não há o que tocar");
  });
  it("«50 mg» não diz quantos: aparece o Quantos vão em cada dose, com 1, e só com o Tenho em casa preenchido", async () => {
    const app = await open();
    const f = { ...(await edit(app, OMEGA)), dose: "50 mg" };
    assert.equal(field(app._renderStockForm(f), "Quantos vão em cada dose"), undefined);
    const c = field(app._renderStockForm({ ...f, tem: "4" }), "Quantos vão em cada dose");
    assert.match(c.attrs, / value="1"/);
    writesText(c, "2");
    assert.equal(app._form.sai, "2");
  });
  it("o Editar mostra o que foi gravado, e o que passa do limite não salva", async () => {
    const app = await open([{ ...CALCIUM, tem: 7.5 }]);
    const f = await edit(app, CALCIUM);
    assert.match(field(app._renderStockForm(f), "Tenho em casa").attrs, / value="7,5"/);
    for (const [change, re] of [[{ tem: "99999999" }, /^Tenho em casa: um número, de 0 para cima$/], [{ tem: "3", dose: "50 mg", sai: "0" }, /^Quantos vão em cada dose: um número maior que 0$/]]) {
      app._setForm(change);
      assert.match(app._stockError(app._form), re);
      await app._saveKindForm();
      assert.match(app._avisos.at(-1)[0], re);
      assert.equal(app._sheet, "form", "a janela continua aberta");
    }
    assert.equal(app._stockError({ kind: "rotina", tem: "xx" }), "");
    assert.equal(app._stockError({ kind: "remedio", tem: null, sai: null }), "");
  });
  it("só o número mudou: grava sem mexer na agenda nem perguntar «só este dia?»", async () => {
    const app = await open();
    await edit(app, OMEGA);
    assert.equal(app._stockOnly(app._form), false, "sem mudança nenhuma");
    app._setForm({ tem: "3" });
    assert.equal(app._stockOnly(app._form), true);
    const changed = [];
    app.api.updateEvent = async (...a) => changed.push(a);
    await app._saveKindForm();
    assert.deepEqual(changed, []);
    await when(app, () => app._stockFor("Ômega 3", "Davi"), "o número gravado");
    assert.equal(app._stockFor("ômega 3", "davi").tem, 3);
    assert.equal(app._avisos.at(-1)[0], "Remédio salvo");
    // com outra mudança junto, é o Salvar de sempre
    await edit(app, OMEGA);
    app._setForm({ tem: "9", notes: "com água" });
    assert.equal(app._stockOnly(app._form), false);
  });
  it("sem conseguir gravar, a frase diz o que faltou; sem o número, para de contar", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    const f = await edit(app, OMEGA);
    const saves = app.api.estoqueSave;
    app.api.estoqueSave = async () => {
      throw new Error("Sem espaço no disco.");
    };
    app._setForm({ tem: "8" });
    assert.match(await app._saveStockFromForm({ ...f, tem: "8" }), /^Não consegui gravar quanto há em casa/);
    await app._saveKindForm();
    assert.match(app._avisos.at(-1)[0], /^Não consegui gravar quanto há em casa/);
    assert.equal(app._form.saving, false);
    app.api.estoqueSave = saves;
    app._setForm({ tem: "" });
    await app._saveKindForm();
    await when(app, () => !app._stockFor("Ômega 3", "Davi"), "sem contar");
    // vazio de quem não conta: nada para gravar
    app.api.estoqueSave = async () => assert.fail("nada para gravar");
    assert.equal(await app._saveStockFromForm({ kind: "remedio", title: "Ômega 3", who: "Davi", dose: "", tem: "", sai: null }), "");
    assert.equal(await app._saveStockFromForm({ kind: "conta", tem: "3" }), "");
  });
  it("o Adicionar grava junto; «Só este dia» grava no remédio da série", async () => {
    const app = await open();
    app._openKindForm({ kind: "remedio" });
    app._setForm({ title: "Zinco", who: "Davi", dose: "20 mg", tem: "4", sai: "2" });
    await app._saveKindForm();
    await when(app, () => app._stockFor("Zinco", "Davi"), "o Zinco");
    assert.deepEqual([app._stockFor("Zinco", "Davi").tem, app._stockFor("Zinco", "Davi").sai], [4, 2]);
    const series = { raw: { summary: "Cálcio", description: "#remédio\nDose: 1 comprimido\nQuem toma: Aurora" }, title: "Cálcio forte", who: "Davi" };
    assert.deepEqual(app._seriesStock(series), { nome: "Cálcio", quem: "Aurora" });
    assert.deepEqual(app._seriesStock({ title: "Avulso" }), { nome: "Avulso", quem: "" });
  });
});

// A informação de um remédio nunca aparece nem se salva no outro
describe("as Informações médicas, quando o nome do remédio ou quem toma muda na janela", () => {
  const INFO = { resumo: "Ajuda os ossos.", como_tomar: [], efeitos_colaterais: [], cuidados: [], interacoes: [] };
  async function withInfo(saved = {}) {
    const app = await open();
    const sent = [];
    app._medInfo = { ...saved };
    app._aiOn = () => true;
    app._haptic = () => {};
    app.api.medInfoFetch = async (p) => ({ key: `${p.nome}|${p.quem}`, info: { ...INFO, resumo: `Sobre ${p.nome}.` } });
    app.api.medInfoSave = async (p) => (sent.push([p.nome, p.info.resumo]), { key: `${p.nome}|${p.quem}`, info: p.info });
    return { app, sent, shown: () => t(app._renderMedInfoForm(app._form)) };
  }
  it("no cadastro: sai com o nome, e a janela oferece buscar de novo; o Salvar não a leva para o outro", async () => {
    const { app, sent, shown } = await withInfo();
    app._openKindForm({ kind: "remedio" });
    app._setForm({ title: "Zinco", who: "Davi" });
    await app._fetchMedInfoForForm();
    assert.match(shown(), /Sobre Zinco\..*Atualizar com a IA/);
    app._setForm({ title: "Losartana" });
    assert.doesNotMatch(shown(), /Zinco|Atualizar/);
    assert.match(shown(), /Buscar com a IA/);
    await app._saveKindForm();
    await when(app, () => app._sheet !== "form", "salvo");
    assert.deepEqual(sent, [], "nada do Zinco vai para a Losartana");
    // só a dose e as maiúsculas: continua, e vai com o nome novo
    app._openKindForm({ kind: "remedio" });
    app._setForm({ title: "Zinco", who: "Davi" });
    await app._fetchMedInfoForForm();
    app._setForm({ title: "ZINCO 20 mg" });
    assert.match(shown(), /Sobre Zinco\./);
    await app._saveKindForm();
    await when(app, () => sent.length, "a informação salva");
    assert.deepEqual(sent, [["ZINCO 20 mg", "Sobre Zinco."]]);
  });
  it("no Editar: a que já estava salva também sai, e volta se a pessoa desfaz o nome", async () => {
    const { app, sent, shown } = await withInfo({ "calcio|aurora": INFO });
    await edit(app, CALCIUM);
    assert.match(shown(), /Ajuda os ossos/);
    app._setForm({ title: "Ibuprofeno" });
    assert.doesNotMatch(shown(), /Ajuda os ossos/);
    app._setForm({ title: "Cálcio" });
    assert.match(shown(), /Ajuda os ossos/);
    // o remédio de todo dia, neste e nos próximos: a do Cálcio não vai para o Ibuprofeno; só com a dose no nome, ela segue
    for (const [title, want] of [["Ibuprofeno", []], ["Cálcio 500 mg", [["Cálcio 500 mg", "Ajuda os ossos."]]]]) {
      if (app._sheet !== "form") await edit(app, CALCIUM);
      app._setForm({ title });
      app.api.updateEvent = async () => ({});
      await app._saveKindForm();
      assert.equal(app._sheet, "scope");
      await app._applyScope("future");
      assert.deepEqual(sent, want, title);
    }
  });
  // A de uma pessoa nunca aparece nem se salva para outra
  const take = (app, name) => controls(app._whoField("Quem toma", { pets: true })).find((c) => c.text.endsWith(name)).on.click();
  it("trocar só quem toma: a da Aurora sai, e volta com ela; a busca é com o perfil do novo", async () => {
    const { app, sent, shown } = await withInfo();
    app._app = ((real) => (k, d) => (k === "people" ? { Aurora: { perfil: "mulher" }, Mimi: { pet: true, perfil: "gato" } } : real.call(app, k, d)))(app._app);
    const asked = [];
    const fetched = app.api.medInfoFetch;
    app.api.medInfoFetch = (p) => (asked.push([p.quem, p.perfil, p.pet]), fetched(p));
    app.api.medInfoSave = async (p) => (sent.push([p.nome, p.quem, p.info.perfil]), { key: `${p.nome}|${p.quem}`, info: p.info });
    app._openKindForm({ kind: "remedio" });
    app._setForm({ title: "Zinco" });
    take(app, "Aurora");
    await app._fetchMedInfoForForm();
    assert.match(shown(), /Sobre Zinco\..*Atualizar com a IA/);
    take(app, "Mimi");
    assert.doesNotMatch(shown(), /Sobre Zinco|Atualizar/);
    assert.match(shown(), /Buscar com a IA/);
    await app._saveMedInfoFromForm(app._form);
    assert.deepEqual(sent, [], "nada da Aurora vai para a Mimi");
    take(app, "Aurora");
    assert.match(shown(), /Sobre Zinco\./, "de volta a ela, sem salvar");
    take(app, "Mimi");
    await app._fetchMedInfoForForm();
    assert.deepEqual(asked, [["Aurora", "mulher", false], ["Mimi", "gato", true]]);
    await app._saveKindForm();
    await when(app, () => sent.length, "a informação salva");
    assert.deepEqual(sent, [["Zinco", "Mimi", "gato"]]);
  });
  it("no Editar: vale a que já estava guardada para a nova pessoa; a de ninguém em especial não entra no lugar", async () => {
    const of = (x) => ({ ...INFO, resumo: `A ${x}.` });
    const { app, sent, shown } = await withInfo({ "calcio|aurora": of("da Aurora"), "calcio|mimi": of("da Mimi"), "calcio|": of("geral") });
    const erased = [];
    app.api.medInfoDelete = async (p) => (erased.push(p.key), {});
    await edit(app, CALCIUM);
    for (const [name, want] of [["Mimi", /A da Mimi\..*Atualizar com a IA/], ["Davi", /Informações médicas Buscar com a IA$/], ["Aurora", /A da Aurora\./]]) {
      if (app._form.who !== name) take(app, name);
      assert.match(shown(), want, name);
      if (name !== "Aurora") assert.doesNotMatch(shown(), /da Aurora|geral/, name);
    }
    // salvar com a Mimi não regrava nada: a dela já estava guardada; o Apagar apaga a dela, e a da Aurora fica
    take(app, "Mimi");
    await app._saveMedInfoFromForm(app._form);
    assert.deepEqual(sent, []);
    await controls(app._renderMedInfoForm(app._form)).find((c) => c.aria === "Apagar informações médicas").on.click();
    await when(app, () => /Buscar com a IA/.test(shown()), "sem a da Mimi");
    assert.deepEqual(erased, ["calcio|mimi"]);
    take(app, "Aurora");
    assert.match(shown(), /A da Aurora\./);
  });
  it("o mesmo remédio: só a dose, os acentos ou as maiúsculas mudam; na dúvida, é outro", async () => {
    const { sameMedicine } = await import("../../frontend/src/screens/routines/medicine-info-ui.js");
    for (const [a, b] of [["Dipirona", "dipirona 500 mg"], ["Dipirona 500mg", "Dipirona 1 g"], ["Cálcio", "calcio"], ["Vitamina D 1.000 UI", "Vitamina D 2000 UI"], ["Zinco  20 mg", "Zinco"]]) assert.equal(sameMedicine(a, b), true, `${a} / ${b}`);
    for (const [a, b] of [["Dipirona", "Dipiron"], ["Ômega 3", "Ômega 6"], ["Vitamina B12", "Vitamina B6"], ["Insulina 70/30", "Insulina"], ["Losartana 50 mg", "Losartana 50/12,5 mg"], ["Amoxicilina", "Amoxicilina 875 mg + 125 mg"], ["500 mg", "20 mg"], ["", ""], [undefined, "Zinco"]]) assert.equal(sameMedicine(a, b), false, `${a} / ${b}`);
  });
});

// Guardada sem dizer de quem é: só uma pessoa a vê, com o aviso, e continua sem dono até ela buscar a dela
describe("as Informações médicas sem dono", () => {
  const of = (x) => ({ resumo: `A ${x}.`, como_tomar: [], efeitos_colaterais: [], cuidados: [], interacoes: [] });
  const SUPPLEMENT = { nome: "Suplemento de exemplo", quem: "Mimi" };
  const NO_OWNER = /Estas informações não dizem para quem foram feitas e podem não servir para Aurora\. Buscar para Aurora/;
  async function withInfo(saved) {
    const app = await open();
    const calls = { salvou: [], buscou: [] };
    app._medInfo = { ...saved };
    app._aiOn = () => true;
    app._haptic = () => {};
    app._app = ((real) => (k, d) => (k === "people" ? { Aurora: { perfil: "mulher" }, Mimi: { pet: true, perfil: "gato" } } : real.call(app, k, d)))(app._app);
    const key = (p) => `${p.nome.toLowerCase().replace("á", "a")}|${p.quem.toLowerCase()}`;
    app.api.medInfoFetch = async (p) => (calls.buscou.push([p.quem, p.salvar]), { key: key(p), info: of(`de ${p.quem}`) });
    app.api.medInfoSave = async (p) => (calls.salvou.push([p.nome, p.quem, p.info.resumo]), { key: key(p), info: p.info });
    return { app, calls, card: (x) => t(app._renderMedInfoSection(infoCard(app, x))), form: () => t(app._renderMedInfoForm(app._form)) };
  }
  it("a de uma pessoa: a ficha e o Editar avisam e oferecem a busca; o Salvar não a põe no nome dela", async () => {
    const { app, calls, card, form } = await withInfo({ "calcio|": of("geral") });
    assert.match(card(CALCIUM), NO_OWNER);
    assert.match(card(CALCIUM), /A geral\./, "continua aparecendo");
    await edit(app, CALCIUM);
    assert.match(form(), NO_OWNER);
    assert.match(form(), /A geral\./);
    assert.equal(button(app._renderMedInfoForm(app._form), "Apagar informações médicas"), undefined, "é de todos: não se apaga pelo remédio de uma pessoa");
    await app._saveMedInfoFromForm(app._form);
    assert.deepEqual([calls.salvou, Object.keys(app._medInfo)], [[], ["calcio|"]]);
    // só a dose mudou no nome: a informação segue o nome novo, e continua sem dono
    app._setForm({ title: "Cálcio 500 mg" });
    assert.match(form(), NO_OWNER);
    await app._saveMedInfoFromForm(app._form);
    assert.deepEqual(calls.salvou, [["Cálcio 500 mg", "", "A geral."]]);
    assert.deepEqual(app._medInfo["calcio|"], of("geral"), "a de antes fica");
    app._openKindForm({ ev: infoCard(app, CALCIUM), copy: true });
    assert.match(form(), NO_OWNER, "no Duplicar, igual");
    app._aiOn = () => false;
    assert.doesNotMatch(card(CALCIUM), /Buscar/, "sem a IA, só o aviso");
  });
  it("a busca, na ficha e no Editar, guarda a dela; a sem dono fica", async () => {
    for (const where of ["ficha", "editar"]) {
      const { app, calls, card, form } = await withInfo({ "calcio|": of("geral") });
      if (where === "editar") await edit(app, CALCIUM);
      const view = () => (where === "ficha" ? app._renderMedInfoSection(infoCard(app, CALCIUM)) : app._renderMedInfoForm(app._form));
      await button(view(), "Buscar para Aurora").on.click();
      await when(app, () => calls.buscou.length && !/Buscando/.test(t(view())), "a busca");
      assert.deepEqual(calls.buscou, [["Aurora", true]], where);
      assert.match(where === "ficha" ? card(CALCIUM) : form(), /A de Aurora\./, where);
      assert.doesNotMatch(t(view()), /não dizem para quem|A geral/, where);
      assert.deepEqual(app._medInfo["calcio|"], of("geral"), where);
    }
  });
  it("num pet, nunca: a ficha fica sem ela, e o Editar oferece o Buscar com a IA", async () => {
    const { app, calls, card, form } = await withInfo({ "suplemento de exemplo|": of("geral") });
    assert.equal(card(SUPPLEMENT), "");
    await edit(app, SUPPLEMENT);
    assert.match(form(), /^Informações médicas Buscar com a IA$/);
    await app._saveMedInfoFromForm(app._form);
    app._setForm({ title: "Suplemento de exemplo 5 mg" });
    await app._saveMedInfoFromForm(app._form);
    assert.deepEqual(calls.salvou, [], "nada vai para ela ao salvar");
  });
  it("com a da própria pessoa, vale a dela; sem ninguém marcado, a sem dono é a do remédio, sem aviso", async () => {
    const { app, calls, card, form } = await withInfo({ "calcio|": of("geral"), "calcio|aurora": of("da Aurora") });
    assert.match(card(CALCIUM), /A da Aurora\./);
    assert.doesNotMatch(card(CALCIUM), /geral|não dizem/);
    await edit(app, CALCIUM);
    assert.match(form(), /A da Aurora\..*Atualizar com a IA/);
    app._setForm({ who: "" });
    assert.match(form(), /A geral\..*Atualizar com a IA/);
    assert.doesNotMatch(form(), /não dizem/);
    const e = infoCard(app, CALCIUM);
    const shared = t(app._renderMedInfoSection({ ...e, kind: { ...e.kind, who: "" } }));
    assert.match(shared, /A geral\./);
    assert.doesNotMatch(shared, /não dizem|Buscar/);
    assert.deepEqual(calls.salvou, []);
  });
});

describe("a ficha", () => {
  it("só de quem conta: quanto há, o Comprei mais e, acabando, o Pôr na lista", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    const e = infoCard(app, OMEGA);
    assert.deepEqual(app._stockFact(e), ["package", "Em casa: 3 cápsulas, acaba em 2 dias"]);
    assert.match(t(app._renderKindFacts(e, "info")), /Em casa: 3 cápsulas, acaba em 2 dias/);
    assert.deepEqual(controls(app._renderStockActions(e)).map((c) => [c.text, c.aria]), [["Pôr na lista", "Pôr na lista de compras: Ômega 3"], ["Comprei mais", "Comprei mais: Ômega 3"]]);
    app.api.compras = false;
    await app.api.stockSum({ ...OMEGA, n: 0 });
    await when(app, () => !app._ix().compras, "sem o EconomIA");
    assert.deepEqual(controls(app._renderStockActions(e)).map((c) => c.text), ["Comprei mais"], "sem o EconomIA, sem o botão da lista");
    const other = infoCard(app, CALCIUM);
    assert.equal(app._stockFact(other), null);
    assert.equal(t(app._renderStockActions(other)), "");
  });
  it("com muito em casa, só o Comprei mais; o que está na lista continua com o botão que tira", async () => {
    const app = await open([{ ...OMEGA, tem: 80 }]);
    const e = infoCard(app, OMEGA);
    assert.deepEqual(controls(app._renderStockActions(e)).map((c) => c.text), ["Comprei mais"]);
    await app.api.stockList({ nome: "Ômega 3", por: true });
    await when(app, () => app._stockFor("Ômega 3", "Davi").na_lista, "na lista");
    assert.deepEqual(controls(app._renderStockActions(e)).map((c) => c.text), ["Na lista", "Comprei mais"]);
  });
});

describe("o Comprei mais", () => {
  it("soma ao que há em casa, mostra com quantos fica, e o Desfazer tira", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    app._sheet = "comprei";
    app._form = { chave: app._stockFor("Ômega 3", "Davi").chave, ...OMEGA, n: "" };
    app._closeSheet = () => (app._sheet = null);
    const asked = [];
    app._refuse = (c) => asked.push(c);
    assert.match(t(app._renderBoughtSheet()), /Comprei mais .*Ômega 3 de Davi: 3 cápsulas em casa Salvar/);
    await app._saveBought();
    assert.deepEqual([app._avisos.at(-1)[0], asked], ["Escreva quantos você comprou", ["n"]]);
    const c = controls(app._renderBoughtSheet()).find((x) => /inputmode="decimal"/.test(x.attrs));
    assert.equal(writesText(c, "60 un"), "60");
    assert.match(t(app._renderBoughtSheet()), /Ômega 3 de Davi: fica com 63 cápsulas/);
    await app._saveBought();
    assert.equal(app._sheet, null);
    const [msg, undoes] = app._avisos.at(-1);
    assert.deepEqual([msg, undoes.label], ["Ômega 3: 63 cápsulas em casa", "Desfazer"]);
    await when(app, () => app._stockFor("Ômega 3", "Davi").tem === 63, "63 em casa");
    await undoes.run();
    await when(app, () => app._stockFor("Ômega 3", "Davi").tem === 3, "de volta a 3");
  });
  it("o que não deu: a janela continua com o número; salvando, o segundo toque não soma de novo", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    app._sheet = "comprei";
    app._form = { chave: "x|y", nome: "Ômega 3", quem: "", n: "10", saving: true };
    app.api.stockSum = async () => assert.fail("não soma duas vezes");
    await app._saveBought();
    assert.match(t(app._renderBoughtSheet()), /Ômega 3: fica com 10 Salvando…/, "o remédio que saiu da conta com a janela aberta");
    app._form = { ...app._form, saving: false };
    app.api.stockSum = async () => {
      throw new Error("Sem conexão com o CronologIA.");
    };
    await app._saveBought();
    assert.match(app._avisos.at(-1)[0], /^Não consegui gravar/);
    assert.deepEqual([app._sheet, app._form.n, app._form.saving], ["comprei", "10", false]);
  });
});

describe("os Remédios acabando no Agora", () => {
  it("uma linha por remédio, com os dois botões; o toque no nome abre a ficha", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }, { ...CALCIUM, tem: 0 }]);
    const v = app._renderRunningOut(true);
    assert.equal(t(v), "Remédios acabando Cálcio Acabou · Aurora Pôr na lista Comprei mais Ômega 3 Acaba em 2 dias · 3 cápsulas · Davi Pôr na lista Comprei mais");
    assert.match(t(app._renderMedsPanel(new Date())), /Remédios de hoje .*Remédios acabando Cálcio Acabou/);
    const didOpen = [];
    app._openIndexItem = (x) => didOpen.push(x.summary);
    controls(v)[0].on.click();
    app._openStock({ chave: "não|existe" });
    assert.deepEqual(didOpen, ["Cálcio"]);
    const dialogs = [];
    app._openSubSheet = (...a) => dialogs.push(a);
    button(v, "Comprei mais: Cálcio").on.click();
    assert.deepEqual(dialogs, [["comprei", { chave: app._stockFor("Cálcio", "Aurora").chave, nome: "Cálcio", quem: "Aurora", n: "" }]]);
  });
  it("Pôr na lista: o aviso é o do EconomIA; o mesmo botão tira, e o Desfazer volta", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    const before = app._nowAttention();
    await button(app._renderRunningOut(true), "Pôr na lista de compras: Ômega 3").on.click();
    await when(app, () => app._stockFor("Ômega 3", "Davi").na_lista, "na lista");
    const [msg, undoes] = app._avisos.at(-1);
    assert.deepEqual([msg, undoes.label], ["Ômega 3 na lista Semanal.", "Desfazer"]);
    assert.equal(app._nowAttention(), before - 1, "na lista de compras, não pede mais nada");
    const b = button(app._renderRunningOut(true), "Tirar da lista de compras: Ômega 3");
    assert.match(b.attrs, /aria-pressed="true"/);
    assert.equal(b.text, "Na lista");
    await undoes.run();
    await when(app, () => !app._stockFor("Ômega 3", "Davi").na_lista, "fora da lista");
    assert.equal(app._avisos.at(-1).length, 1, "o aviso do Desfazer não tem outro Desfazer");
    // sem a frase do EconomIA, a daqui; e o que não deu
    const requests = [];
    app.api.stockList = async (p) => (requests.push(p), { na_lista: p.por });
    await app._inList(app._stockFor("Ômega 3", "Davi"), true);
    await app._inList(app._stockFor("Ômega 3", "Davi"), false);
    // O Desfazer do Tirar diz que é um Desfazer: o item volta como era
    const notices = app._avisos.length;
    await app._avisos.at(-1)[1].run();
    app._avisos.length = notices;
    assert.deepEqual(requests, [{ nome: "Ômega 3", por: true }, { nome: "Ômega 3", por: false }, { nome: "Ômega 3", por: true, desfazer: true }]);
    app.api.stockList = async () => {
      throw new Error("O EconomIA não respondeu.");
    };
    await app._inList(app._stockFor("Ômega 3", "Davi"), true);
    await app._inList(app._stockFor("Ômega 3", "Davi"), false);
    assert.deepEqual(app._avisos.slice(-4).map((x) => x[0].split(":")[0] + (x[0].includes(": na") ? " na" : x[0].includes(": saiu") ? " saiu" : "")), ["Ômega 3 na", "Ômega 3 saiu", "Não consegui pôr na lista", "Não consegui tirar da lista"]);
    // um pedido por vez
    app._naListaIndo = "x";
    app.api.stockList = async () => assert.fail("espera o outro pedido");
    await app._inList(app._stockFor("Ômega 3", "Davi"), true);
  });
  it("no dia sem dose nenhuma, o cartão aparece só com o que acaba; na Tela cheia e sem nada acabando, não", async () => {
    const app = await open([{ ...OMEGA, tem: 1 }]);
    const ix = app._ix();
    app._ix = () => ({ ...ix, meds: [] });
    assert.match(t(app._renderMedsPanel(new Date())), /^Remédios acabando Ômega 3/);
    app._fullOn = () => true;
    assert.deepEqual(app._runningOut(), []);
    delete app._fullOn;
    app._ix = () => ({ ...ix, meds: [], estoque: [] });
    assert.equal(t(app._renderMedsPanel(new Date())), "");
    app._ix = () => ({});
    assert.deepEqual([app._runningOut(), app._stockFor("", "")], [[], null]);
  });
  it("conta no número vermelho, menos o que já está na lista", () => {
    assert.equal(nowAttention({ acabando: [{ na_lista: false }, { na_lista: true }, {}] }), 2);
  });
});

describe("a dose que sai da caixa, na prévia", () => {
  it("o Tomei tira, o Desfazer devolve", async () => {
    const app = await open([{ ...OMEGA, tem: 3 }]);
    const m = dose(app, OMEGA);
    await app.api.setCheck(m.key, true, "remedio", "Davi");
    await when(app, () => app._stockFor("Ômega 3", "Davi").tem === 1, "2 cápsulas a menos");
    await app.api.setCheck(m.key, false, "remedio", "Davi");
    await when(app, () => app._stockFor("Ômega 3", "Davi").tem === 3, "de volta");
  });
});
