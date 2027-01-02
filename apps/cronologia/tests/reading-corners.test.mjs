// Pequenas regras do que se lê e se guarda, nas beiradas: o que é de muito antes, o valor pago, a idade de quem toma o remédio, os carros, as partes do dia e
// os watts da tomada.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { at, makeLog, stashes, tmpDir } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";
import { routineDevice } from "../rootfs/app/ai/device-tools.js";
import { cleanMedCtx, cleanMedInfo, whoTakes } from "../rootfs/app/ai/medicine-info.js";
import { cleanOld } from "../rootfs/app/data/old-records.js";
import { Store } from "../rootfs/app/data/store.js";
import { Gerencia, payWith } from "../rootfs/app/integrations/gerencia.js";

const NOW = at(2026, 11, 3, 10, 0);
const DAY = 86400000;
beforeEach(() => mock.timers.enable({ apis: ["setTimeout", "Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());
const house = (o = {}) => liveTools({ now: () => NOW, ...o });
const ago = (ms) => new Date(NOW.getTime() - ms).toISOString();

describe("O que é de muito antes", () => {
  let dir;
  beforeEach(() => (dir = tmpDir("cronologia-reading-")));
  afterEach(() => fs.rmSync(dir, { recursive: true, force: true }));
  const opened = (data) => (stashes(dir, "dados", { version: 1, calendars: {}, app: {}, ...data }), new Store(dir, makeLog()));

  it("uma linha só do Extrato de antes, sem ponto nem marca com ela, também é guardada", () => {
    const line = { id: 9, type: "ganhou", key: "a", who: "Ana", points: 1, at: ago(500 * DAY) };
    const s = opened({ score: { entries: [], log: [line] } });
    assert.deepEqual(s.data.score.log, []);
    assert.deepEqual(s.logPage(0, 10).map((l) => l.id), [9]);
  });
  it("os pontos de um período de mais de 400 dias atrás: do primeiro instante dele em diante", () => {
    const s = opened({});
    const point = (key, ms) => ({ key, at: ago(ms), who: "Ana", points: 1 });
    s.antigas.keep({ points: [point("antes", 450 * DAY + 1), point("no instante", 450 * DAY), point("depois", 449 * DAY)] });
    const from = (ms) => s.antigas.pointsFrom(NOW.getTime() - ms).map((p) => p.key);
    assert.deepEqual(from(450 * DAY), ["no instante", "depois"]);
    assert.deepEqual(from(400 * DAY - 1), [], "até 400 dias, todos ainda estão nos dados de todo dia");
    assert.deepEqual(from(460 * DAY), ["antes", "no instante", "depois"]);
  });
  it("uma linha estragada não leva as outras do mês", () => {
    const good = { at: ago(300 * DAY), by: "Ana" };
    const old = cleanOld({ desde: "2026-01-01", marcas: { "2026-01": { a: null, b: good, c: "x", d: { by: "Ana" } } }, pontos: { "2026-01": [null, good, 7, {}] }, extrato: { "2026-01": [good, null] } });
    assert.deepEqual(old, { desde: "2026-01-01", marcas: { "2026-01": { b: good } }, pontos: { "2026-01": [good] }, extrato: { "2026-01": [good] } });
    assert.deepEqual(cleanOld({ marcas: null, pontos: null }), { desde: "", marcas: {}, extrato: {}, pontos: {} });
  });
});

describe("O valor pago no GerencIA", () => {
  it("vai o que a pessoa escreveu, até de um real; sem valor, ou com zero, vale o da conta", () => {
    const sent = (valor) => payWith({}, { id: "c1", valor }, NOW);
    assert.deepEqual([sent(1), sent(0.5), sent("150.9")], [{ id: "c1", valor: 1 }, { id: "c1", valor: 0.5 }, { id: "c1", valor: 150.9 }]);
    for (const none of [0, "", undefined, null, -3]) assert.deepEqual(sent(none), { id: "c1" });
  });
});

describe("Quem toma o remédio, para a IA", () => {
  const who = (o) => whoTakes(cleanMedCtx({ nome: "Dipirona", ...o }));
  it("com 18 anos é adulta; um mês antes, ainda não", () => {
    assert.match(who({ perfil: "mulher", idade_meses: 215 }), /^pessoa do sexo feminino, /);
    assert.doesNotMatch(who({ perfil: "mulher", idade_meses: 216 }), /pessoa do sexo/);
  });
  it("o recém-nascido tem idade: zero; a negativa, a quebrada e a escrita não valem", () => {
    assert.equal(cleanMedCtx({ nome: "X", idade_meses: 0 }).idade_meses, 0);
    for (const bad of [-1, 3.5, "12", null, undefined]) assert.equal(cleanMedCtx({ nome: "X", idade_meses: bad }).idade_meses, null);
    assert.throws(() => cleanMedCtx(null), /Escreva o nome do remédio/);
    assert.throws(() => cleanMedCtx("Dipirona"), /Escreva o nome do remédio/);
  });
  it("a resposta da IA com um item solto, com a lista e com a parte vazia", () => {
    const read = (v) => cleanMedInfo({ resumo: "Para dor.", ...v });
    assert.deepEqual(read({ como_tomar: "Com água" }).como_tomar, ["Com água"]);
    assert.deepEqual(read({ como_tomar: ["Com água", "Com água", ""] }).como_tomar, ["Com água"]);
    for (const none of [7, null, "", {}, undefined]) assert.deepEqual(read({ como_tomar: none }).como_tomar, []);
    assert.equal(cleanMedInfo({ info: null, resumo: "Para dor." }).resumo, "Para dor.");
    assert.equal(cleanMedInfo({ info: { resumo: "De dentro." } }).resumo, "De dentro.");
  });
});

describe("Os carros e as horas pela conversa", () => {
  const withCar = () => house({ app: { carros_on: true } });
  it("tirar o carro da lista diz qual manutenção dele continua, e só a que conta os quilômetros", async () => {
    const removed = async (maint) => {
      const h = withCar();
      const car = await h.home.carros.salva({ nome: "Carro da Ana", por_mes: 1000 }, NOW.getTime());
      const index = h.tools.index(NOW);
      h.tools.index = () => index;
      h.home.index = { ...index, maint };
      return h.ask("anotar_quilometros", { tirar_carro: true, carro: car.nome });
    };
    const maint = (summary, more = {}) => ({ summary, carro: "Carro da Ana", km: 10000, ...more });
    assert.match(await removed([maint("Óleo"), maint("Seguro", { km: 0 }), maint("Pneu", { carro: "Outro" })]), /fora da lista\. A manutenção dele continua na agenda, só pelo tempo: Óleo\./);
    assert.match(await removed([maint("Óleo"), maint("Correia")]), /As manutenções dele continuam na agenda, só pelo tempo: Óleo/);
    assert.match(await removed([]), /fora da lista\. Para desfazer/);
  });
  it("a manutenção a cada 100 km vale, a cada 99 não", async () => {
    const create = async (km) => {
      const h = withCar();
      await h.home.carros.salva({ nome: "Carro da Ana", por_mes: 1000, km: 40000 }, NOW.getTime());
      return h.ask("criar_compromisso", { tipo: "manutencao", titulo: "Óleo", data: "2026-12-01", a_cada: "1 ano", ultima_vez: "2026-10-01", km_ultima_vez: 40000, a_cada_km: km, carro: "Carro da Ana" });
    };
    await create(100);
    await create(9999999);
    for (const bad of [99, 10000000, 10.5]) await assert.rejects(create(bad), /a_cada_km: de 100 a 9999999/);
  });
  it("as partes do dia começam em ordem, sem duas na mesma hora", async () => {
    const h = house();
    const parts = (manha, tarde, noite) => h.ask("mudar_opcoes", { partes_do_dia: { manha, tarde, noite } });
    await parts("06:00", "12:00", "18:30");
    for (const bad of [["12:00", "12:00", "18:00"], ["06:00", "18:00", "18:00"], ["07:00", "06:00", "18:00"]]) await assert.rejects(parts(...bad), /nesta ordem/);
    assert.equal((await h.ask("opcoes")).opcoes.partes_do_dia.noite, "18:30");
  });
  it("quantos dias antes o aviso da vacina sai: de 0 a 730", async () => {
    const h = house({ app: { vacinas: { on: true } } });
    await h.ask("mudar_opcoes", { vacinas_dias_antes: 730 });
    await h.ask("mudar_opcoes", { vacinas_dias_antes: 0 });
    for (const bad of [731, -1, 1.5, "7", []]) await assert.rejects(h.ask("mudar_opcoes", { vacinas_dias_antes: bad }), /de 0 a 730 dias/);
  });
  it("a tomada que mede: ligada a partir de 1 a 5000 watts, e só nela", async () => {
    const raw = { summary: "Estender a roupa", description: "#rotina" };
    const kept = [];
    const plug = { nome: "Lavadora", onde: "", opcoes: [{ id: "sensor.tomada", faz: "terminou", nome: "", watts: 3 }] };
    const robot = { nome: "Robô", onde: "", opcoes: [{ id: "vacuum.robo", faz: "terminou", nome: "" }] };
    const devices = { lista: async () => [plug, robot], guarda: (_raw, choice) => kept.push(choice) };
    const ask = (aparelho, ligado_a_partir_de) => routineDevice({ rotina: "x", aparelho, ligado_a_partir_de }, { devices, find: async () => ({ raw }), fail: (m) => new Error(m) });
    for (const watts of [1, 5000]) await ask("sensor.tomada", watts);
    assert.deepEqual(kept.map((c) => c.ligado), [1, 5000]);
    for (const bad of [0, -5, 5001, NaN]) await assert.rejects(ask("sensor.tomada", bad), /os watts, até 5000/, String(bad));
    await assert.rejects(ask("vacuum.robo", 10), /só na tomada que mede/);
    await ask("vacuum.robo", undefined);
    assert.equal("ligado" in kept.at(-1), false);
  });
  it("sem dizer o aparelho, a lista vai até sessenta, e diz quantos ficaram de fora", async () => {
    const many = (n) => Array.from({ length: n }, (_, i) => ({ nome: `Robô ${i}`, onde: "", opcoes: [{ id: `vacuum.r${i}`, faz: "terminou", nome: "" }] }));
    const say = (n) => routineDevice({ rotina: "x" }, { devices: { lista: async () => many(n) }, find: async () => ({ raw: { summary: "X", description: "#rotina" } }), fail: (m) => new Error(m) }).catch((e) => e.message);
    assert.doesNotMatch(await say(60), /e mais/);
    assert.match(await say(61), /; e mais 1 \(/);
  });
});

describe("O que o GerencIA responde", () => {
  it("só o que serve: os cofrinhos com nome, as repetições e os dias que ele diz em texto, e nada quando não vem", async () => {
    const dir = tmpDir("cronologia-gerencia-");
    try {
      const read = async (out, info = {}) => {
        const g = new Gerencia({ shareDir: dir, log: makeLog(), onChange() {} });
        g.info = () => ({ url: "http://x", chave: "k", ...info });
        g.request = async () => out;
        await g.refresh();
        return g.state;
      };
      const full = await read({ contas: [{ id: 1 }], categorias: ["Casa"], cofrinhos: [{ nome: "Davi" }, null, { nome: 7 }, {}], repete: ["mensal", 3, null], no_mes: ["ultimo_dia_util", "ultimo_dia", 5], avisos: [{ texto: "x" }], painel: "/app/gerencia", versao: "1.2" }, { paga_com_data: true, paga_sem_prazo: "sim" });
      assert.deepEqual([full.contas, full.categorias, full.cofrinhos, full.repete, full.no_mes], [[{ id: 1 }], ["Casa"], [{ nome: "Davi" }], ["mensal"], ["ultimo_dia", "ultimo_dia_util"]]);
      assert.deepEqual([full.painel, full.versao, full.avisos.length], ["/app/gerencia", "1.2", 1]);
      assert.equal((await read({ no_mes: ["ultimo_dia"] })).no_mes, undefined, "precisa saber os dois");
      assert.deepEqual([full.ligado, full.paga_com_data, full.paga_sem_prazo], [true, true, undefined]);
      const empty = await read({});
      assert.deepEqual([empty.contas, empty.categorias, empty.cofrinhos], [[], [], undefined]);
      const wrong = await read({ cofrinhos: "nada", repete: "mensal", no_mes: 7, avisos: "x", painel: "https://fora.exemplo" });
      assert.deepEqual([empty.painel, empty.versao, empty.avisos, wrong.avisos, wrong.painel], [null, null, [], [], null]);
      assert.deepEqual([wrong.cofrinhos, (wrong.repete || []).length, (wrong.no_mes || []).length], [undefined, 0, 0]);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
});
