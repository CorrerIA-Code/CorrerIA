// integrations/flights.js e ferramentas voos/gerenciar_voo/cotas (AirLabs API v9 nas Férias).
// Dados inventados (Ana, Beto, LA3021, G31234, TST -> EXM).
import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { bankOf, kept, tmpDir, makeLog, at } from "./helpers.mjs";
import { Flights, cleanCode, cleanDate, timeOf, normalizeStatus, MAX_FLIGHTS, STATUSES, AIRLABS_BASE } from "../rootfs/app/integrations/flights.js";
import { Store } from "../rootfs/app/data/store.js";
import { Home } from "../rootfs/app/services/home.js";
import { Tools } from "../rootfs/app/ai/tools.js";

let dir;
beforeEach(() => {
  dir = tmpDir("cronologia-voos-");
});
afterEach(() => {
  fs.rmSync(dir, { recursive: true, force: true });
});

function fakeFetch(routeList) {
  return async (url) => {
    const u = new URL(url);
    const route = u.pathname.split("/").pop();
    const fn = routeList[route];
    if (!fn) return { ok: false, status: 404, json: async () => ({ error: { code: "not_found", message: "Not found" } }) };
    const r = await fn(u);
    const status = r.status ?? 200;
    return { ok: status >= 200 && status < 300, status, json: async () => r.body ?? r };
  };
}

describe("integrations/flights.js — utilitários", () => {
  it("normaliza código IATA, data e hora", () => {
    assert.equal(cleanCode(" la-3021 "), "LA3021");
    assert.equal(cleanCode("g3 1234"), "G31234");
    assert.equal(cleanCode("TP88"), "TP88");
    assert.equal(cleanCode("invalido!"), "");
    assert.equal(cleanCode(""), "");

    assert.equal(cleanDate("2026-12-20"), "2026-12-20");
    assert.equal(cleanDate("2026-02-30"), "");
    assert.equal(cleanDate("20/12/2026"), "");

    assert.equal(timeOf("2026-12-20 14:35"), "14:35");
    assert.equal(timeOf("2026-12-20T08:05:00Z"), "08:05");
    assert.equal(timeOf("sem hora"), "");
  });

  it("normaliza status da AirLabs (incluindo en-route e desconhecido)", () => {
    assert.equal(normalizeStatus(null), null);
    const st = normalizeStatus(
      {
        status: "en-route",
        airline_iata: "la",
        dep_iata: "tst",
        arr_iata: "exm",
        dep_time: "2026-12-20 14:00",
        dep_estimated: "2026-12-20 14:25",
        dep_terminal: "2",
        dep_gate: "14",
        dep_delayed: 25,
        arr_time: "2026-12-20 15:30",
      },
      "2026-12-20T13:00:00.000Z",
    );
    assert.equal(st.situacao, "active");
    assert.equal(st.situacao_txt, "Em voo");
    assert.equal(st.origem, "TST");
    assert.equal(st.destino, "EXM");
    assert.equal(st.atraso_min, 25);
    assert.equal(st.portao_partida, "14");

    const desc = normalizeStatus({ status: "outro", delayed: -5 });
    assert.equal(desc.situacao, "unknown");
    assert.equal(desc.atraso_min, 0);
  });
});

describe("integrations/flights.js — Voos (chaves, CRUD, AirLabs e alertas)", () => {
  it("salva e apaga chave sem vazar no estado e valida CRUD", () => {
    const v = new Flights({ dir, banco: bankOf(dir), log: makeLog() });
    assert.equal(v.estado().tem_chave, false);
    assert.equal(v.estado().cota, null);

    const e1 = v.saveKey("chave-secreta-123");
    assert.equal(e1.tem_chave, true);
    assert.equal(e1.cota, null, "antes da primeira resposta, nenhum número");
    assert.ok(!JSON.stringify(e1).includes("chave-secreta-123"));

    assert.throws(() => v.adicionar({ codigo: "xx", data: "2026-12-20" }), { code: "invalid_code" });
    assert.throws(() => v.adicionar({ codigo: "LA3021", data: "ruim" }), { code: "invalid_date" });

    const f1 = v.adicionar({ codigo: "la 3021", data: "2026-12-20", nota: "Ida" });
    assert.equal(f1.codigo, "LA3021");
    // duplicado atualiza nota
    const f1b = v.adicionar({ codigo: "LA3021", data: "2026-12-20", nota: "Ida manhã" });
    assert.equal(f1b.id, f1.id);
    assert.equal(f1b.nota, "Ida manhã");
    assert.equal(v.listItems().length, 1);

    assert.equal(v.remover(f1.id), true);
    assert.equal(v.remover("inexistente"), false);
    assert.equal(v.remover(""), false);

    // limite máximo
    for (let i = 1; i <= MAX_FLIGHTS; i += 1) v.adicionar({ codigo: `LA${1000 + i}`, data: "2026-12-20" });
    assert.throws(() => v.adicionar({ codigo: "LA9999", data: "2026-12-20" }), { code: "limit" });

    const e2 = v.saveKey(null);
    assert.equal(e2.tem_chave, false);
    assert.equal(e2.cota, null);
  });

  it("testa chave e trata erros de autenticação, cota, rede e API", async () => {
    const now = at(2026, 12, 16, 10, 0);
    let mode = "ok";
    const v = new Flights({
      dir,
      banco: bankOf(dir),
      log: makeLog(),
      fetchFn: fakeFetch({
        ping: async () => {
          if (mode === "net") throw new Error("ECONNREFUSED");
          if (mode === "auth") return { status: 401, body: { error: { code: "unknown_api_key", message: "bad" } } };
          if (mode === "quota") return { status: 429, body: { error: { code: "month_limit_exceeded", message: "limit" } } };
          if (mode === "api") return { status: 500, body: { error: { code: "internal", message: "Falha interna" } } };
          return { status: 200, body: { request: { key: { limits_by_month: 1000 } }, response: { pong: true } } };
        },
      }),
    });

    assert.equal((await v.testar(now)).ok, false);
    v.saveKey("k-test");

    const ok = await v.testar(now);
    assert.equal(ok.ok, true);
    assert.equal(ok.cota.usadas, 1);
    assert.equal(ok.cota.restam, 999);

    // mês seguinte zera a cota
    assert.equal(v.cota(at(2027, 1, 2, 10, 0)).usadas, 0);

    mode = "auth";
    const rAuth = await v.testar(now);
    assert.equal(rAuth.ok, false);
    assert.match(rAuth.msg, /recusou a chave/i);

    mode = "quota";
    const rQuota = await v.testar(now);
    assert.equal(rQuota.ok, false);
    assert.match(rQuota.msg, /limite/i);

    mode = "net";
    const rNet = await v.testar(now);
    assert.equal(rNet.ok, false);
    assert.match(rNet.msg, /Não consegui falar/i);

    mode = "api";
    const rApi = await v.testar(now);
    assert.equal(rApi.ok, false);
    assert.match(rApi.msg, /Falha interna/);
  });

  it("consulta /flight, faz reserva em /schedules, respeita cache e envia alertas sem repetir", async () => {
    const now = at(2026, 12, 20, 12, 0);
    const notices = [];
    let liveResp = {
      status: "scheduled",
      airline_iata: "LA",
      dep_iata: "TST",
      arr_iata: "EXM",
      dep_time: "2026-12-20 14:00",
      dep_estimated: "2026-12-20 14:20",
      dep_terminal: "2",
      dep_gate: "12",
      dep_delayed: 20,
    };
    let schedResp = [
      { status: "scheduled", dep_iata: "TST", arr_iata: "EXM", dep_time: "2026-12-20 18:00" },
    ];
    let failNotify = false;
    const v = new Flights({
      dir,
      banco: bankOf(dir),
      log: makeLog(),
      notify: async (t, m, tag) => {
        if (failNotify) throw new Error("ha off");
        notices.push({ t, m, tag });
      },
      fetchFn: fakeFetch({
        flight: async (u) => {
          const codeId = u.searchParams.get("flight_iata");
          if (codeId === "G31234") return { status: 404, body: { error: { code: "not_found" } } };
          if (codeId === "AD9999") return { status: 404, body: { error: { code: "not_found" } } };
          return { status: 200, body: { request: { key: { limits_by_month: 1000 } }, response: liveResp } };
        },
        schedules: async (u) => {
          const codeId = u.searchParams.get("flight_iata");
          if (codeId === "AD9999") return { status: 200, body: { request: { key: { limits_by_month: 1000 } }, response: [] } };
          return { status: 200, body: { request: { key: { limits_by_month: 1000 } }, response: schedResp } };
        },
      }),
    });

    v.saveKey("k-voo");
    const f1 = v.adicionar({ codigo: "LA3021", data: "2026-12-20", nota: "Ida" });
    v.adicionar({ codigo: "G31234", data: "2026-12-20", nota: "Conexão" });
    const f3 = v.adicionar({ codigo: "TP88", data: "2026-12-30", nota: "Distante" });

    // soAtivos atualiza só f1 e f2 (dentro de ontem..amanhã), pula f3
    const r1 = await v.refreshAll({ soAtivos: true, agora: now });
    assert.equal(r1.atualizados, 2);
    assert.equal(notices.length, 2); // atraso + portão do LA3021
    assert.match(notices[0].t, /atrasado/i);
    assert.match(notices[1].t, /Portão/i);

    // segunda chamada dentro de 10 min usa cache e não avisa de novo
    const rCache = await v.refreshFlight(f1.id, { agora: at(2026, 12, 20, 12, 5) });
    assert.equal(rCache.cache, true);
    assert.equal(notices.length, 2);

    // portão muda e voo é cancelado -> avisa só os novos
    liveResp = { ...liveResp, status: "cancelled", dep_gate: "15", dep_delayed: 20 };
    const r2 = await v.refreshFlight(f1.id, { forcar: true, agora: at(2026, 12, 20, 12, 20) });
    assert.equal(r2.alertas.length, 2);
    assert.match(r2.alertas[0].titulo, /cancelado/i);
    assert.match(r2.alertas[1].titulo, /Mudou o portão/i);

    // voo não encontrado em nenhum endpoint devolve null
    assert.equal(await v.queryCode("AD9999", { data: "2026-12-20", agora: now }), null);

    // falha no notify não quebra atualização
    failNotify = true;
    liveResp = { ...liveResp, dep_gate: "20" };
    await v.refreshFlight(f1.id, { forcar: true, agora: at(2026, 12, 20, 12, 40) });

    // voo inexistente
    await assert.rejects(() => v.refreshFlight("v-nao-existe"), { code: "not_found" });
    // f3 continua sem status
    assert.equal(v.listItems().find((x) => x.id === f3.id).status, null);
  });
});

describe("Ferramentas do CorrerIA + Home.notifyFlight", () => {
  it("o aviso do voo que nenhum celular recebeu (o Home Assistant reiniciando) sai na consulta seguinte, também o do cancelado", async () => {
    const [sent, now] = [[], (h, mi = 0) => at(2026, 12, 20, h, mi)];
    let down = true;
    const send = async (m) => (down ? Promise.reject(new Error("reiniciando")) : sent.push(m.service_data.title));
    const home = new Home({ store: new Store(dir, makeLog()), ha: { ready: true, send, subscribe: () => ({ unsubscribe() {} }) }, log: makeLog(), calState: () => new Map() });
    home.persons.set("person.ana", { id: "person.ana", name: "Ana", trackers: ["device_tracker.ana"] });
    home.targets.add("mobile_app_ana");
    const response = { status: "cancelled", dep_iata: "TST", arr_iata: "EXM", dep_time: "2026-12-20 14:00", dep_gate: "9" };
    const flights = new Flights({ dir, banco: bankOf(dir), log: makeLog(), notify: (t, m, tag) => home.notifyFlight(t, m, tag), fetchFn: fakeFetch({ flight: async () => ({ status: 200, body: { response } }) }) });
    flights.saveKey("k-cancelado");
    flights.adicionar({ codigo: "LA3021", data: "2026-12-20" });
    await flights.refreshAll({ soAtivos: true, agora: now(10) });
    assert.deepEqual(sent, []);
    down = false;
    for (const mi of [15, 30]) await flights.refreshAll({ soAtivos: true, agora: now(10, mi) });
    assert.deepEqual(sent, ["CronologIA · ✈️ Voo LA3021 cancelado", "CronologIA · ✈️ Portão do voo LA3021"], "uma vez só");
  });
  it("expõe voos, gerenciar_voo e cotas no Ferramentas e envia notifyFlight", async () => {
    const now = at(2026, 12, 20, 10, 0);
    const store = new Store(dir, makeLog());
    const sent = [];
    const ha = {
      ready: true,
      send: async (m) => {
        sent.push(m);
        return null;
      },
      subscribe: () => ({ unsubscribe() {} }),
    };
    const home = new Home({ store, ha, log: makeLog(), calState: () => new Map() });
    home.persons.set("person.ana", { id: "person.ana", name: "Ana", trackers: ["device_tracker.ana"] });
    home.targets.add("mobile_app_ana");

    const nSent = await home.notifyFlight("✈️ Voo LA3021", "Portão 14", "cronologia-voo-1");
    assert.equal(nSent, 1);
    assert.equal(sent[0].domain, "notify");
    assert.equal(sent[0].service, "mobile_app_ana");
    assert.match(sent[0].service_data.title, /^CronologIA · /);

    const flights = new Flights({
      dir,
      banco: bankOf(dir),
      log: makeLog(),
      notify: (t, m, tag) => home.notifyFlight(t, m, tag),
      fetchFn: fakeFetch({
        flight: async () => ({
          status: 200,
          body: {
            request: { key: { limits_by_month: 1000 } },
            response: { status: "active", dep_iata: "TST", arr_iata: "EXM", dep_time: "2026-12-20 14:00", dep_gate: "9" },
          },
        }),
      }),
    });
    flights.saveKey("k-ferr");

    const toolDef = new Tools({
      voos: flights,
      store,
      home,
      gerencia: null,
      calStates: () => new Map(),
      fetchEvents: async () => [],
      createEvent: async () => {},
      updateEvent: async () => {},
      deleteEvent: async () => {},
      log: makeLog(),
    });

    const add = await toolDef.callFn("gerenciar_voo", { acao: "adicionar", codigo: "LA3021", data: "2026-12-20", nota: "Ida" }, {}, now);
    assert.match(add.texto, /LA3021/);

    const lst = JSON.parse((await toolDef.callFn("voos", {}, {}, now)).texto);
    assert.equal(lst.voos.length, 1);
    assert.equal(lst.voos[0].status.portao_partida, "9");

    const one = JSON.parse((await toolDef.callFn("voos", { codigo: "LA3021" }, {}, now)).texto);
    assert.equal(one.encontrado, true);

    const quotas = JSON.parse((await toolDef.callFn("cotas", {}, {}, now)).texto);
    assert.equal(quotas.app, "CronologIA");
    assert.equal(quotas.apis[0].nome, "AirLabs");
    assert.ok(quotas.apis[0].usadas >= 1);

    const rem = await toolDef.callFn("gerenciar_voo", { acao: "remover", codigo: "LA3021" }, {}, now);
    assert.match(rem.texto, /apagado/);
    await assert.rejects(() => toolDef.callFn("gerenciar_voo", { acao: "remover", codigo: "LA3021" }, {}, now));
    // O mesmo número em dois dias (a ida de um e a volta do outro): a IA diz os dois, em vez de tirar ambos
    const [trip, other] = ["2026-12-21", "2026-12-28"].map((data) => flights.adicionar({ codigo: "LA3021", data }));
    await assert.rejects(() => toolDef.callFn("gerenciar_voo", { acao: "remover", codigo: "la 3021" }, {}, now), /Mais de um voo LA3021: 2026-12-21 .*, 2026-12-28 .*Mande o id/);
    await toolDef.callFn("gerenciar_voo", { acao: "remover", id: other.id }, {}, now);
    assert.deepEqual(flights.listItems().map((v) => v.id), [trip.id]);
    flights.remover(trip.id);
    await assert.rejects(() => toolDef.callFn("gerenciar_voo", { acao: "outra" }, {}, now));
    await assert.rejects(() => toolDef.callFn("voos", { codigo: "xx" }, {}, now));
    const upd = JSON.parse((await toolDef.callFn("voos", { atualizar: true }, {}, now)).texto);
    assert.equal(upd.tem_chave, true);

    // sem módulo voos: respostas limpas
    const toolsWithout = new Tools({
      store,
      home,
      gerencia: null,
      calStates: () => new Map(),
      fetchEvents: async () => [],
      createEvent: async () => {},
      updateEvent: async () => {},
      deleteEvent: async () => {},
      log: makeLog(),
    });
    assert.equal(JSON.parse((await toolsWithout.callFn("voos", {}, {}, now)).texto).tem_chave, false);
    assert.deepEqual(JSON.parse((await toolsWithout.callFn("cotas", {}, {}, now)).texto), { app: "CronologIA", apis: [] });
    await assert.rejects(() => toolsWithout.callFn("gerenciar_voo", { acao: "adicionar", codigo: "LA3021", data: "2026-12-20" }, {}, now));

    // refreshAll interrompe em erro de autenticação
    const vAuth = new Flights({
      dir,
      banco: bankOf(dir),
      log: makeLog(),
      fetchFn: fakeFetch({ flight: async () => ({ status: 401, body: { error: { code: "unknown_api_key" } } }) }),
    });
    vAuth.saveKey("k-ruim");
    vAuth.adicionar({ codigo: "LA3021", data: "2026-12-20" });
    vAuth.adicionar({ codigo: "G31234", data: "2026-12-20" });
    const rStop = await vAuth.refreshAll({ forcar: true, agora: now });
    assert.equal(rStop.atualizados, 0);
  });
});

describe("integrations/flights.js — os casos de borda", () => {
  it("utilitários sem valor e o status com os outros nomes da AirLabs", () => {
    assert.equal(cleanDate(undefined), "");
    assert.equal(timeOf(undefined), "");
    const s = normalizeStatus({ airline_icao: "tam", dep_icao: "sbgr", arr_icao: "sbrj", delayed: 12, dep_gate: null }, "2026-12-20T10:00:00.000Z");
    assert.deepEqual([s.situacao, s.situacao_txt, s.companhia, s.origem, s.destino, s.atraso_min, s.portao_partida], ["unknown", STATUSES.unknown, "TAM", "SBGR", "SBRJ", 12, ""]);
  });

  it("a classe: o endereço de sempre, os dados vazios, a cota de outro mês e o limite guardado", async () => {
    const v = new Flights({ dir, banco: bankOf(dir), base: "" });
    assert.equal(v.base, AIRLABS_BASE.replace(/\/+$/, ""));
    assert.equal(new Flights({ dir, banco: bankOf(dir), base: "http://airlabs.test/api///" }).base, "http://airlabs.test/api");
    await assert.rejects(v._askFor("ping"), { code: "no_key" });
    v._writeData({});
    assert.deepEqual(kept(dir, "voos"), { voos: [], cota: null });
    v.saveKey("chave-ana");
    v._writeData({ cota: { mes: "2026-01", usadas: 5, limite: 0 } });
    assert.equal(v.cota(new Date(2026, 11, 20)), null, "a AirLabs não disse o limite");
    v._writeData({ cota: { mes: "2026-01", usadas: 5, limite: 25000 } });
    assert.deepEqual(v.cota(new Date(2026, 11, 20)), { mes: "2026-12", usadas: 0, limite: 25000, restam: 25000, real: false }, "o último que ela disse, no mês novo");
    v._count(null, new Date(2026, 11, 20));
    v._count({ limits_by_month: 500 }, new Date(2026, 11, 20));
    assert.deepEqual(v.cota(new Date(2026, 11, 20)), { mes: "2026-12", usadas: 2, limite: 500, restam: 498, real: false }, "a resposta sem o limite não muda nada; o plano novo, sim");
    v._writeData({ cota: { mes: "2026-12", usadas: "x", limite: 1000 } });
    assert.equal(v.cota(new Date(2026, 11, 20)).usadas, 0, "usadas que não é número");
    v._writeData({ cota: { mes: "2026-12", usadas: 3 } });
    assert.equal(v._count(null, new Date(2026, 11, 20)).usadas, 4, "sem o limite, só a conta daqui");
  });

  it("os pedidos: erro sem mensagem, não achado sem o request, resposta vazia, a data em texto e a programação", async () => {
    let resp;
    const v = new Flights({
      dir,
      banco: bankOf(dir),
      base: "http://airlabs.test/api/v9",
      fetchFn: fakeFetch({
        ping: () => resp,
        flight: () => resp,
        schedules: () => ({ response: [{ flight_iata: "LA3021", dep_iata: "GRU" }, { flight_iata: "LA3021", dep_iata: "GIG", dep_time: "2026-12-21 09:00" }] }),
      }),
    });
    v.saveKey("chave-ana");
    resp = { status: 500, body: { error: { code: "boom" } } };
    await assert.rejects(v._askFor("ping"), { code: "api", message: "A AirLabs respondeu 500." });
    resp = { status: 404, body: { error: { code: "not_found", message: "Not found" } } };
    assert.equal(await v._askFor("ping"), null, "não achado: conta e devolve nada");
    resp = { body: {} };
    assert.equal(await v._askFor("ping"), null, "sem response");
    // o voo ao vivo que vem em lista: vai para a programação; sem a data (ou com outra), a primeira
    resp = { response: [{ x: 1 }] };
    assert.equal((await v.queryCode("LA3021", { agora: "2026-12-20T10:00:00Z" })).origem, "GRU");
    assert.equal((await v.queryCode("LA3021", { data: "2026-12-30", agora: "2026-12-20T10:00:00Z" })).origem, "GRU", "a data que não bate: a primeira");
    v._askFor = async () => {
      throw new Error("");
    };
    assert.deepEqual(await v.testar(), { ok: false, msg: "Não deu para testar a AirLabs agora." });
  });

  it("o mesmo número voa todo dia: o cancelado de hoje não avisa nem encerra o de amanhã", async () => {
    const [notices, asked] = [[], []];
    const flight = (day, more = {}) => ({ flight_iata: "LA3021", dep_iata: "GRU", arr_iata: "GIG", dep_time: `2026-12-${day} 14:00`, status: "scheduled", ...more });
    let schedules = [flight("20", { status: "cancelled" })];
    const v = new Flights({
      dir,
      banco: bankOf(dir),
      base: "http://airlabs.test/api/v9",
      avisar: async (t) => notices.push(t),
      fetchFn: fakeFetch({ flight: () => (asked.push("flight"), { response: flight("20", { status: "cancelled" }) }), schedules: () => (asked.push("schedules"), { response: schedules }) }),
    });
    v.notify = async (t) => notices.push(t);
    v.saveKey("chave-ana");
    const { id } = v.adicionar({ codigo: "LA3021", data: "2026-12-21" });
    const at = (h, m = 0) => new Date(Date.UTC(2026, 11, 20, h, m));
    const first = await v.refreshFlight(id, { agora: at(12) });
    assert.deepEqual([first.voo.status.situacao, first.voo.status.origem, first.voo.status.partida_prev, notices], ["scheduled", "GRU", "", []], "só a rota");
    assert.equal(v._activeInDialog(first.voo, at(12)), true, "continua acompanhado");
    // sem a hora ainda, de hora em hora: de 15 em 15 minutos, um voo só gastava a cota do mês
    asked.length = 0;
    for (const m of [15, 30, 45]) await v.refreshFlight(id, { agora: at(12, m) });
    assert.deepEqual(asked, []);
    // quando a programação já traz o dia dele, vale
    schedules = [flight("20"), flight("21", { dep_gate: "7" })];
    const then = await v.refreshFlight(id, { agora: at(13, 1) });
    assert.deepEqual([then.voo.status.partida_prev, notices.length], ["2026-12-21 14:00", 1], "o portão");
  });

  it("o voo que a AirLabs não conhece é procurado de hora em hora", async () => {
    let n = 0;
    const none = () => (n++, { status: 404, body: { error: { code: "not_found" } } });
    const v = new Flights({ dir, banco: bankOf(dir), base: "http://airlabs.test/api/v9", fetchFn: fakeFetch({ flight: none, schedules: none }) });
    v.saveKey("chave-ana");
    const { id } = v.adicionar({ codigo: "ZZ9999", data: "2026-12-20" });
    for (let q = 0; q < 8; q++) await v.refreshFlight(id, { agora: new Date(Date.UTC(2026, 11, 20, 12, q * 15)) });
    assert.equal(n, 4, "duas perguntas por vez, em 2 vezes nas 2 horas");
    await v.refreshFlight(id, { forcar: true, agora: new Date(Date.UTC(2026, 11, 20, 13, 50)) });
    assert.equal(n, 6, "o Atualizar pergunta na hora");
  });

  it("os avisos: sem status novo, sem rota, sem horário e sem terminal; na janela sem status", async () => {
    const v = new Flights({ dir, banco: bankOf(dir) });
    assert.deepEqual(await v._notifyIfChanged({ id: "v1", codigo: "LA3021" }, null), []);
    const flight = { id: "v1", codigo: "LA3021", avisado: "x" };
    const av = await v._notifyIfChanged(flight, { situacao: "scheduled", atraso_min: 15, portao_partida: "B7" });
    assert.deepEqual(av.map((a) => a.msg), ["LA3021 atrasou 15 min · Portão B7.", "LA3021: embarque no Portão B7."]);
    assert.deepEqual(flight.avisado, { atraso: 15, portao: "B7" });
    assert.equal(v._activeInDialog({ data: "2026-12-20" }, new Date(2026, 11, 20)), true, "sem status ainda: na janela");
  });

  it("atualizar todos: sem chave, nada; a chave recusada para; outro erro segue para o próximo", async () => {
    const notices = [];
    const log = { info() {}, warn: (m) => notices.push(m) };
    const refusal = new Flights({ dir: `${dir}/a`, banco: bankOf(`${dir}/a`), base: "http://airlabs.test/api/v9", log, fetchFn: fakeFetch({ flight: () => ({ status: 401, body: {} }) }) });
    assert.equal((await refusal.refreshAll()).atualizados, 0, "sem chave");
    refusal.saveKey("chave-beto");
    refusal.adicionar({ codigo: "G31234", data: "2026-12-20" });
    refusal.adicionar({ codigo: "LA3021", data: "2026-12-21" });
    await refusal.refreshAll({ agora: "2026-12-20T10:00:00Z" });
    assert.equal(notices.length, 1, "a chave recusada: para no primeiro");
    const failure = new Flights({ dir: `${dir}/b`, banco: bankOf(`${dir}/b`), base: "http://airlabs.test/api/v9", log, fetchFn: fakeFetch({ flight: () => ({ status: 500, body: { error: { message: "Falhou" } } }) }) });
    failure.saveKey("chave-beto");
    failure.adicionar({ codigo: "G31234", data: "2026-12-20" });
    failure.adicionar({ codigo: "LA3021", data: "2026-12-21" });
    await failure.refreshAll({ agora: "2026-12-20T10:00:00Z" });
    assert.equal(notices.length, 3, "outro erro: tenta os dois");
  });

  it("o que muda enquanto a consulta anda fica: a cota dela, um voo posto e um tirado", async () => {
    const v = new Flights({
      dir,
      banco: bankOf(dir),
      base: "http://airlabs.test/api/v9",
      fetchFn: fakeFetch({
        flight: () => {
          v.adicionar({ codigo: "G31234", data: "2026-12-21" });
          v.remover("AD4050");
          return { request: { key: { limits_by_month: 1000 } }, response: { status: "scheduled", dep_iata: "GRU", arr_iata: "GIG" } };
        },
      }),
    });
    v.saveKey("chave-ana");
    const { id } = v.adicionar({ codigo: "LA3021", data: "2026-12-20" });
    v.adicionar({ codigo: "AD4050", data: "2026-12-20" });
    const now = at(2026, 12, 20, 10);
    await v.refreshFlight(id, { agora: now });
    assert.deepEqual(kept(dir, "voos").voos.map((x) => [x.codigo, x.status && x.status.origem]), [["LA3021", "GRU"], ["G31234", null]]);
    assert.equal(v.cota(now).usadas, 1);
  });

  it("o banco não respondeu: a tela fica sem os voos, e nada é gravado por cima até ler; o banco refeito os recebe", () => {
    const notices = [];
    const bank = bankOf(dir);
    new Flights({ dir, banco: bank }).adicionar({ codigo: "LA3021", data: "2026-12-20" });
    const { lerSe: readIf } = bank;
    bank.lerSe = () => {
      throw new Error("EIO: de mentira");
    };
    const v = new Flights({ dir, banco: bank, log: { info() {}, warn: (m) => notices.push(m) } });
    assert.deepEqual(v.listItems(), []);
    assert.throws(() => v.adicionar({ codigo: "G31234", data: "2026-12-20" }), /EIO/);
    assert.deepEqual(notices, ["Não consegui ler os voos: EIO: de mentira"]);
    bank.lerSe = readIf;
    v.adicionar({ codigo: "G31234", data: "2026-12-20" });
    assert.deepEqual(kept(dir, "voos").voos.map((x) => x.codigo), ["LA3021", "G31234"]);
    bank.gravar("voos", { voos: [], cota: null }); // a cópia de ontem, sem eles
    bank.aoRefazer.at(-1)();
    assert.equal(kept(dir, "voos").voos.length, 2);
    bank.gravar = () => {
      throw new Error("ENOSPC: de mentira");
    };
    bank.aoRefazer.at(-1)();
    assert.equal(notices.at(-1), "Não consegui gravar os voos: ENOSPC: de mentira");
  });
});
