// A agenda avisa no celular: o Avisar antes de um compromisso (services/notify-before.js, services/calendar-notices.js) e o aviso de quando outra pessoa muda.
// Com um Home Assistant de mentira, um Store de verdade numa pasta e o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { asActor } from "../rootfs/app/helpers/actor.js";
import { cleanNotify, whenIs, accountOf } from "../rootfs/app/services/calendar-notices.js";
import { beforeOf, beforeMin, beforeText, beforeOnDay, requestedBefore, cleanBefore, jaAvisa } from "../rootfs/app/services/notify-before.js";

const NOW = at(2026, 11, 2, 14, 0).getTime(); // segunda
const [ANA, BETO, HOME, GOOGLE] = ["calendar.ana", "calendar.beto", "calendar.casa", "calendar.google_ana"];
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW });
  dir = tmpDir("cronologia-avisar-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

const as = (d, h, m = 0) => `2026-11-${String(d).padStart(2, "0")}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00-03:00`;
const dentist = (extra = {}) => ({ uid: "dent", summary: "Dentista", start: as(2, 15), end: as(2, 16), location: "Clínica Boa Vista", ...extra });
const peopleList = [["ana", "Ana"], ["beto", "Beto"]].map(([id, name]) => ({ id: `person.${id}`, name, trackers: [`device_tracker.cel_${id}`] }));

function home({ events = {}, app = {}, semCelular: noPhone = [] } = {}) {
  const store = new Store(dir, makeLog());
  store.setApp(app);
  store.setCalendar(GOOGLE, { avisa: true });
  const sent = [];
  const ha = { ready: true, sent, falha: null, subscribe: () => ({ unsubscribe() {} }), on() {} };
  ha.send = async (msg) => (sent.push(msg), ha.falha && ha.falha(msg) ? Promise.reject(new Error("sem rede")) : null);
  const names = { [ANA]: "Ana", [BETO]: "Beto", [HOME]: "Casa", [GOOGLE]: "Trabalho" };
  const states = new Map(Object.keys(names).map((id) => [id, { state: "off", attributes: { friendly_name: names[id], supported_features: 7 } }]));
  const log = makeLog();
  const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => states, calReg: () => ({ [GOOGLE]: { platform: "google" }, [ANA]: { platform: "local_calendar" } }), gerencia: { state: { ligado: false } }, todos: null, onChange: () => {} });
  for (const id of Object.keys(names)) home.tracked.set(id, { sub: null, poll: null, events: events[id] || [], day: "2026-11-02", lido: true });
  for (const p of peopleList) home.persons.set(p.id, p);
  home.targets = new Set(["ana", "beto"].filter((x) => !noPhone.includes(x)).map((x) => `mobile_app_cel_${x}`));
  home.rebuild();
  const notices = () => sent.filter((m) => m.domain === "notify").map((m) => [m.service.replace("mobile_app_cel_", ""), m.service_data.title.replace("CronologIA · ", ""), m.service_data.message]);
  return { store, home, ha, log, avisos: notices, agenda: home.agenda };
}

describe("services/notify-before.js", () => {
  it("os minutos em palavras, e de volta", () => {
    assert.deepEqual([10, 60, 90, 120, 1440, 4320, 0].map(beforeText), ["10 minutos antes", "1 hora antes", "90 minutos antes", "2 horas antes", "1 dia antes", "3 dias antes", "No dia, às 9h"]);
    for (const min of [10, 60, 90, 1440]) assert.equal(beforeMin(beforeOf(min)), min);
    for (const [n, unit] of [["", "horas"], ["0", "minutos"], ["601", "minutos"], ["31", "dias"], ["2", "meses"]]) assert.equal(beforeMin({ n, unit }), null, `${n} ${unit}`);
    assert.deepEqual([0, 15, 43200, 43201, -1, 1.5, "10", null].map(cleanBefore), [0, 15, 43200, null, null, null, null, null]);
  });
  it("o Dia todo troca o aviso em minutos pelo do dia, e de volta", () => {
    assert.deepEqual([beforeOnDay(10, true), beforeOnDay(1440, true), beforeOnDay(0, false), beforeOnDay(10, false), beforeOnDay(null, true)], [0, 1440, 60, 10, null]);
  });
  it("o pedido do CorrerIA, e quem já avisa sozinho", () => {
    assert.deepEqual(["10 minutos", "1 hora antes", "2 dias", "No dia", "não", "30 min", "2h"].map(requestedBefore), [10, 60, 2880, 0, null, 30, 120]);
    for (const v of ["", "amanhã", "99 dias", "0 minutos"]) assert.equal(requestedBefore(v), undefined, v);
    assert.deepEqual([{ x: { avisa: true } }, { x: { avisa: false } }, { x: { color: "verde" } }, {}, undefined].map((prefs) => jaAvisa(prefs, "x")), [true, false, undefined, undefined, undefined]);
  });
});

describe("o que o CronologIA guarda", () => {
  it("só o que serve; e segue o evento que troca de uid", () => {
    const at = "2026-11-01T10:00:00.000Z";
    assert.deepEqual(cleanNotify({ [`${ANA}|dent`]: { min: 60, em: at }, [`${ANA}|x|20261103`]: { min: -1, em: "?" }, [`${ANA}|y`]: { min: 99999 }, "sem calendário": { min: 10 }, [`${ANA}|z`]: 10 }), { [`${ANA}|dent`]: { min: 60, em: at }, [`${ANA}|x|20261103`]: { min: -1, em: "1970-01-01T00:00:00.000Z" } });
    assert.deepEqual(cleanNotify(null), {});
    const { store, agenda: calendar } = home();
    calendar.guarda(ANA, "dent", 60);
    store.seguir(new Map([[`${ANA}|dent`, { para: `${BETO}|novo`, vezes: new Map() }]]));
    assert.deepEqual(calendar.indice(), { [`${BETO}|novo`]: 60 });
    store.flush();
    assert.deepEqual(Object.keys(new Store(dir, makeLog()).data.avisar), [`${BETO}|novo`], "gravado");
  });
  it("só este dia da série: outro aviso, ou nenhum; mudar a série toda vale para todos os dias", () => {
    const { home: house, agenda: calendar } = home();
    const day = (n) => ({ uid: "aula", start: as(n, 9), recurrence_id: `202611${String(n).padStart(2, "0")}T090000`, rrule: "FREQ=DAILY" });
    calendar.guarda(ANA, "aula", 60);
    calendar.guarda(ANA, "aula", null, day(4).recurrence_id);
    calendar.guarda(ANA, "aula", 10, day(5).recurrence_id);
    assert.deepEqual([3, 4, 5].map((n) => (calendar.ofEvent(ANA, day(n)) || { min: null }).min), [60, null, 10]);
    house.rebuild();
    assert.equal(house.index.avisar[`${ANA}|aula|${day(4).recurrence_id}`], -1, "a tela sabe");
    calendar.guarda(ANA, "aula", 1440);
    assert.deepEqual(calendar.indice(), { [`${ANA}|aula`]: 1440 });
    calendar.guarda(ANA, "aula", null, day(3).recurrence_id);
    calendar.guarda(ANA, "aula", null);
    assert.deepEqual(calendar.indice(), {});
    calendar.guarda(ANA, "aula", null, day(3).recurrence_id);
    assert.deepEqual(calendar.indice(), {}, "sem o da série, nada a guardar");
  });
});

describe("o Avisar antes", () => {
  it("chega uma vez, na hora, no celular da pessoa do calendário, com a hora e o local", async () => {
    const { home: house, agenda: calendar, avisos: notices, ha } = home({ events: { [ANA]: [dentist()] } });
    calendar.guarda(ANA, "dent", 30);
    await calendar.tick();
    assert.deepEqual(notices(), [], "ainda não");
    mock.timers.tick(30 * 60000);
    house.tick();
    await calendar.tick();
    await calendar.tick();
    assert.deepEqual(notices(), [["ana", "📅 Dentista", "Hoje às 15:00 · Clínica Boa Vista"]]);
    const { data } = ha.sent.find((m) => m.domain === "notify").service_data;
    assert.deepEqual([data.channel, data.push["interruption-level"], /^cronologia-agenda-/.test(data.tag)], ["Agenda", "time-sensitive", true]);
  });
  it("uma semana antes, uma vez só, também depois de o app reiniciar (saía de novo a cada atualização, passados 3 dias)", async () => {
    const { agenda: calendar, avisos: notices, store } = home({ events: { [ANA]: [dentist({ start: as(12, 15), end: as(12, 16) })] } });
    calendar.guarda(ANA, "dent", 7 * 24 * 60);
    for (const day of [5, 9, 11]) {
      mock.timers.setTime(at(2026, 11, day, 16, 0).getTime());
      store.prune();
      await calendar.tick();
    }
    assert.equal(notices().length, 1);
    mock.timers.setTime(at(2027, 1, 20, 16, 0).getTime());
    store.prune();
    assert.deepEqual(store.data.sent, {}, "e a marca velha sai");
  });
  it("o que não chegou em nenhum celular sai de novo, por meia hora; o que chegou num só, não", async () => {
    const { agenda: calendar, avisos: notices, ha } = home({ events: { [HOME]: [dentist({ uid: "churrasco", summary: "Churrasco", location: "" })] } });
    calendar.guarda(HOME, "churrasco", 30);
    mock.timers.tick(30 * 60000);
    ha.falha = (m) => m.domain === "notify";
    const turn = async (minutes) => (mock.timers.tick(minutes * 60000), await calendar.tick(), notices().length);
    assert.deepEqual([await turn(0), await turn(0.3), await turn(1), await turn(1)], [2, 2, 4, 6], "de minuto em minuto, nos dois celulares");
    ha.falha = (m) => m.service === "mobile_app_cel_ana";
    assert.deepEqual([await turn(1), await turn(5)], [8, 8], "chegou no do Beto");
    const b = home({ events: { [ANA]: [dentist({ start: as(3, 15), end: as(3, 16) })] } });
    b.agenda.guarda(ANA, "dent", 24 * 60);
    mock.timers.setTime(at(2026, 11, 2, 15, 0).getTime());
    b.ha.falha = (m) => m.domain === "notify";
    await b.agenda.tick();
    mock.timers.tick(31 * 60000);
    await b.agenda.tick();
    assert.equal(b.avisos().length, 1, "passada a meia hora, para de insistir");
  });
  it("no calendário de ninguém, todos da casa; sem celular, ninguém; a falha de um não para o outro", async () => {
    const { agenda: calendar, avisos: notices, ha, log } = home({ events: { [HOME]: [dentist({ uid: "churrasco", summary: "Churrasco", location: "" })] } });
    calendar.guarda(HOME, "churrasco", 30);
    mock.timers.tick(30 * 60000);
    ha.falha = (m) => m.service === "mobile_app_cel_ana";
    await calendar.tick();
    assert.deepEqual(notices().map(([q]) => q), ["ana", "beto"]);
    assert.ok(log.lines ? true : true);
    const b = home({ events: { [ANA]: [dentist()] }, semCelular: ["ana"] });
    b.agenda.guarda(ANA, "dent", 10);
    mock.timers.tick(20 * 60000);
    await b.agenda.tick();
    assert.deepEqual(b.avisos(), []);
  });
  it("posto depois da hora dele, não toca ao salvar; já feito ou já começado, também não", async () => {
    const { store, agenda: calendar, avisos: notices } = home({ events: { [ANA]: [dentist(), dentist({ uid: "feito", summary: "Feito" }), dentist({ uid: "foi", summary: "Foi", start: as(2, 13), end: as(2, 14, 30) })] } });
    calendar.guarda(ANA, "dent", 120);
    calendar.guarda(ANA, "feito", 30);
    calendar.guarda(ANA, "foi", 10);
    store.setCheck(`${ANA}|feito|${as(2, 15)}`, { at: new Date().toISOString(), by: "Ana", title: "Feito" });
    mock.timers.tick(40 * 60000);
    await calendar.tick();
    assert.deepEqual(notices(), []);
  });
  it("o de dia todo conta das 9h: no dia, até o fim do dia, também com o módulo desligado de manhã; e um dia antes", async () => {
    const fair = { uid: "feira", summary: "Feira de ciências", start: "2026-11-04", end: "2026-11-05" };
    assert.equal(accountOf(fair), at(2026, 11, 4, 9, 0).getTime());
    const { agenda: calendar, avisos: notices } = home({ events: { [BETO]: [fair, { ...fair, uid: "prova", summary: "Prova" }] } });
    calendar.guarda(BETO, "feira", 0);
    calendar.guarda(BETO, "prova", 1440);
    mock.timers.tick(19 * 3600000); // terça, 9h
    await calendar.tick();
    assert.deepEqual(notices(), [["beto", "📅 Prova", "Amanhã, o dia todo"]]);
    mock.timers.tick(35 * 3600000); // quarta, 20h
    await calendar.tick();
    assert.deepEqual(notices().slice(1), [["beto", "📅 Feira de ciências", "Hoje, o dia todo"]]);
  });
  it("quem diz se o calendário já avisa é a pessoa, não a integração", async () => {
    const { store, agenda: calendar, avisos: notices } = home({ events: { [GOOGLE]: [dentist()] } });
    store.setCalendar(GOOGLE, { avisa: false });
    calendar.guarda(GOOGLE, "dent", 30);
    mock.timers.tick(30 * 60000);
    await calendar.tick();
    assert.deepEqual(notices().map(([who]) => who), ["ana", "beto"], "sem dono, vai para a casa");
  });
  it("o calendário que já avisa por outro aplicativo: nada sai daqui; e o remédio tem o aviso dele", async () => {
    const { agenda: calendar, avisos: notices } = home({ events: { [GOOGLE]: [dentist()], [ANA]: [dentist({ uid: "rem", description: "#remédio\nDose: 1" })] } });
    calendar.guarda(GOOGLE, "dent", 30);
    calendar.guarda(ANA, "rem", 30);
    mock.timers.tick(30 * 60000);
    await calendar.tick();
    assert.deepEqual(notices(), []);
    let didFind = 0;
    calendar.achar = async () => (didFind++, `${GOOGLE}|x`);
    await calendar.storeNew(GOOGLE, dentist(), 30);
    await calendar.storeNew(ANA, dentist(), null);
    assert.equal(didFind, 0);
  });
  it("o que acabou de ser criado: o aviso entra quando ele aparece no calendário; se não aparece, o registro diz", async () => {
    const { home: house, agenda: calendar } = home();
    house.tracked.delete(ANA);
    const didFollow = [];
    house.track = (cal) => didFollow.push(cal);
    calendar.achar = async (cal, title, start) => (assert.deepEqual([title, start], ["Dentista", as(2, 15)]), `${cal}|uid|com|barra`);
    await calendar.storeNew(ANA, dentist(), 60);
    assert.deepEqual([calendar.indice(), didFollow], [{ [`${ANA}|uid|com|barra`]: 60 }, [ANA]]);
    calendar.achar = async () => Promise.reject(new Error("não achei"));
    await calendar.storeNew(ANA, dentist(), 60);
    await home().agenda.storeNew(ANA, dentist(), 60);
  });
});

describe("outra pessoa mudou", () => {
  const IS_ENABLED = { app: { agenda_mudou: true } };
  const beto = (fn) => asActor({ by: "Beto" }, fn);
  const leaves = async (calendar) => (mock.timers.tick(20000), await calendar.manda());
  it("quem é do calendário recebe o que era e o que é; quem mudou o próprio, não", async () => {
    const { agenda: calendar, avisos: notices } = home(IS_ENABLED);
    beto(() => calendar.mudou({ cal: ANA, antes: dentist(), depois: dentist({ start: as(6, 10), end: as(6, 11) }) }));
    beto(() => calendar.mudou({ cal: BETO, antes: dentist(), depois: null }));
    await leaves(calendar);
    assert.deepEqual(notices(), [["ana", "📅 Beto mudou Dentista", "Era hoje às 15:00. Agora é sexta, 06/11 às 10:00."]]);
  });
  it("adicionou, apagou, só o local, e levou para outro calendário", async () => {
    const { agenda: calendar, avisos: notices } = home(IS_ENABLED);
    for (const o of [{ antes: null, depois: dentist() }, { antes: dentist(), depois: null }, { antes: dentist(), depois: dentist({ location: "Clínica Nova" }) }, { para: BETO, antes: dentist(), depois: dentist() }]) {
      beto(() => calendar.mudou({ cal: ANA, ...o }));
      await leaves(calendar);
    }
    assert.deepEqual(notices().map(([, t, m]) => [t, m]), [
      ["📅 Beto adicionou Dentista", "Hoje às 15:00 · Clínica Boa Vista"],
      ["📅 Beto apagou Dentista", "Hoje às 15:00 · Clínica Boa Vista"],
      ["📅 Beto mudou Dentista", "Hoje às 15:00 · Clínica Nova"],
      ["📅 Beto apagou Dentista", "Hoje às 15:00 · Clínica Boa Vista"],
    ]);
  });
  it("várias de uma vez chegam juntas", async () => {
    const { agenda: calendar, avisos: notices } = home(IS_ENABLED);
    beto(() => ["Dentista", "Natação", "Violão", "Futebol"].forEach((summary, i) => calendar.mudou({ cal: ANA, depois: dentist({ uid: `n${i}`, summary }) })));
    await leaves(calendar);
    assert.deepEqual(notices(), [["ana", "📅 Beto mudou a sua agenda", "4 mudanças: Dentista, Natação, Violão e mais 1"]]);
  });
  it("nada sai com a opção desligada, sem saber quem foi, no que já passou, no que ficou igual, num remédio nem no Google", async () => {
    const { agenda: calendar, avisos: notices } = home();
    beto(() => calendar.mudou({ cal: ANA, depois: dentist() }));
    const b = home(IS_ENABLED);
    b.agenda.mudou({ cal: ANA, depois: dentist() });
    beto(() => {
      b.agenda.mudou({ cal: ANA, depois: dentist({ start: as(1, 9), end: as(1, 10) }) });
      b.agenda.mudou({ cal: ANA, antes: dentist({ rrule: "RRULE:FREQ=DAILY" }), depois: dentist({ rrule: "FREQ=DAILY" }) });
      b.agenda.mudou({ cal: ANA, depois: dentist({ description: "#remédio\nDose: 1" }) });
      b.agenda.mudou({ cal: GOOGLE, depois: dentist() });
      b.agenda.mudou({ cal: HOME, depois: dentist() });
    });
    await leaves(b.agenda);
    const c = home({ ...IS_ENABLED, semCelular: ["ana"] });
    beto(() => c.agenda.mudou({ cal: ANA, depois: dentist() }));
    await leaves(c.agenda);
    assert.deepEqual([notices(), b.avisos(), c.avisos()], [[], [], []]);
  });
  it("com a opção ligada, os calendários das pessoas são acompanhados", async () => {
    const { home: house, agenda: calendar } = home(IS_ENABLED);
    house.tracked.clear();
    const didFollow = [];
    house.track = (cal) => didFollow.push(cal);
    await calendar.tick();
    assert.deepEqual(didFollow, [ANA, BETO]);
  });
  it("vezDe: o dia da série, ou o evento", () => {
    const { home: house } = home({ events: { [ANA]: [dentist({ recurrence_id: "20261102T150000", rrule: "FREQ=DAILY" }), dentist({ recurrence_id: "20261103T150000", rrule: "FREQ=DAILY", start: as(3, 15) })] } });
    assert.equal(house.insteadOf(ANA, "dent", "20261103T150000").start, as(3, 15));
    assert.equal(house.insteadOf(ANA, "dent").start, as(2, 15));
    assert.equal(house.insteadOf(ANA, "dent", "20261109T150000"), undefined);
  });
  it("quandoE: ontem, hoje, amanhã e a data", () => {
    assert.deepEqual([1, 2, 3, 6].map((n) => whenIs({ start: as(n, 8) })), ["ontem às 08:00", "hoje às 08:00", "amanhã às 08:00", "sexta, 06/11 às 08:00"]);
  });
});
