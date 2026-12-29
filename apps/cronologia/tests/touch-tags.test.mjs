// A Etiqueta de encostar (integrations/touch-tags.js): o Ler agora, de que item ela é e o que cada toque marca. Com um Home Assistant de mentira, um
// Store de verdade numa pasta e o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { limpaEtiquetas } from "../rootfs/app/integrations/touch-tags.js";
import { chaveDaEtiqueta, etiquetaDo } from "../rootfs/app/services/touch-tag.js";

const CASA = "calendar.casa";
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 11, 2, 8, 10).getTime() }); // segunda
  dir = tmpDir("cronologia-etiquetas-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});
const vaiPara = (d, h, m = 0) => mock.timers.setTime(at(2026, 11, d, h, m).getTime());
const as = (d, h, m = 0) => `2026-11-${String(d).padStart(2, "0")}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00-03:00`;
const dia = (d) => `2026-11-${String(d).padStart(2, "0")}`;
const dose = (d, h, extra = {}) => ({ uid: `dip-${h}`, summary: "Dipirona", description: buildDescription({ kind: "remedio", dose: "20 gotas", who: "Davi", alert: true }), start: as(d, h), end: as(d, h, 15), rrule: "FREQ=DAILY", recurrence_id: `202611${String(d).padStart(2, "0")}T${String(h).padStart(2, "0")}0000`, ...extra });
const rotina = (d, extra = {}) => ({ uid: `rot-${d}`, summary: "Regar as plantas", description: buildDescription({ kind: "rotina", who: "Ana", points: 5 }), start: dia(d), end: dia(d + 1), ...extra });

function casa(events) {
  const store = new Store(dir, makeLog());
  const sent = [];
  const ha = { ready: true, sent, falha: false, subscribe: () => ({ unsubscribe() {} }), on() {} };
  ha.send = async (msg) => (sent.push(msg), ha.falha ? Promise.reject(new Error("sem rede")) : null);
  const estados = new Map([[CASA, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]);
  const log = makeLog();
  const home = new Home({ ha, store, log, rest: "http://ha/api", token: "", calState: () => estados, calReg: () => ({}), gerencia: { state: {}, bills: () => [] }, odisseia: { state: {} }, todos: { lists: () => [] }, onChange() {} });
  home.tracked.set(CASA, { sub: null, poll: null, events, day: dia(2), lido: true });
  for (const [id, name, user_id] of [["ana", "Ana", "u-ana"], ["davi", "Davi", "u-davi"], ["bia", "Bia", "u-bia"]]) home.persons.set(`person.${id}`, { id: `person.${id}`, name, user_id, trackers: [`device_tracker.cel_${id}`] });
  home.targets = new Set(["mobile_app_cel_ana", "mobile_app_cel_davi"]);
  home.trackerDevices = new Map(["ana", "davi"].map((x) => [`device_tracker.cel_${x}`, { id: `dev-${x}`, name: `Cel ${x}`, mobile: true }]));
  home.rebuild();
  const toque = (tag, de = "dev-davi", user = "") => home.etiquetas.lida({ data: { tag_id: tag, device_id: de }, context: { user_id: user } });
  const avisos = () => sent.filter((m) => m.domain === "notify").map((m) => [m.service.replace("mobile_app_cel_", ""), m.service_data.title.replace("CronologIA · ", ""), m.service_data.message]);
  const feitas = () => Object.entries(store.data.checks).map(([k, c]) => [k.split("|")[1], c.by]);
  return { store, home, ha, log, toque, avisos, feitas, etq: home.etiquetas };
}

describe("de que item é a etiqueta", () => {
  it("o tipo, o nome e quem faz ou toma; só a rotina e o remédio", () => {
    assert.equal(etiquetaDo(dose(2, 8)), "remedio|dipirona|davi");
    assert.equal(chaveDaEtiqueta("rotina", "Limpar a Pia", ""), "rotina|limpar a pia|");
    for (const x of [chaveDaEtiqueta("conta", "Luz", ""), chaveDaEtiqueta("rotina", " ", "Ana"), etiquetaDo({ summary: "Dentista" }), etiquetaDo(null)]) assert.equal(x, "");
  });
  it("um item tem uma etiqueta e a etiqueta, um item; tirar; e o que volta do disco é conferido", () => {
    const { etq, store, home } = casa([dose(2, 8), rotina(2)]);
    etq.guarda(dose(2, 8), "t1");
    etq.guarda(dose(2, 8), "t2");
    assert.deepEqual(etq.indice(), { "remedio|dipirona|davi": "t2" });
    etq.guarda(rotina(2), "t2");
    home.rebuild();
    assert.deepEqual(home.index.etiquetas, { "rotina|regar as plantas|ana": "t2" }, "a tela sabe");
    etq.guarda({ summary: "Dentista" }, "t3");
    store.flush();
    assert.deepEqual(new Store(dir, makeLog()).data.etiquetas, { t2: { chave: "rotina|regar as plantas|ana", nome: "Regar as plantas" } });
    etq.guarda(rotina(2), "");
    assert.deepEqual(etq.indice(), {});
    assert.deepEqual(limpaEtiquetas({ a: { chave: "remedio|x|", nome: "X" }, b: { chave: "conta|x|" }, c: null, "": { chave: "rotina|x|" } }), { a: { chave: "remedio|x|", nome: "X" } });
    assert.deepEqual([limpaEtiquetas(null), limpaEtiquetas([1])], [{}, {}]);
  });
  it("vai junto quando o nome ou quem toma muda; com outro horário ainda no nome de antes, espera", () => {
    const { etq, home } = casa([dose(2, 8), dose(2, 20)]);
    etq.guarda(dose(2, 8), "t1");
    const novo = (h) => dose(2, h, { summary: "Dipirona gotas" });
    etq.mudou(dose(2, 8), novo(8), "dip-8");
    assert.deepEqual(Object.keys(etq.indice()), ["remedio|dipirona|davi"], "a dose das 20h ainda tem o nome de antes");
    home.tracked.get(CASA).events = [novo(8), dose(2, 20)];
    etq.mudou(dose(2, 20), novo(20), "dip-20");
    assert.deepEqual(etq.indice(), { "remedio|dipirona gotas|davi": "t1" });
    etq.mudou(novo(8), novo(8), "dip-8");
    etq.mudou(rotina(2), rotina(2, { summary: "Regar" }), "rot-2");
    assert.deepEqual(etq.indice(), { "remedio|dipirona gotas|davi": "t1" }, "o mesmo nome, ou um item sem etiqueta: nada muda");
  });
});

describe("Ler agora", () => {
  it("a próxima etiqueta da pessoa vai para a janela, e não marca nada; o mesmo pedido continua o de antes", async () => {
    const { etq, toque, feitas } = casa([dose(2, 8)]);
    const ler = etq.ler("pedido1", "Davi");
    await toque("t1");
    assert.deepEqual(await ler, { tag: "t1" });
    assert.deepEqual(await etq.ler("pedido1", "Davi"), { tag: "t1" }, "a conexão que caiu enquanto o celular lia");
    etq.guarda(dose(2, 8), "t1");
    await toque("t1");
    assert.deepEqual(feitas(), [], "o mesmo toque lido duas vezes não marca");
    const outra = etq.ler("pedido2", "Davi");
    await toque("t1");
    assert.deepEqual(await outra, { tag: "t1", de: "Dipirona" }, "diz de quem ela era");
  });
  it("a de um item, encostada por outra pessoa enquanto isso, é o Feito dela; a nova, de qualquer uma", async () => {
    const { etq, toque, feitas } = casa([rotina(2)]);
    etq.guarda(rotina(2), "t1");
    const ler = etq.ler("pedido1", "Davi");
    await toque("t1", "dev-ana");
    assert.deepEqual(feitas(), [["rot-2", "Ana"]]);
    await toque("t9", "dev-ana");
    assert.deepEqual(await ler, { tag: "t9" });
  });
  it("sem ninguém encostar em 1 minuto, ou com o Cancelar, volta vazio", async () => {
    const { etq } = casa([]);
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
    const { etq, toque, feitas, avisos } = casa([dose(2, 8), dose(2, 20)]);
    etq.guarda(dose(2, 8), "t1");
    await toque("t1", "dev-ana");
    assert.deepEqual(feitas(), [["dip-8", "Ana"]]);
    await toque("t1", "dev-ana");
    assert.equal(avisos().length, 1, "o mesmo toque lido duas vezes");
    mock.timers.tick(6000);
    await toque("t1", "dev-ana");
    assert.equal(feitas().length, 1);
    vaiPara(2, 19, 10);
    await toque("t1", "dev-ana");
    assert.deepEqual(feitas().map(([k]) => k), ["dip-8", "dip-20"]);
    assert.deepEqual(avisos(), [
      ["ana", "💊 Dipirona", "Tomado: a dose das 08:00."],
      ["ana", "💊 Dipirona", "A dose das 08:00 já estava marcada."],
      ["ana", "💊 Dipirona", "Tomado: a dose das 20:00."],
    ]);
  });
  it("a dose atrasada vem antes da que ainda vai chegar; longe de qualquer dose, diz a próxima", async () => {
    vaiPara(2, 9, 5);
    const a = casa([dose(2, 8), dose(2, 10)]);
    a.etq.guarda(dose(2, 8), "t1");
    await a.toque("t1");
    assert.deepEqual(a.feitas().map(([k]) => k), ["dip-8"]);
    const b = casa([dose(2, 20), dose(3, 8)]);
    b.etq.guarda(dose(2, 20), "t2");
    await b.toque("t2");
    assert.deepEqual(b.avisos(), [["davi", "💊 Dipirona", "Nada para tomar agora; a próxima é hoje às 20:00."]]);
  });
  it("o remédio de dia inteiro vale o dia todo", async () => {
    vaiPara(2, 21);
    const vit = { ...dose(2, 8), uid: "vit", summary: "Vitamina", start: dia(2), end: dia(3), recurrence_id: "20261102" };
    const { etq, toque, avisos } = casa([vit]);
    etq.guarda(vit, "t1");
    await toque("t1");
    assert.deepEqual(avisos(), [["davi", "💊 Vitamina", "Tomado: a dose de hoje."]]);
  });
});

describe("o toque na rotina", () => {
  it("a de hoje fica feita por quem encostou, pelo aparelho ou pelo usuário; a já feita e a de outro dia, não", async () => {
    const { etq, toque, feitas, avisos, home } = casa([rotina(2), rotina(4, { uid: "vidro", summary: "Limpar os vidros" })]);
    etq.guarda(rotina(2), "t1");
    etq.guarda(rotina(4, { summary: "Limpar os vidros" }), "t2");
    await toque("t1", "leitor-da-porta", "u-ana");
    assert.deepEqual(feitas(), [["rot-2", "Ana"]]);
    mock.timers.tick(6000);
    home.rebuild();
    await toque("t1", "dev-ana");
    await toque("t2", "dev-ana");
    assert.deepEqual(avisos(), [
      ["ana", "✅ Regar as plantas", "Feita por Ana."],
      ["ana", "✅ Regar as plantas", "Já estava feita hoje."],
      ["ana", "✅ Limpar os vidros", "Não é de hoje; a próxima é 04/11."],
    ]);
  });
  it("um leitor que não é de ninguém marca em nome de quem faz, sem aviso", async () => {
    const { etq, toque, feitas, avisos } = casa([rotina(2)]);
    etq.guarda(rotina(2), "t1");
    await toque("t1", "leitor-da-porta");
    assert.deepEqual([feitas(), avisos()], [[["rot-2", "Ana"]], []]);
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
    const c = casa([dose(2, 8), rotina(2)]);
    c.etq.guarda(dose(2, 8), TAG);
    assert.deepEqual(await fromApp(c, 1), { known: true, title: "💊 Dipirona", message: "Tomado: a dose das 08:00." });
    assert.deepEqual([c.feitas(), c.avisos()], [[["dip-8", "Ana"]], []]);
    assert.deepEqual(await fromApp(c, 2, 0, "etiqueta-desconhecida1"), { known: false });
  });
  it("uma vez só: o mesmo toque mandado de novo não marca outra dose, nem depois de reiniciar", async () => {
    const c = casa([dose(2, 8), dose(2, 20)]);
    c.etq.guarda(dose(2, 8), TAG);
    await fromApp(c, 1);
    vaiPara(2, 19, 30);
    assert.deepEqual(await fromApp(c, 1), { known: true, repeated: true });
    c.store.flush();
    assert.deepEqual(new Store(dir, makeLog()).data.etiquetas[TAG].toques, [id(1)]);
    assert.equal(c.feitas().length, 1);
    c.etq.guarda(rotina(2), TAG);
    assert.deepEqual(c.store.data.etiquetas[TAG].toques, [id(1)], "a etiqueta que muda de item continua sabendo o que já fez");
    for (let n = 2; n < 40; n++) await fromApp(c, n);
    assert.equal(c.store.data.etiquetas[TAG].toques.length, 20, "só os últimos ficam");
    assert.deepEqual(limpaEtiquetas({ a: { chave: "remedio|x|", nome: "X", toques: ["curto", 5, id(1)] } }).a.toques, [id(1)]);
  });
  it("o que esperou a internet vale na hora do toque, e a resposta vai num aviso", async () => {
    vaiPara(2, 13);
    const c = casa([dose(2, 8), dose(2, 13)]);
    c.etq.guarda(dose(2, 8), TAG);
    await fromApp(c, 1, 4 * HOUR + 50 * MINUTE);
    const mark = Object.values(c.store.data.checks)[0];
    assert.deepEqual([c.feitas(), new Date(mark.at).getTime()], [[["dip-8", "Ana"]], at(2026, 11, 2, 8, 10).getTime()]);
    assert.deepEqual(c.avisos(), [["ana", "💊 Dipirona", "Tomado: a dose das 08:00. O toque foi às 08:10."]]);
    await fromApp(c, 2, 11 * HOUR);
    assert.deepEqual(c.avisos().at(-1), ["ana", "💊 Dipirona", "Nada para tomar naquela hora. O toque foi às 02:00."]);
  });
  it("a rotina de ontem fica feita ontem, e a de hoje continua por fazer", async () => {
    const c = casa([rotina(2), rotina(3)]);
    c.etq.guarda(rotina(2), TAG);
    vaiPara(3, 9);
    c.home.rebuild();
    await fromApp(c, 1, 11 * HOUR);
    assert.deepEqual(c.feitas(), [["rot-2", "Ana"]]);
    await fromApp(c, 2, 10 * HOUR);
    await fromApp(c, 3, 36 * HOUR);
    assert.deepEqual(c.avisos().map(([, , m]) => m), ["Feita por Ana. O toque foi em 02/11, às 22:00.", "Já estava feita. O toque foi em 02/11, às 23:00.", "Não era daquele dia. O toque foi em 01/11, às 21:00."]);
    assert.equal(c.feitas().length, 1);
  });
  it("o remédio de dia inteiro que esperou de um dia para o outro é o daquele dia", async () => {
    const vitamin = (d) => ({ ...dose(d, 8), uid: `vit-${d}`, summary: "Vitamina", start: dia(d), end: dia(d + 1), recurrence_id: `202611${String(d).padStart(2, "0")}` });
    const c = casa([vitamin(2), vitamin(3)]);
    c.etq.guarda(vitamin(2), TAG);
    vaiPara(3, 9);
    await fromApp(c, 1, 12 * HOUR);
    assert.deepEqual([c.feitas(), c.avisos().at(-1)[2]], [[["vit-2", "Ana"]], "Tomado: a dose daquele dia. O toque foi em 02/11, às 21:00."]);
  });
  it("a mesma etiqueta lida duas vezes seguidas é um toque; a fila que chega fora de ordem, não", async () => {
    const c = casa([dose(2, 8), dose(2, 6)]);
    c.etq.guarda(dose(2, 8), TAG);
    await fromApp(c, 1);
    assert.equal((await fromApp(c, 2, 2000)).repeated, true);
    assert.equal((await fromApp(c, 3, 2 * HOUR)).title, "💊 Dipirona");
    assert.deepEqual(c.feitas().map(([k]) => k), ["dip-8", "dip-6"]);
  });
  it("com a agenda ainda por ler, ou o Home Assistant fora, espera e vale quando chegar de novo", async () => {
    const c = casa([]);
    const cal = c.home.tracked.get(CASA);
    c.etq.guarda(rotina(2), TAG);
    cal.lido = false;
    assert.deepEqual(await fromApp(c, 1), { known: true, retry: true });
    Object.assign(cal, { lido: true, events: [rotina(2)] });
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
    const c = casa([rotina(2)]);
    const ler = c.etq.ler("pedido1", "Ana");
    assert.deepEqual(await fromApp(c, 1, MINUTE), { known: false });
    assert.equal((await fromApp(c, 2)).known, true);
    assert.deepEqual(await ler, { tag: TAG });
    assert.deepEqual(c.feitas(), []);
  });
});

describe("o que pode dar errado", () => {
  it("a etiqueta de ninguém, a de um item que saiu, o Home Assistant fora e um evento sem etiqueta", async () => {
    const { etq, toque, avisos, ha, log, home } = casa([rotina(2)]);
    assert.equal(await toque("desconhecida"), null);
    assert.equal(await home.etiquetas.lida({ data: {} }), null);
    assert.equal(await home.etiquetas.lida(null), null);
    etq.guarda(dose(2, 8), "t1");
    await toque("t1");
    assert.deepEqual(avisos(), [["davi", "🏷️ Dipirona", "Não está mais na agenda."]]);
    etq.guarda(rotina(2), "t2");
    ha.falha = true;
    await toque("t2");
    assert.ok(log.lines.some(([n, m]) => n === "warn" && /o aviso não foi/.test(m)));
    ha.falha = false;
    home.check = async () => Promise.reject(new Error("quebrou"));
    home.store.data.checks = {};
    home.rebuild();
    mock.timers.tick(6000);
    await toque("t2");
    assert.deepEqual(avisos().at(-1), ["davi", "⚠️ Regar as plantas", "Não consegui marcar. Marque no CronologIA."]);
  });
});
