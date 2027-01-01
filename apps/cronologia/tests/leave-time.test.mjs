// A Hora de sair (services/leave-time.js, services/leave-notice.js): o celular avisa quando sair para um compromisso com Local, com o trânsito que o
// EconomIA pergunta ao Google. Com um EconomIA e um Home Assistant de mentira e o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { TimeToLeave, RouteList, DO_NOT_LEAVE, durationLen } from "../rootfs/app/services/leave-notice.js";
import { arriveOrder, arriveText, cleanArrive, canLeave } from "../rootfs/app/services/leave-time.js";

const NOW = at(2026, 11, 2, 8, 0).getTime();
const [ANA, GOOGLE] = ["calendar.ana", "calendar.google_ana"];
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW });
  dir = tmpDir("cronologia-sair-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});
const as = (h, m = 0, d = 2) => `2026-11-${String(d).padStart(2, "0")}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00-03:00`;
const time = (h, m = 0) => at(2026, 11, 2, h, m).getTime();
const dentist = (extra = {}) => ({ uid: "dent", summary: "Dentista", start: as(15), end: as(16), location: "Clínica Boa Vista", ...extra });

/** O EconomIA de mentira: responde os minutos da vez (o último vale para as seguintes); um texto é o erro. */
function home({ eventos: events = [dentist()], minutos: minutesCount = [35], voos: flights = [], app = {}, tem: has = true, credito: credit } = {}) {
  const store = new Store(dir, makeLog());
  store.setApp({ sair_on: true, ...app });
  const sent = [];
  const ha = { ready: true, sent, falha: null, subscribe: () => ({ unsubscribe() {} }), on() {} };
  ha.send = async (msg) => (sent.push(msg), ha.falha && ha.falha(msg) ? Promise.reject(new Error("sem rede")) : null);
  const names = { [ANA]: "Ana", [GOOGLE]: "Trabalho" };
  const states = new Map(Object.keys(names).map((id) => [id, { state: "off", attributes: { friendly_name: names[id], supported_features: 7 } }]));
  const log = makeLog();
  store.setCalendar(GOOGLE, { avisa: true });
  const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => states, calReg: () => ({ [GOOGLE]: { platform: "google" }, [ANA]: { platform: "local_calendar" } }), gerencia: { state: { ligado: false } }, todos: null, onChange: () => {} });
  for (const id of Object.keys(names)) home.tracked.set(id, { sub: null, poll: null, events: id === ANA ? events : [], day: "2026-11-02", lido: true });
  home.persons.set("person.ana", { id: "person.ana", name: "Ana", trackers: ["device_tracker.cel_ana"] });
  home.targets = new Set(["mobile_app_cel_ana"]);
  const requests = [];
  const leave = home.sair;
  leave.voos = () => flights;
  leave.rotas = {
    info: () => (has ? {} : null),
    viagem: async (local, { sair: when }) => {
      requests.push([local, when]);
      const m = minutesCount.length > 1 ? minutesCount.shift() : minutesCount[0];
      if (typeof m === "string") throw new Error(m);
      return { lugar: "Clínica Boa Vista", endereco: "Rua das Flores, 120", lat: 1, lon: 2, minutos: m, sem_transito: 20, km: 12, ...(credit ? { credito: credit } : {}) };
    },
  };
  home.rebuild();
  const notices = () => sent.filter((m) => m.domain === "notify").map((m) => m.service_data);
  /** O relógio anda de 20 em 20 segundos, com o tick de cada volta. */
  const until = async (end) => {
    while (Date.now() < end) {
      mock.timers.setTime(Math.min(end, Date.now() + 20000));
      await leave.tick(Date.now());
    }
  };
  return { store, home, ha, log, sair: leave, pedidos: requests, avisos: notices, ate: until, minutos: minutesCount };
}
const title = (a) => String(a.title || a.message).replace("CronologIA · ", "");

describe("services/leave-time.js", () => {
  it("o que serve, em palavras e no pedido do CorrerIA", () => {
    assert.deepEqual([0, 10, 720, 721, -1, 1.5, "10", null].map(cleanArrive), [0, 10, 720, null, null, null, null, null]);
    assert.deepEqual([0, 10, 120].map(arriveText), ["na hora", "10 minutos antes", "2 horas antes"]);
    assert.deepEqual(["na hora", "Na Hora", "10 minutos antes", "2 horas", "nao"].map(arriveOrder), [0, 0, 10, 120, null]);
    for (const v of ["", "no dia", "2 dias", "logo"]) assert.equal(arriveOrder(v), undefined, v);
    assert.deepEqual([{ location: "Clínica" }, { location: "Clínica", allDay: true }, { location: " " }, { location: "https://meet.google.com/abc" }, {}].map(canLeave), [true, false, false, false, false]);
    assert.deepEqual([1, 35, 60, 95].map(durationLen), ["1 minuto", "35 minutos", "1 h", "1 h 35 min"]);
  });
});

describe("a hora de sair", () => {
  it("meia hora antes, a contagem na tela bloqueada; na hora, o aviso com o mapa, e a contagem sai", async () => {
    const { sair: leave, avisos: notices, ate: until, pedidos: requests, home: house, store } = home();
    leave.guarda(ANA, "dent", 0);
    await until(time(13, 54));
    assert.deepEqual(notices(), [], "sai às 14:25: a contagem começa às 13:55");
    assert.equal(requests[0][1], time(14, 15), "a primeira pergunta supõe 45 minutos");
    assert.deepEqual(house.sair.indice(), { tem: true, de: { [`${ANA}|dent`]: 0 }, agora: { [`${ANA}|dent|${as(15)}`]: { sai: time(14, 25), min: 35 } } });
    await until(time(13, 55));
    const [alive] = notices();
    assert.deepEqual([title(alive), alive.message], ["🚗 Saia às 14:25: Dentista", "35 minutos até Clínica Boa Vista"]);
    assert.deepEqual([alive.data.live_update, alive.data.chronometer, alive.data.when, alive.data.silent], [true, true, time(14, 25) / 1000, undefined]);
    assert.match(alive.data.tag, /^cronologia-saindo-\w+$/);
    await until(time(14, 26));
    const [, leaves, clean, ...more] = notices();
    assert.deepEqual([title(leaves), leaves.message], ["🚗 Hora de sair: Dentista", "35 minutos até Clínica Boa Vista, para chegar às 15:00."]);
    assert.deepEqual(leaves.data.actions, [{ action: "URI", title: "Abrir o mapa", uri: "https://www.google.com/maps/dir/?api=1&travelmode=driving&destination=Cl%C3%ADnica%20Boa%20Vista%2C%20Rua%20das%20Flores%2C%20120" }]);
    assert.deepEqual(clean, { message: "clear_notification", data: { tag: alive.data.tag } });
    await until(time(15, 5));
    assert.deepEqual(more, []);
    assert.equal(notices().length, 3, "uma vez só");
    assert.ok(requests.length <= 10, `${requests.length} consultas`);
    assert.deepEqual(Object.keys(store.data.sent), [`sair|${ANA}|dent|${as(15)}|${time(15)}`]);
  });

  it("chegar antes, o trânsito que muda (calado; 5 minutos a mais tocam) e o voo com o portão", async () => {
    const flights = [
      { codigo: "LA3021", data: "2026-11-02", status: { partida_prev: "2026-11-02 17:00", partida_est: "2026-11-02 17:20", terminal_partida: "2", portao_partida: "214" } },
      { codigo: "G31000", data: "2026-11-02", status: { partida_prev: "2026-11-02 08:00" } },
      { codigo: "AD2000", data: "2026-11-03", status: null },
    ];
    const { sair: leave, avisos: notices, ate: until, minutos: minutesCount } = home({ eventos: [dentist({ summary: "Aeroporto", location: "Aeroporto" })], voos: flights });
    leave.guarda(ANA, "dent", 10);
    await until(time(13, 50));
    assert.deepEqual([title(notices()[0]), notices()[0].message], ["🚗 Saia às 14:15: Aeroporto", "35 minutos até Clínica Boa Vista · Voo LA3021 às 17:20, terminal 2, portão 214"]);
    minutesCount.splice(0, 9, 38);
    await until(time(14, 5));
    const silenced = notices().at(-1);
    assert.deepEqual([title(silenced), silenced.data.silent, silenced.data.alert_once, silenced.data.push["interruption-level"]], ["🚗 Saia às 14:12: Aeroporto", true, true, "passive"]);
    minutesCount.splice(0, 9, 44);
    flights[0].status.portao_partida = "";
    await until(time(14, 8));
    const [topEdge, clean] = notices().slice(-2);
    assert.match(topEdge.message, /^44 minutos até Clínica Boa Vista, para chegar às 14:50\. Voo LA3021 às 17:20, terminal 2\.$/);
    assert.equal(clean.message, "clear_notification");
  });

  it("só o voo do mesmo dia que sai do começo do compromisso até 8 horas depois", () => {
    const { sair: leave } = home();
    const says = (when, status = {}) => {
      leave.voos = () => [{ codigo: "LA1", data: when.slice(0, 10), status: { partida_prev: when, ...status } }];
      return leave.flightOf(dentist({ summary: "Aeroporto" })); // às 15:00 de 2/11
    };
    assert.deepEqual(["14:59", "15:00", "23:00", "23:01"].map((h) => says(`2026-11-02 ${h}`)), ["", "Voo LA1 às 15:00", "Voo LA1 às 23:00", ""]);
    assert.equal(says("2026-11-01 16:00"), "", "o de ontem");
    assert.equal(says("2026-11-02 22:50", { partida_est: "2026-11-02 23:10" }), "", "atrasou para depois das 23h: vale a hora nova");
  });

  it("quanto dura o caminho, em palavras", () => {
    assert.deepEqual([1, 59, 60, 61, 95, 120].map(durationLen), ["1 minuto", "59 minutos", "1 h", "1 h 1 min", "1 h 35 min", "2 h"]);
  });

  it("o trânsito piora 5 minutos com tempo sobrando: toca de novo", async () => {
    const { sair: leave, avisos: notices, ate: until, minutos: minutesCount } = home({ minutos: [35] });
    leave.guarda(ANA, "dent", 0);
    await until(time(13, 56));
    minutesCount.splice(0, 9, 43);
    await until(time(14, 12));
    const a = notices().at(-1);
    assert.deepEqual([title(a), a.data.silent], ["🚗 Saia às 14:17: Dentista", undefined]);
  });

  it("pelo TomTom, o crédito que ele pede vai no aviso e na tela", async () => {
    const { sair: leave, avisos: notices, ate: until } = home({ credito: "© TomTom" });
    leave.guarda(ANA, "dent", 0);
    await until(time(13, 56));
    assert.match(notices().at(-1).message, /^35 minutos até Clínica Boa Vista \(© TomTom\)/);
    assert.equal(Object.values(leave.indice().agora)[0].credito, "© TomTom");
  });

  it("sem o trânsito até uma hora antes, um aviso diz; e o registro, uma vez", async () => {
    const { sair: leave, avisos: notices, ate: until, log, pedidos: requests } = home({ minutos: ["O Google não achou este lugar."] });
    leave.guarda(ANA, "dent", 0);
    await until(time(14, 30));
    assert.deepEqual(notices().map((a) => [title(a), a.message]), [["📅 Dentista", "Não consegui ver o trânsito até lá. Hoje às 15:00 · Clínica Boa Vista"]]);
    assert.equal(log.lines.filter((l) => /Hora de sair para «Dentista»/.test(l.join ? l.join(" ") : l)).length, 1);
    assert.ok(requests.length <= 10);
  });

  it("mudou o horário ou perdeu o aviso com a contagem na tela: ela sai; feito, férias, desligada e sem EconomIA: nada", async () => {
    const c = home();
    c.sair.guarda(ANA, "dent", 0);
    await c.ate(time(14, 0));
    assert.equal(c.avisos().length, 1);
    c.home.tracked.get(ANA).events = [dentist({ start: as(18), end: as(19) })];
    await c.ate(time(14, 1));
    assert.equal(c.avisos().at(-1).message, "clear_notification");
    await c.ate(time(17, 0));
    assert.equal(title(c.avisos().at(-1)), "🚗 Saia às 17:25: Dentista");
    c.ha.falha = (m) => m.service_data.message === "clear_notification";
    c.sair.guarda(ANA, "dent", null);
    await c.ate(time(17, 1));
    assert.equal(c.avisos().at(-1).message, "clear_notification");
    assert.equal(c.sair.viagens.size, 0);
    for (const [app, has] of [[{ sair_on: null }, true], [{ away: { from: "2026-11-01", to: "2026-11-05" } }, true], [{}, false]]) {
      const d = home({ app, tem: has });
      d.sair.guarda(ANA, "dent", 0);
      await d.sair.tick(time(14, 30));
      assert.deepEqual([d.avisos(), d.pedidos], [[], []], JSON.stringify(app));
    }
  });

  it("não vale no de dia todo, na reunião pela internet, num remédio nem num calendário que sumiu; vale no do Google", async () => {
    const events = [
      dentist({ uid: "dia", start: "2026-11-02", end: "2026-11-03" }), dentist({ uid: "web", location: "https://zoom.us/j/1" }),
      dentist({ uid: "rem", description: "[cronologia]\ntipo: remedio" }), dentist({ uid: "longe", start: as(9, 0, 9), end: as(10, 0, 9) }),
    ];
    const { sair: leave, pedidos: requests, home: house, store } = home({ eventos: events });
    for (const e of events.filter((x) => x.uid !== "rem")) leave.guarda(ANA, e.uid, 0);
    store.data.sair["calendar.sumiu|x"] = { min: 0, em: "2026-11-01T10:00:00.000Z" };
    await leave.tick(time(14, 0));
    assert.deepEqual(requests, []);
    house.tracked.get(GOOGLE).events = [dentist({ uid: "g" })];
    leave.achar = async () => `${GOOGLE}|g`;
    await leave.storeNew(GOOGLE, dentist(), 120);
    assert.equal(store.data.sair[`${GOOGLE}|g`].min, 120);
    await leave.tick(time(12, 0));
    assert.equal(requests.length, 1);
    leave.achar = async () => Promise.reject(new Error("não achei no calendário"));
    await leave.storeNew(GOOGLE, dentist(), 0);
  });

  it("uma volta de cada vez; e o que fica guardado segue o evento", async () => {
    const { sair: leave, store } = home();
    leave.busy = true;
    await leave.tick(time(14));
    assert.equal(leave.viagens.size, 0);
    leave.guarda(ANA, "dent", 15);
    store.seguir(new Map([[`${ANA}|dent`, { para: `${GOOGLE}|novo`, vezes: new Map() }]]));
    store.flush();
    assert.deepEqual(Object.keys(new Store(dir, makeLog()).data.sair), [`${GOOGLE}|novo`]);
    assert.deepEqual(new TimeToLeave({ store, log: makeLog(), home: {} }).tem(), false);
  });
});

describe("o EconomIA", () => {
  it("o pedido leva só o Local; o erro dele chega como veio; e a recusa diz o caminho", async () => {
    mock.timers.reset();
    const arrived = [];
    let answers = [200, { lugar: "Clínica", endereco: "Rua A", minutos: 12 }];
    const srv = http.createServer((req, res) => {
      let b = "";
      req.on("data", (x) => (b += x)).on("end", () => {
        arrived.push([req.method, req.url, req.headers["x-app"], JSON.parse(b)]);
        res.writeHead(answers[0], { "content-type": "application/json" }).end(JSON.stringify(answers[1]));
      });
    });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r));
    try {
      const routeList = new RouteList({ shareDir: dir, log: makeLog() });
      await assert.rejects(routeList.viagem("Clínica"), { message: DO_NOT_LEAVE });
      fs.mkdirSync(path.join(dir, "economia"));
      const writes = (more) => fs.writeFileSync(path.join(dir, "economia", "integracao.json"), JSON.stringify({ url: `http://127.0.0.1:${srv.address().port}`, chave: "k".repeat(40), compras: "/api/integracao/compras", compras_de: [], ...more }));
      writes({});
      assert.equal(routeList.info(), null);
      writes({ sair: "/api/integracao/sair" });
      assert.equal((await routeList.viagem(" Clínica \n Boa Vista ", { sair: NOW + 500 })).minutos, 12);
      await routeList.viagem("Clínica", { soLugar: true });
      assert.deepEqual(arrived, [["POST", "/api/integracao/sair", "CronologIA", { local: "Clínica Boa Vista", sair_em: NOW / 1000 + 1 }], ["POST", "/api/integracao/sair", "CronologIA", { local: "Clínica", so_lugar: true }]]);
      answers = [400, { erro: "O Google não achou este lugar." }];
      await assert.rejects(routeList.viagem("xx"), { message: "O Google não achou este lugar." });
      answers = [401, { erro: "não" }];
      await assert.rejects(routeList.viagem("xx"), { message: DO_NOT_LEAVE });
    } finally {
      srv.closeAllConnections();
      srv.close();
    }
  });
});
