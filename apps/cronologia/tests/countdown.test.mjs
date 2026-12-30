// Os dias que faltam para um compromisso (services/countdown.js): a frase, a figura que o nome sugere, até três ao mesmo tempo, e o que acontece
// quando o compromisso muda de dia, sai da agenda, volta ou passa. Tudo inventado.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { makeLog } from "./helpers.mjs";
import { Countdowns, FIGURES, keyOf, missingText, figure, cleanCounts, suggestsFigure } from "../rootfs/app/services/countdown.js";
import { dataFollows } from "../rootfs/app/data/series.js";

const CAL = "calendar.familia";
const BEACH = { uid: "p1", summary: "Viagem para a praia", start: "2027-01-22", end: "2027-01-30" };
const MIN = 60000;

/** Uma casa com um calendário: o que o Contagens pede da casa. eventos: o que ele mostra; mudo: não respondeu. */
function home({ on = true, eventos: events = [BEACH], hoje: today = "2027-01-10" } = {}) {
  const store = { data: { app: { contagem_on: on || null }, contagens: {} }, vezes: 0, save() { this.vezes++; } };
  const home = {
    eventos: events, mudo: false, quieto: false, mudancas: 0, segue: new Set(),
    changed() { this.mudancas++; },
    agenda: { segue: (c) => home.segue.add(c) },
    preparos: { evento: (k, c) => (home.mudo ? undefined : home.eventos.find((e) => k === keyOf(CAL, e.uid, c.vez ? e.recurrence_id : "")) || null) },
  };
  const c = new Countdowns({ store, log: makeLog(), home });
  c.hoje = () => today;
  return { c, store, home, dia: (d) => (today = d) };
}

describe("a frase e a figura", () => {
  it("quantos dias faltam", () => {
    assert.deepEqual(["2027-01-22", "2027-01-11", "2027-01-10", "2027-01-09"].map((d) => missingText(d, "2027-01-10")), ["Faltam 12 dias", "Falta 1 dia", "É hoje!", ""]);
  });
  it("a que o nome sugere; sem nenhuma, Especial", () => {
    const names = { "Viagem para a praia": "praia", "Voo para Lisboa": "viagem", "Aniversário do Davi": "aniversario", "Festa junina": "festa", "Ceia de Natal": "natal", "Dia das Mães": "presente", "Show na praça": "show", "Final do campeonato": "jogo", "Acampamento": "passeio", "Volta às aulas": "escola", "Chegada do bebê": "bebe", "Mudança para o apartamento": "especial", "": "especial" };
    for (const [name, id] of Object.entries(names)) assert.equal(suggestsFigure(name), id, name);
    assert.deepEqual([figure("natal").ic, figure("x").id, FIGURES.length], ["tree-pine", "especial", 12]);
  });
  it("o que está nos dados é conferido campo a campo", () => {
    const correct = { nome: "Praia", data: "2027-01-22", figura: "praia" };
    const r = cleanCounts({ [`${CAL}|a`]: { ...correct, nome: "  Praia  ", lixo: 1 }, ruim: correct, [`${CAL}|b`]: { ...correct, data: "x" }, [`${CAL}|c|v`]: { data: "2027-02-01", figura: "zzz", vez: true, sumiu: true }, [`${CAL}|d`]: correct, [`${CAL}|e`]: correct });
    assert.deepEqual(r, { [`${CAL}|a`]: correct, [`${CAL}|c|v`]: { nome: "Compromisso", data: "2027-02-01", figura: "especial", vez: true, sumiu: true }, [`${CAL}|d`]: correct });
    assert.deepEqual([cleanCounts(null), cleanCounts([1])], [{}, {}]);
  });
  it("segue o compromisso quando o calendário troca o uid", () => {
    const d = dataFollows({ checks: {}, sent: {}, score: { entries: [], log: [] }, contagens: { [`${CAL}|a`]: { nome: "x" } } }, new Map([[`${CAL}|a`, { para: `${CAL}|b`, vezes: new Map() }]]));
    assert.deepEqual(Object.keys(d.contagens), [`${CAL}|b`]);
  });
});

describe("contar os dias", () => {
  it("põe, troca a figura e tira; o índice vai da mais perto para a mais longe", () => {
    const { c, store, home: house } = home();
    const k = c.put(BEACH, { cal: CAL });
    assert.equal(k, `${CAL}|p1`);
    c.put({ uid: "n", recurrence_id: "20271225", summary: "  Ceia  de Natal ", start: "2027-12-25T20:00:00-03:00" }, { cal: CAL, fig: "festa" });
    c.put({ uid: "z", start: "2027-01-22T10:00:00-03:00" }, { cal: CAL });
    assert.deepEqual(c.indice().map((x) => [x.chave, x.cal, x.nome, x.data, x.figura]), [
      [`${CAL}|z`, CAL, "Compromisso", "2027-01-22", "especial"],
      [k, CAL, "Viagem para a praia", "2027-01-22", "praia"],
      [`${CAL}|n|20271225`, CAL, "Ceia de Natal", "2027-12-25", "festa"],
    ]);
    c.put(BEACH, { cal: CAL, fig: "viagem" });
    assert.equal(c.todas[k].figura, "viagem", "de novo: só a figura, e não conta como mais uma");
    assert.deepEqual([store.vezes, house.mudancas, [...house.segue]], [4, 4, [CAL]]);
    c.tira(k);
    assert.equal(c.indice().length, 2);
    assert.throws(() => c.tira(k), { code: "not_found" });
  });
  it("recusa: desligado, o quarto, o que passou, o que não está na agenda e o que não é compromisso", () => {
    const { c, store, dia: day } = home({ on: false });
    assert.throws(() => c.put(BEACH, { cal: CAL }), { code: "contagem_off" });
    assert.deepEqual(c.indice(), []);
    store.data.app.contagem_on = true;
    for (const bad of [null, { uid: "" }, { uid: "a", start: "x" }]) assert.throws(() => c.put(bad, { cal: CAL }), { code: "not_found" });
    assert.throws(() => c.put({ ...BEACH, start: "2027-01-09" }, { cal: CAL }), { code: "passou" });
    assert.throws(() => c.put({ ...BEACH, description: "#remedio" }, { cal: CAL }), { code: "invalid_format" });
    for (const n of [1, 2, 3]) c.put({ uid: `u${n}`, summary: `Festa ${n}`, start: `2027-01-1${n}` }, { cal: CAL });
    assert.throws(() => c.put(BEACH, { cal: CAL }), (e) => e.code === "cheio" && /Até 3 contagens\. Pare uma antes: Festa 1, Festa 2, Festa 3\./.test(e.message));
    day("2027-01-12");
    c.put(BEACH, { cal: CAL });
    assert.deepEqual(c.indice().map((x) => x.nome), ["Festa 2", "Festa 3", "Viagem para a praia"], "a que passou dá o lugar");
  });
  it("o compromisso muda de dia e de nome, e a contagem muda junto; no dia seguinte, sai", () => {
    const { c, store, home: house, dia: day } = home();
    c.put(BEACH, { cal: CAL });
    house.eventos = [{ ...BEACH, start: "2027-01-24", summary: "Praia!" }];
    c.sync();
    assert.deepEqual([c.indice()[0].data, c.indice()[0].nome], ["2027-01-24", "Praia!"]);
    const n = store.vezes;
    c.sync();
    assert.equal(store.vezes, n, "sem mudança, não grava");
    day("2027-01-24");
    c.sync();
    assert.equal(missingText(c.indice()[0].data, c.hoje()), "É hoje!");
    day("2027-01-25");
    assert.deepEqual(c.indice(), []);
    c.sync();
    assert.deepEqual(c.todas, {});
    c.sync();
  });
  it("saiu do calendário: espera 10 minutos; sem resposta, fica", () => {
    const { c, home: house } = home();
    c.put(BEACH, { cal: CAL });
    house.mudo = true;
    c.sync(0);
    c.sync(20 * MIN);
    assert.equal(c.indice().length, 1);
    Object.assign(house, { mudo: false, eventos: [] });
    c.sync(30 * MIN);
    c.sync(39 * MIN);
    assert.equal(c.indice().length, 1);
    house.eventos = [BEACH];
    c.sync(39.5 * MIN);
    house.eventos = [];
    c.sync(41 * MIN);
    assert.equal(c.indice().length, 1, "voltou no meio: a conta recomeça");
    c.sync(52 * MIN);
    assert.deepEqual(c.todas, {});
    house.quieto = true;
    c.put(BEACH, { cal: CAL });
    c.sync(90 * MIN);
    assert.equal(c.indice().length, 1, "no meio de um Restaurar, nada muda");
  });
  it("apagado pelo app: sai na hora; o Desfazer traz de volta", () => {
    const { c, home: house } = home();
    const occasion = (rid, start) => ({ uid: "s", recurrence_id: rid, summary: "Jogo", start });
    c.put(BEACH, { cal: CAL });
    c.put(occasion("r1", "2027-02-01"), { cal: CAL });
    c.put(occasion("r2", "2027-03-01"), { cal: CAL });
    c.apagou(CAL, "s", { recurrence_id: "r1" });
    assert.deepEqual(c.indice().map((x) => x.nome), ["Viagem para a praia", "Jogo"]);
    c.apagou(CAL, "s", { recurrence_id: "r2", recurrence_range: "THISANDFUTURE" });
    c.apagou(CAL, "outro");
    assert.equal(c.indice().length, 1);
    c.apagou(CAL, "p1");
    const now = Date.now();
    c.sync(now);
    assert.equal(c.indice().length, 0, "o calendário ainda mostra por um instante: não é a volta");
    house.eventos = [];
    c.sync(now + MIN);
    house.eventos = [BEACH];
    c.sync(now + 2 * MIN);
    assert.deepEqual(c.indice().map((x) => x.nome), ["Viagem para a praia"]);
    assert.ok(!c.todas[`${CAL}|p1`].sumiu);
  });
});
