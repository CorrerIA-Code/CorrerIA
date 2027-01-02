// Dados: exportar (o .ics, o .csv, o .json, o .zip e o banco), importar, restaurar, Apagados e Começar do zero, pelos pedidos da tela.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveApp } from "./live-app.mjs";

const NOON = Date.parse("2027-03-10T12:00:00-03:00");
mock.timers.enable({ apis: ["Date"], now: NOON });
const app = await liveApp({ cals: ["calendar.casa", "calendar.remedios", "calendar.ana"] });
const { home, store, context, wiring, calendars, model, call, http } = app;
const CASA = "calendar.casa";
const MEDS = "calendar.remedios";
const OWNERS = [{ id: "u-ana", is_owner: true }, { id: "u-beto", is_owner: false, group_ids: [] }];
app.answers["config/auth/list"] = () => OWNERS;
const state = (id, v, attributes = {}) => calendars.setCalState(id, { entity_id: id, state: v, attributes: { supported_features: model.calendars[id].features, ...attributes } });
const routine = (summary, more = {}) => ({ summary, start: "2027-03-15T10:00:00", end: "2027-03-15T11:00:00", rrule: "FREQ=WEEKLY", description: "#rotina", ...more });
const names = (cal) => [...new Set(model.calendars[cal].events.map((e) => e.summary))].sort();
const spy = (owner, name, answer) => mock.method(owner, name, () => answer);
const args = (s) => s.mock.calls.map((c) => c.arguments);
beforeEach(() => {
  for (const id of app.cals) ((model.calendars[id].events = []), app.sync(id), state(id, "off"));
  Object.assign(store.data, { checks: {}, calendars: {}, kind_cals: [] });
  context.ha.ready = true;
  app.log.length = 0;
});
afterEach(() => mock.restoreAll());

describe("Exportar", () => {
  it("cada formato com o tipo e o nome dele", async () => {
    app.put(CASA, routine("Varrer"));
    for (const [format, type, start] of [["csv", "text/csv; charset=utf-8", ""], ["json", "application/json; charset=utf-8", "{"], ["zip", "application/zip", "PK"], ["banco", "application/vnd.sqlite3", "SQLite format 3"]]) {
      const r = await http("GET", `/api/export/${format}`);
      assert.deepEqual([r.status, r.headers["Content-Type"]], [200, type], format);
      assert.match(r.headers["Content-Disposition"], new RegExp(`filename="cronologia-2027-03-10[^"]*\\.${format === "banco" ? "db" : format}"`));
      assert.ok(r.body.subarray(0, 20).toString("latin1").replace("ï»¿", "").startsWith(start), format);
      if (format === "json") assert.deepEqual(r.json.events.map((c) => [c.entity_id, c.events.map((e) => e.summary)]), [[CASA, ["Varrer"]]]);
      if (format === "csv") assert.match(r.body.toString("utf8"), /Varrer/);
    }
  });

  it("o banco, só quem administra; sem conexão, nenhum arquivo sai", async () => {
    const r = await http("GET", "/api/export/banco", { user: "u-beto" });
    assert.deepEqual([r.status, r.json], [403, { error: "Só quem administra baixa o banco de dados.", code: "unauthorized" }]);
    context.ha.ready = false;
    mock.method(context.ha, "whenReady", () => Promise.reject(new Error("fora")));
    for (const format of ["json", "zip", "csv"]) assert.deepEqual((await http("GET", `/api/export/${format}`)).json, { error: "Sem conexão com o Home Assistant. Tente de novo." });
  });
});

describe("Exportar o calendário (.ics)", () => {
  const ics = async (start, end, calendarsAsked = CASA) => http("GET", `/api/export/ics?calendars=${calendarsAsked}&start=${start}&end=${end}`);
  const titles = (r) => [...r.body.toString("utf8").matchAll(/SUMMARY:(.*)\r?\n/g)].map((m) => m[1]).sort();

  it("só o que cai no período; o que encosta na ponta fica de fora, e o que se repete vai inteiro", async () => {
    app.put(CASA, { summary: "Antes", start: "2027-03-31T22:00:00", end: "2027-04-01T00:00:00" }); // acaba na hora em que o período começa
    app.put(CASA, { summary: "Cruza", start: "2027-03-31T23:00:00", end: "2027-04-01T00:30:00" });
    app.put(CASA, { summary: "Dentro", start: "2027-04-10T10:00:00", end: "2027-04-10T11:00:00" });
    app.put(CASA, { summary: "Depois", start: "2027-05-01T00:00:00", end: "2027-05-01T01:00:00" }); // começa na hora em que o período acaba
    app.put(CASA, routine("Toda semana", { start: "2027-01-04T10:00:00", end: "2027-01-04T11:00:00" }));
    app.put(CASA, routine("Série que acabou", { start: "2027-01-04T10:00:00", end: "2027-01-04T11:00:00", rrule: "FREQ=WEEKLY;COUNT=3" }));
    const r = await ics("2027-04-01T03:00:00.000Z", "2027-05-01T03:00:00.000Z"); // abril, no fuso de São Paulo
    assert.equal(r.status, 200);
    assert.deepEqual(titles(r), ["Cruza", "Dentro", "Toda semana"]);
    assert.match(r.body.toString("utf8"), /RRULE:FREQ=WEEKLY/);
    assert.match(r.headers["Content-Disposition"], /2027-03-10/);
  });

  it("a série não perde o dia em que o período acaba", async () => {
    // 1 de junho de 2028 é uma quinta-feira, e a leitura vai só até o começo dela
    app.put(CASA, routine("Toda quinta", { start: "2027-03-11T10:00:00", end: "2027-03-11T11:00:00" }));
    const r = await ics("2027-03-11T03:00:00.000Z", "2028-06-01T03:00:00.000Z");
    assert.deepEqual(titles(r), ["Toda quinta"]);
    assert.doesNotMatch(r.body.toString("utf8"), /EXDATE/);
  });

  it("sem calendário, ou com um período errado, diz por quê; o calendário fora do ar não é erro da pessoa", async () => {
    for (const asked of ["", "light.sala"]) assert.deepEqual([(await ics("2027-04-01", "2027-05-01", asked)).status, (await ics("2027-04-01", "2027-05-01", asked)).json.error], [400, "Escolha pelo menos um calendário"]);
    const none = await http("GET", "/api/export/ics");
    assert.deepEqual([none.status, none.json.error], [400, "Escolha pelo menos um calendário"]);
    assert.equal((await ics("2027-05-01", "2027-04-01")).status, 400);
    app.site = () => app.json({}, 500);
    assert.equal((await ics("2027-04-01", "2027-05-01")).status, 502);
    app.site = null;
  });
});

describe("Importar", () => {
  const post = (body, more = {}) => http("POST", "/api/import", { body, ...more });

  it("só quem administra; o arquivo que não é um backup volta com o motivo", async () => {
    const no = await post("{}", { user: "u-beto" });
    assert.deepEqual([no.status, no.json], [403, { error: "Só quem administra importa dados.", code: "unauthorized" }]);
    const bad = await post("isto não é um backup");
    assert.equal(bad.status, 400);
    assert.ok(bad.json.error && bad.json.code);
  });

  it("o nome do arquivo decide se é um .zip, e vai para o registro; sem nome, «arquivo»", async () => {
    app.put(CASA, routine("Varrer"));
    const copy = (await http("GET", "/api/export/json")).body;
    assert.equal((await post(copy, { headers: { "x-file-name": encodeURIComponent("férias da Ana.json") } })).status, 200);
    assert.ok(app.log.some((l) => l.includes("importado de férias da Ana.json")));
    assert.equal((await post(copy)).status, 200);
    assert.ok(app.log.some((l) => l.includes("importado de arquivo")));
    assert.equal((await post(copy, { headers: { "x-file-name": "%E0%A4%A" } })).status, 200);
    assert.equal((await post(copy, { headers: { "x-file-name": "x.zip" } })).status, 400);
  });

  it("o erro que não diz qual é vem como «failed»; o grande demais, como 413", async () => {
    app.put(CASA, routine("Varrer"));
    const copy = (await http("GET", "/api/export/json")).body;
    mock.method(store, "previousBackup", () => {
      throw new Error("o disco encheu");
    });
    const r = await post(copy);
    assert.deepEqual([r.status, r.json.code], [400, "failed"]);
    const big = await post(Buffer.alloc(30 * 1024 * 1024 + 1));
    assert.deepEqual([big.status, big.json.error], [413, "O arquivo passa de 30 MB, o máximo para importar."]);
  });
});

describe("Restaurar: os eventos do app que faltam voltam", () => {
  const copy = async () => (await http("GET", "/api/export/json")).json;
  const restore = (raw) => http("POST", "/api/import", { body: raw }).then((r) => (assert.equal(r.status, 200, JSON.stringify(r.json)), r.json));

  it("o que foi apagado volta ao calendário dele; o que está lá não é criado de novo", async () => {
    app.put(CASA, routine("Varrer"));
    app.put(CASA, routine("Regar", { start: "2027-03-16T10:00:00", end: "2027-03-16T11:00:00" }));
    const raw = await copy();
    model.calendars[CASA].events = model.calendars[CASA].events.filter((e) => e.summary !== "Regar");
    app.sync(CASA);
    const r = await restore(raw);
    assert.deepEqual([r.events, r.haviam, r.faltou, r.traz_eventos], [1, 1, [], true]);
    assert.deepEqual([names(CASA), model.calendars[CASA].events.length], [["Regar", "Varrer"], 2]);
  });

  it("o calendário que mudou de endereço é achado pelo nome; o que está fora do ar fica para depois, e a resposta diz", async () => {
    store.setCalendar(MEDS, { name: "Remédios da casa" });
    app.put(MEDS, routine("Losartana", { description: "#remedio\nQuem toma: Ana" }));
    const raw = await copy();
    model.calendars[MEDS].events = [];
    app.sync(MEDS);
    raw.events[0].entity_id = "calendar.antigo";
    assert.equal((await restore(raw)).events, 1);
    assert.deepEqual(names(MEDS), ["Losartana"]);
    model.calendars[MEDS].events = [];
    app.sync(MEDS);
    raw.events[0].entity_id = MEDS;
    state(MEDS, "unavailable");
    const r = await restore(raw);
    assert.deepEqual([r.events, names(MEDS)], [0, []]);
    assert.ok(JSON.stringify(r.faltou).includes("Remédios da casa"), JSON.stringify(r.faltou));
  });

  it("o nome que o Home Assistant dá também serve para achar", async () => {
    app.put(CASA, routine("Varrer"));
    const raw = await copy();
    model.calendars[CASA].events = [];
    app.sync(CASA);
    state(CASA, "off", { friendly_name: "Agenda da casa" });
    store.setCalendar(CASA, { name: "Nossa agenda" });
    Object.assign(raw.events[0], { entity_id: "calendar.antigo", name: "Agenda da casa" });
    assert.equal((await restore(raw)).events, 1);
    assert.deepEqual(names(CASA), ["Varrer"]);
  });

  it("o que mudou pelo app depois do backup é o mesmo: não volta em dobro, nem em outro calendário nem com outro número", async () => {
    for (const to of [MEDS, CASA]) {
      for (const id of app.cals) ((model.calendars[id].events = []), app.sync(id), (model.calendars[id].features = 3), state(id, "off"));
      const uid = app.put(CASA, routine("Varrer"));
      const raw = await copy();
      // o Google só cria e apaga: toda mudança dá outro número ao evento
      await call("calendar/event/update", { entity_id: CASA, uid, event: routine("Varrer a garagem"), para: to });
      const [now] = model.calendars[to].events;
      assert.notEqual(now.uid, uid);
      const r = await restore(raw);
      assert.deepEqual([r.events, r.haviam, r.parecidos], [0, 1, []], to);
      assert.deepEqual([names(CASA), names(MEDS)], to === MEDS ? [[], ["Varrer a garagem"]] : [["Varrer a garagem"], []]);
    }
    for (const id of app.cals) model.calendars[id].features = 7;
  });

  it("o histórico dos Gráficos volta só quando o arquivo tem um", async () => {
    const back = spy(context.historyLog, "restaurar", true);
    app.put(CASA, routine("Varrer"));
    const raw = await copy();
    delete raw.historico;
    await restore(raw);
    assert.equal(back.mock.callCount(), 0);
    await restore({ ...raw, historico: { dias: {} } });
    assert.deepEqual(args(back), [[{ dias: {} }]]);
    assert.equal(app.log.filter((l) => l.includes("Histórico dos gráficos: voltou do backup")).length, 1);
  });

  it("o Adicionar do parecido cria mesmo assim; sem dizer qual, não", async () => {
    app.put(CASA, routine("Varrer"));
    const raw = await copy();
    await assert.rejects(call("cronologia/data/bring", { events: [] }), { code: "invalid_format", message: "Compromisso inválido" });
    raw.events[0].events[0] = { ...raw.events[0].events[0], uid: "de-outra-casa", start: "2027-03-17T15:00:00", end: "2027-03-17T16:00:00" };
    assert.equal((await call("cronologia/data/bring", { events: raw.events })).events, 1);
    assert.equal(model.calendars[CASA].events.length, 2);
  });

  it("uma versão ou um backup que não existe não muda nada", async () => {
    app.put(CASA, routine("Varrer"));
    for (const type of ["versions", "backups"]) for (const msg of [{}, { name: "../x.json" }, { name: "nao-ha.zip" }]) await assert.rejects(call(`cronologia/${type}/restore`, msg));
    const made = await call("cronologia/backups/create");
    model.calendars[CASA].events = [];
    app.sync(CASA);
    assert.equal((await call("cronologia/backups/restore", { name: made.name })).events, 1);
    store.setCalendar(CASA, { name: "Um nome" });
    await call("cronologia/data/reset");
    const versions = await call("cronologia/versions/list");
    const { name } = versions.find((v) => v.events === 1);
    assert.equal((await call("cronologia/versions/restore", { name })).events, 1);
    assert.deepEqual(names(CASA), ["Varrer"]);
  });
});

describe("Apagados e as cópias antigas", () => {
  it("voltar: os escolhidos, no calendário dito; um destino que não é calendário é recusado", async () => {
    const back = spy(wiring.deleted, "goBack", { voltaram: 1 });
    await call("cronologia/apagados/voltar", { ids: ["a", 2], entity_id: MEDS });
    await call("cronologia/apagados/voltar", { ids: "a" });
    await call("cronologia/apagados/voltar");
    assert.deepEqual(args(back), [[["a", "2"], MEDS], [["a"], ""], [[], ""]]);
    await assert.rejects(call("cronologia/apagados/voltar", { ids: ["a"], entity_id: "light.sala" }), { code: "invalid_format", message: "Não é um calendário" });
    assert.equal(back.mock.callCount(), 3);
  });

  it("o que foi apagado pela tela volta pelo Trazer de volta", async () => {
    const uid = app.put(CASA, routine("Varrer"));
    await call("calendar/event/delete", { entity_id: CASA, uid });
    assert.deepEqual(names(CASA), []);
    const [item] = await call("cronologia/apagados/list");
    await call("cronologia/apagados/voltar", { ids: [item.id] });
    assert.deepEqual(names(CASA), ["Varrer"]);
  });

  it("tirar as cópias: só as do calendário da chave", async () => {
    const read = [];
    mock.method(home.trocas, "casa", () => ({ ler: async (cal) => (read.push(cal), []) }));
    for (const keys of [[`${MEDS}|u1|20270310`], `${CASA}|u2|20270310`]) await call("cronologia/copias/tirar", { keys });
    assert.deepEqual(read, [MEDS, CASA]);
  });

  it("tirar as cópias sem dizer quais não tira nenhuma", async () => {
    const r = await call("cronologia/copias/tirar");
    assert.deepEqual([r.sairam, r.erro], [0, ""]);
  });
});

describe("Começar do zero", () => {
  const reset = () => call("cronologia/data/reset");

  it("apaga só o que o app pôs, e deixa o calendário escondido e o que não responde", async () => {
    app.put(CASA, routine("Varrer"));
    app.put(CASA, { summary: "Dentista", start: "2027-03-20T10:00:00", end: "2027-03-20T11:00:00" });
    app.put("calendar.ana", routine("Ler"));
    app.put(MEDS, routine("Losartana", { description: "#remedio\nQuem toma: Ana" }));
    store.setCalendar("calendar.ana", { hidden: true });
    store.data.kind_cals = [MEDS];
    state(MEDS, "unavailable");
    store.setCheck("k", { kind: "rotina" });
    const r = await reset();
    assert.deepEqual([r.events, r.checks], [1, 0]);
    assert.deepEqual(r.ficou, [{ nome: MEDS, eventos: 0, motivo: "sem_resposta", quais: [] }]);
    assert.deepEqual([names(CASA), names("calendar.ana"), names(MEDS)], [["Dentista"], ["Ler"], ["Losartana"]]);
  });

  it("a conexão que cai no meio: o que não saiu é dito, uma vez só cada um", async () => {
    for (const [i, name] of ["Aspirar", "Lavar", "Passar", "Varrer"].entries()) app.put(CASA, routine(name, { start: `2027-03-1${i + 5}T10:00:00`, end: `2027-03-1${i + 5}T11:00:00` }));
    let n = 0;
    app.answers["calendar/event/delete"] = () => {
      if (++n === 2) throw Object.assign(new Error("caiu"), { code: "disconnected" });
      return null;
    };
    const r = await reset();
    delete app.answers["calendar/event/delete"];
    assert.equal(n, 2);
    assert.deepEqual([r.events, r.ficou], [1, [{ nome: CASA, eventos: 3, motivo: "ficou", quais: ["Lavar", "Passar", "Varrer"] }]]);
  });

  it("um que o calendário recusa não impede os outros", async () => {
    for (const [i, name] of ["Aspirar", "Lavar", "Passar"].entries()) app.put(CASA, routine(name, { start: `2027-03-1${i + 5}T10:00:00`, end: `2027-03-1${i + 5}T11:00:00` }));
    let n = 0;
    app.answers["calendar/event/delete"] = () => {
      if (++n === 1) throw Object.assign(new Error("recusou"), { code: "failed" });
      return null;
    };
    const r = await reset();
    delete app.answers["calendar/event/delete"];
    assert.deepEqual([r.events, r.ficou], [2, [{ nome: CASA, eventos: 1, motivo: "ficou", quais: ["Aspirar"] }]]);
  });

  it("duas trocas ao mesmo tempo, não", async () => {
    const first = reset();
    await assert.rejects(reset(), { code: "busy" });
    await first;
  });
});
