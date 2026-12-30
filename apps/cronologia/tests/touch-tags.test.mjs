// A Etiqueta de encostar (integrations/touch-tags.js): o Ler agora, de que item ela é e o que cada toque marca. Com um Home Assistant de mentira, um
// Store de verdade numa pasta e o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { cleanTags } from "../rootfs/app/integrations/touch-tags.js";
import { tagKey, tagOfThe } from "../rootfs/app/services/touch-tag.js";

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
const goesTo = (d, h, m = 0) => mock.timers.setTime(at(2026, 11, d, h, m).getTime());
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

describe("de que item é a etiqueta", () => {
  it("o tipo, o nome e quem faz ou toma; só a rotina e o remédio", () => {
    assert.equal(tagOfThe(dose(2, 8)), "remedio|dipirona|davi");
    assert.equal(tagKey("rotina", "Limpar a Pia", ""), "rotina|limpar a pia|");
    for (const x of [tagKey("conta", "Luz", ""), tagKey("rotina", " ", "Ana"), tagOfThe({ summary: "Dentista" }), tagOfThe(null)]) assert.equal(x, "");
  });
  it("um item tem uma etiqueta e a etiqueta, um item; tirar; e o que volta do disco é conferido", () => {
    const { etq, store, home: house } = home([dose(2, 8), routine(2)]);
    etq.guarda(dose(2, 8), "t1");
    etq.guarda(dose(2, 8), "t2");
    assert.deepEqual(etq.indice(), { "remedio|dipirona|davi": "t2" });
    etq.guarda(routine(2), "t2");
    house.rebuild();
    assert.deepEqual(house.index.etiquetas, { "rotina|regar as plantas|ana": "t2" }, "a tela sabe");
    etq.guarda({ summary: "Dentista" }, "t3");
    store.flush();
    assert.deepEqual(new Store(dir, makeLog()).data.etiquetas, { t2: { chave: "rotina|regar as plantas|ana", nome: "Regar as plantas" } });
    etq.guarda(routine(2), "");
    assert.deepEqual(etq.indice(), {});
    assert.deepEqual(cleanTags({ a: { chave: "remedio|x|", nome: "X" }, b: { chave: "conta|x|" }, c: null, "": { chave: "rotina|x|" } }), { a: { chave: "remedio|x|", nome: "X" } });
    assert.deepEqual([cleanTags(null), cleanTags([1])], [{}, {}]);
  });
  it("vai junto quando o nome ou quem toma muda; com outro horário ainda no nome de antes, espera", () => {
    const { etq, home: house } = home([dose(2, 8), dose(2, 20)]);
    etq.guarda(dose(2, 8), "t1");
    const newItem = (h) => dose(2, h, { summary: "Dipirona gotas" });
    etq.mudou(dose(2, 8), newItem(8), "dip-8");
    assert.deepEqual(Object.keys(etq.indice()), ["remedio|dipirona|davi"], "a dose das 20h ainda tem o nome de antes");
    house.tracked.get(HOME).events = [newItem(8), dose(2, 20)];
    etq.mudou(dose(2, 20), newItem(20), "dip-20");
    assert.deepEqual(etq.indice(), { "remedio|dipirona gotas|davi": "t1" });
    etq.mudou(newItem(8), newItem(8), "dip-8");
    etq.mudou(routine(2), routine(2, { summary: "Regar" }), "rot-2");
    assert.deepEqual(etq.indice(), { "remedio|dipirona gotas|davi": "t1" }, "o mesmo nome, ou um item sem etiqueta: nada muda");
  });
});

describe("Ler agora", () => {
  it("a próxima etiqueta da pessoa vai para a janela, e não marca nada; o mesmo pedido continua o de antes", async () => {
    const { etq, toque: tap, feitas: doneList } = home([dose(2, 8)]);
    const read = etq.ler("pedido1", "Davi");
    await tap("t1");
    assert.deepEqual(await read, { tag: "t1" });
    assert.deepEqual(await etq.ler("pedido1", "Davi"), { tag: "t1" }, "a conexão que caiu enquanto o celular lia");
    etq.guarda(dose(2, 8), "t1");
    await tap("t1");
    assert.deepEqual(doneList(), [], "o mesmo toque lido duas vezes não marca");
    const another = etq.ler("pedido2", "Davi");
    await tap("t1");
    assert.deepEqual(await another, { tag: "t1", de: "Dipirona" }, "diz de quem ela era");
  });
  it("a de um item, encostada por outra pessoa enquanto isso, é o Feito dela; a nova, de qualquer uma", async () => {
    const { etq, toque: tap, feitas: doneList } = home([routine(2)]);
    etq.guarda(routine(2), "t1");
    const read = etq.ler("pedido1", "Davi");
    await tap("t1", "dev-ana");
    assert.deepEqual(doneList(), [["rot-2", "Ana"]]);
    await tap("t9", "dev-ana");
    assert.deepEqual(await read, { tag: "t9" });
  });
  it("sem ninguém encostar em 1 minuto, ou com o Cancelar, volta vazio", async () => {
    const { etq } = home([]);
    const a = etq.ler("pedido1");
    mock.timers.tick(60000);
    assert.deepEqual(await a, {});
    const b = etq.ler("pedido2");
    etq.para("pedido2");
    etq.para("naotem");
    assert.deepEqual(await b, {});
    mock.timers.tick(10 * 60000);
    const c = etq.ler("pedido3");
    assert.deepEqual([...etq.leituras.keys()], ["pedido3"], "as velhas saem");
    etq.para("pedido3");
    await c;
  });
});

describe("o toque no remédio", () => {
  it("marca a dose da hora em nome de quem encostou e diz no celular dela; de novo, não marca outra", async () => {
    const { etq, toque: tap, feitas: doneList, avisos: notices } = home([dose(2, 8), dose(2, 20)]);
    etq.guarda(dose(2, 8), "t1");
    await tap("t1", "dev-ana");
    assert.deepEqual(doneList(), [["dip-8", "Ana"]]);
    await tap("t1", "dev-ana");
    assert.equal(notices().length, 1, "o mesmo toque lido duas vezes");
    mock.timers.tick(6000);
    await tap("t1", "dev-ana");
    assert.equal(doneList().length, 1);
    goesTo(2, 19, 10);
    await tap("t1", "dev-ana");
    assert.deepEqual(doneList().map(([k]) => k), ["dip-8", "dip-20"]);
    assert.deepEqual(notices(), [
      ["ana", "💊 Dipirona", "Tomado: a dose das 08:00."],
      ["ana", "💊 Dipirona", "A dose das 08:00 já estava marcada."],
      ["ana", "💊 Dipirona", "Tomado: a dose das 20:00."],
    ]);
  });
  it("a dose atrasada vem antes da que ainda vai chegar; longe de qualquer dose, diz a próxima", async () => {
    goesTo(2, 9, 5);
    const a = home([dose(2, 8), dose(2, 10)]);
    a.etq.guarda(dose(2, 8), "t1");
    await a.toque("t1");
    assert.deepEqual(a.feitas().map(([k]) => k), ["dip-8"]);
    const b = home([dose(2, 20), dose(3, 8)]);
    b.etq.guarda(dose(2, 20), "t2");
    await b.toque("t2");
    assert.deepEqual(b.avisos(), [["davi", "💊 Dipirona", "Nada para tomar agora; a próxima é hoje às 20:00."]]);
  });
  it("o remédio de dia inteiro vale o dia todo", async () => {
    goesTo(2, 21);
    const vit = { ...dose(2, 8), uid: "vit", summary: "Vitamina", start: day(2), end: day(3), recurrence_id: "20261102" };
    const { etq, toque: tap, avisos: notices } = home([vit]);
    etq.guarda(vit, "t1");
    await tap("t1");
    assert.deepEqual(notices(), [["davi", "💊 Vitamina", "Tomado: a dose de hoje."]]);
  });
});

describe("o toque na rotina", () => {
  it("a de hoje fica feita por quem encostou, pelo aparelho ou pelo usuário; a já feita e a de outro dia, não", async () => {
    const { etq, toque: tap, feitas: doneList, avisos: notices, home: house } = home([routine(2), routine(4, { uid: "vidro", summary: "Limpar os vidros" })]);
    etq.guarda(routine(2), "t1");
    etq.guarda(routine(4, { summary: "Limpar os vidros" }), "t2");
    await tap("t1", "leitor-da-porta", "u-ana");
    assert.deepEqual(doneList(), [["rot-2", "Ana"]]);
    mock.timers.tick(6000);
    house.rebuild();
    await tap("t1", "dev-ana");
    await tap("t2", "dev-ana");
    assert.deepEqual(notices(), [
      ["ana", "✅ Regar as plantas", "Feita por Ana."],
      ["ana", "✅ Regar as plantas", "Já estava feita hoje."],
      ["ana", "✅ Limpar os vidros", "Não é de hoje; a próxima é 04/11."],
    ]);
  });
  it("um leitor que não é de ninguém marca em nome de quem faz, sem aviso", async () => {
    const { etq, toque: tap, feitas: doneList, avisos: notices } = home([routine(2)]);
    etq.guarda(routine(2), "t1");
    await tap("t1", "leitor-da-porta");
    assert.deepEqual([doneList(), notices()], [[["rot-2", "Ana"]], []]);
  });
});

describe("o toque lido pelo aplicativo do Android", () => {
  const TAG = "etiqueta-de-teste-0001";
  const id = (n) => `toque-de-teste-${String(n).padStart(4, "0")}`;
  /** Um toque da Ana dado há `ago` milésimos. */
  const fromApp = (c, n, ago = 0, tag = TAG, who = "Ana") => c.etq.fromApp({ tag, id: id(n), who, at: Date.now() - ago, now: Date.now() });
  const MINUTE = 60000;
  const HOUR = 60 * MINUTE;

  it("na hora: marca como o do Home Assistant e responde na tela, sem aviso", async () => {
    const c = home([dose(2, 8), routine(2)]);
    c.etq.guarda(dose(2, 8), TAG);
    assert.deepEqual(await fromApp(c, 1), { known: true, title: "💊 Dipirona", message: "Tomado: a dose das 08:00." });
    assert.deepEqual([c.feitas(), c.avisos()], [[["dip-8", "Ana"]], []]);
    assert.deepEqual(await fromApp(c, 2, 0, "etiqueta-desconhecida1"), { known: false });
  });
  it("uma vez só: o mesmo toque mandado de novo não marca outra dose, nem depois de reiniciar", async () => {
    const c = home([dose(2, 8), dose(2, 20)]);
    c.etq.guarda(dose(2, 8), TAG);
    await fromApp(c, 1);
    goesTo(2, 19, 30);
    assert.deepEqual(await fromApp(c, 1), { known: true, repeated: true });
    c.store.flush();
    assert.deepEqual(new Store(dir, makeLog()).data.etiquetas[TAG].toques, [id(1)]);
    assert.equal(c.feitas().length, 1);
    c.etq.guarda(routine(2), TAG);
    assert.deepEqual(c.store.data.etiquetas[TAG].toques, [id(1)], "a etiqueta que muda de item continua sabendo o que já fez");
    for (let n = 2; n < 40; n++) await fromApp(c, n);
    assert.equal(c.store.data.etiquetas[TAG].toques.length, 20, "só os últimos ficam");
    assert.deepEqual(cleanTags({ a: { chave: "remedio|x|", nome: "X", toques: ["curto", 5, id(1)] } }).a.toques, [id(1)]);
  });
  it("o que esperou a internet vale na hora do toque, e a resposta vai num aviso", async () => {
    goesTo(2, 13);
    const c = home([dose(2, 8), dose(2, 13)]);
    c.etq.guarda(dose(2, 8), TAG);
    await fromApp(c, 1, 4 * HOUR + 50 * MINUTE);
    const mark = Object.values(c.store.data.checks)[0];
    assert.deepEqual([c.feitas(), new Date(mark.at).getTime()], [[["dip-8", "Ana"]], at(2026, 11, 2, 8, 10).getTime()]);
    assert.deepEqual(c.avisos(), [["ana", "💊 Dipirona", "Tomado: a dose das 08:00. O toque foi às 08:10."]]);
    await fromApp(c, 2, 11 * HOUR);
    assert.deepEqual(c.avisos().at(-1), ["ana", "💊 Dipirona", "Nada para tomar naquela hora. O toque foi às 02:00."]);
  });
  it("a rotina de ontem fica feita ontem, e a de hoje continua por fazer", async () => {
    const c = home([routine(2), routine(3)]);
    c.etq.guarda(routine(2), TAG);
    goesTo(3, 9);
    c.home.rebuild();
    await fromApp(c, 1, 11 * HOUR);
    assert.deepEqual(c.feitas(), [["rot-2", "Ana"]]);
    await fromApp(c, 2, 10 * HOUR);
    await fromApp(c, 3, 36 * HOUR);
    assert.deepEqual(c.avisos().map(([, , m]) => m), ["Feita por Ana. O toque foi em 02/11, às 22:00.", "Já estava feita. O toque foi em 02/11, às 23:00.", "Não era daquele dia. O toque foi em 01/11, às 21:00."]);
    assert.equal(c.feitas().length, 1);
  });
  it("o remédio de dia inteiro que esperou de um dia para o outro é o daquele dia", async () => {
    const vitamin = (d) => ({ ...dose(d, 8), uid: `vit-${d}`, summary: "Vitamina", start: day(d), end: day(d + 1), recurrence_id: `202611${String(d).padStart(2, "0")}` });
    const c = home([vitamin(2), vitamin(3)]);
    c.etq.guarda(vitamin(2), TAG);
    goesTo(3, 9);
    await fromApp(c, 1, 12 * HOUR);
    assert.deepEqual([c.feitas(), c.avisos().at(-1)[2]], [[["vit-2", "Ana"]], "Tomado: a dose daquele dia. O toque foi em 02/11, às 21:00."]);
  });
  it("a mesma etiqueta lida duas vezes seguidas é um toque; a fila que chega fora de ordem, não", async () => {
    const c = home([dose(2, 8), dose(2, 6)]);
    c.etq.guarda(dose(2, 8), TAG);
    await fromApp(c, 1);
    assert.equal((await fromApp(c, 2, 2000)).repeated, true);
    assert.equal((await fromApp(c, 3, 2 * HOUR)).title, "💊 Dipirona");
    assert.deepEqual(c.feitas().map(([k]) => k), ["dip-8", "dip-6"]);
  });
  it("com a agenda ainda por ler, ou o Home Assistant fora, espera e vale quando chegar de novo", async () => {
    const c = home([]);
    const cal = c.home.tracked.get(HOME);
    c.etq.guarda(routine(2), TAG);
    cal.lido = false;
    assert.deepEqual(await fromApp(c, 1), { known: true, retry: true });
    Object.assign(cal, { lido: true, events: [routine(2)] });
    c.home.rebuild();
    const { check } = c.home;
    c.home.check = async () => Promise.reject(Object.assign(new Error("fora"), { code: "ha_fora" }));
    assert.equal((await fromApp(c, 1)).retry, true);
    assert.deepEqual(c.store.data.etiquetas[TAG].toques, []);
    c.home.check = check;
    assert.equal((await fromApp(c, 1)).message, "Feita por Ana.");
    cal.events = [];
    mock.timers.tick(6000);
    assert.equal((await fromApp(c, 2)).message, "Não está mais na agenda.");
  });
  it("com o Ler agora aberto em outro aparelho, o toque vai para a janela; o que esperou, não", async () => {
    const c = home([routine(2)]);
    const read = c.etq.ler("pedido1", "Ana");
    assert.deepEqual(await fromApp(c, 1, MINUTE), { known: false });
    assert.equal((await fromApp(c, 2)).known, true);
    assert.deepEqual(await read, { tag: TAG });
    assert.deepEqual(c.feitas(), []);
  });
});

describe("o que pode dar errado", () => {
  it("a etiqueta de ninguém, a de um item que saiu, o Home Assistant fora e um evento sem etiqueta", async () => {
    const { etq, toque: tap, avisos: notices, ha, log, home: house } = home([routine(2)]);
    assert.equal(await tap("desconhecida"), null);
    assert.equal(await house.etiquetas.lida({ data: {} }), null);
    assert.equal(await house.etiquetas.lida(null), null);
    etq.guarda(dose(2, 8), "t1");
    await tap("t1");
    assert.deepEqual(notices(), [["davi", "🏷️ Dipirona", "Não está mais na agenda."]]);
    etq.guarda(routine(2), "t2");
    ha.falha = true;
    await tap("t2");
    assert.ok(log.lines.some(([n, m]) => n === "warn" && /o aviso não foi/.test(m)));
    ha.falha = false;
    house.check = async () => Promise.reject(new Error("quebrou"));
    house.store.data.checks = {};
    house.rebuild();
    mock.timers.tick(6000);
    await tap("t2");
    assert.deepEqual(notices().at(-1), ["davi", "⚠️ Regar as plantas", "Não consegui marcar. Marque no CronologIA."]);
  });
});
