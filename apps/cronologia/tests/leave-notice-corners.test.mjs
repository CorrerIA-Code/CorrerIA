// A hora de sair, nas beiradas: em que minutos o trânsito é consultado, quando toca de novo e quando fica calado.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";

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
  /** O relógio anda de minuto em minuto. */
  const until = async (end) => {
    while (Date.now() < end) {
      mock.timers.setTime(Math.min(end, Date.now() + 60000));
      await leave.tick(Date.now());
    }
  };
  return { store, home, ha, log, sair: leave, pedidos: requests, avisos: notices, ate: until, minutos: minutesCount };
}
const MIN = 60000;
const clock = (ms) => `${new Date(ms).getHours()}:${String(new Date(ms).getMinutes()).padStart(2, "0")}`;
/** Cada minuto de `from` a `to`, e em quais ele consultou. */
const asks = async (h, from, to) => {
  const out = [];
  for (let t = from; t <= to; t += MIN) {
    mock.timers.setTime(t);
    const { length } = h.pedidos;
    await h.sair.tick(t);
    if (h.pedidos.length > length) out.push(clock(t));
  }
  return out;
};
beforeEach(() => mock.timers.setTime(time(2, 50)));

describe("Em que minutos o trânsito é consultado", () => {
  it("com resposta: 12 horas antes, depois na metade do tempo que falta, e de 5 em 5 minutos no fim", async () => {
    const h = home();
    h.sair.guarda(ANA, "dent", 0);
    // às 15h, com 35 minutos de caminho: sair às 14:25
    assert.deepEqual(await asks(h, time(2, 50), time(14, 59)), ["3:00", "8:43", "11:34", "13:00", "13:43", "14:04", "14:15", "14:20", "14:25"]);
  });
  it("sem resposta: na terça parte do que falta até uma hora antes, no máximo dez vezes; e às 14h um aviso diz", async () => {
    const h = home({ minutos: ["fora do ar"] });
    h.sair.guarda(ANA, "dent", 0);
    assert.deepEqual(await asks(h, time(2, 50), time(13, 59)), ["3:00", "6:40", "9:07", "10:45", "11:50", "12:34", "13:03", "13:22", "13:35", "13:44"]);
    assert.equal(h.avisos().length, 0);
    await asks(h, time(14), time(14));
    assert.match(h.avisos()[0].message, /Não consegui ver o trânsito/);
  });
  it("perdeu o trânsito depois de já saber: a conta da próxima é pela hora de sair que se sabia", async () => {
    const h = home({ minutos: [35, "fora do ar"] });
    h.sair.guarda(ANA, "dent", 0);
    // às 8:43 falta até 14:25 (5h42): um terço é 1h54
    assert.deepEqual((await asks(h, time(2, 50), time(12))).slice(0, 3), ["3:00", "8:43", "10:37"]);
  });
  it("na hora em que o compromisso começa, já não há o que consultar", async () => {
    const h = home();
    h.sair.guarda(ANA, "dent", 0);
    assert.deepEqual(await asks(h, time(15), time(15, 5)), []);
    assert.deepEqual(h.avisos(), []);
  });
  it("o trânsito pedido é o da hora de sair; faltando dois minutos ou menos, o de agora", async () => {
    const h = home();
    const ask = async (left) => {
      await h.sair.pergunta({ vezes: 0, sai: time(14) + left, erro: "" }, { raw: dentist(), chega: time(15) }, time(14));
      return h.pedidos.at(-1)[1];
    };
    assert.deepEqual([await ask(2 * MIN), await ask(2 * MIN + 1), await ask(3 * MIN)], [null, time(14, 2) + 1, time(14, 3)]);
  });
  it("um minuto de caminho é resposta; zero não é", async () => {
    for (const [minutes, known] of [[1, true], [0, false]]) {
      const h = home({ minutos: [minutes] });
      h.sair.guarda(ANA, "dent", 0);
      await h.sair.tick(time(12));
      assert.equal(!!h.sair.indice().agora, known);
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
    }
  });
});

describe("Quando o trânsito muda com a contagem na tela", () => {
  /** A contagem já saiu às 14h (35 minutos); às 14:13 o caminho leva `minutes`. */
  const then = async (minutes) => {
    const h = home({ minutos: [35, minutes] });
    h.sair.guarda(ANA, "dent", 0);
    await h.sair.tick(time(14));
    assert.equal(h.avisos().length, 1);
    await h.sair.tick(time(14, 13));
    const list = h.avisos().slice(1);
    fs.rmSync(dir, { recursive: true, force: true });
    fs.mkdirSync(dir, { recursive: true });
    return list.map((a) => (a.data && a.data.silent ? "calado" : "toca"));
  };
  it("até dois minutos, nada; três ou quatro, muda calado; cinco, toca", async () => {
    assert.deepEqual([await then(36), await then(37), await then(38), await then(39), await then(40), await then(32)], [[], [], ["calado"], ["calado"], ["toca"], ["calado"]]);
  });
  it("na hora exata de sair, avisa que é a hora", async () => {
    const h = home();
    h.sair.guarda(ANA, "dent", 0);
    await h.sair.tick(time(14));
    mock.timers.setTime(time(14, 25));
    await h.sair.tick(time(14, 25));
    assert.ok(h.avisos().some((a) => /Hora de sair/.test(a.title || "")));
  });
});
