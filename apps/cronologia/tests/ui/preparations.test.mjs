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
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { click, controls, fire, text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const dayPlus = (n) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, "0")).join("-");
};
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");
const CAL = "calendar.pessoal";

async function newApp(app0 = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { resolvia_on: true, preparar_on: true, away: null, todo_owner: null, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, undo) => app.avisos.push([sentence, undo]);
  /** Um compromisso novo no calendário inventado, como a tela o tem. */
  app.put = (summary, days, more = {}) => {
    const raw = { uid: `x-${summary}`, summary, start: `${dayPlus(days)}T15:00:00-03:00`, end: `${dayPlus(days)}T17:00:00-03:00`, ...more };
    app.api.model.calendars[CAL].events.push(raw);
    return toEvent(CAL, raw);
  };
  app.feitos = () => app.api.preparosStore.data.preparos.feitos;
  app.itens = (id = "todo.casa") => app.api.todoModel.items(id).map((x) => x.summary);
  /** O Salvar até o fim (a API da prévia leva um instante). */
  app.criou = async (n) => {
    for (let i = 0; i < 60 && app.avisos.length < n; i++) await waits(20);
    app.api._pushHome();
    await waits(110);
  };
  return app;
}
const dialog = (app) => app._renderPrepare();
/** O i-ésimo campo de texto da janela (o nome do modelo novo, depois o da tarefa aberta). */
const field = (app, i, value, event = "input", ev = {}) => controls(dialog(app)).filter((c) => c.on.keydown && c.on.input)[i].on[event]({ target: { value: value }, ...ev });

describe("a chave e o botão", () => {
  it("desligado, nada; a chave liga e o Preparar aparece no compromisso que vem", async () => {
    const app = await newApp({ preparar_on: null });
    const e = app.put("Aniversário da Ana", 20);
    assert.equal(app._renderPrepButton(e), nothing);
    assert.equal(app._renderPrepsNow(), nothing);
    const v = app._renderPrepOption();
    assert.match(text(v), /^Preparar festas e viagens No compromisso, o Preparar cria as tarefas/);
    fire(v, "Preparar festas e viagens", "change", { target: { checked: true } });
    await waits(200);
    app.api._pushHome();
    await waits(110);
    assert.equal(app._app("preparar_on", false), true);
    assert.equal(text(app._renderPrepButton(e)), "Preparar");
    assert.equal(app._renderPrepButton(app.put("Festa de ontem", -1)), nothing, "o que passou, não");
    assert.equal(app._renderPrepButton(app.put("Lixo", 3, { description: "#rotina\nQuem faz: Ana" })), nothing, "a rotina, não");
    fire(app._renderPrepOption(), "Preparar festas e viagens", "change", { target: { checked: false } });
    await waits(200);
    assert.equal(app._app("preparar_on", false), false);
  });
});

describe("a janela Preparar", () => {
  it("o nome sugere o modelo; tirar, desmarcar, o Outro e a tarefa nova; as mudanças ficam no modelo", async () => {
    const app = await newApp();
    const e = app.put("Aniversário da Ana", 60);
    app._openSheet("event", { ev: e });
    click(app._renderPrepButton(e), "Preparar");
    assert.deepEqual([app._sheet, app._form.modelo, app._form.tarefas.length], ["preparar", "festa", 8]);
    assert.match(text(dialog(app)), /Aniversário da Ana · .* Modelo Festa Viagem Volta às aulas Novo modelo Tarefas Fazer a lista de convidados 30 dias antes · /);
    assert.match(text(dialog(app)), /Criar 8 tarefas$/);
    assert.doesNotMatch(text(dialog(app)), /Suas mudanças/);
    fire(dialog(app), "Comprar a decoração", "click");
    assert.match(text(dialog(app)), /Suas mudanças ficam no modelo Festa para a próxima vez\. Voltar ao modelo original .*Criar 7 tarefas$/);
    // abrir uma: o Quando, com o Outro
    click(dialog(app), /^Encomendar o bolo e os doces 7 dias/);
    click(dialog(app), "3 dias antes");
    const cake = () => app._form.tarefas.find((t) => t.nome.startsWith("Encomendar"));
    assert.deepEqual([cake().dias, cake().outro], [3, null]);
    click(dialog(app), "Outro");
    fire(dialog(app), "Quantos dias antes", "input", { target: { value: "" } });
    assert.match(text(dialog(app)), /Escreva quantos dias antes/);
    click(dialog(app), "Criar 7 tarefas");
    assert.match(app.avisos.at(-1)[0], /^Quando: de 0 a 730 dias/);
    fire(dialog(app), "Quantos dias antes", "input", { target: { value: "10" } });
    assert.equal(cake().dias, 10);
    // tirar uma, e o Desfazer
    click(dialog(app), "Tirar");
    assert.equal(app._form.tarefas.length, 7);
    assert.match(app.avisos.at(-1)[0], /^Encomendar o bolo.*: fora do modelo$/);
    app.avisos.at(-1)[1].run();
    assert.equal(app._form.tarefas.length, 8);
    // a nova, sem nome, não entra
    click(dialog(app), "Adicionar tarefa");
    const newOne = app._form.tarefas.at(-1);
    app._form.prepOpen = 0;
    click(dialog(app), "Criar 8 tarefas");
    assert.deepEqual([app._missing, app._form.prepOpen, app.avisos.at(-1)[0]], [`prep-${newOne.id}`, newOne.id, "Escreva o nome da tarefa"]);
    field(app, 0, "Alugar  as cadeiras");
    click(dialog(app), "Casa");
    const before = app.avisos.length;
    click(dialog(app), "Criar 8 tarefas");
    assert.match(text(dialog(app)), /Criando…$/);
    await app._savePrepare(); // de novo no meio: não faz nada
    await app.criou(before + 1);
    assert.equal(app.avisos.at(-1)[0], "8 tarefas no ResolvIA");
    assert.equal(app._sheet, "event", "volta para o compromisso");
    assert.ok(app.itens().includes("Alugar as cadeiras") && !app.itens().includes("Comprar a decoração"));
    const stored0 = app.api.preparosStore.data.preparos.modelos.festa.tarefas;
    assert.deepEqual(stored0.find((t) => t.nome === "Comprar a decoração"), { nome: "Comprar a decoração", dias: 10, fora: true });
    assert.equal(JSON.parse(localStorage.getItem("cronologia.todo_list")), "todo.casa");
    // na próxima, o modelo da casa, e o Voltar ao modelo original
    const e2 = app.put("Aniversário do Beto", 90);
    app._openSheet("event", { ev: e2 });
    app._openPrepare(e2);
    assert.equal(app._form.tarefas.length, 9);
    click(dialog(app), "Voltar ao modelo original");
    assert.equal(app._form.tarefas.length, 8);
    app._form.tarefas = app._form.tarefas.map((t) => ({ ...t, fora: true }));
    await app._savePrepare();
    assert.equal(app.avisos.at(-1)[0], "Marque pelo menos uma tarefa");
  });

  it("um modelo novo pede o nome; fica para a próxima, e dá para apagar e desfazer", async () => {
    const app = await newApp();
    const e = app.put("Mutirão da horta", 10);
    app._openSheet("event", { ev: e });
    app._openPrepare(e);
    assert.deepEqual([app._form.modelo, app._form.tarefas], ["", []]);
    app._savePrepare(); // o que falta: sem esperar (a tela de mentira não desenha)
    assert.equal(app.avisos.at(-1)[0], "Escolha o modelo");
    click(dialog(app), "Novo modelo");
    app._savePrepare();
    assert.deepEqual([app.avisos.at(-1)[0], app._missing], ["Escreva o nome do modelo", "nome"]);
    controls(dialog(app)).find((c) => /id="prep-template"/.test(c.attrs)).on.input({ target: { value: "Horta" } });
    field(app, 0, "Comprar as mudas");
    assert.doesNotMatch(text(dialog(app)), /Tirar/, "com uma só, não dá para tirar");
    const before = app.avisos.length;
    field(app, 0, "", "keydown", { key: "Enter", preventDefault() {} });
    await app.criou(before + 1);
    assert.equal(app.avisos.at(-1)[0], "1 tarefa no ResolvIA");
    const e2 = app.put("Horta da escola", 30);
    app._openSheet("event", { ev: e2 });
    app._openPrepare(e2);
    assert.match(app._form.modelo, /^m/, "o nome do modelo da casa sugere");
    click(dialog(app), "Apagar o modelo Horta");
    await waits(150);
    assert.deepEqual([app.avisos.at(-1)[0], app._form.modelo, Object.keys(app.api.preparosStore.data.preparos.modelos).length], ["Modelo Horta apagado", "", 0]);
    app.avisos.at(-1)[1].run();
    await waits(150);
    assert.equal(Object.values(app.api.preparosStore.data.preparos.modelos)[0].nome, "Horta");
  });

  it("o Desfazer do Tirar devolve só aquela tarefa, no lugar dela: o que foi escrito depois fica", async () => {
    const app = await newApp();
    const e = app.put("Aniversário da Ana", 60);
    app._openSheet("event", { ev: e });
    app._openPrepare(e);
    const names = () => app._form.tarefas.map((t) => t.nome);
    const before = names();
    const [cake, last] = [app._form.tarefas[3], app._form.tarefas.at(-1)];
    app._prepRemove(cake);
    const undo = app.avisos.at(-1)[1].run;
    app._prepChange(app._form.tarefas[0].id, { nome: "Lista de convidados" });
    app._prepNew();
    app._prepChange(app._form.tarefas.at(-1).id, { nome: "Alugar as cadeiras" });
    undo();
    undo(); // de novo: ela já está lá
    assert.deepEqual(names(), ["Lista de convidados", ...before.slice(1), "Alugar as cadeiras"]);
    // a última, e o Desfazer de outra festa: não mexe nesta
    app._setForm({ tarefas: app._form.tarefas.slice(0, -1) });
    app._prepRemove(last);
    const undoLast = app.avisos.at(-1)[1].run;
    undoLast();
    assert.equal(names().at(-1), last.nome);
    app._prepRemove(last);
    app._openPrepare(app.put("Festa do Beto", 60));
    const other = names();
    app.avisos.at(-1)[1].run();
    assert.deepEqual(names(), other);
  });

  it("fechar com as tarefas mudadas pergunta antes; sem mudança (abrir uma para ver), fecha direto", async () => {
    const app = await newApp();
    const e = app.put("Aniversário da Ana", 60);
    const opened = (more) => {
      app._openSheet("event", { ev: e });
      app._openPrepare(e, more);
    };
    opened();
    click(dialog(app), /^Encomendar o bolo e os doces 7 dias/); // só abriu a linha
    app._requestClose();
    assert.notEqual(app._sheet, "preparar");
    opened(true);
    field(app, 0, "Alugar as cadeiras");
    app._requestClose();
    assert.deepEqual([app._sheet, app._leaving], ["preparar", true]);
    assert.match(text(app._renderLeave()), /^Salvar as mudanças\? .*Descartar Salvar$/);
    const before = app.avisos.length;
    await app._leaveSave();
    await app.criou(before + 1);
    assert.equal(app.avisos.at(-1)[0], "1 tarefa no ResolvIA");
    assert.deepEqual([app._sheet, app.itens(app._prepLists()[0].id).concat(app.itens()).includes("Alugar as cadeiras")], ["event", true]);
  });

  it("o erro fica dito e a janela aberta", async () => {
    const app = await newApp();
    const e = app.put("Viagem para a serra", 20);
    app._openSheet("event", { ev: e });
    app._openPrepare(e);
    app.api.prepsCreate = async () => { throw new Error("A lista não respondeu."); };
    await app._savePrepare();
    assert.match(app.avisos.at(-1)[0], /^Não consegui preparar/);
    assert.deepEqual([app._sheet, app._form.prepBusy], ["preparar", false]);
    app.api.prepsCreate = async () => ({ criadas: 2, faltam: 5 });
    await app._savePrepare();
    assert.equal(app.avisos.at(-1)[0], "2 de 7 no ResolvIA. As outras entram sozinhas.");
    app.api.prepsModel = async () => { throw new Error("x"); };
    await app._deletesModel({ id: "mx", nome: "Horta" });
    assert.match(app.avisos.at(-1)[0], /^Não consegui apagar/);
  });
});

describe("na ficha do compromisso, no Apagar e no Agora", () => {
  async function isReady() {
    const app = await newApp();
    const e = app.put("Viagem para a serra", 20);
    app._openSheet("event", { ev: e });
    app._openPrepare(e);
    app._form.lista = "todo.casa";
    const before = app.avisos.length;
    await app._savePrepare();
    await app.criou(before + 1);
    app.k = `${CAL}|${e.uid}`;
    return { app, e };
  }
  it("a lista: concluir, somar mais, e a lixeira com o Desfazer", async () => {
    const { app, e } = await isReady();
    assert.equal(app._renderPrepButton(e), nothing, "já preparado: sem o Preparar");
    assert.match(text(app._renderPreps(e)), /^Preparativos · 0 de 7 feitas 0 de 7 feitas Conferir os documentos Hoje Reservar onde ficar /);
    let done = null;
    app._todoDone = (t, on) => (done = [t.uid, on]);
    click(app._renderPreps(e), "Concluir Conferir os documentos");
    assert.deepEqual(done, [app.feitos()[app.k].tarefas[0].uid, true]);
    click(app._renderPreps(e), "Adicionar tarefa");
    assert.deepEqual([app._sheet, app._form.mais, app._form.tarefas.length], ["preparar", true, 1]);
    assert.match(text(dialog(app)), /^Adicionar tarefa .* Tarefas Tarefa nova 7 dias antes/);
    assert.doesNotMatch(text(dialog(app)), /Modelo|Lista do ResolvIA/);
    field(app, 0, "Calibrar os pneus");
    let before = app.avisos.length;
    await app._savePrepare();
    await app.criou(before + 1);
    assert.match(text(app._renderPreps(e)), /0 de 8 feitas/);
    click(app._renderPreps(e), "Apagar as tarefas que faltam");
    before = app.avisos.length;
    await app.criou(before + 1);
    assert.equal(app.avisos.at(-1)[0], "8 tarefas saíram do ResolvIA");
    assert.equal(app._renderPreps(e), nothing);
    app.avisos.at(-1)[1].run();
    await app.criou(before + 2);
    assert.equal(app.avisos.at(-1)[0], "Preparativos de Viagem para a serra de volta");
    assert.match(text(app._renderPreps(e)), /0 de 8 feitas/);
  });
  it("o que entra depois, o vencido, o feito e o que alguém tirou da lista", async () => {
    const { app, e } = await isReady();
    const p = { lista: "todo.casa", nome: "x", data: dayPlus(20), tarefas: [{ nome: "A", dias: 1, prazo: dayPlus(-2), uid: "u1" }, { nome: "B", dias: 0, prazo: "", uid: "u2" }, { nome: "C", dias: 0, prazo: dayPlus(3) }, { nome: "D", dias: 1, prazo: dayPlus(1), uid: "u4", feita: true }, { nome: "E", dias: 1, uid: "u5", saiu: true }] };
    app._prepOf = () => p;
    const v = text(app._renderPreps(e));
    assert.match(v, /1 de 4 feitas A Venceu .* B No dia C Entrando na lista… D Feita/);
    p.tarefas = [];
    assert.match(text(app._renderPreps(e)), /nenhuma tarefa Nenhuma tarefa na lista\. Adicionar tarefa$/);
    app.api.prepsDelete = async () => { throw new Error("x"); };
    await app._deletesPrep(e, p);
    assert.match(app.avisos.at(-1)[0], /^Não consegui apagar/);
  });
  it("apagar o compromisso: a chave, ligada de início; desligada, as tarefas ficam", async () => {
    let { app, e } = await isReady();
    app._askDelete(e);
    assert.match(text(app._renderPrepDelete()), /^Apagar também as 7 tarefas dos preparativos As que faltam fazer, no ResolvIA\./);
    await app._form.run();
    await waits(100);
    assert.ok(!app.itens().includes("Arrumar as malas"));
    ({ app, e } = await isReady());
    app._askDelete(e);
    fire(app._renderPrepDelete(), "Apagar também as 7 tarefas dos preparativos", "change", { target: { checked: false } });
    await app._form.run();
    await waits(100);
    app.api._pushHome();
    await waits(110);
    assert.ok(app.itens().includes("Arrumar as malas"));
    assert.equal(app._renderPrepsNow(), nothing, "a pessoa já disse: o Agora não pergunta");
    app.api.prepsKeep = async () => { throw new Error("x"); };
    await app._prepAfter("k", false);
    assert.match(app.avisos.at(-1)[0], /^O compromisso saiu, mas as tarefas não/);
    app._form = { prepN: 1, prepSai: true };
    assert.match(text(app._renderPrepDelete()), /^Apagar também a tarefa dos preparativos/);
    app._form = { prepN: 0 };
    assert.equal(app._renderPrepDelete(), nothing);
  });
  it("saiu da agenda por outro caminho: o Agora pergunta; Deixar e Apagar as tarefas", async () => {
    for (const [button, stays, notice] of [["Deixar", true, "As tarefas continuam no ResolvIA"], ["Apagar as tarefas", false, "7 tarefas saíram do ResolvIA"]]) {
      const { app, e } = await isReady();
      await app.api.deleteEvent(CAL, e.uid, { antes: e.raw });
      app.api._pushHome();
      await waits(110);
      assert.match(text(app._renderPrepsNow()), /^Preparativos Viagem para a serra saiu da agenda \(era .*\)\. 7 tarefas continuam no ResolvIA\. Deixar Apagar as tarefas$/);
      const before = app.avisos.length;
      click(app._renderPrepsNow(), button);
      await app.criou(before + 1);
      assert.equal(app.avisos.at(-1)[0], notice);
      assert.equal(app.itens().includes("Arrumar as malas"), stays);
      assert.equal(app._renderPrepsNow(), nothing);
    }
    const { app, e } = await isReady();
    app._ix = () => ({ preparos: { on: true, feitos: { k: { nome: "Festa", data: dayPlus(5), sumiu: true, tarefas: [{ nome: "A", uid: "u1" }] } } } });
    assert.match(text(app._renderPrepsNow()), /1 tarefa continua no ResolvIA/);
    app.api.prepsDelete = async () => { throw new Error("x"); };
    click(app._renderPrepsNow(), "Apagar as tarefas");
    await waits(20);
    assert.match(app.avisos.at(-1)[0], /^Não consegui/);
    app._fullOn = () => true;
    assert.equal(app._renderPrepsNow(), nothing, "na Tela cheia, não");
    assert.ok(e.uid);
  });
});
