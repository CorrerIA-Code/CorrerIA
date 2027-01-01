// services/allowance.js: a mesada pelos pontos: os valores de cada pessoa, a conta do período, o que vai para o cofrinho do GerencIA quando o placar
// fecha (uma vez só, mesmo que ele esteja fechado na hora) e o que a tela mostra. Pessoas inventadas.
import { at, makeLog, tmpDir, flushPromises } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { cleanAllowance, cleanQueue, amountOf } from "../rootfs/app/services/allowance.js";
import { scoreSettings } from "../rootfs/app/services/score.js";

const NOW = at(2026, 11, 2, 14, 0).getTime(); // segunda
const PAST_ONE = { key: "2026-10-26", start: "2026-10-26", end: "2026-11-02" };
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW });
  dir = tmpDir("cronologia-mesada-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

const ALLOWANCE = { on: true, pessoas: { Davi: { fixo: 5, ponto: 0.5 } } };
function home({ mesada: allowance = ALLOWANCE, ligado: isEnabled = true, cofrinhos: piggyBanks = [], falha: failure = null, score = {} } = {}) {
  const store = new Store(dir, makeLog());
  store.setApp({ gerencia_on: true, score: { enabled: true, participants: ["Davi", "Aurora"], period: "semana", mesada: allowance, ...score } });
  const log = makeLog();
  const sent = [];
  const ha = { ready: true, send: async (m) => sent.push(m), subscribe: () => ({ unsubscribe() {} }), on() {} };
  const g = { state: { ligado: isEnabled, contas: [], ...(piggyBanks ? { cofrinhos: piggyBanks } : {}) }, pedidos: [], leu: 0, falha: failure };
  g.request = async (method, route, body) => {
    g.pedidos.push([method, route, body]);
    if (g.falha) throw new Error(g.falha);
    return { ok: true };
  };
  g.refresh = async () => g.leu++;
  const home = new Home({ ha, store, log, rest: "", token: "", calState: () => new Map(), gerencia: g, todos: null, onChange: () => {} });
  home.persons.set("person.davi", { id: "person.davi", name: "Davi", user_id: "u", trackers: ["device_tracker.celular_do_davi"] });
  home.targets = new Set(["mobile_app_celular_do_davi"]);
  const pointList = (who, points, when) => store.addPoints({ key: `k${Math.random()}`, who, points, title: "t", kind: "extra", at: when.toISOString() });
  return { store, home, g, sent, log, pontos: pointList };
}

describe("mesada: o que se guarda", () => {
  it("só quem participa e só valores que contam", () => {
    assert.equal(cleanAllowance(null, ["Davi"]), null);
    assert.equal(cleanAllowance({ on: false, pessoas: { Davi: { fixo: 0 } } }, ["Davi"]), null);
    assert.deepEqual(cleanAllowance({ on: true }, ["Davi"]), { on: true, pessoas: {} });
    assert.deepEqual(cleanAllowance({ on: 1, pessoas: { Davi: { fixo: "5.005", ponto: -3 }, Visita: { fixo: 9 }, Aurora: "x" } }, ["Davi", "Aurora"]), { on: true, pessoas: { Davi: { fixo: 5.01, ponto: 0 } } });
    assert.deepEqual(cleanAllowance({ pessoas: { Davi: { fixo: 25000, ponto: 1500 } } }, ["Davi"]), { on: false, pessoas: { Davi: { fixo: 25000, ponto: 1500 } } });
    assert.equal("mesada" in scoreSettings({}), false);
    assert.deepEqual(scoreSettings({ score: { mesada: ALLOWANCE } }).mesada, ALLOWANCE);
  });
  it("a fila e o dia pago ficam no arquivo", () => {
    assert.deepEqual(cleanQueue("x"), []);
    const m = { ref: "a|b|Davi", pessoa: "Davi", valor: 3, nome: "Mesada", data: "2026-11-02" };
    assert.deepEqual(cleanQueue([null, { ref: "x" }, { ...m, valor: 0 }, m, { ref: "c", pessoa: "Davi", valor: 2 }]), [m, { ref: "c", pessoa: "Davi", valor: 2, nome: "Mesada", data: "" }]);
    const { store } = home();
    store.storeAllowances([m], "2026-11-02");
    store.storeAllowances([m], "2026-10-01"); // de novo não repete, e o dia pago não volta
    store.flush();
    const another = new Store(dir, makeLog());
    another.load?.();
    assert.deepEqual([another.data.score.mesadas, another.data.score.mesada_ate], [[m], "2026-11-02"]);
  });
  it("a conta: o fixo, os pontos e nunca abaixo de zero", () => {
    assert.equal(amountOf({ fixo: 5, ponto: 0.5 }, 13), 11.5);
    assert.equal(amountOf({ fixo: 5, ponto: 0.5 }, -40), 0);
    assert.equal(amountOf({ fixo: 20, ponto: 0 }, 0, 0.5), 10);
    assert.equal(amountOf({ fixo: 5, ponto: 0.5 }, -4), 3, "os pontos perdidos saem do fixo");
    assert.equal(amountOf({ fixo: 20, ponto: 0.35 }, 3, 1 / 3), 7.72, "6,666… e 1,05, em centavos");
  });
});

describe("mesada: quando o placar fecha", () => {
  it("vai para o cofrinho, uma vez, e o celular diz quanto", async () => {
    const { store, home: house, g, sent, pontos: pointList } = home();
    store.setCurrentPeriod(PAST_ONE);
    pointList("Davi", 30, at(2026, 10, 28));
    pointList("Davi", 100, at(2026, 11, 2, 9)); // já é desta semana
    await house.rollover();
    await flushPromises();
    assert.deepEqual(store.data.score.history[0].mesada, { Davi: 20 });
    assert.deepEqual(g.pedidos, [["POST", "/api/integracao/cofrinho", { ref: "2026-10-26|2026-11-02|Davi", pessoa: "Davi", valor: 20, nome: "Mesada de 26 out a 1 nov", data: "2026-11-02" }]]);
    assert.equal(g.leu, 1, "lê o cofrinho de novo");
    assert.deepEqual([store.data.score.mesadas, store.data.score.mesada_ate], [[], "2026-11-02"]);
    assert.match(sent.find((m) => m.domain === "notify").service_data.message, /^Davi venceu: 30 × 0\. Mesada: Davi R\$\u00a020,00\.$/);
    await house.rollover();
    await house.mesada.submit();
    assert.equal(g.pedidos.length, 1);
  });
  it("com o GerencIA fechado, espera e vai depois", async () => {
    const { store, home: house, g, log, pontos: pointList } = home({ falha: "O GerencIA não respondeu." });
    store.setCurrentPeriod(PAST_ONE);
    pointList("Davi", 1, at(2026, 10, 28));
    await house.rollover();
    await flushPromises();
    const said = () => log.lines.filter((l) => String(l).includes("Mesada: O GerencIA não respondeu.")).length;
    assert.equal(said(), 1);
    await house.mesada.submit();
    assert.equal(store.data.score.mesadas.length, 1);
    assert.equal(said(), 1, "o mesmo erro, uma vez no registro");
    g.falha = null;
    assert.equal(await house.mesada.submit(), true);
    assert.deepEqual([store.data.score.mesadas.length, g.pedidos.at(-1)[2].valor], [0, 5.5]);
    g.state = { ligado: false };
    store.storeAllowances([{ ref: "x", pessoa: "Davi", valor: 1, nome: "Mesada", data: "2026-11-02" }], "2026-11-02");
    assert.equal(await house.mesada.submit(), false, "sem o GerencIA, nem tenta");
  });
  it("dois pedidos ao mesmo tempo são um só", async () => {
    const { store, home: house, g } = home();
    store.storeAllowances([{ ref: "x", pessoa: "Davi", valor: 1, nome: "Mesada", data: "2026-11-02" }], "2026-11-02");
    const [a, b] = [house.mesada.submit(), house.mesada.submit()];
    assert.equal(a, b);
    await a;
    assert.equal(g.pedidos.length, 1);
  });
  it("sem valor nenhum, nada vai; desligada ou sem a integração, nada se conta", async () => {
    const a = home({ mesada: { on: true, pessoas: { Davi: { fixo: 0, ponto: 1 } } } });
    a.store.setCurrentPeriod(PAST_ONE);
    await a.home.rollover();
    assert.deepEqual([a.store.data.score.history[0].mesada, a.g.pedidos], [{ Davi: 0 }, []]);
    const b = home({ mesada: { on: false, pessoas: ALLOWANCE.pessoas } });
    b.store.setCurrentPeriod(PAST_ONE);
    await b.home.rollover();
    assert.equal("mesada" in b.store.data.score.history[0], false);
    assert.equal(b.store.data.score.mesada_ate, null);
    b.store.setApp({ gerencia_on: false, score: { enabled: true, participants: ["Davi"], mesada: ALLOWANCE } });
    assert.deepEqual(b.home.scoreIndex(NOW).mesada_agora, []);
  });
  it("o placar passou da semana para o mês: o que já foi pago não entra de novo", () => {
    const { store, home: house, pontos: pointList } = home({ mesada: { on: true, pessoas: { Davi: { fixo: 30, ponto: 1 } } }, score: { period: "mes" } });
    pointList("Davi", 7, at(2026, 11, 3));
    pointList("Davi", 4, at(2026, 11, 20));
    const nov = { start: "2026-11-01", end: "2026-12-01" };
    assert.equal(house.mesada.contas(nov)[0].valor, 41);
    store.storeAllowances([], "2026-11-16");
    assert.deepEqual(house.mesada.contas(nov), [{ nome: "Davi", pontos: 4, valor: 19 }], "15 dos 30 dias e os pontos do dia 20");
    store.storeAllowances([], "2026-12-05");
    assert.equal(house.mesada.contas(nov)[0].valor, 0);
    assert.equal(house.mesada.fechar({ start: "2026-12-01", end: "2027-01-01" }).Davi > 0, true);
    assert.equal(store.data.score.mesadas[0].nome, "Mesada de dezembro");
  });
  it("pago até o dia 5, dezembro paga os 27 dias que faltam dos 31, e só os pontos desde o dia 5", () => {
    const { store, home: house, pontos: pointList } = home({ mesada: { on: true, pessoas: { Davi: { fixo: 31, ponto: 1 } } }, score: { period: "mes" } });
    pointList("Davi", 9, at(2026, 12, 4, 23, 59));
    pointList("Davi", 2, at(2026, 12, 5, 0, 0));
    store.storeAllowances([], "2026-12-05");
    const dec = { start: "2026-12-01", end: "2027-01-01" };
    assert.deepEqual(house.mesada.contas(dec), [{ nome: "Davi", pontos: 2, valor: 29 }]);
    assert.deepEqual(house.mesada.contas({ start: "2026-12-05", end: "2026-12-12" }), [{ nome: "Davi", pontos: 2, valor: 33 }], "o período que começa no dia pago vale inteiro");
    assert.deepEqual(house.mesada.fechar(dec), { Davi: 29 });
    assert.deepEqual(store.data.score.mesadas, [{ ref: "2026-12-01|2027-01-01|Davi", pessoa: "Davi", valor: 29, nome: "Mesada de dezembro", data: "2027-01-01" }]);
    assert.equal(store.data.score.mesada_ate, "2027-01-01");
    assert.deepEqual(house.mesada.fechar(dec), { Davi: 0 }, "fechar de novo não paga duas vezes");
    assert.equal(store.data.score.mesadas.length, 1);
  });
  it("parada um tempo e ligada de novo: o período vale inteiro, sem cobrar o que passou; e 50 centavos também vão", () => {
    const { store, home: house, pontos: pointList } = home({ mesada: { on: true, pessoas: { Davi: { fixo: 30, ponto: 1 }, Aurora: { fixo: 0, ponto: 0.25 } } }, score: { period: "mes" } });
    store.storeAllowances([], "2026-09-10");
    pointList("Davi", 6, at(2026, 10, 15));
    pointList("Davi", 1, at(2026, 11, 1));
    pointList("Aurora", 2, at(2026, 11, 2));
    assert.deepEqual(house.mesada.fechar({ start: "2026-11-01", end: "2026-12-01" }), { Davi: 31, Aurora: 0.5 });
    assert.deepEqual(store.data.score.mesadas.map((m) => [m.pessoa, m.valor]), [["Davi", 31], ["Aurora", 0.5]]);
  });
  it("a mesada de um que o GerencIA recusa não segura a do outro, e só ela espera", async () => {
    const { store, home: house, g } = home();
    const m = (who, value) => ({ ref: `p|${who}`, pessoa: who, valor: value, nome: "Mesada", data: "2026-11-02" });
    store.storeAllowances([m("Davi", 3), m("Aurora", 4)], "2026-11-02");
    g.request = async (method, route, body) => {
      g.pedidos.push(body.pessoa);
      if (body.pessoa === "Davi") throw new Error("O cofrinho do Davi está fechado.");
      return { ok: true };
    };
    assert.equal(await house.mesada.submit(), true);
    assert.deepEqual([g.pedidos, store.data.score.mesadas.map((x) => x.pessoa)], [["Davi", "Aurora"], ["Davi"]]);
  });
});

describe("mesada: o cofrinho e a tela", () => {
  it("quem ganhou uma mesada agora já tem o cofrinho aberto", async () => {
    const { home: house, g } = home({ mesada: { on: true, pessoas: { Davi: { fixo: 5 }, Aurora: { fixo: 5 } } }, cofrinhos: [{ nome: "davi", saldo: 3 }] });
    await house.mesada.mudou();
    assert.deepEqual(g.pedidos.map((p) => p[2]), [{ pessoa: "Aurora", valor: 0 }]);
    assert.equal(await house.mesada.submit(), false);
  });
  it("o que a tela mostra: quanto já dá, o cofrinho e o que falta", () => {
    const { home: house, pontos: pointList } = home({ mesada: { on: true, pessoas: { Davi: { fixo: 5, ponto: 0.5 }, Aurora: { ponto: 1 } } }, cofrinhos: [{ nome: "Davi", saldo: 33.2, quer: "Patins", custa: 180, falta: 146.8 }] });
    pointList("Davi", 3, at(2026, 11, 2, 9));
    assert.deepEqual(house.scoreIndex(NOW).mesada_agora, [{ nome: "Davi", valor: 6.5, saldo: 33.2, quer: "Patins", custa: 180, falta: 146.8 }, { nome: "Aurora", valor: 0 }]);
    const stale = home({ cofrinhos: null });
    assert.equal(stale.home.mesada.cofrinhos(), null, "um GerencIA de antes da 1.209.0");
    assert.deepEqual(stale.home.scoreIndex(NOW).mesada_agora, [{ nome: "Davi", valor: 5 }]);
  });
});
