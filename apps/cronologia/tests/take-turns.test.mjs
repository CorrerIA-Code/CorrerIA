// «Revezar» nas rotinas: a ordem escrita no evento, de quem é a vez, os próximos dias da agenda, o Feito que passa, o Pular e o Feito em parte que
// não passam, o Desfazer que devolve, e as ferramentas do CorrerIA. A casa é inventada.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { itemList } from "../rootfs/app/ai/definitions.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { parseKind, buildDescription, occurrenceKey } from "../rootfs/app/services/kinds.js";
import { dataFollows } from "../rootfs/app/data/series.js";
import { theyTakeTurns, homeOrder, turnNow, afterOf, inTurn, shiftsOf, timeOfDay, currentId, cleanTurn, saysWho } from "../rootfs/app/services/take-turns.js";
import { cronologiaReportData } from "../rootfs/app/reports/report.js";

const CAL = "calendar.casa";
const NOW = at(2026, 12, 2, 14, 0).getTime(); // uma quarta-feira
const THREE_ITEMS = ["Ana", "Beto", "Carla"];
const p2 = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
const day = (n) => ymd(at(2026, 12, 2 + n));
const descr = (k = {}) => buildDescription({ kind: "rotina", points: 10, reveza: THREE_ITEMS, ...k });

describe("a ordem escrita no evento", () => {
  it("vai no último campo e volta igual; uma versão antiga lê o resto e a tem como observação", () => {
    const text = buildDescription({ kind: "rotina", who: "", points: 10, period: "noite", skipHolidays: true, reveza: ["Ana", "Beto"], notes: "Com o detergente azul" });
    assert.equal(text, "#rotina\nPontos: 10\nPeríodo: Noite\nFeriados: pular\nReveza: Ana; Beto\nCom o detergente azul");
    const k = parseKind(text);
    assert.deepEqual([k.reveza, k.who, k.points, k.skipHolidays, k.notes], [["Ana", "Beto"], "", 10, true, "Com o detergente azul"]);
  });
  it("uma pessoa só, repetida ou vazia, não reveza; o ponto e vírgula no nome não divide", () => {
    for (const l of [["Ana"], ["Ana", "ana "], [], null]) assert.ok(!buildDescription({ kind: "rotina", reveza: l }).includes("Reveza"), JSON.stringify(l));
    assert.equal(parseKind("#rotina\nReveza: Ana").reveza, undefined);
    assert.deepEqual(parseKind(buildDescription({ kind: "rotina", reveza: ["Ana; mãe", "Beto"] })).reveza, ["Ana, mãe", "Beto"]);
    assert.equal(parseKind(buildDescription({ kind: "rotina", reveza: Array.from({ length: 20 }, (_, i) => `Pessoa ${i}`) })).reveza.length, 20);
    assert.equal(theyTakeTurns(parseKind(descr())), true);
    for (const k of [null, parseKind("#rotina"), parseKind("#remédio\nQuem toma: Ana")]) assert.equal(theyTakeTurns(k), false);
  });
});

describe("de quem é a vez", () => {
  it("do primeiro, de quem está guardado, e de quem vem depois", () => {
    assert.equal(turnNow(THREE_ITEMS, null), "Ana");
    assert.equal(turnNow(["Ana", "Beto", "Davi"], { nome: "Aurora" }), "Ana", "quem saiu da ordem sem o lugar guardado: recomeça da primeira");
    assert.equal(turnNow(THREE_ITEMS, { nome: "beto", i: 1 }), "Beto");
    assert.deepEqual(THREE_ITEMS.map((n) => afterOf(THREE_ITEMS, n)), ["Beto", "Carla", "Ana"]);
    assert.deepEqual([inTurn(THREE_ITEMS, "Carla"), inTurn(THREE_ITEMS, "Davi")], [{ nome: "Carla", i: 2 }, { nome: "Davi", i: 0 }]);
  });
  it("quem saiu da casa sai da ordem, e a vez vai a quem vinha depois", () => {
    assert.deepEqual(homeOrder(THREE_ITEMS, ["beto"]), ["Ana", "Carla"]);
    assert.equal(turnNow(THREE_ITEMS, { nome: "Beto", i: 1 }, ["Beto"]), "Carla");
    assert.equal(turnNow(THREE_ITEMS, { nome: "Carla", i: 2 }, ["Carla"]), "Ana");
    assert.equal(turnNow(THREE_ITEMS, null, ["Ana"]), "Beto");
    // se todos saíram, a ordem inteira
    assert.deepEqual([homeOrder(THREE_ITEMS, THREE_ITEMS), homeOrder(THREE_ITEMS, ["Davi"])], [THREE_ITEMS, THREE_ITEMS]);
  });
  it("quem foi tirado da rotina, na janela, dá a vez a quem ficou no lugar", () => {
    assert.equal(turnNow(["Ana", "Carla"], { nome: "Beto", i: 1 }), "Carla");
    assert.equal(turnNow(["Ana", "Beto"], { nome: "Carla", i: 2 }), "Ana");
  });
  it("o que se guarda, conferido campo a campo", () => {
    assert.deepEqual(cleanTurn({ nome: " Ana ", i: "2", rotina: "lixo", em: "2026-12-02T10:00:00Z", x: 1 }), { nome: "Ana", i: 2, rotina: "lixo", em: "2026-12-02T10:00:00Z" });
    assert.deepEqual(cleanTurn({ nome: "Ana", i: -3, em: "ontem" }), { nome: "Ana", i: 0, rotina: "" });
    for (const v of [null, "Ana", {}, { nome: 3 }, { nome: " " }]) assert.equal(cleanTurn(v), null);
  });
  it("como a tela diz", () => {
    assert.deepEqual([{ who: "Ana" }, { who: "Ana", reveza: THREE_ITEMS }, { reveza: THREE_ITEMS }, {}].map(saysWho), ["Ana", "vez de Ana", "", ""]);
  });
});

/** Uma rotina de todo dia (ou de `cada` em `cada` dias) às 20h, de `desde` a `ate`. */
const series = (uid = "louca", { desde: since = -3, ate: until = 12, cada: each = 1, k = {}, nome: name = "Lavar a louça", rrule = "FREQ=DAILY" } = {}) => {
  const out = [];
  for (let n = since; n <= until; n += each) out.push({ uid, summary: name, start: `${day(n)}T20:00:00-03:00`, end: `${day(n)}T20:30:00-03:00`, rrule, recurrence_id: `${day(n).replace(/-/g, "")}T200000`, description: descr(k) });
  return out;
};
const instances = (events) => events.map((raw) => ({ cal: CAL, raw, k: parseKind(raw.description), key: occurrenceKey(CAL, raw), start: Date.parse(raw.start) || at(2026, 12, 2).getTime() }));
const shift = (events, more = {}) => shiftsOf({ ocorrencias: instances(events), now: NOW, ...more }).get(`${CAL}|${events[0].uid}`);
const days = (t, ns) => ns.map((n) => timeOfDay(t, day(n)));

describe("a agenda", () => {
  it("hoje é de quem está na vez, e os dias seguintes seguem a ordem", () => {
    const t = shift(series(), { vezes: { [`${CAL}|louca`]: { nome: "Beto", i: 1 } }, marcaDe: (o) => (o.raw.start.startsWith(day(-1)) ? { by: "Ana" } : null) });
    assert.deepEqual([t.vez, t.de, t.ate, t.ordem], ["Beto", day(0), day(0), THREE_ITEMS]);
    assert.deepEqual(days(t, [-2, -1, 0, 1, 2, 3, 4]), ["", "", "Beto", "Carla", "Ana", "Beto", "Carla"]);
  });
  it("a de ontem que ninguém fez é da mesma pessoa que a de hoje", () => {
    const t = shift(series());
    assert.deepEqual([t.de, t.ate], [day(-1), day(0)]);
    assert.deepEqual(days(t, [-2, -1, 0, 1]), ["", "Ana", "Ana", "Beto"]);
  });
  it("feita ou pulada hoje: a vez é da próxima; a pulada adiante não conta", () => {
    const brands = new Map([[day(-1), { by: "Ana" }], [day(0), { skipped: true }], [day(2), { skipped: true }]]);
    const t = shift(series(), { marcaDe: (o) => brands.get(o.raw.start.slice(0, 10)) || null });
    assert.deepEqual([t.de, t.ate], [day(1), day(1)]);
    assert.deepEqual(days(t, [0, 1, 2, 3, 4]), ["", "Ana", "", "Beto", "Carla"]);
  });
  it("o resto de uma feita em parte continua de quem está na vez", () => {
    const t = shift(series(), { marcaDe: (o) => (o.raw.start.startsWith(day(-3)) ? { part: { frac: 0.5 } } : o.start < NOW ? { by: "Ana" } : null) });
    assert.equal(t.de, day(-3));
    assert.deepEqual(days(t, [-3, 0, 1]), ["Ana", "Ana", "Beto"]);
  });
  it("o feriado e as férias não gastam a vez de ninguém", () => {
    const christmas = shiftsOf({ ocorrencias: instances(series("n", { desde: 0, ate: 30, k: { skipHolidays: true } })), now: NOW }).get(`${CAL}|n`);
    assert.equal(timeOfDay(christmas, "2026-12-25"), "");
    assert.equal(timeOfDay(christmas, "2026-12-26"), timeOfDay(shift(series("n", { desde: 0, ate: 30 })), "2026-12-25"));
    const disabled = shiftsOf({ ocorrencias: instances(series("n", { desde: 0, ate: 30, k: { skipHolidays: true } })), now: NOW, feriados: false }).get(`${CAL}|n`);
    assert.notEqual(timeOfDay(disabled, "2026-12-25"), "");
    const outside = shift(series(), { away: { from: day(1), to: day(5) } });
    assert.deepEqual(days(outside, [0, 1, 5, 6]), ["Ana", "", "", "Beto"]);
  });
  it("a que volta depois de feita: a da agenda é sempre de quem está na vez; uma de outro tipo, sem vez", () => {
    const back = [{ uid: "v", summary: "Regar", start: day(4), end: day(5), description: descr({ after: { n: 4, unit: "dias" }, history: [day(0)] }) }];
    const t = shift(back);
    assert.deepEqual(t, { ordem: THREE_ITEMS, vez: "Ana" });
    assert.equal(timeOfDay(t, day(4)), "Ana");
    assert.equal(timeOfDay(null, day(4)), "");
    assert.equal(shiftsOf({ ocorrencias: instances(series("fixa", { k: { reveza: [], who: "Ana" } })), now: NOW }).size, 0);
  });
  it("uma de vez em quando, sem outra na agenda: a vez continua dita", () => {
    const t = shift(series("so", { desde: -5, ate: -5 }));
    assert.deepEqual([t.vez, t.de, t.dias], ["Ana", day(0), []]);
  });
  it("a parte nova de uma série dividida segue a vez da outra; duas do mesmo nome, cada uma a sua", () => {
    const stored = { [`${CAL}|louca`]: { nome: "Carla", i: 2, rotina: "lavar a louca", em: "2026-12-01T10:00:00Z" }, [`${CAL}|antiga`]: { nome: "Beto", i: 1, rotina: "lavar a louca", em: "2026-10-01T10:00:00Z" } };
    const twoOf = (rrule) => shiftsOf({ ocorrencias: instances([...series("louca", { ate: 3, rrule }), ...series("nova", { desde: 4 })]), vezes: stored, now: NOW });
    assert.equal(twoOf("FREQ=DAILY;UNTIL=20261205T235959Z").get(`${CAL}|nova`).vez, "Carla");
    delete stored[`${CAL}|antiga`];
    assert.equal(twoOf("FREQ=DAILY").get(`${CAL}|nova`).vez, "Ana", "a outra continua para sempre: não é a mesma");
  });
  it("a vez segue com o evento que troca de uid", () => {
    const data = { checks: {}, sent: {}, score: { entries: [], log: [] }, vez: { [`${CAL}|a`]: { nome: "Beto", i: 1 }, [`${CAL}|b`]: { nome: "Ana", i: 0 } } };
    dataFollows(data, new Map([[`${CAL}|a`, { para: "calendar.outro|z", vezes: new Map() }]]));
    assert.deepEqual(Object.keys(data.vez), ["calendar.outro|z", `${CAL}|b`]);
    assert.equal(currentId(CAL, { summary: "Sem uid" }), `${CAL}|Sem uid`);
  });
});

// ------------------------------------------------------------------ no servidor

let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW });
  dir = tmpDir("cronologia-reveza-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

function home(events, { pessoas: peopleList = THREE_ITEMS } = {}) {
  const store = new Store(dir, makeLog());
  const ha = { ready: true, send: async () => null, subscribe: () => ({ unsubscribe() {} }), on: () => {} };
  const calStates = new Map([[CAL, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]);
  const home = new Home({ ha, store, log: makeLog(), rest: "http://ha/api", token: "", calState: () => calStates, gerencia: { state: { ligado: false } }, todos: null, onChange: () => {} });
  for (const n of peopleList) home.persons.set(`person.${n.toLowerCase()}`, { id: `person.${n.toLowerCase()}`, name: n, user_id: `u-${n.toLowerCase()}`, trackers: [] });
  home.tracked.set(CAL, { sub: null, poll: null, events, day: "2026-12-02" });
  const row = (n = 0) => {
    home.rebuild();
    return home.index.routines.find((r) => r.start.startsWith(day(n)));
  };
  const key = (n = 0, uid = "louca") => occurrenceKey(CAL, events.find((e) => e.uid === uid && e.start.startsWith(day(n))));
  return { store, home, linha: row, chave: key, vez: () => (home.rebuild(), home.index.vezes[`${CAL}|louca`].vez) };
}

describe("o Feito passa a vez", () => {
  it("faça quem fizer; marcar de novo não passa outra vez; o Desfazer devolve", () => {
    const { store, home: house, linha: row, chave: key, vez: occasion } = home(series());
    store.setApp({ score: { enabled: true, participants: THREE_ITEMS } });
    assert.deepEqual([row().who, row().reveza], ["Ana", THREE_ITEMS]);
    assert.equal(house.index.catalog[0].who, "Ana");
    house.check(key(), true, "Beto", "rotina", "Beto");
    assert.equal(occasion(), "Beto", "a vez era da Ana: passou, com o Beto fazendo");
    assert.deepEqual(store.data.checks[key()].vez, { nome: "Ana", i: 0 });
    assert.equal(row().who, "Ana", "a de hoje, feita, continua sendo a vez de quem era");
    assert.equal(store.pointsByKey(key()).who, "Beto", "os pontos são de quem fez");
    house.check(key(), true, "Carla", "rotina", "Carla"); // Quem fez?
    assert.equal(occasion(), "Beto");
    assert.equal(store.data.checks[key()].by, "Carla");
    house.check(key(), false, "Beto", "rotina");
    assert.equal(occasion(), "Ana");
    assert.equal(store.data.checks[key()], undefined);
  });
  it("dá a volta, e a próxima da agenda é de quem vem depois", () => {
    const { home: house, chave: key, vez: occasion } = home(series());
    for (const [n, who] of [[-1, "Beto"], [0, "Carla"], [1, "Ana"]]) {
      house.check(key(n), true, "Ana", "rotina", "Ana");
      assert.equal(occasion(), who);
      mock.timers.setTime(NOW + (n + 1) * 86400000);
    }
  });
  it("o Pular e o Feito em parte não passam; o resto passa, e o Desfazer dele devolve", async () => {
    const { home: house, chave: key, vez: occasion, linha: row, store } = home(series("louca", { desde: 0 }));
    await house.skip(key(), "Ana");
    assert.equal(occasion(), "Ana");
    assert.equal(row().done.skipped, true);
    house.check(key(), true, "Ana", "rotina", "Ana");
    assert.equal(occasion(), "Beto", "a pulada, feita depois");
    house.check(key(), false, "Ana", "rotina");
    assert.equal(occasion(), "Ana");
    await house.part(key(), 0.5, "Ana", "Ana");
    assert.equal(occasion(), "Ana");
    mock.timers.setTime(NOW + 86400000);
    house.check(key(), true, "Beto", "rotina", "Beto");
    assert.equal(occasion(), "Beto");
    house.check(key(), false, "Beto", "rotina");
    assert.equal(occasion(), "Ana");
    assert.equal(store.data.parts[key()].done, 0.5, "e a parte de antes volta");
  });
  it("feita antes do dia, com a de hoje por fazer: a de hoje continua de quem está na vez", () => {
    const { home: house, chave: key, vez: occasion, store } = home(series());
    house.check(key(1), true, "Beto", "rotina", "Beto");
    assert.equal(occasion(), "Ana");
    assert.equal(store.data.checks[key(1)].vez, undefined);
  });
  it("quem saiu da casa não entra mais; sem o Home Assistant dizer as pessoas, a ordem inteira", () => {
    const c = home(series());
    assert.deepEqual(c.linha().reveza, THREE_ITEMS);
    c.home.persons.delete("person.beto");
    assert.deepEqual(c.linha().reveza, ["Ana", "Carla"]);
    assert.ok(!c.home.index.people.some((p) => p.name === "Beto"));
    c.home.check(c.chave(), true, "Ana", "rotina", "Ana");
    assert.equal(c.vez(), "Carla");
    c.home.persons.clear();
    assert.deepEqual(c.linha().reveza, THREE_ITEMS);
    // quem nunca foi do Home Assistant nem de Mais › Família (a pessoa que ajuda na casa) fica na ordem
    const another = home(series(), { pessoas: ["Ana"] });
    assert.deepEqual(another.linha().reveza, THREE_ITEMS);
    assert.ok(another.home.index.people.some((p) => p.name === "Carla"));
  });
  it("de quem é a vez fica no arquivo e no backup; Começar do zero volta ao primeiro", () => {
    const { store, home: house, chave: key } = home(series());
    house.check(key(), true, "Ana", "rotina", "Ana");
    store.flush();
    const another = new Store(dir, makeLog());
    assert.equal(another.data.vez[`${CAL}|louca`].nome, "Beto");
    another.setVez(`${CAL}|x`, { nome: "" });
    assert.equal(another.data.vez[`${CAL}|x`], undefined);
    assert.throws(() => another.setVez("", { nome: "Ana" }), /item inválido/);
    for (let i = 0; i < 310; i++) another.setVez(`${CAL}|r${i}`, { nome: "Ana" });
    assert.equal(Object.keys(another.data.vez).length, 311, "nenhuma rotina perde a vez");
    another.resetAll();
    assert.deepEqual(another.data.vez, {});
  });
});

describe("onde mais aparece", () => {
  it("o Relatório e as Esquecidas dizem «vez de», pela vez de agora", () => {
    const events = series("louca", { desde: -60 });
    const { home: house, chave: key, store } = home(events);
    house.check(key(-40), true, "Ana", "rotina", "Ana");
    house.check(key(), true, "Ana", "rotina", "Ana");
    house.rebuild();
    const rep = cronologiaReportData({ calendars: [{ entity_id: CAL, name: "Casa", events }], checks: store.data.checks, startYmd: day(-3), endYmd: day(3), agora: NOW, ix: house.index });
    const occasion = house.index.vezes[`${CAL}|louca`].vez;
    assert.notEqual(occasion, "Ana");
    assert.deepEqual(rep.rotinas.map((r) => [r.nome, r.quem]), [["Lavar a louça", `vez de ${occasion}`]]);
    const without = cronologiaReportData({ calendars: [{ entity_id: CAL, name: "Casa", events }], checks: {}, startYmd: day(-3), endYmd: day(3), agora: NOW });
    assert.equal(without.rotinas[0].quem, "", "sem o índice, ninguém, e não um nome errado");
    store.data.checks = {};
    house.rebuild();
    const { puladas: skipped, esquecidas: forgotten } = house.index.esquecidas;
    assert.deepEqual([...skipped, ...forgotten].map((x) => [x.nome, x.quem]), [["Lavar a louça", `vez de ${occasion}`]]);
  });
  it("numa automação (a etiqueta NFC), «quem» escolhe a rotina de quem está na vez, e o Feito passa a vez", async () => {
    const { home: house, store, chave: key, vez: occasion } = home([...series("louca", { desde: 0 }), ...series("outra", { desde: 0, k: { reveza: ["Beto", "Carla"] } })]);
    house.rebuild();
    house.onFeito({ nome: "lavar a louça", quem: "Beto" });
    await new Promise((r) => setImmediate(r));
    assert.deepEqual([!!store.data.checks[key()], !!store.data.checks[key(0, "outra")]], [false, true]);
    assert.deepEqual([occasion(), house.index.vezes[`${CAL}|outra`].vez], ["Ana", "Carla"]);
    house.onFeito({ nome: "lavar a louça" });
    await new Promise((r) => setImmediate(r));
    assert.equal(occasion(), "Beto");
  });
});

describe("as ferramentas do CorrerIA", () => {
  const opens = (events) => {
    const c = home(events);
    const done = [];
    const calStates = new Map([[CAL, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]);
    const f = new Tools({
      log: makeLog(),
      store: c.store, home: c.home, gerencia: { state: { ligado: false, contas: [] } }, calStates: () => calStates, fetchEvents: async () => events,
      createEvent: async (cal, ev) => done.push(["criar", ev]), updateEvent: async (cal, uid, ev) => (done.push(["mudar", ev]), { entity_id: cal, uid }), deleteEvent: async () => {},
    });
    c.home.rebuild();
    const asks = async (name, args = {}) => (await f.callFn(name, args, { pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" }, new Date())).texto;
    const refusal = (name, args, re) => assert.rejects(asks(name, args), (err) => (assert.equal(err.status, 400, err.message), assert.match(err.message, re), true));
    return { ...c, f, feitos: done, pede: asks, recusa: refusal };
  };
  it("dizem de quem é a vez e quem se reveza", async () => {
    const { pede: asks } = opens(series());
    const summary = JSON.parse(await asks("resumo"));
    const today = summary.rotinas_hoje.find((r) => r.situacao !== "de ontem, não feita");
    assert.deepEqual([today.vez_de, today.revezam, today.quem], ["Ana", THREE_ITEMS, undefined]);
    const [c] = JSON.parse(await asks("cadastros")).cadastrados;
    assert.deepEqual([c.vez_de, c.revezam], ["Ana", THREE_ITEMS]);
    const calendar = JSON.parse(await asks("agenda", { de: day(1), ate: day(2) }));
    const evs = (calendar.eventos || calendar.dias.flatMap((d) => d.eventos)).filter((e) => e.titulo === "Lavar a louça");
    assert.deepEqual(evs.map((e) => e.vez_de), ["Beto", "Carla"]);
    const now = await asks("agora");
    assert.match(now, /vez de Ana/);
  });
  it("criam, mudam e param de revezar", async () => {
    const { pede: asks, recusa: refusal, feitos: done, chave: key } = opens(series());
    assert.ok(["criar_compromisso", "editar_compromisso", "alterar_rotinas"].every((n) => itemList({ placar: true }).find((x) => x.nome.endsWith(n)).entrada.properties.revezam));
    await asks("criar_compromisso", { titulo: "Pôr a mesa", data: day(1), tipo: "rotina", revezam: ["beto", "Ana"] });
    assert.deepEqual(parseKind(done.at(-1)[1].description).reveza, ["Beto", "Ana"]);
    await refusal("criar_compromisso", { titulo: "X", data: day(1), tipo: "rotina", revezam: ["Ana"] }, /duas pessoas ou mais/);
    await refusal("criar_compromisso", { titulo: "X", data: day(1), tipo: "rotina", revezam: "Ana" }, /a lista das pessoas/);
    await refusal("criar_compromisso", { titulo: "X", data: day(1), tipo: "rotina", revezam: ["Ana", "Davi"] }, /não é uma pessoa da casa/);
    await refusal("criar_compromisso", { titulo: "X", data: day(1), tipo: "rotina", quem: "Ana", revezam: ["Ana", "Beto"] }, /quem ou revezam/);
    await refusal("criar_compromisso", { titulo: "X", data: day(1), tipo: "rotina", repete: "nao", revezam: ["Ana", "Beto"] }, /se repete/);
    await refusal("criar_compromisso", { titulo: "X", data: day(1), revezam: ["Ana", "Beto"] }, /só vale para rotina/);
    await asks("editar_compromisso", { id: key(), revezam: ["Carla", "Beto"], escopo: "este_e_proximos" });
    assert.deepEqual(parseKind(done.at(-1)[1].description).reveza, ["Carla", "Beto"]);
    await asks("editar_compromisso", { id: key(), quem: "Beto", escopo: "este_e_proximos" });
    assert.deepEqual([parseKind(done.at(-1)[1].description).reveza, parseKind(done.at(-1)[1].description).who], [undefined, "Beto"]);
    await asks("editar_compromisso", { id: key(), revezam: [], escopo: "este_e_proximos" });
    assert.equal(parseKind(done.at(-1)[1].description).reveza, undefined);
    await refusal("editar_compromisso", { id: key(), quem: "Ana", revezam: ["Ana", "Beto"], escopo: "este_e_proximos" }, /quem ou revezam/);
  });
  it("mudam várias, e o Desfazer da tela devolve a ordem", async () => {
    const { f, chave: key, feitos: done } = opens(series());
    const r = await f.lote("alterar", [{ id: key(), campos: { quem: "Ana" } }], { nome: "Ana" });
    assert.equal(r.feitos, 1, JSON.stringify(r.falhas));
    assert.deepEqual(r.desfazer[0].campos, { revezam: THREE_ITEMS });
    await f.lote("alterar", r.desfazer, { nome: "Ana" });
    assert.deepEqual(parseKind(done.at(-1)[1].description).reveza, THREE_ITEMS);
  });
});
