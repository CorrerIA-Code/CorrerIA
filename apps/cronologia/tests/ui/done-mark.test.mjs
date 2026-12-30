// CronologIA: o Feito numa rotina que volta N dias depois de feita, da tela inteira ao servidor. O app, o Home e o Store de verdade; o Home
// Assistant é de mentira: aplica o que o app manda, na hora ou só quando o teste diz.
import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const NOW = new Date(2026, 10, 18, 10, 0, 0).getTime(); // quarta, 18/11/2026, 10:00
mock.timers.enable({ apis: ["Date"], now: NOW });

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const n of ["pushState", "replaceState", "back", "forward", "go"]) if (typeof history[n] !== "function") history[n] = () => {};
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent, eventsOfDay } = await import("../../frontend/src/core/events.js");
const { Home } = await import("../../rootfs/app/services/home.js");
const { Store } = await import("../../rootfs/app/data/store.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");

const CAL = "calendar.familia";
const CHANGES = 7; // o calendário do Home Assistant: cria, apaga e muda
const GOOGLE = 3; // o do Google: cria e apaga
const log = { info() {}, warn() {}, error() {}, debug() {} };
const day = (n) => new Date(2026, 10, 18 + n);
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const d = (n) => ymd(day(n));
const br = (s) => s.split("-").reverse().join("/");
const at = (n) => new Date(NOW + n * 86400000).toISOString();

/** A rotina que volta N dias depois de feita: no dia `n`, feita antes nos dias `feitas`. */
const after = (name, n, doneList = [], { volta: back = "3 dias", pts = 20, uid = "u1", quem: who = "", extra = "" } = {}) => ({
  uid,
  summary: name,
  start: d(n),
  end: d(n + 1),
  description: ["#rotina", who && `Quem faz: ${who}`, `Pontos: ${pts}`, `Volta: ${back} depois de feita`, doneList.length && `Feito em: ${doneList.map((x) => br(d(x))).join(", ")}`, extra].filter(Boolean).join("\n"),
});

/** A casa: `demora` = o calendário só mostra a mudança no chega(). */
async function home({ events, features = CHANGES, demora: delayTime = false, checks = {}, pontos: pointList = [] }) {
  const store = new Store(fs.mkdtempSync(path.join(os.tmpdir(), "cr-feito-")), log);
  store.setApp({ score: { enabled: true, participants: ["Ana", "Davi"], period: "semana" }, who_pick: true });
  store.data.checks = structuredClone(checks);
  for (const p of pointList) store.addPoints(p);
  let real = events.map((e) => ({ ...e }));
  let seen = real;
  let newOnes = 0;
  const queue = [];
  const applies = (m) => {
    const ev = m.event && { summary: m.event.summary, start: m.event.dtstart, end: m.event.dtend, description: m.event.description };
    if (m.type === "calendar/event/update") real = real.map((e) => (e.uid === m.uid ? { ...e, ...ev } : e));
    if (m.type === "calendar/event/delete") real = real.filter((e) => e.uid !== m.uid);
    if (m.type === "calendar/event/create") real = [...real, { uid: `novo-${++newOnes}`, ...ev }];
  };
  const ha = {
    ready: true,
    on() {},
    subscribe: () => ({ unsubscribe() {} }),
    send: async (m) => {
      if (/^calendar\/event\//.test(m.type)) delayTime ? queue.push(m) : applies(m);
      return null;
    },
  };
  const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => new Map([[CAL, { state: "off", attributes: { supported_features: features } }]]), gerencia: { state: { ligado: false } }, todos: null, onChange() {} });
  home.healAfter = async () => {};
  const app = new defs["cronologia-app"]();
  Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
  const cal = { ...app._cals()[0], id: CAL, name: "Família", hidden: false, canCreate: true, canUpdate: !!(features & 4), canDelete: true };
  Object.assign(app, { _cals: () => [cal], _cal: (id) => (id === CAL ? cal : null), _now: Date.now(), _todoEvents: () => [], _gerenciaEvents: () => [], _haptic() {} });
  app._store = { ensure: () => true, query: (a, b) => seen.map((raw) => toEvent(CAL, raw)).filter((e) => e.start < b && e.end > a), refresh() {}, loading: () => false, setCalendars() {}, errors: () => new Map() };
  const shows = () => {
    home.tracked.set(CAL, { sub: null, poll: null, events: seen, day: ymd(new Date()) });
    home.rebuild();
    clearTimeout(home.dirty);
    app._home = home.index;
    app._now = Date.now();
  };
  const notices = [];
  app._showToast = (text, action) => notices.push({ texto: text, acao: action });
  app._closeSheet = async () => (app._sheet = null);
  const send = async (fn) => {
    const r = await fn();
    if (!delayTime) seen = real;
    shows();
    return r;
  };
  app.api = {
    setCheck: (key, done, kind, who, frac) => send(() => home.check(key, done, "Davi", kind, who, frac)),
    checkPart: (key, frac, who) => send(() => home.part(key, frac, "Davi", who)),
    skipCheck: (key) => send(() => home.skip(key, "Davi")),
  };
  const itemList = (n) => eventsOfDay(app._events(day(n), day(n + 1)), day(n));
  const row = (e) => `${e.summary}: ${app._rowDone(e) ? "feita" : "a fazer"}`;
  shows();
  return {
    app,
    home,
    store,
    mostra: shows,
    avisos: notices,
    /** O que a lista do dia mostra. */
    dia: (n) => itemList(n).map(row),
    /** O toque no botão da pessoa, na linha a fazer daquele dia; devolve o aviso. */
    async plays(n, name, who = "Davi", finds = () => true) {
      const e = itemList(n).find((x) => x.summary === name && !app._rowDone(x) && finds(x));
      assert.ok(e, `${name} está a fazer no dia ${n}`);
      const { mark } = app._markerOf(e, day(n));
      assert.ok(mark, `${name} tem o botão no dia ${n}`);
      await mark(who);
      return (notices.at(-1) || {}).texto;
    },
    undoes: async (n, name) => {
      const e = itemList(n).find((x) => x.summary === name && app._rowDone(x));
      const { unmark } = app._markerOf(e, day(n));
      await unmark();
    },
    agora: () => home.index.routines.map((r) => `${r.summary}: ${r.done ? "feita" : r.late ? `atrasada ${r.late}` : "a fazer"}`),
    pontos: () => store.data.score.entries.map((e) => `${e.who} ${e.points}`),
    eventos: () => real.map((e) => `${e.summary} ${e.start}${(parseKind(e.description).history || []).length ? ` (${parseKind(e.description).history.length})` : ""}`),
    chega() {
      queue.splice(0).forEach(applies);
      seen = real;
      shows();
    },
  };
}

const cases = [
  ["o calendário do Home Assistant", { features: CHANGES }],
  ["o do Google", { features: GOOGLE }],
  ["o do Home Assistant, que demora a mostrar", { features: CHANGES, demora: true }],
  ["o do Google, que demora a mostrar", { features: GOOGLE, demora: true }],
];

for (const [name, opts] of cases) {
  test(`atrasada (${name}): o Feito aparece no dia que venceu e em hoje, e a rotina vai para a próxima data`, async () => {
    const c = await home({ ...opts, events: [after("Regar as plantas", -9, [-12])] });
    assert.deepEqual(c.dia(-9), ["Regar as plantas: a fazer"]);
    assert.equal(await c.plays(-9, "Regar as plantas"), "Feito por Davi · +20");
    for (const step of ["na hora", "depois que o calendário mostra"]) {
      assert.deepEqual(c.dia(-9), ["Regar as plantas: feita"], `${step}: o dia que venceu`);
      assert.deepEqual(c.dia(0), ["Regar as plantas: feita"], `${step}: hoje`);
      assert.deepEqual(c.agora(), ["Regar as plantas: feita"], `${step}: o Agora`);
      c.chega();
    }
    assert.deepEqual(c.pontos(), ["Davi 20"]);
    assert.deepEqual(c.eventos(), [`Regar as plantas ${d(3)} (2)`]);
  });

  test(`parada no dia em que foi feita, com a marca daquele dia (${name}): o Feito de agora vale, e a de antes fica`, async () => {
    const key = `${CAL}|u1|${d(-12)}`;
    const c = await home({
      ...opts,
      events: [after("Regar as plantas", -12, [-12])],
      checks: { [key]: { by: "Ana", kind: "rotina", at: at(-12), moved: { cal: CAL, uid: "u1", start: d(-12), end: d(-11), day: d(-12), summary: "Regar as plantas" } } },
      pontos: [{ key: key, at: at(-12), who: "Ana", points: 20, title: "Regar as plantas", kind: "rotina" }],
    });
    assert.deepEqual(c.agora(), ["Regar as plantas: atrasada 9"]);
    assert.deepEqual(c.dia(-9), ["Regar as plantas: a fazer"]);
    assert.equal(await c.plays(-9, "Regar as plantas"), "Feito por Davi · +20");
    for (const step of ["na hora", "depois que o calendário mostra"]) {
      assert.deepEqual(c.dia(-9), ["Regar as plantas: feita"], `${step}: o dia que venceu`);
      assert.deepEqual(c.dia(-12), ["Regar as plantas: feita"], `${step}: o dia da outra vez`);
      assert.deepEqual(c.agora(), ["Regar as plantas: feita"], `${step}: o Agora`);
      c.chega();
    }
    assert.deepEqual(c.pontos().sort(), ["Ana 20", "Davi 20"], "os pontos das duas vezes");
    assert.deepEqual(c.eventos(), [`Regar as plantas ${d(3)} (2)`]);
  });

  test(`sobrou uma cópia num dia que passou (${name}): ela sai do Calendário e do Agora`, async () => {
    const c = await home({ ...opts, events: [after("Regar as plantas", -9, [-12]), after("Regar as plantas", 3, [0, -9, -12], { uid: "u2" })] });
    assert.deepEqual(c.dia(-9), []);
    assert.deepEqual(c.agora(), []);
    assert.deepEqual(c.dia(3), ["Regar as plantas: a fazer"]);
  });
}

test("a cópia marcada numa tela aberta de antes: só ela sai do calendário, a rotina fica na data dela, e o Desfazer não mexe nela", async () => {
  for (const features of [CHANGES, GOOGLE]) {
    const c = await home({ features, events: [after("Regar as plantas", -9, [-12]), after("Regar as plantas", 2, [-1, -9, -12], { uid: "u2" })] });
    const key = `${CAL}|u1|${d(-9)}`;
    assert.deepEqual(await c.app.api.setCheck(key, true, "rotina", "Davi"), { moved: true });
    assert.deepEqual(c.eventos(), [`Regar as plantas ${d(2)} (3)`]);
    assert.deepEqual([c.dia(-9), c.dia(0), c.pontos()], [["Regar as plantas: feita"], [], ["Davi 20"]], "feita no dia dela, e só lá");
    await c.app.api.setCheck(key, false, "rotina");
    assert.deepEqual([c.eventos(), c.pontos(), c.dia(-9)], [[`Regar as plantas ${d(2)} (3)`], [], []]);
  }
});

for (const [name, features] of [["o calendário do Home Assistant", CHANGES], ["o do Google", GOOGLE]]) {
  test(`a mesma rotina para duas pessoas (${name}): cada uma tem o seu Feito`, async () => {
    const c = await home({ features, events: [after("Arrumar a cama", 0, [-1], { volta: "1 dia", quem: "Ana", uid: "a" }), after("Arrumar a cama", 0, [-1], { volta: "1 dia", quem: "Davi", uid: "b" })] });
    assert.deepEqual(c.agora(), ["Arrumar a cama: a fazer", "Arrumar a cama: a fazer"], "as duas no Agora");
    assert.equal(await c.plays(0, "Arrumar a cama", "Ana", (e) => e.kind.who === "Ana"), "Feito por Ana · +20");
    assert.deepEqual(c.dia(0).sort(), ["Arrumar a cama: a fazer", "Arrumar a cama: feita"], "a do Davi continua a fazer");
    assert.deepEqual(c.agora().sort(), ["Arrumar a cama: a fazer", "Arrumar a cama: feita"]);
    assert.equal(await c.plays(0, "Arrumar a cama", "Davi"), "Feito por Davi · +20");
    assert.deepEqual(c.dia(0), ["Arrumar a cama: feita", "Arrumar a cama: feita"]);
    assert.deepEqual(c.pontos().sort(), ["Ana 20", "Davi 20"]);
    assert.deepEqual(c.eventos(), [`Arrumar a cama ${d(1)} (2)`, `Arrumar a cama ${d(1)} (2)`], "as duas voltam amanhã");
    // o Desfazer da primeira traz só a dela
    const [key] = Object.entries(c.store.data.checks).find(([, v]) => v.by === "Ana");
    await c.app.api.setCheck(key, false, "rotina");
    assert.deepEqual(c.pontos(), ["Davi 20"]);
    assert.deepEqual(c.home.index.routines.map((r) => `${r.who} ${r.done ? "feita" : "a fazer"}`).sort(), ["Ana a fazer", "Davi feita"]);
  });

  test(`a de todo dia feita na véspera (${name}): no dia ela está a fazer, e marca`, async (t) => {
    const c = await home({ features, events: [after("Arrumar a cama", 1, [-1], { volta: "1 dia" })] });
    await c.app.api.setCheck(`${CAL}|u1|${d(1)}`, true, "rotina", "Ana");
    assert.deepEqual(c.eventos(), [`Arrumar a cama ${d(1)} (2)`], "volta 1 dia depois: no mesmo dia em que já estava");
    assert.deepEqual([c.dia(0), c.dia(1)], [["Arrumar a cama: feita"], ["Arrumar a cama: a fazer"]]);
    mock.timers.setTime(NOW + 86400000);
    t.after(() => mock.timers.setTime(NOW));
    c.mostra();
    assert.deepEqual(c.agora(), ["Arrumar a cama: a fazer"]);
    assert.deepEqual(c.dia(1), ["Arrumar a cama: a fazer"]);
    assert.equal(await c.plays(1, "Arrumar a cama", "Davi"), "Feito por Davi · +20");
    assert.deepEqual([c.dia(0), c.dia(1), c.dia(2)], [["Arrumar a cama: feita"], ["Arrumar a cama: feita"], ["Arrumar a cama: a fazer"]]);
    assert.deepEqual(c.pontos().sort(), ["Ana 20", "Davi 20"], "os pontos dos dois dias");
    assert.deepEqual(c.agora(), ["Arrumar a cama: feita"]);
  });

  test(`Pular a de ontem e fazer a de hoje (${name}): o Feito marca`, async () => {
    const c = await home({ features, events: [after("Arrumar a cama", -1, [-2], { volta: "1 dia" })] });
    await c.app.api.skipCheck(`${CAL}|u1|${d(-1)}`);
    assert.deepEqual(c.agora(), ["Arrumar a cama: a fazer"]);
    assert.equal(await c.plays(0, "Arrumar a cama"), "Feito por Davi · +20");
    assert.deepEqual([c.dia(0), c.agora(), c.pontos()], [["Arrumar a cama: feita"], ["Arrumar a cama: feita"], ["Davi 20"]]);
    assert.deepEqual(c.eventos(), [`Arrumar a cama ${d(1)} (2)`]);
  });

  test(`uma parte e o resto no mesmo dia (${name}): o resto marca, com os pontos que faltavam`, async (t) => {
    const c = await home({ features, events: [after("Regar as plantas", 0, [-3])] });
    await c.app.api.checkPart(`${CAL}|u1|${d(0)}`, 0.5, "Ana");
    const rest = c.home.occurrences().next().value;
    assert.equal(rest.raw.start, d(1), "o resto foi para amanhã");
    mock.timers.setTime(NOW + 3600000);
    t.after(() => mock.timers.setTime(NOW));
    await c.app._markDone({ key: rest.key, summary: "Regar as plantas", points: 20, part: { done: 0.5, points: 10 } }, "rotina", "Davi");
    assert.deepEqual(c.pontos().sort(), ["Ana 10", "Davi 10"]);
    assert.deepEqual([c.agora(), c.dia(0), c.dia(1)], [["Regar as plantas: feita"], ["Regar as plantas: feita"], []], "uma linha só, no dia em que foi feita");
    assert.deepEqual(c.eventos(), [`Regar as plantas ${d(3)} (2)`]);
  });
}

test("o aviso diz a verdade: a já feita hoje não ganha outro Feito nem outros pontos, e o resto diz só os pontos que faltavam", async () => {
  const c = await home({ features: GOOGLE, events: [after("Regar as plantas", 0, [-3])] });
  const notices = [];
  c.app._showToast = (t) => notices.push(t);
  await c.app.api.setCheck(`${CAL}|u1|${d(0)}`, true, "rotina", "Ana");
  const nextOne = c.home.occurrences().next().value;
  await c.app._markDone({ key: nextOne.key, summary: "Regar as plantas", points: 20 }, "rotina", "Davi");
  await c.app._finishPart({ key: nextOne.key, summary: "Regar as plantas", points: 20 }, 0.5, "Davi");
  await c.app._markPart({ key: nextOne.key, summary: "Regar as plantas", points: 20 }, 0.5, "Davi");
  assert.deepEqual(notices, Array(3).fill("Regar as plantas: já foi feita hoje por Ana"));
  assert.deepEqual(c.pontos(), ["Ana 20"]);
  assert.deepEqual(c.eventos(), [`Regar as plantas ${d(3)} (2)`], "continua na próxima data");
  c.app.api = { setCheck: async () => null };
  await c.app._markDone({ key: "k", summary: "Limpar o box", points: 20, part: { done: 0.5, points: 10 } }, "rotina", "Davi");
  assert.equal(notices.at(-1), "Feito por Davi · +10");
});

test("Desfazer de uma atrasada: volta para o dia que venceu, a fazer, sem marca em dia nenhum", async () => {
  for (const features of [CHANGES, GOOGLE]) {
    const c = await home({ features, events: [after("Regar as plantas", -9, [-12])] });
    await c.plays(-9, "Regar as plantas");
    await c.undoes(-9, "Regar as plantas");
    assert.deepEqual([c.dia(-9), c.dia(0), c.agora(), c.pontos()], [["Regar as plantas: a fazer"], [], ["Regar as plantas: atrasada 9"], []]);
    assert.deepEqual(c.eventos(), [`Regar as plantas ${d(-9)} (1)`]);
  }
});

test("Refazer depois do Desfazer volta ao que era: a mesma pessoa, a parte ou pulada", async () => {
  for (const features of [CHANGES, GOOGLE]) {
    const redoes = async (brand, checks) => {
      const c = await home({ features, events: [after("Regar as plantas", 0, [-3])] });
      const key = `${CAL}|u1|${d(0)}`;
      await brand(c.app.api, key);
      const before = [c.dia(0), c.agora(), c.pontos(), c.eventos()];
      await c.app._undoCheck({ key: key, summary: "Regar as plantas" }, "rotina");
      assert.deepEqual([c.dia(0), c.pontos(), c.eventos()], [["Regar as plantas: a fazer"], [], [`Regar as plantas ${d(0)} (1)`]]);
      const { texto: text, acao: action } = c.avisos.at(-1);
      assert.deepEqual([text, action.label], ["Regar as plantas: desmarcado", "Refazer"]);
      await action.run();
      assert.deepEqual([c.dia(0), c.agora(), c.pontos(), c.eventos()], before);
      checks(Object.values(c.store.data.checks), c);
    };
    await redoes((api, k) => api.setCheck(k, true, "rotina", "Ana"), (l, c) => assert.deepEqual([l.length, l[0].by, c.pontos()], [1, "Ana", ["Ana 20"]]));
    await redoes((api, k) => api.setCheck(k, true, "rotina", "Ana", 0.5), (l, c) => assert.deepEqual([l[0].frac, c.pontos()], [0.5, ["Ana 10"]]));
    await redoes((api, k) => api.checkPart(k, 0.25, "Ana"), (l, c) => assert.deepEqual([l[0].part.frac, c.pontos()], [0.25, ["Ana 5"]]));
    await redoes((api, k) => api.skipCheck(k), (l, c) => assert.deepEqual([l[0].skipped, c.pontos()], [true, []], "a pulada não vira feita"));
  }
});

test("1.221.0: a manutenção que se repete na agenda: o Refazer também volta ao que era, feita por ela ou pulada", async () => {
  for (const features of [CHANGES, GOOGLE]) {
    const key = `${CAL}|m1|${d(0)}`;
    const redoes = async (brand, checks) => {
      const c = await home({ features, events: [{ uid: "m1", summary: "Limpar o filtro", start: d(0), end: d(1), rrule: "FREQ=MONTHLY", recurrence_id: d(0), description: "#manutenção\nPontos: 10" }] });
      await brand(c.app.api);
      const before = [c.dia(0), c.pontos(), c.eventos()];
      await c.app._undoCheck({ key: key, summary: "Limpar o filtro" }, "manutencao");
      assert.deepEqual([c.dia(0), c.pontos(), Object.keys(c.store.data.checks)], [["Limpar o filtro: a fazer"], [], []]);
      assert.equal(c.avisos.at(-1).acao.label, "Refazer");
      await c.avisos.at(-1).acao.run();
      assert.deepEqual([c.dia(0), c.pontos(), c.eventos()], before);
      checks(c.store.data.checks[key], c);
    };
    await redoes((api) => api.setCheck(key, true, "manutencao", "Ana"), (m, c) => assert.deepEqual([m.by, !!m.skipped, c.pontos()], ["Ana", false, ["Ana 10"]]));
    await redoes((api) => api.skipCheck(key), (m, c) => assert.deepEqual([m.kind, m.skipped, c.pontos()], ["manutencao", true, []], "a pulada não vira feita"));
  }
});

test("a parada que venceu de novo: a janela dela, aberta pelo Agora ou pelo dia, tem o Feito", async () => {
  const { labels } = await import("../_lit.mjs");
  const c = await home({ events: [after("Regar as plantas", -12, [-12])] });
  const names = () => labels(c.app._renderKindFacts(c.app._form.ev, "acoes"));
  c.app._openIndexItem(c.home.index.routines[0]);
  assert.equal(ymd(c.app._form.ev.start), d(-9), "no dia em que ela venceu, como na lista do dia");
  assert.ok(names().some((n) => /^(Feito|Davi|D ?Davi)/.test(n)), names().join(" | "));
  c.app._openEvent(eventsOfDay(c.app._events(day(-9), day(-8)), day(-9))[0]);
  assert.ok(names().some((n) => /^(Feito|Davi|D ?Davi)/.test(n)), names().join(" | "));
});
