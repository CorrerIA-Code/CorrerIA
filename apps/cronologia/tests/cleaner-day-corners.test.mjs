// O dia da diarista e os alertas da Defesa Civil, nas beiradas: o pagamento que entra uma vez, a visita de hoje até acabar, a guia, e o desenho da área.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { at, makeLog } from "./helpers.mjs";
import { feed } from "./_civil-defense.mjs";
import { Cleaner, whereToStart } from "../rootfs/app/services/cleaner.js";
import { checkNames, isInside, readAlerts } from "../rootfs/app/integrations/civil-defense.js";

const CAL = "calendar.casa";
const MIN = 60000;
const NOW = at(2026, 11, 3, 10, 0).getTime(); // terça
const t = (d, h, m = 0) => at(2026, 11, d, h, m).getTime();
const iso = (d, h) => `2026-11-0${d}T${String(h).padStart(2, "0")}:00-03:00`;
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
afterEach(() => mock.timers.reset());

const visit = (d, from = 8, to = 16, more = {}) => ({ uid: `v${d}-${from}`, summary: "Diarista", start: iso(d, from), end: iso(d, to), ...more });
function house({ events = [visit(3)], accounts = [], options = {}, products = async () => [], asks = [] } = {}) {
  const h = { asked: asks, changed: 0, log: makeLog(), trouble: "" };
  h.store = { data: { app: { diarista: { on: true, palavra: "Diarista", conta: true, valor: 200, dia: 7, ...options } }, faxina: { guia: "", contas: {} }, sent: {} }, save() {} };
  h.gerencia = { state: { ligado: true, contas: accounts }, act: async (what, body) => {
    h.asked.push([what, body.descricao, body.valor, body.vencimento]);
    if (h.trouble) throw new Error(h.trouble);
  } };
  h.home = { calState: () => new Map([[CAL, {}]]), eventosDe: () => events, index: {}, changed: () => h.changed++ };
  h.cleaner = new Cleaner({ store: h.store, log: h.log, home: h.home, gerencia: h.gerencia, agenda: { segue() {} }, limpeza: { info: () => ({}), produtos: products } });
  return h;
}

describe("O pagamento em Contas a pagar", () => {
  it("entra uma vez; outra conta no mesmo dia, ou o pagamento de outro dia, não o segura", async () => {
    for (const accounts of [[], [{ vencimento: "2026-11-03", descricao: "Luz" }], [{ vencimento: "2026-10-27", descricao: "Diarista" }]]) {
      const h = house({ accounts });
      await h.cleaner.tick(NOW);
      await h.cleaner.tick(NOW + 20 * MIN);
      assert.deepEqual(h.asked, [["nova", "Diarista", 200, "2026-11-03"]]);
    }
  });
  it("a que já está lá não entra de novo", async () => {
    const h = house({ accounts: [{ vencimento: "2026-11-03", descricao: "diarista" }] });
    await h.cleaner.tick(NOW);
    assert.deepEqual(h.asked, []);
  });
  it("sem resposta, tenta de novo cinco minutos depois, e o registro diz uma vez só", async () => {
    const h = house();
    h.cleaner.limpeza = null; // a casa sem o EconomIA
    h.trouble = "fora do ar";
    for (const ms of [0, 5 * MIN - 1, 5 * MIN, 10 * MIN]) await h.cleaner.tick(NOW + ms);
    assert.equal(h.asked.length, 3);
    assert.equal(h.log.lines.filter((l) => JSON.stringify(l).includes("não foi ao GerencIA")).length, 1);
    h.trouble = "sem senha";
    await h.cleaner.tick(NOW + 15 * MIN);
    assert.equal(h.log.lines.filter((l) => JSON.stringify(l).includes("não foi ao GerencIA")).length, 2, "outro motivo é dito");
  });
  it("com a opção desligada, ou com uma volta ainda andando, nada", async () => {
    const off = house({ options: { on: false } });
    await off.cleaner.tick(NOW);
    const busy = house();
    busy.cleaner.busy = true;
    await busy.cleaner.tick(NOW);
    assert.deepEqual([off.asked, busy.asked], [[], []]);
  });
});

describe("A visita e o que falta", () => {
  const next = (events, now) => {
    const h = house({ events });
    const v = h.cleaner.visita(h.cleaner.opcoes(), now);
    return v && v.raw.uid;
  };
  it("a de hoje vale até acabar; depois, a de amanhã; de duas no dia, a primeira", () => {
    const list = [visit(4), visit(3, 13, 16), visit(3, 8, 12)];
    assert.equal(next(list, NOW), "v3-8");
    assert.equal(next(list, t(3, 12)), "v3-13");
    assert.equal(next(list, t(3, 15, 59)), "v3-13");
    assert.equal(next(list, t(3, 16)), "v4-8");
  });
  it("os produtos são perguntados de dez em dez minutos, e a tela só muda quando a lista muda", async () => {
    let asked = 0;
    let list = ["Sabão"];
    const h = house({ products: async () => (asked++, list), options: { conta: false } });
    await h.cleaner.tick(NOW);
    assert.deepEqual([asked, h.changed], [1, 1]);
    await h.cleaner.tick(NOW + 10 * MIN - 1);
    assert.equal(asked, 1);
    await h.cleaner.tick(NOW + 10 * MIN);
    assert.deepEqual([asked, h.changed], [2, 1], "a mesma lista: a tela fica");
    list = ["Sabão", "Esponja"];
    await h.cleaner.tick(NOW + 20 * MIN);
    assert.deepEqual([asked, h.changed], [3, 2]);
  });
  it("por onde começar: o cômodo com mais coisa e, entre iguais, pelo nome", () => {
    const late = (summary, rooms) => ({ summary, rooms, late: 1, kind: "rotina", description: "#rotina" });
    const rooms = whereToStart({ routines: [late("Pia", ["Cozinha"]), late("Chão", ["Sala", "Banheiro"]), late("Vidros", ["Sala"])], maint: [] }, NOW);
    assert.deepEqual(rooms.map((r) => [r.nome, r.itens.length]), [["Sala", 2], ["Banheiro", 1], ["Cozinha", 1]]);
  });
  it("a guia do dia 7, um sábado, vence na sexta, dia 6, e aparece até o dia 16", () => {
    const october = Array.from({ length: 31 }, (_, i) => `2026-10-${String(i + 1).padStart(2, "0")}`).map((d) => ({ uid: d, summary: "Diarista", start: d, end: d }));
    const h = house({ events: october });
    const guide = (d) => h.cleaner.guiaDe(h.cleaner.opcoes(), t(1, 12) + (d - 1) * 86400000, 1);
    assert.deepEqual(guide(16), { mes: "2026-10", vence: "2026-11-06", dias: -10 });
    assert.equal(guide(17), null);
  });
});

describe("Os alertas da Defesa Civil", () => {
  it("dentro e fora do desenho da área, também com lados inclinados", () => {
    const square = "0,0 0,10 10,10 10,0";
    const inside = (shape, lat, lon) => isInside(shape, { lat, lon });
    assert.deepEqual([inside(square, 5, 5), inside(square, 5, 11), inside(square, 11, 5), inside(square, -1, 5), inside(square, 5, -1)], [true, false, false, false, false]);
    // o triângulo (0,0), (0,10), (10,0): a linha do meio é lat + lon = 10
    const triangle = "0,0 0,10 10,0";
    assert.deepEqual([[2, 7], [2, 9], [7, 2], [9, 2], [4, 5], [5, 6], [1, 1]].map(([lat, lon]) => inside(triangle, lat, lon)), [true, false, true, false, true, false, true]);
    // ao sul do Equador e a oeste, como aqui; fechado ou aberto dá o mesmo
    const house = { lat: -16.7, lon: -49.3 };
    for (const shape of ["-16,-50 -16,-49 -17,-49 -17,-50", "-16,-50 -16,-49 -17,-49 -17,-50 -16,-50", "-16.6,-49.6 -16.6,-49 -17,-49.3"]) assert.equal(isInside(shape, house), true, shape);
    assert.equal(isInside("-16.6,-49.6 -16.6,-49 -17,-49.3", { lat: -16.95, lon: -49.5 }), false);
    // a casa na altura exata de uma ponta: conta uma vez só
    const hexagon = "0,0 2,4 0,8 -2,8 -4,4 -2,0";
    assert.deepEqual([inside(hexagon, 0, 4), inside(hexagon, 0, -1), inside(hexagon, 0, 9), inside(hexagon, -2, 4), inside(hexagon, -2, 9)], [true, false, false, true, false]);
  });
  it("sem a hora em que começa, vale a hora em que foi mandado; o que acaba na hora em que começa não é alerta", async () => {
    const text = (from, to) => feed([{ onset: from, expires: to, codes: ["5208707"] }]);
    const place = { ibge: "5208707", points: [{ lat: 0, lon: 0 }] };
    const list = async (xml) => (await readAlerts([Buffer.from(xml)], place)).length;
    assert.equal(await list(text("2026-12-28T14:00:00-03:00", "2026-12-28T15:00:00-03:00")), 1);
    assert.equal(await list(text("2026-12-28T14:00:00-03:00", "2026-12-28T14:00:00-03:00")), 0);
    const noOnset = text("2026-12-28T14:00:00-03:00", "2026-12-28T15:00:00-03:00").replace(/<onset>[^<]*<\/onset>/, "");
    assert.equal((await readAlerts([Buffer.from(noOnset)], place))[0].inicio, Date.parse("2026-12-28T14:00:00-03:00"));
  });
  it("metade dos alertas sem os campos ainda é lista; mais do que a metade, ela mudou de formato", async () => {
    const bad = (xml, n) => {
      let left = n;
      return xml.replace(/<severity>[^<]*<\/severity>/g, (m) => (left-- > 0 ? "" : m));
    };
    const five = feed([1, 2, 3, 4, 5].map((n) => ({ id: `${n}/2026` })));
    const lists = (n) => readAlerts([Buffer.from(bad(five, n))], { ibge: "0", points: [] });
    await lists(2);
    await assert.rejects(lists(3), /a lista mudou: 3 de 5 alertas/);
  });
  it("um alerta que não acaba mais é recusado antes de encher a memória", async () => {
    let sent = 0;
    const endless = async function* () {
      for (; sent < 60; sent++) yield Buffer.alloc(1024 * 1024, 120);
    };
    await assert.rejects(readAlerts(endless(), { ibge: "0", points: [] }), /grande demais/);
    assert.equal(sent, 40, "para no primeiro pedaço depois de 40 MB");
  });
  it("a tabela dos nomes: de um a duzentos, de três a sessenta letras", () => {
    const names = (n) => ({ nomes: Array.from({ length: n }, () => ["chuva", "Chuva"]) });
    for (const ok of [names(1), names(200), { nomes: [["sol", "Sol"]] }, { nomes: [["a".repeat(60), "b".repeat(60)]] }]) checkNames(ok);
    for (const bad of [names(0), names(201), { nomes: [["so", "Sol"]] }, { nomes: [["sol", "So"]] }, { nomes: [["a".repeat(61), "Sol"]] }, { nomes: [["Sol", "Sol"]] }, null]) assert.throws(() => checkNames(bad));
  });
});
