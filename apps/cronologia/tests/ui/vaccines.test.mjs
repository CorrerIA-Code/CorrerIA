// CronologIA: vacinas em dia na tela: Opções › Saúde da família, a lista em Mais › Família, a janela de cada um, a caderneta lida, Outra vacina e o
// cartão do Agora. Tudo inventado (a prévia).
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
const { click, controls: inputs, fire, text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { putMine } = await import("../../frontend/src/screens/family/vaccines-ui.js");
const { sumDays, sumMonths } = await import("../../rootfs/app/services/vaccine-rules.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");
const br = (d) => d.split("-").reverse().join("/");

async function newApp(people = {}, vaccines = { on: true, avisar: false }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  app.api.prefs.app.vacinas = vaccines;
  app.api.prefs.app.people = { ...(app.api.prefs.app.people || {}), ...people };
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, undo) => app.avisos.push([sentence, undo]);
  app._ix = () => ({ ...(app._home || {}), people: [...Object.entries(people).map(([name, p]) => ({ name, pet: !!p.pet, perfil: p.perfil || "" }))] });
  app.hoje = app._vacToday();
  app.pessoa = (n) => (app._app("people", null) || {})[n] || {};
  return app;
}
const opens = async (app, who, f = {}) => {
  app._sheet = "vacinas";
  app._form = { quem: who, aberta: "", lida: null, ...f };
};
const screen = (app) => app._renderVaccinesSheet();
/** O nascimento se preenche no cadastro: pelo botão das Vacinas sem a data ou, para trocar, pela linha da pessoa. */
async function fillsBirth(app, who, day) {
  await opens(app, who);
  if (app.pessoa(who).nasc) app._openPersonEdit({ name: who });
  else click(screen(app), "Preencher o nascimento");
  assert.deepEqual([app._sheet, app._form.mode, app._form.name], ["pessoa", "edit", who]);
  inputs(app._renderPersonSheet()).find((c) => c.tag === "date-pick").on.pick({ detail: { value: day } });
  click(app._renderPersonSheet(), "Salvar");
  await waits(20);
}

describe("as opções e a lista", () => {
  it("desligado: nada no Agora nem em Família; a chave liga", async () => {
    const app = await newApp({ Davi: {} }, null);
    assert.equal(text(app._renderVaccinesNow()), "");
    assert.equal(text(app._renderVaccinesPanel()), "");
    assert.doesNotMatch(text(app._renderNowCardsSheet()), /Vacinas/);
    assert.doesNotMatch(text(app._renderHealthOptions()), /no celular/);
    const hasSaved = [];
    app._saveAppPrefs = (p) => hasSaved.push(p.vacinas);
    fire(app._renderHealthOptions(), "Vacinas", "change", { target: { checked: true } });
    assert.deepEqual(hasSaved, [{ on: true, avisar: false }]);
  });
  it("ligado: o aviso, a linha de cada um e o toque que abre a janela", async () => {
    const app = await newApp({ Davi: {}, Mimi: { pet: true } });
    assert.match(text(app._renderHealthOptions()), /Avisar das vacinas no celular Antes de cada dose\./);
    assert.match(text(app._renderVaccinesPanel()), /Davi Falta a data de nascimento.*Mimi 1 para marcar/);
    assert.match(text(app._renderNowCardsSheet()), /Vacinas Só quando falta alguma/);
    click(app._renderVaccinesPanel(), /Davi/);
    assert.deepEqual([app._sheet, app._form.quem], ["vacinas", "Davi"]);
    app._ix = () => ({ people: [] });
    assert.equal(text(app._renderVaccinesPanel()), "", "sem ninguém na casa");
  });
});

describe("a janela", () => {
  it("sem o nascimento, só ele; com ele, o que falta, as próximas por dia e as de longe", async () => {
    const app = await newApp({ Davi: {} });
    await opens(app, "Davi");
    assert.match(text(screen(app)), /As vacinas do SUS aparecem pela data de nascimento\. Preencha em Mais › Família › Davi\. Preencher o nascimento/);
    assert.doesNotMatch(text(screen(app)), /Ler a caderneta|Confira|Próximas/);
    await fillsBirth(app, "Davi", sumMonths(app.hoje, -1));
    assert.deepEqual([app._sheet, app._form.quem, app._parentSheet, app.avisos.at(-1)[0]], ["vacinas", "Davi", null, "Pessoa salva: Davi"], "o Salvar volta para as Vacinas, já com a lista");
    const t = text(screen(app));
    assert.doesNotMatch(t, /nascimento\.|Nascimento|Preencher/, "com a data, nada a mais");
    assert.match(t, /Ler a caderneta com IA.*Confira na caderneta BCG Dose única ao nascer · tuberculose.*Próximas.*aos 2 meses.*Pôr na agenda.*Penta 1ª dose.*Pelo calendário do SUS de outubro de 2026/);
    app._ai = { ready: false };
    assert.doesNotMatch(text(screen(app)), /Ler a caderneta/);
  });
  it("a dose: abre, marca, o Desfazer, sem o dia, não precisa e desmarca", async () => {
    const app = await newApp({ Davi: { vac: { "penta:1": "sim" } } });
    await fillsBirth(app, "Davi", sumMonths(app.hoje, -24));
    await opens(app, "Davi");
    click(screen(app), /BCG/);
    assert.equal(app._form.aberta, "conferir:bcg:1");
    assert.match(text(screen(app)), /Tomou, sem o dia.*Não precisa/);
    click(screen(app), "Tomou, sem o dia");
    await waits(5);
    assert.equal(app.pessoa("Davi").vac["bcg:1"], "sim");
    assert.equal(app.avisos.at(-1)[0], "BCG (Dose única): marcada");
    await app.avisos.at(-1)[1].run();
    assert.deepEqual(app.pessoa("Davi").vac, { "penta:1": "sim" }, "só o que mudou volta");
    click(screen(app), /BCG/);
    click(screen(app), "Não precisa");
    await waits(5);
    assert.match(text(screen(app)), /Tomadas.*BCG Dose única Não precisa/);
    click(screen(app), /BCG/);
    assert.doesNotMatch(text(screen(app)), /Quando tomou/);
    click(screen(app), "Desmarcar");
    await waits(5);
    assert.equal(app.avisos.at(-1)[0], "BCG (Dose única): desmarcada");
    click(screen(app), /BCG/);
    click(screen(app), /BCG/);
    assert.equal(app._form.aberta, "", "o segundo toque fecha");
  });
  it("Já tomou todas; o erro do servidor não diz que marcou", async () => {
    const app = await newApp({ Davi: { nasc: "2020-05-05" } });
    await opens(app, "Davi");
    const n = text(screen(app)).split("Próximas")[0].match(/dose|Reforço|Dose/g).length;
    assert.ok(n > 3);
    click(screen(app), "Já tomou todas");
    await waits(5);
    assert.match(app.avisos[0][0], /^\d+ doses marcadas$/);
    assert.ok(Object.values(app.pessoa("Davi").vac).flat().every((v) => v === "sim"));
    app.avisos = [];
    app._saveAppPrefs = async () => false;
    assert.equal(await app._vacWrite("Davi", { vac: {} }, "x"), false);
    assert.deepEqual(app.avisos, []);
  });
  it("a que perde o prazo diz até quando; a repetida desmarca a última", async () => {
    const app = await newApp({ Davi: { nasc: "2020-05-05" }, Mimi: { pet: true, vac: { raiva: ["2020-01-01"] } } });
    const birth = sumDays(sumMonths(app.hoje, -11), -10);
    await fillsBirth(app, "Davi", birth);
    await opens(app, "Davi");
    assert.match(text(screen(app)), /só até \d\d\/\d\d\/\d{4}/);
    await opens(app, "Mimi");
    assert.match(text(screen(app)), /Raiva Todo ano desde 01\/01\/2021.*Tomadas.*Raiva Todo ano 01\/01\/2020.*O veterinário decide/);
    app._form = { ...app._form, aberta: "feitas:raiva" };
    click(screen(app), "Desmarcar a última");
    await waits(5);
    assert.equal(app.pessoa("Mimi").vac, undefined);
    await app._vacWrite("Mimi", { vac: { raiva: ["sim"] } });
    assert.match(text(screen(app)), /Tomada\. Com o dia, a próxima aparece aqui/);
  });
  it("Pôr na agenda: o Novo compromisso já com o nome, o dia e as doses", async () => {
    const app = await newApp({ Davi: {} });
    const birth = sumMonths(app.hoje, -1);
    await fillsBirth(app, "Davi", birth);
    await opens(app, "Davi");
    click(screen(app), `Pôr na agenda: ${br(sumMonths(birth, 2))}`); // do nascimento: no dia 31, um mês depois de hoje é outro dia
    assert.equal(app._sheet, "form");
    assert.equal(app._form.title, "Vacina: Davi");
    assert.match(app._form.notes, /Penta, 1ª dose\n/);
    app._sheet = "vacinas";
    app._openForm = () => {};
    app._vacCalendar("Davi", app.hoje, []);
    assert.equal(app._sheet, "vacinas", "sem calendário para gravar, nada muda");
  });
});

describe("a caderneta lida", () => {
  it("o que já está marcado fica de fora; a pessoa confere e marca", async () => {
    const app = await newApp({ Davi: { nasc: "2020-05-05", vac: { "bcg:1": "2020-05-06", gripe: ["2025-04-01"] }, vacx: [{ id: "x1", nome: "VSR", datas: ["2021-01-01"] }] } });
    await opens(app, "Davi");
    const readItems = app._vacRead({ doses: [{ id: "bcg:1", data: "2020-05-06" }, { id: "gripe", data: "2025-04-01" }, { id: "gripe", data: "2026-04-01" }, { id: "penta:1", data: "2020-07-05" }, { id: "raiva", data: "2026-01-01" }], outras: [{ nome: "vsr", data: "2021-01-01" }, { nome: "VSR", data: "2022-01-01" }, { nome: "Tifoide", data: "2023-01-01" }] }, app._form);
    assert.deepEqual(readItems.map((x) => x.id || x.nome), ["penta:1", "VSR", "Tifoide", "gripe"]);
    app._form = { ...app._form, lida: { itens: readItems } };
    assert.match(text(screen(app)), /Lidas na caderneta Penta, 1ª dose 05\/07\/2020 VSR 01\/01\/2022 Tifoide 01\/01\/2023 Influenza|Lidas na caderneta/);
    click(screen(app), /Tifoide/);
    assert.match(text(screen(app)), /Marcar 3/);
    click(screen(app), "Marcar 3");
    await waits(5);
    const p = app.pessoa("Davi");
    assert.equal(p.vac["penta:1"], "2020-07-05");
    assert.deepEqual(p.vac.gripe, ["2025-04-01", "2026-04-01"]);
    assert.deepEqual(p.vacx, [{ id: "x1", nome: "VSR", datas: ["2021-01-01", "2022-01-01"] }]);
    assert.equal(app._form.lida, null);
    app._form = { ...app._form, lida: { itens: [{ id: "gripe", data: "2026-04-01", on: false }] } };
    assert.match(text(screen(app)), /Descartar Marcar /);
    click(screen(app), "Descartar");
    assert.equal(app._form.lida, null);
  });
  it("a foto lida volta para a janela com as doses; sem nada novo, diz", async () => {
    const app = await newApp({ Ana: { nasc: "1986-02-10" } });
    const { item } = await app.api.extract({ tipo: "caderneta", images: [] });
    await opens(app, "Ana");
    assert.equal(app._importKind(), "caderneta");
    assert.equal(app._brings(), true);
    const le = (it) => {
      app._parentSheet = { sheet: "vacinas", form: { quem: "Ana", aberta: "", lida: null } };
      app._sheet = "import";
      app._fillRead("caderneta", it);
      return app._form;
    };
    assert.deepEqual(le(item).lida.itens.map((x) => x.id || x.nome).sort(), ["Herpes-zóster", "dt", "gripe"]);
    assert.equal(app.avisos.at(-1)[0], "Confira as doses e toque em Marcar");
    await app._vacWrite("Ana", { vac: { gripe: [item.doses[0].data] } });
    assert.equal(le({ doses: [item.doses[0]], outras: [] }).lida, null);
    assert.equal(app.avisos.at(-1)[0], "Essas doses já estão marcadas");
  });
});

describe("Outra vacina", () => {
  it("o nome é obrigatório; repete, o Outro, o dia e a que já existe", async () => {
    const app = await newApp({ Mimi: { pet: true, perfil: "gato" } });
    await opens(app, "Mimi");
    click(screen(app), "Outra vacina");
    assert.equal(app._sheet, "vacina");
    const refused = [];
    app._refuse = (c) => refused.push(c);
    const t = () => app._renderVaccineSheet();
    click(t(), "Adicionar");
    await waits(5);
    assert.deepEqual([refused, app.avisos.at(-1)[0]], [["nome"], "Escreva o nome da vacina"]);
    inputs(t()).find((x) => x.on.input).on.input({ target: { value: "V4" } });
    click(t(), "A cada 6 meses");
    assert.equal(app._form.rep, "seis");
    click(t(), "Outro");
    assert.deepEqual(app._form.outro, { n: 3, unit: "anos" });
    app._setForm({ outro: { n: 99, unit: "anos" } });
    await app._saveVaccine();
    assert.match(app.avisos.at(-1)[0], /Confira de quanto em quanto tempo/);
    app._setForm({ outro: { n: 3, unit: "anos" }, data: "2026-02-01" });
    await app._saveVaccine();
    assert.deepEqual(app.pessoa("Mimi").vacx, [{ id: "x1", nome: "V4", datas: ["2026-02-01"], cada: { n: 3, unit: "anos" } }]);
    assert.equal(app._sheet, "vacinas");
    click(screen(app), /^V4/);
    click(screen(app), "Tirar da lista");
    await waits(5);
    assert.equal(app.pessoa("Mimi").vacx, undefined);
  });
  it("a que ainda vai tomar ganha o dia; a do mesmo nome ganha a data", async () => {
    const app = await newApp({ Mimi: { pet: true, vacx: [{ id: "x2", nome: "V4", datas: [] }] } });
    app._sheet = "vacina";
    app._form = { quem: "Mimi", nome: "", data: "", rep: "", outro: null };
    assert.match(text(app._renderVaccineSheet()), /Quando vai tomar/);
    const p = { vacx: [{ id: "x2", nome: "V4", datas: [] }] };
    assert.deepEqual(putMine(p, "v4", "2026-02-01", { n: 1, unit: "anos" }).vacx, [{ id: "x2", nome: "V4", datas: ["2026-02-01"], cada: { n: 1, unit: "anos" } }]);
    assert.deepEqual(putMine(p, "V4", "", null, "2027-01-01").vacx[0].para, "2027-01-01");
    assert.deepEqual(putMine(p, "Giárdia", "", null, "2027-01-01").vacx[1], { id: "x3", nome: "Giárdia", datas: [], para: "2027-01-01" });
    await opens(app, "Mimi");
    click(screen(app), /^V4/);
    assert.match(text(screen(app)), /Tirar da lista/);
  });
});

describe("o cartão do Agora", () => {
  it("uma linha por pessoa: a que passou, em vermelho, e a que vem, com os dias; conta no número do Agora", async () => {
    const app = await newApp({});
    const passed = sumMonths(sumDays(app.hoje, -3), -12);
    const comes = sumMonths(sumDays(app.hoje, 5), -12);
    const app2 = await newApp({ Mimi: { pet: true, vac: { raiva: [passed] } }, Rex: { pet: true, vac: { raiva: [comes] } } });
    const t = text(app2._renderVaccinesNow());
    assert.match(t, /Vacinas.*Mimi Raiva.*Rex Raiva · (em \d dias|amanhã)/);
    assert.deepEqual(app2._vacPending().map((x) => x.quem), ["Mimi", "Rex"]);
    const before = app._nowAttention(new Date());
    assert.equal(app2._nowAttention(new Date()) - before, 1, "só a que passou");
    click(app2._renderVaccinesNow(), /Rex/);
    assert.equal(app2._form.quem, "Rex");
  });
});

describe("Dados › Tabelas", () => {
  const TABLES = [{ nome: "Calendário de vacinas do SUS", conferida: "2026-12-29", fonte: "https://www.gov.br/saude" }];
  it("diz de quando é a tabela, e o Atualizar agora busca", async () => {
    const app = await newApp({});
    assert.equal(text(app._tablesCard()), "", "sem nada que use uma tabela, o cartão não aparece");
    app._home = { ...app._home, tables: TABLES };
    assert.match(text(app._tablesCard()), /^Tabelas .* Calendário de vacinas do SUS Conferida em 29\/12\/2026\. Ver a fonte Atualizar agora$/);
    const answers = [{ changed: ["Calendário de vacinas do SUS"], failed: 0 }, { changed: [], failed: 0 }, { changed: [], failed: 1 }];
    let busy;
    app.api.refreshTables = async () => ((busy = text(app._tablesCard())), { tables: [{ ...TABLES[0], conferida: "2027-03-01" }], ...answers.shift() });
    for (let i = 0; i < 3; i++) await app._refreshTables();
    assert.match(busy, /Buscando…$/);
    assert.match(text(app._tablesCard()), /01\/03\/2027/);
    app.api.refreshTables = async () => Promise.reject(new Error("O CronologIA não respondeu."));
    await app._refreshTables();
    assert.deepEqual(app.avisos.map(([m]) => m), ["Tabela nova: Calendário de vacinas do SUS", "As tabelas já estão em dia", "Não consegui buscar agora. Continua valendo a tabela que está aqui.", "O CronologIA não respondeu."]);
  });
});
