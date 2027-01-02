// O que o servidor conta aos outros módulos no integracao.json (integrations/presence.js) e o retrato do dia para os Gráficos (services/snapshots.js).
// Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { done, open, openServer } from "./_server.mjs";
import { toIsoDay } from "../rootfs/app/shared/dates.js";

const HOME = "todo.casa"; // aceita prazo
const ALEXA = "todo.alexa"; // o prazo dela fica no app
const ALERTS = "todo.alertas"; // escreve as próprias datas: são informação
const DAY = 86400000;
const day = (n) => toIsoDay(Date.now() + n * DAY);

const s = await openServer();
const { context: c, store, snapshots, wiring } = s;
const app = (prefs) => (store.data.prefs.app = { ...prefs });
const published = (prefs = {}) => {
  app(prefs);
  s.presence.publishPresence();
  return s.published();
};

beforeEach(() => {
  for (const id of [...c.todoStates.keys()]) s.lists.setTodoState(id, null);
  s.lists.syncItemSubs();
  store.data.prefs = { lists: {}, app: {} };
  Object.assign(store.data, { points: {}, rules: {}, dues: {}, notas: {}, rooms: {}, equips: {} });
  Object.assign(wiring.inventaria.state, { comodos: [{ id: "sala", nome: "Sala", cor: "azul" }, { id: "bens", nome: "Bens", tipo: "bens" }], itens: [{ id: "tv", nome: "Televisão", comodo: "sala" }, { id: "bola", nome: "Bola", comodo: "sumiu" }], erro: null });
  s.list(HOME, "Casa", 127, [open("h1", "Varrer", { due: day(-2) }), open("h2", "Podar", { due: day(0) }), open("h3", "Lavar"), done("h4", "Regar", { due: day(-9) }), open("h5", "  ")]);
  s.list(ALEXA, "Alexa", 7, [open("a1", "Ração")]);
  s.list(ALERTS, "Alertas", 7, [open("x1", "Luz da sala", { due: "2026-01-01" })]);
});

describe("as listas que os outros módulos oferecem", () => {
  const offered = (prefs) => published(prefs).listas.map(({ id, nome, prazo, prazo_app: appDue }) => [id, nome, prazo, !!appDue]);

  it("as que recebem tarefa, com o nome da casa e de quem é o prazo", () => {
    store.setListPrefs(HOME, { name: "Nossa casa" });
    s.state("todo.so_mostra", "Avisos", 4);
    for (const state of ["unavailable", "unknown"]) s.state(`todo.${state}`, state, 127, state);
    assert.deepEqual(offered(), [[ALERTS, "Alertas", false, false], [ALEXA, "Alexa", false, true], [HOME, "Nossa casa", true, false]]);
    assert.deepEqual(offered({ due_off: true }), [[ALERTS, "Alertas", false, false], [ALEXA, "Alexa", false, false], [HOME, "Nossa casa", false, false]]);
  });

  it("a oculta sai, e a de datas que são só informação não oferece prazo", () => {
    store.setListPrefs(HOME, { hidden: true });
    store.setListPrefs(ALEXA, { dates_info: true });
    const p = published();
    assert.deepEqual([p.listas.map((l) => [l.id, l.prazo, l.prazo_app]), p.inativas], [[[ALERTS, false, undefined], [ALEXA, false, undefined]], [HOME]]);
  });

  it("os prazos do app, só das listas em que ele os guarda agora", () => {
    store.setDue(ALEXA, "Ração", "2027-01-20");
    store.setDue(HOME, "Varrer", "2027-01-21"); // de quando a lista não aceitava prazo
    assert.deepEqual([published().prazos_app, published().sem_prazo.sort()], [{ [ALEXA]: { racao: "2027-01-20" } }, [ALERTS, ALEXA].sort()]);
    store.setListPrefs(ALEXA, { dates_info: true });
    assert.deepEqual(published().prazos_app, {});
  });
});

describe("os cômodos e os equipamentos que vão para os outros módulos", () => {
  it("só com a opção ligada e o InventarIA lido", () => {
    store.setRoom(HOME, "Varrer", "sala");
    store.setEquip(HOME, "Varrer", "tv");
    const sent = (prefs) => ((p) => [p.comodos, p.equipamentos])(published(prefs));
    assert.deepEqual(sent(), [undefined, undefined]);
    assert.deepEqual(sent({ rooms_on: true, equips_on: true }), [
      { lista: [{ id: "sala", nome: "Sala", cor: "azul" }, { id: "bens", nome: "Bens", tipo: "bens" }], tarefas: { [HOME]: { varrer: "sala" } } },
      { lista: [{ id: "tv", nome: "Televisão", comodo: "Sala" }, { id: "bola", nome: "Bola", comodo: "" }], tarefas: { [HOME]: { varrer: "tv" } } },
    ]);
    Object.assign(wiring.inventaria.state, { comodos: [], itens: [] });
    assert.deepEqual(sent({ rooms_on: true, equips_on: true }), [undefined, undefined], "ainda não leu");
    wiring.inventaria.state.erro = "fora do ar";
    assert.deepEqual(sent({ rooms_on: true, equips_on: true }), [undefined, { lista: [], tarefas: { [HOME]: { varrer: "tv" } } }], "sem resposta, as ligações vão sem os nomes");
  });
});

describe("os nomes das listas de tempos em tempos", () => {
  it("o arquivo é escrito de novo quando o nome do aparelho sai da frente, e o Home Assistant só é perguntado de 5 em 5 minutos", async (t) => {
    s.answers["config/entity_registry/list_for_display"] = { entities: [{ ei: HOME, di: "d1" }] };
    s.answers["config/device_registry/list"] = [{ id: "d1", name: "Casa da Ana" }];
    s.state(HOME, "Casa da Ana tarefas", 127);
    const asked = () => s.sent.filter((m) => m.type === "config/device_registry/list").length;
    const wait = () => new Promise((r) => setImmediate(r));
    t.mock.timers.enable({ apis: ["Date"], now: Date.now() + 3600000 });
    s.sent.length = 0;
    s.presence.publishPresence();
    await wait();
    assert.deepEqual([s.published().listas.find((l) => l.id === HOME).nome, asked()], ["Tarefas", 1]);
    t.mock.timers.tick(4 * 60000);
    s.presence.publishPresence();
    await s.lists.lookOfLists(); // os Gráficos e as ferramentas usam os mesmos nomes
    await wait();
    assert.equal(asked(), 1);
    t.mock.timers.tick(2 * 60000);
    s.presence.publishPresence();
    await wait();
    assert.equal(asked(), 2);
  });
});

describe("o retrato do dia", () => {
  const today = () => c.historyLog.dias[toIsoDay(Date.now())];
  const shot = (prefs) => {
    app(prefs);
    c.historyLog.dias = {};
    snapshots.snapshotNow();
    return structuredClone(today());
  };

  it("pendentes, atrasadas e para hoje, com prazo só onde ele vale", () => {
    assert.deepEqual(shot().l, { [HOME]: { p: 3, a: 1, h: 1 }, [ALEXA]: { p: 1, a: 0, h: 0 }, [ALERTS]: { p: 1, a: 0, h: 0 } });
    assert.deepEqual(shot({ due_off: true }).l[HOME], { p: 3, a: 0, h: 0 });
    store.setListPrefs(HOME, { dates_info: true });
    assert.deepEqual(shot().l[HOME], { p: 3, a: 0, h: 0 });
  });

  it("os lugares de cada pendente, só com a opção ligada e o InventarIA lido", () => {
    store.setRoom(HOME, "Varrer", ["sala"]);
    store.setEquip(HOME, "Varrer", ["tv"]);
    const places = (prefs) => ((l) => [l.rc, l.ec])(shot(prefs).l[HOME]);
    assert.deepEqual([places({}), places({ rooms_on: true }), places({ equips_on: true })], [[undefined, undefined], [{ sala: 1 }, undefined], [undefined, { tv: 1 }]]);
    Object.assign(wiring.inventaria.state, { comodos: [], itens: [] });
    assert.deepEqual(places({ rooms_on: true, equips_on: true }), [undefined, undefined]);
  });

  it("duas listas da mesma pessoa somam", () => {
    for (const id of [HOME, ALEXA]) store.setListPrefs(id, { owner: "Ana" });
    assert.deepEqual(shot({ owners_on: true }).q, { Ana: { p: 4, a: 1 } });
  });
});

describe("de quem é a repetição, e quem reabriu", () => {
  const rule = (id, more) => ({ id, entity_id: HOME, uid: null, match: null, summary: id, days: 2, ...more });
  it("pela tarefa, ou pelo nome enquanto ela não chegou, e sempre da mesma lista", () => {
    store.data.rules = { r1: rule("r1", { uid: "h1" }), r2: rule("r2", { match: "Lavar" }), r3: rule("r3", { entity_id: ALEXA, uid: "h2" }) };
    const of = (id, uid, summary) => (snapshots.ruleOf(id, { uid, summary }) || {}).id;
    assert.deepEqual([of(HOME, "h1", "Varrer"), of(HOME, "h3", "Lavar"), of(HOME, "h2", "Podar"), of(ALEXA, "h2", "Podar"), of(ALEXA, "h1", "Lavar")], ["r1", "r2", undefined, "r3", undefined]);
  });

  it("a repetição na hora dela, ou a rotina do CronologIA: não foi a pessoa", (t) => {
    t.mock.method(c.scoreboard, "mirrored", (id, uid) => (uid === "a1" ? { tipo: "rotina" } : null));
    const now = Date.now();
    store.data.rules = { r1: rule("r1", { uid: "h1", completed_at: now - DAY, reopen_at: now - 1000 }), r2: rule("r2", { uid: "h2", completed_at: now, reopen_at: now + DAY }), r3: rule("r3", { uid: "h3" }) };
    const alone = (id, uid, description) => snapshots.comesBackAlone(id, { uid, description });
    assert.deepEqual([alone(HOME, "h1"), alone(HOME, "h2"), alone(HOME, "h3")], [true, false, true]);
    assert.deepEqual([alone(HOME, "h4", "Toda manhã [cr:0a1b2c3d]"), alone(ALEXA, "a1"), alone(HOME, "h4", "Da Ana"), alone(HOME, "h4")], [true, true, false, false]);
  });
});

describe("as pessoas e os gráficos", () => {
  it("o nome de quem é um usuário do Home Assistant; a pessoa sem nome, pelo endereço dela", () => {
    snapshots.rememberPerson({ entity_id: "person.ana", attributes: { user_id: "u1", friendly_name: "Ana" } });
    snapshots.rememberPerson({ entity_id: "person.beto", attributes: { user_id: "u2" } });
    for (const gone of [null, { entity_id: "person.davi" }, { entity_id: "person.davi", attributes: {} }]) snapshots.rememberPerson(gone);
    assert.deepEqual(["u1", "u2", "u3"].map(snapshots.userPerson), ["Ana", "beto", ""]);
  });

  it("o prazo de uma lista vale com o Controlar prazos ligado e as datas sendo prazo", () => {
    const due = () => [HOME, ALEXA, ALERTS, "todo.nenhuma"].map(snapshots.dueDateIn);
    assert.deepEqual(due(), [true, true, false, false]);
    app({ due_off: true });
    assert.deepEqual(due(), [false, false, false, false]);
  });

  it("as repetidas aparecem com a repetição ligada, ou sem dizer, com alguma", () => {
    const shown = (prefs, rules = {}) => ((app(prefs), (store.data.rules = rules)), snapshots.trendsOf().repetidas !== null);
    const one = { r1: rule1() };
    assert.deepEqual([shown({}), shown({}, one), shown({ repeat_on: true }), shown({ repeat_on: false }, one)], [false, true, true, false]);
  });
  const rule1 = () => ({ id: "r1", entity_id: HOME, uid: "h1", summary: "Varrer", days: 2 });

  it("as paradas dizem quais são: só as pendentes com nome; e as atrasadas, só com os prazos", () => {
    const old = Date.now() - 40 * DAY;
    c.ages.map = { [HOME]: { h1: old, h3: old - DAY, h4: old, h5: old } };
    const week = { l: { [HOME]: { p: 1, a: 0, h: 0 } }, q: {} };
    const says = (prefs) => {
      app(prefs);
      c.historyLog.dias = { [day(-7)]: week };
      return snapshots.signalsNow();
    };
    assert.deepEqual(says(), [
      { id: "atrasadas_crescendo", texto: "Atrasadas crescendo", detalhe: "1 agora, 0 há 7 dias" },
      { id: "paradas_30d", texto: "Paradas há mais de 30 dias", detalhe: "Lavar, Varrer e mais 2" },
    ]);
    assert.deepEqual(says({ due_off: true }).map((x) => x.id), ["paradas_30d"]);
  });

  it("os indicadores dizem quantas há agora; sem nenhum retrato, zero", async (t) => {
    const count = async () => (await snapshots.indicatorsNow()).itens.slice(0, 3).map((i) => i.valor);
    assert.deepEqual(await count(), [5, 1, 1]);
    for (const id of [HOME, ALEXA, ALERTS]) store.setListPrefs(id, { hidden: true });
    assert.deepEqual(await count(), [0, 0, 0]);
  });
});
