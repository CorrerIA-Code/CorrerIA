// CronologIA: os preparativos na tela: a chave, o Preparar no compromisso (o modelo, as tarefas, o Outro, o modelo da casa), a lista na ficha, o
// Apagar com as tarefas e a pergunta no Agora. Tudo inventado (a prévia, com o services/preparations.js de verdade).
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
const { click, controls, fire, text: comNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const diaMais = (n) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, "0")).join("-");
};
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");
const CAL = "calendar.pessoal";

async function novoApp(app0 = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { resolvia_on: true, preparar_on: true, away: null, todo_owner: null, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app.avisos = [];
  app._showToast = (frase, desfazer) => app.avisos.push([frase, desfazer]);
  /** Um compromisso novo no calendário inventado, como a tela o tem. */
  app.poe = (summary, dias, mais = {}) => {
    const raw = { uid: `x-${summary}`, summary, start: `${diaMais(dias)}T15:00:00-03:00`, end: `${diaMais(dias)}T17:00:00-03:00`, ...mais };
    app.api.model.calendars[CAL].events.push(raw);
    return toEvent(CAL, raw);
  };
  app.feitos = () => app.api.preparosStore.data.preparos.feitos;
  app.itens = (id = "todo.casa") => app.api.todoModel.items(id).map((x) => x.summary);
  /** O Salvar até o fim (a API da prévia leva um instante). */
  app.criou = async (n) => {
    for (let i = 0; i < 60 && app.avisos.length < n; i++) await espera(20);
    app.api._pushHome();
    await espera(110);
  };
  return app;
}
const janela = (app) => app._renderPreparar();
/** O i-ésimo campo de texto da janela (o nome do modelo novo, depois o da tarefa aberta). */
const campo = (app, i, valor, evento = "input", ev = {}) => controls(janela(app)).filter((c) => c.on.keydown && c.on.input)[i].on[evento]({ target: { value: valor }, ...ev });

describe("a chave e o botão", () => {
  it("desligado, nada; a chave liga e o Preparar aparece no compromisso que vem", async () => {
    const app = await novoApp({ preparar_on: null });
    const e = app.poe("Aniversário da Ana", 20);
    assert.equal(app._renderPrepBotao(e), nothing);
    assert.equal(app._renderPreparosAgora(), nothing);
    const v = app._renderPrepOpcao();
    assert.match(text(v), /^Preparar festas e viagens No compromisso, o Preparar cria as tarefas/);
    fire(v, "Preparar festas e viagens", "change", { target: { checked: true } });
    await espera(200);
    app.api._pushHome();
    await espera(110);
    assert.equal(app._app("preparar_on", false), true);
    assert.equal(text(app._renderPrepBotao(e)), "Preparar");
    assert.equal(app._renderPrepBotao(app.poe("Festa de ontem", -1)), nothing, "o que passou, não");
    assert.equal(app._renderPrepBotao(app.poe("Lixo", 3, { description: "#rotina\nQuem faz: Ana" })), nothing, "a rotina, não");
    fire(app._renderPrepOpcao(), "Preparar festas e viagens", "change", { target: { checked: false } });
    await espera(200);
    assert.equal(app._app("preparar_on", false), false);
  });
});

describe("a janela Preparar", () => {
  it("o nome sugere o modelo; tirar, desmarcar, o Outro e a tarefa nova; as mudanças ficam no modelo", async () => {
    const app = await novoApp();
    const e = app.poe("Aniversário da Ana", 60);
    app._openSheet("event", { ev: e });
    click(app._renderPrepBotao(e), "Preparar");
    assert.deepEqual([app._sheet, app._form.modelo, app._form.tarefas.length], ["preparar", "festa", 8]);
    assert.match(text(janela(app)), /Aniversário da Ana · .* Modelo Festa Viagem Volta às aulas Novo modelo Tarefas Fazer a lista de convidados 30 dias antes · /);
    assert.match(text(janela(app)), /Criar 8 tarefas$/);
    assert.doesNotMatch(text(janela(app)), /Suas mudanças/);
    fire(janela(app), "Comprar a decoração", "click");
    assert.match(text(janela(app)), /Suas mudanças ficam no modelo Festa para a próxima vez\. Voltar ao modelo original .*Criar 7 tarefas$/);
    // abrir uma: o Quando, com o Outro
    click(janela(app), /^Encomendar o bolo e os doces 7 dias/);
    click(janela(app), "3 dias antes");
    const bolo = () => app._form.tarefas.find((t) => t.nome.startsWith("Encomendar"));
    assert.deepEqual([bolo().dias, bolo().outro], [3, null]);
    click(janela(app), "Outro");
    fire(janela(app), "Quantos dias antes", "input", { target: { value: "" } });
    assert.match(text(janela(app)), /Escreva quantos dias antes/);
    click(janela(app), "Criar 7 tarefas");
    assert.match(app.avisos.at(-1)[0], /^Quando: de 0 a 365 dias/);
    fire(janela(app), "Quantos dias antes", "input", { target: { value: "10" } });
    assert.equal(bolo().dias, 10);
    // tirar uma, e o Desfazer
    click(janela(app), "Tirar");
    assert.equal(app._form.tarefas.length, 7);
    assert.match(app.avisos.at(-1)[0], /^Encomendar o bolo.*: fora do modelo$/);
    app.avisos.at(-1)[1].run();
    assert.equal(app._form.tarefas.length, 8);
    // a nova, sem nome, não entra
    click(janela(app), "Adicionar tarefa");
    const nova = app._form.tarefas.at(-1);
    app._form.prepOpen = 0;
    click(janela(app), "Criar 8 tarefas");
    assert.deepEqual([app._falta, app._form.prepOpen, app.avisos.at(-1)[0]], [`prep-${nova.id}`, nova.id, "Escreva o nome da tarefa"]);
    campo(app, 0, "Alugar  as cadeiras");
    click(janela(app), "Casa");
    const antes = app.avisos.length;
    click(janela(app), "Criar 8 tarefas");
    assert.match(text(janela(app)), /Criando…$/);
    await app._salvaPreparar(); // de novo no meio: não faz nada
    await app.criou(antes + 1);
    assert.equal(app.avisos.at(-1)[0], "8 tarefas no ResolvIA");
    assert.equal(app._sheet, "event", "volta para o compromisso");
    assert.ok(app.itens().includes("Alugar as cadeiras") && !app.itens().includes("Comprar a decoração"));
    const guardado0 = app.api.preparosStore.data.preparos.modelos.festa.tarefas;
    assert.deepEqual(guardado0.find((t) => t.nome === "Comprar a decoração"), { nome: "Comprar a decoração", dias: 10, fora: true });
    assert.equal(JSON.parse(localStorage.getItem("cronologia.todo_list")), "todo.casa");
    // na próxima, o modelo da casa, e o Voltar ao modelo original
    const e2 = app.poe("Aniversário do Beto", 90);
    app._openSheet("event", { ev: e2 });
    app._abrePreparar(e2);
    assert.equal(app._form.tarefas.length, 9);
    click(janela(app), "Voltar ao modelo original");
    assert.equal(app._form.tarefas.length, 8);
    app._form.tarefas = app._form.tarefas.map((t) => ({ ...t, fora: true }));
    await app._salvaPreparar();
    assert.equal(app.avisos.at(-1)[0], "Marque pelo menos uma tarefa");
  });

  it("um modelo novo pede o nome; fica para a próxima, e dá para apagar e desfazer", async () => {
    const app = await novoApp();
    const e = app.poe("Mutirão da horta", 10);
    app._openSheet("event", { ev: e });
    app._abrePreparar(e);
    assert.deepEqual([app._form.modelo, app._form.tarefas], ["", []]);
    app._salvaPreparar(); // o que falta: sem esperar (a tela de mentira não desenha)
    assert.equal(app.avisos.at(-1)[0], "Escolha o modelo");
    click(janela(app), "Novo modelo");
    app._salvaPreparar();
    assert.deepEqual([app.avisos.at(-1)[0], app._falta], ["Escreva o nome do modelo", "nome"]);
    controls(janela(app)).find((c) => /id="prep-modelo"/.test(c.attrs)).on.input({ target: { value: "Horta" } });
    campo(app, 0, "Comprar as mudas");
    assert.doesNotMatch(text(janela(app)), /Tirar/, "com uma só, não dá para tirar");
    const antes = app.avisos.length;
    campo(app, 0, "", "keydown", { key: "Enter", preventDefault() {} });
    await app.criou(antes + 1);
    assert.equal(app.avisos.at(-1)[0], "1 tarefa no ResolvIA");
    const e2 = app.poe("Horta da escola", 30);
    app._openSheet("event", { ev: e2 });
    app._abrePreparar(e2);
    assert.match(app._form.modelo, /^m/, "o nome do modelo da casa sugere");
    click(janela(app), "Apagar o modelo Horta");
    await espera(150);
    assert.deepEqual([app.avisos.at(-1)[0], app._form.modelo, Object.keys(app.api.preparosStore.data.preparos.modelos).length], ["Modelo Horta apagado", "", 0]);
    app.avisos.at(-1)[1].run();
    await espera(150);
    assert.equal(Object.values(app.api.preparosStore.data.preparos.modelos)[0].nome, "Horta");
  });

  it("o erro fica dito e a janela aberta", async () => {
    const app = await novoApp();
    const e = app.poe("Viagem para a serra", 20);
    app._openSheet("event", { ev: e });
    app._abrePreparar(e);
    app.api.preparosCriar = async () => { throw new Error("A lista não respondeu."); };
    await app._salvaPreparar();
    assert.match(app.avisos.at(-1)[0], /^Não consegui preparar/);
    assert.deepEqual([app._sheet, app._form.prepBusy], ["preparar", false]);
    app.api.preparosCriar = async () => ({ criadas: 2, faltam: 5 });
    await app._salvaPreparar();
    assert.equal(app.avisos.at(-1)[0], "2 de 7 no ResolvIA. As outras entram sozinhas.");
    app.api.preparosModelo = async () => { throw new Error("x"); };
    await app._apagaModelo({ id: "mx", nome: "Horta" });
    assert.match(app.avisos.at(-1)[0], /^Não consegui apagar/);
  });
});

describe("na ficha do compromisso, no Apagar e no Agora", () => {
  async function pronto() {
    const app = await novoApp();
    const e = app.poe("Viagem para a serra", 20);
    app._openSheet("event", { ev: e });
    app._abrePreparar(e);
    app._form.lista = "todo.casa";
    const antes = app.avisos.length;
    await app._salvaPreparar();
    await app.criou(antes + 1);
    app.k = `${CAL}|${e.uid}`;
    return { app, e };
  }
  it("a lista: concluir, somar mais, e a lixeira com o Desfazer", async () => {
    const { app, e } = await pronto();
    assert.equal(app._renderPrepBotao(e), nothing, "já preparado: sem o Preparar");
    assert.match(text(app._renderPreparos(e)), /^Preparativos · 0 de 7 feitas 0 de 7 feitas Conferir os documentos Hoje Reservar onde ficar /);
    let feito = null;
    app._todoDone = (t, on) => (feito = [t.uid, on]);
    click(app._renderPreparos(e), "Concluir Conferir os documentos");
    assert.deepEqual(feito, [app.feitos()[app.k].tarefas[0].uid, true]);
    click(app._renderPreparos(e), "Adicionar tarefa");
    assert.deepEqual([app._sheet, app._form.mais, app._form.tarefas.length], ["preparar", true, 1]);
    assert.match(text(janela(app)), /^Adicionar tarefa .* Tarefas Tarefa nova 7 dias antes/);
    assert.doesNotMatch(text(janela(app)), /Modelo|Lista do ResolvIA/);
    campo(app, 0, "Calibrar os pneus");
    let antes = app.avisos.length;
    await app._salvaPreparar();
    await app.criou(antes + 1);
    assert.match(text(app._renderPreparos(e)), /0 de 8 feitas/);
    click(app._renderPreparos(e), "Apagar as tarefas que faltam");
    antes = app.avisos.length;
    await app.criou(antes + 1);
    assert.equal(app.avisos.at(-1)[0], "8 tarefas saíram do ResolvIA");
    assert.equal(app._renderPreparos(e), nothing);
    app.avisos.at(-1)[1].run();
    await app.criou(antes + 2);
    assert.equal(app.avisos.at(-1)[0], "Preparativos de Viagem para a serra de volta");
    assert.match(text(app._renderPreparos(e)), /0 de 8 feitas/);
  });
  it("o que entra depois, o vencido, o feito e o que alguém tirou da lista", async () => {
    const { app, e } = await pronto();
    const p = { lista: "todo.casa", nome: "x", data: diaMais(20), tarefas: [{ nome: "A", dias: 1, prazo: diaMais(-2), uid: "u1" }, { nome: "B", dias: 0, prazo: "", uid: "u2" }, { nome: "C", dias: 0, prazo: diaMais(3) }, { nome: "D", dias: 1, prazo: diaMais(1), uid: "u4", feita: true }, { nome: "E", dias: 1, uid: "u5", saiu: true }] };
    app._prepDe = () => p;
    const v = text(app._renderPreparos(e));
    assert.match(v, /1 de 4 feitas A Venceu .* B No dia C Entrando na lista… D Feita/);
    p.tarefas = [];
    assert.match(text(app._renderPreparos(e)), /nenhuma tarefa Nenhuma tarefa na lista\. Adicionar tarefa$/);
    app.api.preparosApagar = async () => { throw new Error("x"); };
    await app._apagaPreparos(e, p);
    assert.match(app.avisos.at(-1)[0], /^Não consegui apagar/);
  });
  it("apagar o compromisso: a chave, ligada de início; desligada, as tarefas ficam", async () => {
    let { app, e } = await pronto();
    app._askDelete(e);
    assert.match(text(app._renderPrepApagar()), /^Apagar também as 7 tarefas dos preparativos As que faltam fazer, no ResolvIA\./);
    await app._form.run();
    await espera(100);
    assert.ok(!app.itens().includes("Arrumar as malas"));
    ({ app, e } = await pronto());
    app._askDelete(e);
    fire(app._renderPrepApagar(), "Apagar também as 7 tarefas dos preparativos", "change", { target: { checked: false } });
    await app._form.run();
    await espera(100);
    app.api._pushHome();
    await espera(110);
    assert.ok(app.itens().includes("Arrumar as malas"));
    assert.equal(app._renderPreparosAgora(), nothing, "a pessoa já disse: o Agora não pergunta");
    app.api.preparosDeixar = async () => { throw new Error("x"); };
    await app._prepDepois("k", false);
    assert.match(app.avisos.at(-1)[0], /^O compromisso saiu, mas as tarefas não/);
    app._form = { prepN: 1, prepSai: true };
    assert.match(text(app._renderPrepApagar()), /^Apagar também a tarefa dos preparativos/);
    app._form = { prepN: 0 };
    assert.equal(app._renderPrepApagar(), nothing);
  });
  it("saiu da agenda por outro caminho: o Agora pergunta; Deixar e Apagar as tarefas", async () => {
    for (const [botao, fica, aviso] of [["Deixar", true, "As tarefas continuam no ResolvIA"], ["Apagar as tarefas", false, "7 tarefas saíram do ResolvIA"]]) {
      const { app, e } = await pronto();
      await app.api.deleteEvent(CAL, e.uid, { antes: e.raw });
      app.api._pushHome();
      await espera(110);
      assert.match(text(app._renderPreparosAgora()), /^Preparativos Viagem para a serra saiu da agenda \(era .*\)\. 7 tarefas continuam no ResolvIA\. Deixar Apagar as tarefas$/);
      const antes = app.avisos.length;
      click(app._renderPreparosAgora(), botao);
      await app.criou(antes + 1);
      assert.equal(app.avisos.at(-1)[0], aviso);
      assert.equal(app.itens().includes("Arrumar as malas"), fica);
      assert.equal(app._renderPreparosAgora(), nothing);
    }
    const { app, e } = await pronto();
    app._ix = () => ({ preparos: { on: true, feitos: { k: { nome: "Festa", data: diaMais(5), sumiu: true, tarefas: [{ nome: "A", uid: "u1" }] } } } });
    assert.match(text(app._renderPreparosAgora()), /1 tarefa continua no ResolvIA/);
    app.api.preparosApagar = async () => { throw new Error("x"); };
    click(app._renderPreparosAgora(), "Apagar as tarefas");
    await espera(20);
    assert.match(app.avisos.at(-1)[0], /^Não consegui/);
    app._fullOn = () => true;
    assert.equal(app._renderPreparosAgora(), nothing, "na Tela cheia, não");
    assert.ok(e.uid);
  });
});
