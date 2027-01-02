// O resumo da casa, os cadastros e o que chega de uma automação, nas beiradas: o dia de cada compromisso, as contas do GerencIA, as férias, qual item o
// cronologia_feito marca, e o que o Trazer do ResolvIA cria.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at, isoLocal } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";
import { buildDescription, parseKind } from "../rootfs/app/services/kinds.js";

const NOW = at(2026, 11, 3, 10, 0); // terça
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());

const CASA = "calendar.casa";
const T = (day, hour) => `2026-11-${String(day).padStart(2, "0")}T${hour}:00-03:00`;
const ev = (summary, start, end, more = {}) => ({ uid: summary, summary, start, end, ...more });
const house = (o = {}) => liveTools({ now: () => NOW, ...o });
const only = (list) => async (cal) => (cal === CASA ? list : []);

describe("O resumo", () => {
  it("hoje e amanhã, cada compromisso no dia dele: o da virada é do dia que começa", async () => {
    const list = [
      ev("acaba na virada", T(3, "22:00"), T(4, "00:00")), ev("começa na virada", T(4, "00:00"), T(4, "00:00")), ev("passa da virada", T(3, "23:00"), T(4, "01:00")),
      ev("depois de amanhã", T(5, "00:00"), T(5, "01:00")),
    ];
    const { compromissos } = await house({ fetchEvents: only(list) }).ask("resumo");
    assert.deepEqual(compromissos.hoje.map((x) => x.titulo), ["acaba na virada", "passa da virada"]);
    assert.deepEqual(compromissos.amanha.map((x) => x.titulo), ["passa da virada", "começa na virada"]);
  });

  it("as férias: no último dia ainda valem, no primeiro já são agora, e na véspera ainda não", async () => {
    const say = async (from, to) => (await house({ app: { away: { from, to } } }).ask("resumo")).ferias;
    assert.equal((await say("2026-10-30", "2026-11-03")).agora, true);
    assert.equal((await say("2026-11-03", "2026-11-10")).agora, true);
    assert.equal((await say("2026-11-04", "2026-11-10")).agora, false);
    assert.equal(await say("2026-10-30", "2026-11-02"), undefined);
  });

  it("o que as férias deixaram em dois dias não é o que está fora do dia", async () => {
    const h = house();
    const left = h.tools._awayLeft([{ cal: CASA, nome: "Louça", sai: "2026-11-09", fica: "2026-11-12" }, { cal: CASA, nome: "Pia", sai: "2026-11-12", fica: "2026-11-09", duvida: "um" }, { cal: CASA, nome: "Chão", sai: "2026-11-09", fica: "2026-11-12", duvida: "dois" }]);
    assert.deepEqual(left.em_dois_dias.map((x) => [x.nome, x.sobra_em]), [["Louça", "2026-11-09"], ["Chão", "2026-11-09"]]);
    assert.deepEqual(left.fora_do_dia.map((x) => [x.nome, x.esta_em]), [["Pia", "2026-11-12"]]);
  });

  it("as contas do GerencIA: até daqui a nove dias, a de hoje a pagar e a de ontem atrasada, com o dia em que vai pagar se ainda não passou", async () => {
    const contas = [["hoje", "2026-11-03"], ["ontem", "2026-11-02"], ["nove", "2026-11-12"], ["dez", "2026-11-13"], ["paga", "2026-11-04", true]].map(([id, vencimento, pago]) => ({ id, descricao: id, valor: 10, vencimento, pago: !!pago }));
    const app = { gerencia_on: true, pagar_em: { hoje: "2026-11-03", ontem: "2026-11-02", nove: "2026-11-05" } };
    const list = (await house({ app, gerencia: { ligado: true, contas } }).ask("resumo")).contas;
    assert.deepEqual(list.map((c) => [c.nome, c.situacao, c.vai_pagar_em]), [["ontem", "atrasada", undefined], ["hoje", "a pagar", "2026-11-03"], ["nove", "a pagar", "2026-11-05"]]);
    assert.deepEqual((await house({ app: { ...app, gerencia_on: false }, gerencia: { ligado: true, contas } }).ask("resumo")).contas, [], "com a integração desligada, nada do GerencIA");
  });

  it("a rotina de ontem para trás: um dia de atraso já é atrasada", async () => {
    const h = house();
    const ix = h.tools.index(NOW);
    const routine = (late) => ({ key: `r${late}`, cal: CASA, uid: `r${late}`, summary: "Filtro", late, done: null });
    h.tools.index = () => ({ ...ix, routines: [routine(0), routine(1), routine(2)] });
    assert.deepEqual((await h.ask("resumo")).rotinas_hoje.map((r) => r.situacao), ["a fazer", "atrasada 1 dia", "atrasada 2 dias"]);
  });

  it("o aviso da dose só aparece quando a IA achou a dose estranha", async () => {
    for (const [confere, shown] of [[false, true], [true, false]]) {
      const h = house();
      h.criar({ summary: "Cálcio", start: "2026-11-03", end: "2026-11-04", rrule: "FREQ=DAILY", description: buildDescription({ kind: "remedio", who: "Ana", dose: "1 comprimido" }) }, "calendar.remedios");
      h.tools._medInfoFrom = () => ({ info: { resumo: "Para os ossos", confere, aviso_dose: "Dose alta" } });
      assert.equal((await h.ask("resumo")).remedios_hoje[0].aviso_dose, shown ? "Dose alta" : undefined);
      assert.equal((await h.ask("cadastros")).cadastrados.find((c) => c.nome === "Cálcio").aviso_dose, shown ? "Dose alta" : undefined);
    }
  });
});

describe("Os indicadores e os cadastros", () => {
  const states = (list) => () => new Map(Object.entries(list).map(([id, [name, features, off]]) => [`calendar.${id}`, { state: off ? "unavailable" : "off", attributes: { friendly_name: name, supported_features: features } }]));
  it("o ano vai de 2000 a 2100", async () => {
    const asked = [];
    const h = house({ indicadores: async (o) => (asked.push(o.ano), {}) });
    for (const ano of [2000, 2100]) await h.ask("indicadores", { ano });
    assert.deepEqual(asked, [2000, 2100]);
    for (const ano of [1999, 2101, 2026.5]) await assert.rejects(h.ask("indicadores", { ano }), /ano: use 4 números/);
  });
  it("o compromisso que acaba agora já acabou; o lembrete desta hora também", async () => {
    let sent;
    const list = [ev("acabou", T(3, "09:00"), T(3, "10:00")), ev("lembrete", T(3, "10:00"), T(3, "10:00")), ev("antes", "2026-11-03T09:59:59-03:00", "2026-11-03T09:59:59-03:00"), ev("segue", T(3, "09:00"), T(3, "10:01"))];
    await house({ fetchEvents: only(list), indicadores: async (o) => ((sent = o.compromissos), {}) }).ask("indicadores");
    assert.deepEqual(sent.map((x) => x.titulo), ["segue", "lembrete"], "o lembrete das 10h ainda vale às 10h em ponto");
  });
  it("só um calendário é o padrão, e a pessoa com o calendário fora do ar fica sem ele", async () => {
    const h = house({ calStates: states({ casa: ["Casa", 7], ana: ["Ana", 7], beto: ["Beto", 7, true] }) });
    const r = await h.ask("cadastros");
    assert.equal(r.calendarios.filter((c) => c.padrao).length, 1);
    assert.deepEqual(r.pessoas, ["Ana (calendário Ana)", "Beto"]);
    assert.equal("proximo" in r, false);
  });
  it("sem calendário que aceite, nenhum é o padrão", async () => {
    const r = await house({ calStates: states({ casa: ["Casa", 0] }) }).ask("cadastros");
    assert.deepEqual(r.calendarios.map((c) => c.padrao), [undefined]);
  });
  it("a página cheia não promete outra; com um a mais, diz de onde continuar", async () => {
    const h = house();
    const ix = h.tools.index(NOW);
    const row = (i) => ({ key: `k${i}`, kind: "rotina", cal: CASA, uid: `k${i}`, summary: `Rotina ${i}`, rooms: [] });
    const ask = async (n) => ((h.tools.index = () => ({ ...ix, catalog: Array.from({ length: n }, (_, i) => row(i)) })), h.ask("cadastros"));
    const page = (await ask(5000)).cadastrados.length;
    assert.ok(page > 10 && page < 5000);
    assert.equal("proximo" in (await ask(page)), false);
    const more = await ask(page + 1);
    assert.deepEqual([more.cadastrados_ao_todo, more.proximo], [page + 1, page + 1]);
  });
});

describe("O que chega de uma automação", () => {
  const DAY = 86400000;
  const occ = (summary, kind, start, more = {}, k = {}) => {
    const raw = { uid: `${summary}-${start}`, summary, start, end: start.length === 10 ? new Date(Date.parse(`${start}T12:00:00`) + DAY).toISOString().slice(0, 10) : start, description: buildDescription({ kind, ...k }), ...more };
    return raw;
  };
  const done = async (events, data, prepare = () => {}) => {
    const h = house();
    for (const e of events) h.criar(e);
    prepare(h);
    const marked = [];
    h.home.check = async (key, _on, _by, _kind, who) => void marked.push([key.split("|")[2], who]);
    h.home.maintDone = async (_cal, uid, _by, who) => void marked.push([uid, who]);
    h.home.onFeito(data);
    await Promise.resolve();
    return marked;
  };
  it("com dois do mesmo nome, o de quem fez; sem dizer quem, o mais perto de agora", async () => {
    const events = [occ("Banho", "rotina", T(3, "09:00"), { end: T(3, "09:30") }, { who: "Ana" }), occ("Banho", "rotina", T(3, "18:00"), { end: T(3, "18:30") }, { who: "Beto" })];
    assert.match((await done(events, { nome: "banho", quem: "beto" }))[0][0], /18:?00/);
    assert.match((await done(events, { nome: "Banho" }))[0][0], /09:?00/);
  });
  it("com duas manutenções do mesmo nome, a de quem fez; e quem fez vai junto", async () => {
    const events = [occ("Filtro", "manutencao", "2026-11-03", { uid: "da-ana" }, { who: "Ana", every: { n: 6, unit: "meses" } }), occ("Filtro", "manutencao", "2026-11-03", { uid: "do-beto" }, { who: "Beto", every: { n: 6, unit: "meses" } })];
    const [first] = await done(events, { nome: "Filtro", quem: "Beto" });
    assert.equal(first[1], "Beto");
    const uids = new Set((await done(events, { nome: "Filtro", quem: "Ana" })).map((x) => x[0]));
    assert.ok(!uids.has(first[0]), "a da Ana é outra");
  });
  it("a de amanhã ainda não é de hoje, e a que acabou à meia-noite também não", async () => {
    assert.deepEqual(await done([occ("Louça", "rotina", "2026-11-04")], { nome: "Louça" }), []);
    assert.deepEqual(await done([occ("Louça", "rotina", "2026-11-02", { rrule: "FREQ=DAILY;UNTIL=20261102" })], { nome: "Louça" }), []);
    assert.equal((await done([occ("Louça", "rotina", "2026-11-03")], { nome: "Louça" })).length, 1);
  });
  it("a dose única de ontem, que ninguém tomou, não é marcada hoje", async () => {
    assert.deepEqual(await done([occ("Vermífugo", "remedio", T(2, "09:00"), { end: T(2, "09:30") }, { who: "Ana" })], { nome: "Vermífugo" }), []);
  });
  it("de quanto em quanto tempo ele olha: a casa a cada 20 segundos, as pessoas a cada 10 minutos e os calendários a cada 6 horas", () => {
    const h = house();
    h.home.ha = { ready: false, subscribe: () => ({}), on() {} };
    const times = [];
    const original = globalThis.setInterval;
    globalThis.setInterval = (_fn, ms) => times.push(ms);
    try {
      h.home.start();
    } finally {
      globalThis.setInterval = original;
    }
    assert.deepEqual(times.sort((a, b) => a - b), [20000, 600000, 21600000]);
  });
  it("sem o aviso mudado, a dose atrasa com 30 minutos; com zero, também; no máximo, uma hora", () => {
    const late = (alerts) => {
      const h = house({ app: alerts === undefined ? {} : { alerts } });
      return h.home.settings().atraso;
    };
    assert.deepEqual([late(undefined), late({ late: 0 }), late({ late: 15 }), late({ late: 360 })], [30, 30, 15, 60]);
  });
  it("o Não avisar entre diz quando é o do CorrerIA", () => {
    const h = house({ app: { nao_avisar: { de: "22:00", ate: "07:00" } } });
    assert.equal(h.home.naoAvisar().correria, undefined);
    h.home.escolhas = { read: () => ({ nao_avisar: { de: "23:00", ate: "06:00" } }) };
    assert.deepEqual(h.home.naoAvisar(), { de: "23:00", ate: "06:00", correria: true });
  });
});

describe("Trazer uma lista do ResolvIA", () => {
  const LIST = "todo.casa";
  const bring = (items, app = {}) => {
    const h = house({ app: { resolvia_on: true } });
    const sent = [];
    h.home.todos = { states: new Map([[LIST, { attributes: { friendly_name: "Casa", supported_features: 127 } }]]), items: new Map([[LIST, items]]), app: () => ({ semPrazo: [], repete: {}, ...app }), pointsOf: () => 0, refresh() {} };
    h.home.ha = { ...h.home.ha, ready: true, send: async (m) => (sent.push(m), null) };
    return { h, sent, out: () => h.home.bringPreview(LIST).items };
  };
  const task = (uid, more = {}) => ({ uid, summary: uid, status: "needs_action", ...more });
  it("a que se repete todo dia, a de prazo passado e a de hoje", () => {
    const { out } = bring([task("todo dia", { due: "2026-10-30" }), task("nunca", { due: "2026-10-30" }), task("hoje", { due: "2026-11-03" }), task("longe", { due: "2026-11-20" }), task("zero")], { repete: { [LIST]: { "todo dia": 1, zero: 0, nunca: "x" } } });
    const by = Object.fromEntries(out().map((i) => [i.uid, [i.every, i.date]]));
    assert.deepEqual(by, { "todo dia": [1, "2026-10-30"], nunca: [null, "2026-11-03"], hoje: [null, "2026-11-03"], longe: [null, "2026-11-20"], zero: [null, "2026-11-03"] });
  });
  it("só o dia não vira hora; com hora, a rotina dura meia hora", async () => {
    const at1830 = isoLocal(at(2026, 11, 5, 18, 30));
    const { h, sent, out } = bring([task("dia", { due: "2026-11-05" }), task("hora", { due: at1830 })]);
    assert.deepEqual(out().map((i) => [i.uid, i.time]), [["dia", null], ["hora", "18:30"]]);
    await h.home.bring({ entity_id: LIST, calendar: CASA, uids: ["hora"], remove: false });
    const { event } = sent.find((m) => m.type === "calendar/event/create");
    assert.equal(Date.parse(event.dtend) - Date.parse(event.dtstart), 30 * 60000);
  });
  it("a repetição vira «volta depois de feita»: até um ano em dias, e mais do que isso em meses", async () => {
    for (const [days, after] of [[365, { n: 365, unit: "dias" }], [366, { n: 12, unit: "meses" }]]) {
      const { h, sent } = bring([task("x")], { repete: { [LIST]: { x: days } } });
      await h.home.bring({ entity_id: LIST, calendar: CASA, uids: ["x"], remove: false });
      assert.deepEqual(parseKind(sent.find((m) => m.type === "calendar/event/create").event.description).after, after);
    }
  });
});
