// Os dias que faltam para um compromisso (services/countdown.js): a frase, a figura que o nome sugere, até três ao mesmo tempo, e o que acontece
// quando o compromisso muda de dia, sai da agenda, volta ou passa. Tudo inventado.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { makeLog } from "./helpers.mjs";
import { Contagens, FIGURAS, chaveDe, faltaTexto, figura, limpaContagens, sugereFigura } from "../rootfs/app/services/countdown.js";
import { dadosSeguem } from "../rootfs/app/data/series.js";

const CAL = "calendar.familia";
const PRAIA = { uid: "p1", summary: "Viagem para a praia", start: "2027-01-22", end: "2027-01-30" };
const MIN = 60000;

/** Uma casa com um calendário: o que o Contagens pede da casa. eventos: o que ele mostra; mudo: não respondeu. */
function casa({ on = true, eventos = [PRAIA], hoje = "2027-01-10" } = {}) {
  const store = { data: { app: { contagem_on: on || null }, contagens: {} }, vezes: 0, save() { this.vezes++; } };
  const home = {
    eventos, mudo: false, quieto: false, mudancas: 0, segue: new Set(),
    changed() { this.mudancas++; },
    agenda: { segue: (c) => home.segue.add(c) },
    preparos: { evento: (k, c) => (home.mudo ? undefined : home.eventos.find((e) => k === chaveDe(CAL, e.uid, c.vez ? e.recurrence_id : "")) || null) },
  };
  const c = new Contagens({ store, log: makeLog(), home });
  c.hoje = () => hoje;
  return { c, store, home, dia: (d) => (hoje = d) };
}

describe("a frase e a figura", () => {
  it("quantos dias faltam", () => {
    assert.deepEqual(["2027-01-22", "2027-01-11", "2027-01-10", "2027-01-09"].map((d) => faltaTexto(d, "2027-01-10")), ["Faltam 12 dias", "Falta 1 dia", "É hoje!", ""]);
  });
  it("a que o nome sugere; sem nenhuma, Especial", () => {
    const nomes = { "Viagem para a praia": "praia", "Voo para Lisboa": "viagem", "Aniversário do Davi": "aniversario", "Festa junina": "festa", "Ceia de Natal": "natal", "Dia das Mães": "presente", "Show na praça": "show", "Final do campeonato": "jogo", "Acampamento": "passeio", "Volta às aulas": "escola", "Chegada do bebê": "bebe", "Mudança para o apartamento": "especial", "": "especial" };
    for (const [nome, id] of Object.entries(nomes)) assert.equal(sugereFigura(nome), id, nome);
    assert.deepEqual([figura("natal").ic, figura("x").id, FIGURAS.length], ["tree-pine", "especial", 12]);
  });
  it("o que está nos dados é conferido campo a campo", () => {
    const certo = { nome: "Praia", data: "2027-01-22", figura: "praia" };
    const r = limpaContagens({ [`${CAL}|a`]: { ...certo, nome: "  Praia  ", lixo: 1 }, ruim: certo, [`${CAL}|b`]: { ...certo, data: "x" }, [`${CAL}|c|v`]: { data: "2027-02-01", figura: "zzz", vez: true, sumiu: true }, [`${CAL}|d`]: certo, [`${CAL}|e`]: certo });
    assert.deepEqual(r, { [`${CAL}|a`]: certo, [`${CAL}|c|v`]: { nome: "Compromisso", data: "2027-02-01", figura: "especial", vez: true, sumiu: true }, [`${CAL}|d`]: certo });
    assert.deepEqual([limpaContagens(null), limpaContagens([1])], [{}, {}]);
  });
  it("segue o compromisso quando o calendário troca o uid", () => {
    const d = dadosSeguem({ checks: {}, sent: {}, score: { entries: [], log: [] }, contagens: { [`${CAL}|a`]: { nome: "x" } } }, new Map([[`${CAL}|a`, { para: `${CAL}|b`, vezes: new Map() }]]));
    assert.deepEqual(Object.keys(d.contagens), [`${CAL}|b`]);
  });
});

describe("contar os dias", () => {
  it("põe, troca a figura e tira; o índice vai da mais perto para a mais longe", () => {
    const { c, store, home } = casa();
    const k = c.poe(PRAIA, { cal: CAL });
    assert.equal(k, `${CAL}|p1`);
    c.poe({ uid: "n", recurrence_id: "20271225", summary: "  Ceia  de Natal ", start: "2027-12-25T20:00:00-03:00" }, { cal: CAL, fig: "festa" });
    c.poe({ uid: "z", start: "2027-01-22T10:00:00-03:00" }, { cal: CAL });
    assert.deepEqual(c.indice().map((x) => [x.chave, x.cal, x.nome, x.data, x.figura]), [
      [`${CAL}|z`, CAL, "Compromisso", "2027-01-22", "especial"],
      [k, CAL, "Viagem para a praia", "2027-01-22", "praia"],
      [`${CAL}|n|20271225`, CAL, "Ceia de Natal", "2027-12-25", "festa"],
    ]);
    c.poe(PRAIA, { cal: CAL, fig: "viagem" });
    assert.equal(c.todas[k].figura, "viagem", "de novo: só a figura, e não conta como mais uma");
    assert.deepEqual([store.vezes, home.mudancas, [...home.segue]], [4, 4, [CAL]]);
    c.tira(k);
    assert.equal(c.indice().length, 2);
    assert.throws(() => c.tira(k), { code: "not_found" });
  });
  it("recusa: desligado, o quarto, o que passou, o que não está na agenda e o que não é compromisso", () => {
    const { c, store, dia } = casa({ on: false });
    assert.throws(() => c.poe(PRAIA, { cal: CAL }), { code: "contagem_off" });
    assert.deepEqual(c.indice(), []);
    store.data.app.contagem_on = true;
    for (const ruim of [null, { uid: "" }, { uid: "a", start: "x" }]) assert.throws(() => c.poe(ruim, { cal: CAL }), { code: "not_found" });
    assert.throws(() => c.poe({ ...PRAIA, start: "2027-01-09" }, { cal: CAL }), { code: "passou" });
    assert.throws(() => c.poe({ ...PRAIA, description: "#remedio" }, { cal: CAL }), { code: "invalid_format" });
    for (const n of [1, 2, 3]) c.poe({ uid: `u${n}`, summary: `Festa ${n}`, start: `2027-01-1${n}` }, { cal: CAL });
    assert.throws(() => c.poe(PRAIA, { cal: CAL }), (e) => e.code === "cheio" && /Até 3 contagens\. Pare uma antes: Festa 1, Festa 2, Festa 3\./.test(e.message));
    dia("2027-01-12");
    c.poe(PRAIA, { cal: CAL });
    assert.deepEqual(c.indice().map((x) => x.nome), ["Festa 2", "Festa 3", "Viagem para a praia"], "a que passou dá o lugar");
  });
  it("o compromisso muda de dia e de nome, e a contagem muda junto; no dia seguinte, sai", () => {
    const { c, store, home, dia } = casa();
    c.poe(PRAIA, { cal: CAL });
    home.eventos = [{ ...PRAIA, start: "2027-01-24", summary: "Praia!" }];
    c.sync();
    assert.deepEqual([c.indice()[0].data, c.indice()[0].nome], ["2027-01-24", "Praia!"]);
    const n = store.vezes;
    c.sync();
    assert.equal(store.vezes, n, "sem mudança, não grava");
    dia("2027-01-24");
    c.sync();
    assert.equal(faltaTexto(c.indice()[0].data, c.hoje()), "É hoje!");
    dia("2027-01-25");
    assert.deepEqual(c.indice(), []);
    c.sync();
    assert.deepEqual(c.todas, {});
    c.sync();
  });
  it("saiu do calendário: espera 10 minutos; sem resposta, fica", () => {
    const { c, home } = casa();
    c.poe(PRAIA, { cal: CAL });
    home.mudo = true;
    c.sync(0);
    c.sync(20 * MIN);
    assert.equal(c.indice().length, 1);
    Object.assign(home, { mudo: false, eventos: [] });
    c.sync(30 * MIN);
    c.sync(39 * MIN);
    assert.equal(c.indice().length, 1);
    home.eventos = [PRAIA];
    c.sync(39.5 * MIN);
    home.eventos = [];
    c.sync(41 * MIN);
    assert.equal(c.indice().length, 1, "voltou no meio: a conta recomeça");
    c.sync(52 * MIN);
    assert.deepEqual(c.todas, {});
    home.quieto = true;
    c.poe(PRAIA, { cal: CAL });
    c.sync(90 * MIN);
    assert.equal(c.indice().length, 1, "no meio de um Restaurar, nada muda");
  });
  it("apagado pelo app: sai na hora; o Desfazer traz de volta", () => {
    const { c, home } = casa();
    const vez = (rid, start) => ({ uid: "s", recurrence_id: rid, summary: "Jogo", start });
    c.poe(PRAIA, { cal: CAL });
    c.poe(vez("r1", "2027-02-01"), { cal: CAL });
    c.poe(vez("r2", "2027-03-01"), { cal: CAL });
    c.apagou(CAL, "s", { recurrence_id: "r1" });
    assert.deepEqual(c.indice().map((x) => x.nome), ["Viagem para a praia", "Jogo"]);
    c.apagou(CAL, "s", { recurrence_id: "r2", recurrence_range: "THISANDFUTURE" });
    c.apagou(CAL, "outro");
    assert.equal(c.indice().length, 1);
    c.apagou(CAL, "p1");
    const agora = Date.now();
    c.sync(agora);
    assert.equal(c.indice().length, 0, "o calendário ainda mostra por um instante: não é a volta");
    home.eventos = [];
    c.sync(agora + MIN);
    home.eventos = [PRAIA];
    c.sync(agora + 2 * MIN);
    assert.deepEqual(c.indice().map((x) => x.nome), ["Viagem para a praia"]);
    assert.ok(!c.todas[`${CAL}|p1`].sumiu);
  });
});
