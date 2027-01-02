// A Etiqueta de encostar, nas beiradas: até quando um toque vale, qual dose ele marca, e de quem é cada toque.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { cleanTags } from "../rootfs/app/integrations/touch-tags.js";

const HOME = "calendar.casa";
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 11, 2, 8, 10).getTime() }); // segunda
  dir = tmpDir("cronologia-etiquetas-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});
const as = (d, h, m = 0) => `2026-11-${String(d).padStart(2, "0")}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00-03:00`;
const day = (d) => `2026-11-${String(d).padStart(2, "0")}`;
const dose = (d, h, extra = {}) => ({ uid: `dip-${h}`, summary: "Dipirona", description: buildDescription({ kind: "remedio", dose: "20 gotas", who: "Davi", alert: true }), start: as(d, h), end: as(d, h, 15), rrule: "FREQ=DAILY", recurrence_id: `202611${String(d).padStart(2, "0")}T${String(h).padStart(2, "0")}0000`, ...extra });
const routine = (d, extra = {}) => ({ uid: `rot-${d}`, summary: "Regar as plantas", description: buildDescription({ kind: "rotina", who: "Ana", points: 5 }), start: day(d), end: day(d + 1), ...extra });

function home(events) {
  const store = new Store(dir, makeLog());
  const sent = [];
  const ha = { ready: true, sent, falha: false, subscribe: () => ({ unsubscribe() {} }), on() {} };
  ha.send = async (msg) => (sent.push(msg), ha.falha ? Promise.reject(new Error("sem rede")) : null);
  const states = new Map([[HOME, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]);
  const log = makeLog();
  const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => states, calReg: () => ({}), gerencia: { state: {}, bills: () => [] }, odisseia: { state: {} }, todos: { lists: () => [] }, onChange() {} });
  home.tracked.set(HOME, { sub: null, poll: null, events, day: day(2), lido: true });
  for (const [id, name, user_id] of [["ana", "Ana", "u-ana"], ["davi", "Davi", "u-davi"], ["bia", "Bia", "u-bia"]]) home.persons.set(`person.${id}`, { id: `person.${id}`, name, user_id, trackers: [`device_tracker.cel_${id}`] });
  home.targets = new Set(["mobile_app_cel_ana", "mobile_app_cel_davi"]);
  home.trackerDevices = new Map(["ana", "davi"].map((x) => [`device_tracker.cel_${x}`, { id: `dev-${x}`, name: `Cel ${x}`, mobile: true }]));
  home.rebuild();
  const tap = (tag, src = "dev-davi", user = "") => home.etiquetas.lida({ data: { tag_id: tag, device_id: src }, context: { user_id: user } });
  const notices = () => sent.filter((m) => m.domain === "notify").map((m) => [m.service.replace("mobile_app_cel_", ""), m.service_data.title.replace("CronologIA · ", ""), m.service_data.message]);
  const doneList = () => Object.entries(store.data.checks).map(([k, c]) => [k.split("|")[1], c.by]);
  return { store, home, ha, log, toque: tap, avisos: notices, feitas: doneList, etq: home.etiquetas };
}

const SECOND = 1000;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;
const when = (d, h, m = 0) => at(2026, 11, d, h, m).getTime();
const DOSE = "remedio|dipirona|davi";

describe("Até quando um toque vale", () => {
  it("o mesmo toque lido duas vezes em 5 segundos conta uma; depois disso, responde de novo", async () => {
    const { etq } = home([dose(2, 8)]);
    etq.guarda(dose(2, 8), "t1");
    const tap = (ms) => etq.touched({ tag: "t1", who: "Davi", at: when(2, 8) + ms, now: when(2, 8) + ms });
    await tap(0);
    assert.equal((await tap(4999)).repeated, true);
    assert.equal((await tap(5000)).repeated, undefined);
  });

  it("o toque que chega até 10 segundos depois é de agora; passou disso, a resposta diz a hora e vai num aviso", async () => {
    for (const [late, said, notices] of [[10 * SECOND, false, 0], [10 * SECOND + 1, true, 1]]) {
      const h = home([dose(2, 8)]);
      h.etq.guarda(dose(2, 8), "t1");
      const r = await h.etq.fromApp({ tag: "t1", id: "toque-de-numero-1", who: "Davi", at: when(2, 8, 5), now: when(2, 8, 5) + late });
      assert.equal(/O toque foi às 08:05/.test(r.message), said);
      assert.equal(h.avisos().length, notices);
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
    }
  });

  it("o Ler agora espera até o último instante, e a resposta fica guardada por mais três vezes esse tempo", async () => {
    const { etq } = home([dose(2, 8)]);
    etq.espera = 30 * SECOND;
    const now = when(2, 8);
    const first = etq.ler("janela-1", "Ana", now);
    assert.equal((await etq.touched({ tag: "nova", who: "Ana", at: now + 30 * SECOND, now: now + 30 * SECOND })).read.tag, "nova");
    assert.deepEqual(await first, { tag: "nova" });
    const end = now + 30 * SECOND;
    const known = [...etq.leituras.values()][0];
    assert.equal(etq.ler("janela-1", "Ana", end + 90 * SECOND - 1), known.pronto, "a tela que caiu pega a resposta");
    etq.ler("janela-2", "Ana", end + 24 * HOUR);
    assert.equal(etq.leituras.has("janela-1"), false, "e depois ela sai");
    etq.para("janela-2");
  });

  it("com o Ler agora da Ana aberto, o toque do Davi numa etiqueta de item é o Feito dele", async () => {
    const h = home([dose(2, 8)]);
    h.etq.guarda(dose(2, 8), "t1");
    h.etq.ler("janela", "Ana", when(2, 8));
    await h.etq.touched({ tag: "t1", who: "Davi", at: when(2, 8), now: when(2, 8) });
    assert.equal(h.feitas().length, 1);
    const r = await h.etq.touched({ tag: "t1", who: "", at: when(2, 8) + 10 * SECOND, now: when(2, 8) + 10 * SECOND });
    assert.deepEqual(r.read, { tag: "t1", de: "Dipirona" }, "sem saber quem foi, é o da janela");
  });
});

describe("Qual dose ele marca", () => {
  const marked = async (events, h, m = 0, tag = "t1") => {
    const house = home(events);
    house.etq.guarda(events[0], tag);
    const { message } = await house.etq.touched({ tag, who: "Davi", at: when(2, h, m), now: when(2, h, m) });
    fs.rmSync(dir, { recursive: true, force: true });
    fs.mkdirSync(dir, { recursive: true });
    return message;
  };
  it("a de daqui a uma hora já vale, e a de doze horas atrás ainda vale; um minuto além, não", async () => {
    assert.match(await marked([dose(2, 20)], 19), /^Tomado: a dose das 20:00/);
    assert.match(await marked([dose(2, 20)], 18, 59), /^Nada para tomar agora; a próxima é hoje às 20:00/);
    assert.match(await marked([dose(2, 8)], 20), /^Tomado: a dose das 08:00/);
    assert.match(await marked([dose(2, 8)], 20, 1), /^Nada para tomar agora/);
  });
  it("a próxima é a mais perto, e não a última", async () => {
    assert.match(await marked([dose(4, 7), dose(3, 7), dose(5, 7)], 12), /a próxima é 03\/11 às 07:00/);
  });
  it("a rotina de hoje com outro uid no mesmo dia não é a dela: só a do próprio evento", async () => {
    const mine = routine(2), other = { ...routine(2), uid: "outra", summary: "Limpar a pia" };
    const h = home([mine, other]);
    h.etq.guarda(mine, "t1");
    await h.etq.touched({ tag: "t1", who: "Ana", at: when(2, 9), now: when(2, 9) });
    assert.deepEqual(h.feitas().map((x) => x[0]), [mine.uid]);
    h.home.rebuild();
    const r = await h.etq.touched({ tag: "t1", who: "Ana", at: when(2, 9, 1), now: when(2, 9, 1) });
    assert.match(r.message, /Já estava feita hoje/, "a outra, que falta, não é marcada");
    assert.equal(h.feitas().length, 1);
  });
});

describe("De quem é o toque e a etiqueta", () => {
  it("no Extrato fica quem encostou; sem saber quem, a etiqueta", async () => {
    for (const [who, by] of [["Davi", "Davi"], ["", "Etiqueta"]]) {
      const h = home([routine(2)]);
      h.store.setApp({ score: { enabled: true, participants: ["Ana", "Davi"] } });
      h.home.rebuild();
      h.etq.guarda(routine(2), "t1");
      await h.etq.touched({ tag: "t1", who, at: when(2, 9), now: when(2, 9) });
      assert.deepEqual(h.store.data.score.log.map((l) => l.by), [by]);
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
    }
  });
  it("o nome novo leva a etiqueta quando só ontem ficou com o de antes; com a de hoje à meia-noite, espera", () => {
    const h = home([dose(1, 8, { uid: "ontem" })]);
    h.etq.guarda(dose(2, 8), "t1");
    h.etq.mudou(dose(2, 8), dose(2, 8, { summary: "Dipirona gotas" }), "dip-8");
    assert.deepEqual(h.etq.indice(), { "remedio|dipirona gotas|davi": "t1" });
    fs.rmSync(dir, { recursive: true, force: true });
    fs.mkdirSync(dir, { recursive: true });
    const t = home([dose(2, 0, { uid: "meia-noite" })]);
    t.etq.guarda(dose(2, 8), "t1");
    t.etq.mudou(dose(2, 8), dose(2, 8, { summary: "Dipirona gotas" }), "dip-8");
    assert.deepEqual(t.etq.indice(), { [DOSE]: "t1" });
  });
  it("o item que saiu da agenda só é dado por fora quando a agenda já foi lida", async () => {
    const h = home([dose(2, 9)]);
    h.store.data.etiquetas = { t1: { chave: "remedio|calcio|ana", nome: "Cálcio" } };
    h.home.tracked.get(HOME).lido = false;
    const ask = (id) => h.etq.fromApp({ tag: "t1", id, who: "Ana", at: when(2, 9), now: when(2, 9) });
    assert.deepEqual(await ask("toque-de-numero-1"), { known: true, retry: true });
    h.home.tracked.get(HOME).lido = true;
    assert.match((await ask("toque-de-numero-1")).message, /Não está mais na agenda/);
  });
  it("o id de 255 letras vale; o de 256, não", () => {
    const tag = { chave: DOSE, nome: "Dipirona" };
    assert.deepEqual(Object.keys(cleanTags({ ["a".repeat(255)]: tag, ["b".repeat(256)]: tag })), ["a".repeat(255)]);
  });
});
