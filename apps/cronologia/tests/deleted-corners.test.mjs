// Os cantos dos Apagados e do índice dos calendários: o dia de uma série que o app não tem lido, o apagar sem o evento na mão, o registro quebrado no
// banco, o que volta pela metade, e o que o índice dá aos avisos e às outras telas. Com o relógio parado e a casa inventada.
import { at, addDaysYmd, isoLocal, stashes } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { Deleted } from "../rootfs/app/data/deleted.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";

const CAL = "calendar.casa";
const NOW = at(2026, 12, 2, 14).getTime();
const TODAY = "2026-12-02";
const day = (n) => addDaysYmd(TODAY, n);
const MIN = 60000;
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());

const ROUTINE = { kind: "rotina", points: 5 };
const routine = (name, n, k = {}, more = {}) => ({ summary: name, start: day(n), end: day(n + 1), description: buildDescription({ ...ROUTINE, ...k }), ...more });
const dose = (name, n, h, who = "Ana", more = {}) => ({ summary: name, start: isoLocal(at(2026, 12, 2 + n, h)), end: isoLocal(at(2026, 12, 2 + n, h, 15)), description: buildDescription({ kind: "remedio", dose: "1 comprimido", who }), ...more });

function casa(google = true) {
  const h = liveHome({ google });
  h.opensDeleted = () => (h.deleted = h.home.trocas.apagados = new Deleted({ dir: h.dir, banco: h.store.banco, log: h.log, home: h.home, arquivos: h.arquivos, nome: (id) => h.modelo.calendars[id].name, agora: () => NOW }));
  h.opensDeleted();
  h.remove = async (o) => (await h.home.trocas.mudar({ cal: CAL, ...o })).apagado;
  h.days = (name) => (h.sincroniza(), h.home.tracked.get(CAL).events.filter((e) => e.summary === name).map((e) => e.start));
  return h;
}

describe("o que sai", () => {
  /** A série de todo dia, com o app tendo lido só até amanhã. */
  const partly = () => {
    const h = casa();
    h.criar(routine("Louça", 0, {}, { rrule: "FREQ=DAILY;COUNT=8" }));
    const all = h.home.tracked.get(CAL).events;
    h.home.tracked.get(CAL).events = all.slice(0, 2);
    return { h, uid: all[0].uid, rid: all[4].recurrence_id };
  };
  it("um dia que o app ainda não tinha lido: só ele vai para os Apagados, e só ele volta", async () => {
    const { h, uid, rid } = partly();
    const id = await h.remove({ uid, rid });
    const [x] = h.deleted.lista();
    assert.deepEqual([x.escopo, x.start, x.rrule], ["vez", day(4), undefined]);
    assert.deepEqual(h.days("Louça"), [0, 1, 2, 3, 5, 6, 7].map((n) => day(n)));
    await h.deleted.goBack([id]);
    assert.deepEqual(h.days("Louça").sort(), [0, 1, 2, 3, 4, 5, 6, 7].map((n) => day(n)));
  });
  it("daquele dia em diante, sem ter lido o resto: volta tudo, até o fim da série", async () => {
    const { h, uid, rid } = partly();
    const id = await h.remove({ uid, rid, proximos: true });
    assert.equal(h.deleted.lista()[0].escopo, "proximos");
    assert.deepEqual(h.days("Louça"), [0, 1, 2, 3].map((n) => day(n)));
    await h.deleted.goBack([id]);
    assert.deepEqual(h.days("Louça").sort(), [0, 1, 2, 3, 4, 5, 6, 7].map((n) => day(n)));
  });
  it("apagado sem dizer como o evento era (a Conversa): também fica nos Apagados", async () => {
    const h = casa();
    h.criar(routine("Armário", 3));
    await h.remove({ uid: h.vez("Armário").uid });
    assert.deepEqual(h.deleted.lista().map((x) => x.summary), ["Armário"]);
  });
});

describe("o que volta", () => {
  it("um registro quebrado no banco fica de fora, e os outros continuam", () => {
    const h = casa();
    const ok = { id: "a1", em: NOW, cal: CAL, uid: "u1", nome: "Casa", series: [{ summary: "Louça", start: TODAY, end: day(1) }] };
    const serie = ok.series[0];
    const bad = [{ id: 5 }, { uid: "" }, { series: [null] }, { series: [{ ...serie, start: 5 }] }, { series: [{ ...serie, end: undefined }] }, { series: [] }, { em: "ontem" }];
    stashes(h.dir, "apagados", { versao: 1, itens: [...bad.map((more, i) => ({ ...ok, id: `b${i}`, ...more })), null, ok] });
    assert.deepEqual(h.opensDeleted().lista().map((x) => x.id), ["a1"]);
  });
  it("o que já voltou por fora, o mesmo, só sai dos Apagados: nada é trocado", async () => {
    const h = casa();
    h.criar(routine("Armário", 3));
    const raw = { ...h.eventos()[0] };
    const id = await h.remove({ uid: raw.uid });
    h.modelo.calendars[CAL].events.push(raw);
    h.sincroniza();
    const r = await h.deleted.goBack([id]);
    assert.deepEqual([r.haviam, h.days("Armário").length, h.store.data.caminho, h.store.data.trocas], [1, 1, [], []]);
  });
  it("a segunda parte que o calendário recusa não derruba a volta da primeira", async () => {
    const h = casa();
    const part = (n, more) => ({ summary: "Louça", start: day(n), end: day(n + 1), description: buildDescription(ROUTINE), ...more });
    h.deleted.itens = [{ id: "a1", em: NOW, cal: CAL, uid: "u1", nome: "Casa", series: [part(0, { rrule: "FREQ=DAILY;COUNT=2" }), part(5)] }];
    h.falhar = (m, n) => n === 2 && "recusa";
    const r = await h.deleted.goBack(["a1"]);
    assert.deepEqual([r.voltaram, h.days("Louça").slice(0, 2)], [1, [day(0), day(1)]]);
  });
  it("criado, e o calendário ainda não mostrou: o outro de mesmo nome que já estava lá não é ele", async () => {
    const h = casa();
    h.criar(routine("Armário", 3));
    h.criar(routine("Armário", 6));
    const [gone, other] = h.eventos().map((e) => e.uid);
    const id = await h.remove({ uid: gone });
    h.sincroniza();
    h.quieto = true;
    await h.deleted.goBack([id]);
    const [t] = h.store.data.trocas;
    assert.deepEqual([t.passo, [...t.havia].sort()], ["seguir", [gone, other].sort()]);
  });
});

describe("o índice dos calendários", () => {
  it("os outros horários são os do mesmo remédio e da mesma pessoa", () => {
    const h = casa();
    for (const e of [dose("Cálcio", 0, 8), dose("Cálcio", 0, 20), dose("Cálcio", 0, 8, "Beto"), dose("Vitamina D", 0, 8)]) h.criar(e);
    const key = (i) => `${CAL}|${h.eventos()[i].uid}`;
    assert.deepEqual(h.home.otherTimes(key(0)), [key(1)]);
  });
  it("a dose de ontem à noite, que ninguém tomou, avisa com o nome dela", () => {
    const h = casa();
    h.criar(dose("Melatonina", -1, 23));
    h.home.rebuild();
    assert.deepEqual(h.home.ontem.map((m) => [m.summary, m.who, m.time]), [["Melatonina", "Ana", "23:00"]]);
  });
  it("as listas escondidas vão para quem conta as tarefas; com o ResolvIA desligado, ninguém conta", () => {
    const h = casa();
    h.home.todos = { index: (now, hidden) => ({ lists: [], items: [], hidden }) };
    h.store.setApp({ resolvia_on: true, todo_hidden: ["todo.trabalho"] });
    h.home.rebuild();
    assert.deepEqual(h.home.index.todos.hidden, ["todo.trabalho"]);
    h.store.setApp({ resolvia_on: false });
    h.home.rebuild();
    assert.deepEqual(h.home.index.todos, { lists: [], items: [] });
  });
  it("a dose de quem tem um celular só diz que avisa no celular; a de quem não tem, não", () => {
    const h = casa();
    h.criar(dose("Cálcio", 0, 20));
    const phone = (...l) => ((h.home.phonesOf = () => l), h.home.rebuild(), h.home.index.meds[0].phone);
    assert.deepEqual([phone("mobile_app_ana"), phone()], [true, false]);
  });
  it("os dias fora e os Feriados desligados chegam ao Agora e às Esquecidas", () => {
    const h = casa();
    // 25/12 é feriado: a rotina que pula só é para fazer com os Feriados desligados
    h.criar(routine("Lixo", 0, { skipHolidays: true }, { rrule: "FREQ=DAILY" }));
    mock.timers.setTime(at(2026, 12, 25, 14).getTime());
    h.sincroniza();
    const today = () => (h.home.rebuild(), h.home.index.routines.filter((r) => !r.yesterday).map((r) => r.summary));
    assert.deepEqual(today(), []);
    const days = () => h.home.index.esquecidas.esquecidas.map((x) => x.razao);
    const holidays = days();
    h.store.setApp({ feriados: false });
    assert.deepEqual(today(), ["Lixo"]);
    assert.equal(days()[0], holidays[0] + 1, "o dia 25 passa a contar como atraso");
    h.store.setApp({ away: { from: "2026-12-10", to: "2026-12-19" } });
    today();
    assert.equal(days()[0], holidays[0] + 1 - 10, "os 10 dias fora não contam");
    h.store.setApp({ away: { from: "2026-12-24", to: "2026-12-26" } });
    assert.deepEqual([today(), h.home.index.away.to], [[], "2026-12-26"]);
  });
  it("o Refazer com a chave de antes ainda acha a rotina minutos depois do Desfazer", async () => {
    const h = casa();
    h.criar(routine("Regar", 0, { after: { n: 3, unit: "dias" } }));
    const key = h.chave(h.vez("Regar"));
    await h.home.check(key, true, "App", "rotina", "Ana");
    h.sincroniza();
    await h.home.check(key, false, "App", "rotina");
    h.sincroniza();
    mock.timers.setTime(NOW + 5 * MIN);
    const [before] = h.home.voltaram.keys();
    h.home.trocas.chave = (k) => k; // o caminho dos uids já não diz
    assert.equal(h.home.findOccurrence(before).raw.start, TODAY);
    mock.timers.setTime(NOW + 11 * MIN);
    assert.equal(h.home.findOccurrence(before), null);
  });
});

describe("a rotina que o calendário deixou parada no dia em que foi feita", () => {
  const br = (d) => d.split("-").reverse().join("/");
  const stuck = (name) => ({ summary: name, start: TODAY, end: day(1), description: `#rotina\nPontos: 5\nVolta: 3 dias depois de feita\nFeito em: ${br(TODAY)}` });
  const house = () => {
    const h = casa(false);
    for (const n of ["Regar", "Varrer"]) h.criar(stuck(n));
    // só a Regar foi feita por aqui
    const { uid } = h.vez("Regar");
    h.store.setCheck(`${CAL}|${uid}|${day(-3)}`, { by: "Ana", kind: "rotina", moved: { cal: CAL, uid, summary: "Regar", start: day(-3), day: TODAY } });
    h.heal = async () => (await h.home.healAfter([...h.home.occurrences()]), h.sincroniza(), ["Regar", "Varrer"].map((n) => h.vez(n).start));
    return h;
  };
  it("vai para a próxima data; a que não foi feita por aqui fica", async () => {
    assert.deepEqual(await house().heal(), [day(3), TODAY]);
  });
  it("num Restaurar, ou com uma troca pela metade, espera", async () => {
    const quiet = house();
    quiet.home.quieto = true;
    assert.deepEqual(await quiet.heal(), [TODAY, TODAY]);
    const pending = house();
    Object.defineProperty(pending.home.trocas, "pendente", { value: true });
    assert.deepEqual(await pending.heal(), [TODAY, TODAY]);
  });
});
