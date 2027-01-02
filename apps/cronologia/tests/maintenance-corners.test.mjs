// Os cantos da manutenção e dos avisos de antes: 1 ponto, o Desfazer até 30 minutos depois (com o que estava escrito no evento), o «Quem fez?» que
// chega tarde do ResolvIA, e o aviso da vacina que passou há 3 dias. Na casa inventada, com o relógio parado.
import { at, addDaysYmd, makeLog } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { beforeMin, requestedBefore } from "../rootfs/app/services/notify-before.js";
import { Vaccines } from "../rootfs/app/services/vaccine-notices.js";

const CAL = "calendar.casa";
const NOW = at(2026, 12, 2, 14).getTime();
const TODAY = "2026-12-02";
const MIN = 60000;
const day = (n) => addDaysYmd(TODAY, n);
const EVERY = { kind: "manutencao", every: { n: 6, unit: "meses" }, warn: 7 };
let house;
let home;
let store;
beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: NOW });
  house = liveHome({ google: false });
  ({ home, store } = house);
});
afterEach(() => mock.timers.reset());
const put = (summary, k, more) => house.criar({ summary, start: TODAY, end: day(1), description: buildDescription(k), ...more }).uid;
const given = () => store.data.score.entries.map((e) => [e.who, e.points]);

describe("o Feito de uma manutenção", () => {
  it("de 1 ponto dá 1, e a resposta leva a chave; sem pontos, não leva", async () => {
    const one = await home.maintDone(CAL, put("Filtro", { ...EVERY, points: 1 }), "Ana", "Ana");
    assert.deepEqual([given(), one.key.startsWith("maint|")], [[["Ana", 1]], true]);
    const none = await home.maintDone(CAL, put("Calha", EVERY), "Ana", "Ana");
    assert.deepEqual([given().length, none.key, none.next], [1, null, "2027-06-02"]);
  });
  it("o Desfazer vale por 30 minutos, e o evento volta inteiro para o dia dele", async () => {
    const uid = put("Filtro", { ...EVERY, points: 5, notes: "O do quarto" }, { location: "Casa" });
    const before = { ...house.vez("Filtro") };
    await home.maintDone(CAL, uid, "Ana", "Ana");
    house.sincroniza();
    assert.equal(house.vez("Filtro").start, "2027-06-02");
    mock.timers.setTime(NOW + 30 * MIN);
    await home.maintUndo(CAL, uid);
    house.sincroniza();
    const now = house.vez("Filtro");
    assert.deepEqual([now.start, now.description, now.location, given()], [TODAY, before.description, "Casa", []]);
    await home.maintDone(CAL, uid, "Ana", "Ana");
    mock.timers.setTime(NOW + 61 * MIN);
    await assert.rejects(home.maintUndo(CAL, uid), { code: "not_found" });
  });
  it("o Amanhã desfeito devolve o dia e tudo o que estava escrito", async () => {
    const uid = put("Regar", { kind: "rotina", points: 5, period: "manha", notes: "Só a da sala" });
    const { description } = house.vez("Regar");
    await home.toTomorrow(CAL, uid);
    house.sincroniza();
    assert.equal(house.vez("Regar").start, day(1));
    await home.maintUndo(CAL, uid);
    house.sincroniza();
    assert.deepEqual([house.vez("Regar").start, house.vez("Regar").description], [TODAY, description]);
  });
});

describe("o «Quem fez?» que chega depois, do ResolvIA", () => {
  const KEY = `maint|${CAL}|u1|${TODAY}`;
  const late = (k, who) => {
    store.setCheck(KEY, { by: "ResolvIA", kind: "manutencao" });
    home.lateMaintPoints(KEY, CAL, k ? put("Filtro", k) : "não-existe", "Filtro", who);
    return [store.data.checks[KEY].by, given()];
  };
  it("os pontos vão a quem foi, também quando é 1", () => assert.deepEqual(late({ ...EVERY, points: 1 }, "Beto"), ["Beto", [["Beto", 1]]]));
  it("sem pontos, só o nome muda", () => assert.deepEqual(late(EVERY, "Beto"), ["Beto", []]));
  it("com o evento já apagado, também", () => assert.deepEqual(late(null, "Beto"), ["Beto", []]));
  it("sem dizer quem, a marca fica como estava", () => assert.deepEqual(late({ ...EVERY, points: 5 }, ""), ["ResolvIA", []]));
});

it("o Avisar antes vai até o máximo de cada unidade: 600 minutos, 72 horas, 30 dias", () => {
  const of = (unit, n) => beforeMin({ n, unit });
  assert.deepEqual([of("minutos", 600), of("minutos", 601), of("horas", 72), of("horas", 73), of("dias", 30), of("dias", 31)], [600, null, 4320, null, 43200, null]);
  assert.deepEqual([requestedBefore("30 dias antes"), requestedBefore("31 dias")], [43200, undefined]);
});

it("a vacina que passou há 3 dias ainda vira aviso; a de 4 dias, só fica no Agora", async () => {
  const sent = [];
  const people = (para) => ({ Ana: { vacx: [{ id: "x1", nome: "Alergia", datas: [], para }] } });
  const of = async (para) => {
    sent.length = 0;
    const app = { people: people(para), vacinas: { on: true, avisar: true } };
    const fake = { data: { app }, wasSent: () => false, markSent() {}, received() {} };
    const agenda = { todos: () => ["mobile_app_ana"], envia: async (phones, title, text) => (sent.push(text), phones.length) };
    await new Vaccines({ store: fake, log: makeLog(), home: { phonesOf: () => ["mobile_app_ana"], carePhones: () => [] }, agenda }).tick(at(2026, 12, 2, 10, 5).getTime());
    return [...sent];
  };
  assert.deepEqual(await of(day(-3)), ["Alergia: desde 29/11."]);
  assert.deepEqual(await of(day(-4)), []);
});
