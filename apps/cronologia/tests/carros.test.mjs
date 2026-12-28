// O carro pelos quilômetros: as contas (services/carro-regras.js), as leituras e o dia das manutenções (services/carros.js) e o que fica escrito no
// evento (services/kinds.js). Tudo inventado: Carro da Ana e Solaris.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { acharCarro, comLeitura, diaDosKm, hodometros, idadeDaLeitura, kmDoEstado, kmNoDia, kmTexto, lerKm, limpaCarros, limpaPostos, limpaSaidos, ondePor, peloTempo, proximaVez, ritmo } from "../rootfs/app/services/carro-regras.js";
import { Carros } from "../rootfs/app/services/carros.js";
import { buildDescription, cadaLabel, maintDone, parseKind } from "../rootfs/app/services/kinds.js";
import { makeLog } from "./helpers.mjs";

const HOJE = "2026-12-20";
const AGORA = new Date(2026, 11, 20, 10).getTime();
const DIA = 86400000;
const l = (em, km, de) => ({ em, km, ...(de ? { de } : {}) });
const carro = (leituras = [], mais = {}) => ({ id: "c1", nome: "Carro da Ana", sensor: "", por_mes: 1000, leituras, ...mais });
const OLEO = { kind: "manutencao", every: { n: 1, unit: "anos" }, km: 10000, carro: "Carro da Ana", kmFeita: 40000, history: ["2026-06-20"] };

describe("carro: as contas", () => {
  it("lê o número do painel escrito de todo jeito", () => {
    assert.deepEqual(["45.230", "45230 km", "45 230", "45.230,7", 45230.4, "1.045.230", "0", " 12 Km "].map((x) => lerKm(x)), [45230, 45230, 45230, 45231, 45230, 1045230, 0, 12]);
    for (const x of ["", null, undefined, "abc", "-5", "1,2,3", 3000000, "12.34.5"]) assert.equal(lerKm(x), null, String(x));
    assert.equal(lerKm(200, 100), null);
    assert.equal(kmTexto(45230), "45.230\u00a0km");
  });
  it("limpa os carros: sem nome, sem id ou repetido sai; a leitura boa fica, uma por dia, na ordem", () => {
    const r = limpaCarros([
      { id: "a1", nome: " Carro;  da: Ana ", sensor: "sensor.carro_odometer", por_mes: 90000, antes: ["Velho", ""], leituras: [l("2026-12-10", "500"), l("2026-12-01", 400, "carro"), l("2026-02-30", 1), l("2026-12-10", 600), null, l("ontem", 5)] },
      { id: "a1", nome: "Outro" }, { id: "X!", nome: "Outro" }, { id: "b", nome: "  " }, null, { id: "c", nome: "Solaris", sensor: "torto", por_mes: 0 },
    ]);
    assert.deepEqual(r, [
      { id: "a1", nome: "Carro da Ana", antes: ["Velho"], sensor: "sensor.carro_odometer", por_mes: 30000, leituras: [l("2026-12-01", 400, "carro"), l("2026-12-10", 600)] },
      { id: "c", nome: "Solaris", sensor: "", por_mes: 1000, leituras: [] },
    ]);
    for (const x of [null, "x", {}]) assert.deepEqual(limpaCarros(x), []);
    assert.equal(limpaCarros(Array.from({ length: 12 }, (_, i) => ({ id: `c${i}`, nome: `Carro ${i}` }))).length, 8);
    assert.deepEqual(limpaPostos({ "cal|a": "2026-12-01", "cal|b": "mao|2026-12-01", "cal|c": "2026-12-01@2027-01-01", sem: "2026-12-01", "cal|d": "x", "cal|e": 3 }), { "cal|a": "2026-12-01", "cal|b": "mao|2026-12-01", "cal|c": "2026-12-01@2027-01-01" });
    for (const x of [null, [], "x"]) assert.deepEqual(limpaPostos(x), {});
  });
  it("acha o carro pelo nome de agora ou por um que ele já teve", () => {
    const cs = [carro(), carro([], { id: "c2", nome: "Solaris", antes: ["Carro do Beto", "Carro da Ana"] })];
    assert.deepEqual([acharCarro(cs, "carro da ana").id, acharCarro(cs, "Carro do Beto").id, acharCarro(cs, "Outro"), acharCarro(cs, ""), acharCarro(null, "Solaris")], ["c1", "c2", null, null, null]);
  });
  it("quanto anda por mês: pelas leituras, com 14 dias ou mais; antes disso, o que a pessoa disse", () => {
    assert.deepEqual(ritmo(carro()), { porMes: 1000, medido: false });
    assert.deepEqual(ritmo(null), { porMes: 1000, medido: false });
    assert.deepEqual(ritmo(carro([l("2026-12-10", 100), l("2026-12-20", 900)])), { porMes: 1000, medido: false });
    assert.deepEqual(ritmo(carro([l("2026-11-20", 1000), l("2026-12-20", 1600)])), { porMes: 609, medido: true });
    // só o último ano conta; o carro parado vale o que a pessoa disse
    assert.deepEqual(ritmo(carro([l("2024-01-01", 0), l("2026-06-20", 30000), l("2026-12-20", 36000)])), { porMes: 998, medido: true });
    assert.equal(ritmo(carro([l("2026-11-20", 1000), l("2026-12-20", 1000)])).medido, false);
  });
  it("quantos quilômetros num dia, e em que dia chega: entre duas leituras, pela conta das duas; fora, pelo ritmo", () => {
    const c = carro([l("2026-11-20", 40000), l("2026-12-20", 41000)]);
    assert.deepEqual([kmNoDia(c, "2026-12-05"), kmNoDia(c, "2026-12-20"), kmNoDia(c, "2026-11-20"), kmNoDia(c, "2027-01-19"), kmNoDia(c, "2026-10-21"), kmNoDia(carro(), HOJE), kmNoDia(null, HOJE)], [40500, 41000, 40000, 42000, 39000, null, null]);
    assert.equal(kmNoDia(carro([l("2026-12-20", 10)]), "2026-01-01"), 0);
    assert.deepEqual([diaDosKm(c, 40500), diaDosKm(c, 42000), diaDosKm(c, 40000), diaDosKm(c, 30000), diaDosKm(carro(), 1)], ["2026-12-05", "2027-01-19", "2026-11-20", "2026-11-20", null]);
    assert.equal(diaDosKm(carro([l(HOJE, 0)], { por_mes: 1 }), 100000), "2036-12-17", "no máximo dez anos adiante");
    assert.deepEqual([idadeDaLeitura(c, "2026-12-25"), idadeDaLeitura(carro(), HOJE)], [5, null]);
  });
  it("a próxima vez: o que vier primeiro, quantos faltam; sem o carro ou sem leitura, só o tempo", () => {
    const c = carro([l("2026-11-20", 44000), l("2026-12-20", 46000)]);
    const conta = (k, cs = [c]) => proximaVez(k, cs, { tempo: "2027-06-20", hoje: HOJE });
    assert.deepEqual(conta(OLEO), { dia: "2027-02-18", por: "km", tempo: "2027-06-20", km: "2027-02-18", limite: 50000, falta: 4000 });
    assert.deepEqual([conta({ ...OLEO, km: 50000 }).por, conta({ ...OLEO, km: 50000 }).dia], ["tempo", "2027-06-20"]);
    assert.equal(conta({ ...OLEO, km: 5000 }).falta, -1000);
    for (const x of [conta(OLEO, []), conta({ ...OLEO, kmFeita: null }), conta({ ...OLEO, km: 0 })]) assert.deepEqual(x, { dia: "2027-06-20", por: "tempo", tempo: "2027-06-20", km: null });
    assert.deepEqual(conta(OLEO, [carro()]), { dia: "2027-06-20", por: "tempo", tempo: "2027-06-20", km: null, limite: 50000 });
    assert.deepEqual([peloTempo(OLEO, "2027-01-01"), peloTempo({ ...OLEO, history: [] }, "2027-01-01T00:00:00"), peloTempo(OLEO, "2027-01-01", "2027-01-01@2028-06-20")], ["2027-06-20", "2027-01-01", "2028-06-20"]);
  });
  it("para onde a manutenção vai: o app muda o dia que ele pôs; o que a pessoa escolheu fica", () => {
    const c = [carro([l("2026-11-20", 44000), l("2026-12-20", 46000)])]; // chega em 18/2/2027
    const onde = (comeca, posto, k = OLEO, cs = c) => ondePor(k, cs, comeca, posto, HOJE);
    assert.deepEqual(onde("2027-06-20", ""), { dia: "2027-02-18", posto: "2027-02-18" });
    assert.deepEqual(onde("2027-06-20", "2027-06-20"), { dia: "2027-02-18", posto: "2027-02-18" });
    assert.deepEqual(onde("2027-02-16", "2027-02-16"), { dia: null, posto: "2027-02-16" }, "dois dias de diferença não mexem no calendário");
    assert.deepEqual(onde("2027-03-10", "2027-02-18"), { dia: null, posto: "mao|2027-03-10" });
    assert.deepEqual(onde("2027-03-10", "mao|2027-03-10"), { dia: null, posto: "mao|2027-03-10" });
    assert.deepEqual(onde("2027-06-20", "2027-06-20@2027-06-20"), { dia: "2027-02-18", posto: "2027-02-18@2027-06-20" });
    // a que nunca foi feita guarda o dia pelo tempo, para poder voltar a ele
    const nunca = { ...OLEO, history: [] };
    assert.deepEqual(onde("2027-06-20", "2027-06-20", nunca), { dia: "2027-02-18", posto: "2027-02-18@2027-06-20" });
    assert.deepEqual(ondePor({ ...nunca, km: 60000 }, c, "2027-02-18", "2027-02-18@2027-06-20", HOJE), { dia: "2027-06-20", posto: "2027-06-20@2027-06-20" });
    // já passou dos quilômetros: vem para hoje, não para um dia que passou; o que já venceu fica onde está
    const passou = { ...OLEO, km: 5000 };
    assert.deepEqual(onde("2027-06-20", "", passou), { dia: HOJE, posto: HOJE });
    assert.deepEqual(onde("2026-12-21", "2026-12-21", passou), { dia: HOJE, posto: HOJE });
    assert.deepEqual(onde("2026-12-10", "2026-12-10", passou), { dia: null, posto: "2026-12-10" });
  });
  it("a leitura nova: o número não volta para trás, e o dia não passa de hoje", () => {
    const c = carro([l("2026-12-01", 45000), l("2026-12-15", 45600)]);
    assert.deepEqual(comLeitura(c, { em: HOJE, km: "45.700" }, HOJE).map((x) => x.km), [45000, 45600, 45700]);
    assert.deepEqual(comLeitura(c, { em: "2026-12-15", km: 45500, de: "carro" }, HOJE), [l("2026-12-01", 45000), l("2026-12-15", 45500, "carro")]);
    assert.throws(() => comLeitura(c, { em: HOJE, km: 45000 }, HOJE), /Em 15\/12\/2026 o painel marcava 45\.600\u00a0km\. Confira o número\./);
    assert.throws(() => comLeitura(c, { em: "2026-12-10", km: 46000 }, HOJE), /Em 15\/12\/2026 o painel marcava/);
    for (const em of ["2026-12-21", "20/12", "2026-02-30", undefined]) assert.throws(() => comLeitura(c, { em, km: 46000 }, HOJE), /não pode ser depois de hoje/);
    for (const km of ["", "muito", null]) assert.throws(() => comLeitura(c, { em: HOJE, km }, HOJE), /como 45\.230/);
  });
  it("o hodômetro do Home Assistant: em quilômetros, milhas ou metros, e só o total", () => {
    const st = (entity_id, state, un, friendly_name) => ({ entity_id, state, attributes: { unit_of_measurement: un, friendly_name } });
    assert.deepEqual([kmDoEstado(st("sensor.a", "18250.4", "km")), kmDoEstado(st("sensor.a", "1000", "mi")), kmDoEstado(st("sensor.a", "9000", "m")), kmDoEstado(st("sensor.a", "unknown", "km")), kmDoEstado(st("sensor.a", "5", "L")), kmDoEstado(st("sensor.a", "0", "km")), kmDoEstado(null), kmDoEstado({ state: "1" })], [18250, 1609, 9, null, null, null, null, null]);
    const r = hodometros([st("sensor.solaris_odometer", "18250", "km", "Solaris Odometer"), st("sensor.solaris_range", "300", "km", "Solaris Range"), st("light.odometer", "on", "km"), st("sensor.x", "90000", "km", "Hodômetro da Ana"), st("sensor.y_mileage", "unavailable", "km"), st("input_number.mileage", "12", "km")]);
    assert.deepEqual(r, [{ id: "sensor.x", nome: "Hodômetro da Ana", km: 90000 }, { id: "input_number.mileage", nome: "input_number.mileage", km: 12 }, { id: "sensor.solaris_odometer", nome: "Solaris Odometer", km: 18250 }]);
    assert.deepEqual(hodometros(null), []);
  });
});

describe("carro: o que fica escrito no evento", () => {
  const k = { kind: "manutencao", every: { n: 1, unit: "anos" }, warn: 7, history: ["2026-06-20"], points: 0, rooms: [], equips: [], km: 10000, carro: "Carro da Ana", kmFeita: 40000, notes: "Óleo 5W30" };
  it("os quilômetros vão e voltam, nas últimas linhas; sem eles, nada muda", () => {
    const d = buildDescription(k);
    assert.match(d, /Quilômetros: 10\.000 km\nCarro: Carro da Ana\nFeita com: 40\.000 km/);
    const v = parseKind(d);
    assert.deepEqual([v.km, v.carro, v.kmFeita, v.notes], [10000, "Carro da Ana", 40000, "Óleo 5W30"]);
    assert.equal(buildDescription(v), d);
    const sem = parseKind(buildDescription({ ...k, km: 0 }));
    assert.deepEqual([sem.km, sem.carro], [undefined, undefined]);
    assert.equal(parseKind(buildDescription({ ...k, kmFeita: null })).kmFeita, null);
    assert.deepEqual([cadaLabel(k), cadaLabel({ every: { n: 6, unit: "meses" } })], ["1 ano ou 10.000\u00a0km", "6 meses"]);
  });
  it("«Carro: …» de uma observação de antes continua uma observação", () => {
    const d = buildDescription({ ...k, km: 0, notes: "Carro: levar na oficina\nQuilômetros: ver no painel" });
    assert.equal(parseKind(d).notes, "Carro: levar na oficina\nQuilômetros: ver no painel");
    assert.equal(parseKind(d).km, undefined);
  });
  it("o Feito guarda com quantos quilômetros", () => {
    const e = maintDone({ summary: "Óleo", start: "2026-12-20", end: "2026-12-21" }, { ...k, kmFeita: 49000 }, new Date(2026, 11, 20));
    assert.equal(parseKind(e.description).kmFeita, 49000);
    assert.deepEqual(parseKind(e.description).history, ["2026-12-20", "2026-06-20"]);
  });
});

/** Uma casa de mentira: um calendário com as manutenções, que deixa mudar. */
function casa({ carros = [carro([l("2026-11-20", 44000), l("2026-12-20", 46000)])], eventos = [{ uid: "oleo", start: "2027-06-20", k: OLEO }], on = true, features = 7, estados = [] } = {}) {
  const evs = eventos.map(({ uid, start, k, rrule }) => ({ uid, summary: uid === "oleo" ? "Troca de óleo" : uid, start, end: start, description: buildDescription(k), ...(rrule ? { rrule } : {}) }));
  const c = { salvou: 0, mudou: 0, evs, log: makeLog() };
  c.store = { data: { app: { carros_on: on }, carros: limpaCarros(carros), carros_dia: {} }, save: () => c.salvou++ };
  c.home = {
    trocas: {}, quieto: false,
    features: () => features,
    occurrences: () => evs.map((raw) => ({ cal: "calendar.casa", raw, k: parseKind(raw.description) })),
    moveRaw: async (cal, raw, event) => {
      if (c.falha) throw new Error(c.falha);
      Object.assign(raw, event);
    },
    refreshCalendar() {}, changed: () => c.mudou++,
  };
  c.estados = estados;
  c.ha = { send: async () => c.estados };
  c.carros = new Carros({ ha: c.ha, store: c.store, log: c.log, home: c.home });
  c.oleo = () => evs.find((e) => e.uid === "oleo");
  c.posto = () => c.store.data.carros_dia["calendar.casa|oleo"];
  return c;
}

describe("carro: as leituras e o dia das manutenções", () => {
  it("anotar muda o dia da manutenção; tirar a leitura devolve", async () => {
    const c = casa({ carros: [carro([l("2026-11-20", 44000)])] });
    await c.carros.acerta(AGORA);
    assert.equal(c.oleo().start, "2027-05-22", "mil por mês, como a pessoa disse");
    const r = await c.carros.anota("c1", { km: "46.000" }, AGORA);
    assert.deepEqual(r, { leitura: l(HOJE, 46000), mudaram: [{ nome: "Troca de óleo", dia: "2027-02-18" }] });
    assert.equal(c.posto(), "2027-02-18");
    assert.deepEqual(await c.carros.tira("c1", HOJE, AGORA), l(HOJE, 46000));
    assert.equal(c.oleo().start, "2027-05-22");
    await assert.rejects(c.carros.tira("c1", HOJE, AGORA), /já não está na lista/);
    await assert.rejects(c.carros.anota("c1", { km: 10 }, AGORA), /o painel marcava 44\.000/);
    await assert.rejects(c.carros.anota("nenhum", { km: 10 }, AGORA), /Esse carro já não está na lista/);
    assert.equal(c.carros.de("c1").leituras.length, 1, "a leitura recusada não entra");
  });
  it("o dia escolhido pela pessoa fica, até o Feito", async () => {
    const c = casa();
    await c.carros.acerta(AGORA);
    assert.equal(c.oleo().start, "2027-02-18");
    c.oleo().start = "2027-04-01";
    assert.deepEqual(await c.carros.acerta(AGORA), []);
    assert.deepEqual([c.oleo().start, c.posto()], ["2027-04-01", "mao|2027-04-01"]);
    const raw = c.oleo();
    const nk = { ...parseKind(raw.description), ...c.carros.feita(parseKind(raw.description), 46100, new Date(AGORA), AGORA) };
    assert.equal(nk.kmFeita, 46100);
    const e = c.carros.leva("calendar.casa", raw, nk, maintDone(raw, nk, new Date(AGORA)), false, AGORA);
    assert.deepEqual([e.start, c.posto()], ["2027-05-12", "2027-05-12"], "10.000 km adiante chega antes de um ano");
    c.carros.desfaz("calendar.casa", "oleo");
    assert.equal(c.posto(), "mao|2027-04-01", "o Desfazer devolve o que era");
    c.carros.desfaz("calendar.casa", "oleo");
    assert.equal(c.posto(), "mao|2027-04-01");
  });
  it("vista pela primeira vez, guarda o dia: mudar antes da primeira conta também é escolha da pessoa", async () => {
    const c = casa();
    c.carros.viu({ cal: "calendar.casa", uid: "oleo", start: "2027-06-20T00:00:00" });
    c.carros.viu({ cal: "calendar.casa", uid: "oleo", start: "2027-07-20" });
    assert.equal(c.posto(), "2027-06-20");
    c.oleo().start = "2027-03-30";
    await c.carros.acerta(AGORA);
    assert.equal(c.oleo().start, "2027-03-30");
    const off = casa({ on: false });
    off.carros.viu({ cal: "calendar.casa", uid: "oleo", start: "2027-06-20" });
    assert.deepEqual(off.store.data.carros_dia, {});
  });
  it("pular: os quilômetros contam de novo de hoje, e o tempo não volta para a última vez", async () => {
    const c = casa({ carros: [carro([l("2026-11-20", 44000), l(HOJE, 44500)])] });
    const raw = c.oleo();
    const nk = { ...OLEO, ...c.carros.feita(OLEO, null, new Date(AGORA), AGORA) };
    assert.equal(nk.kmFeita, 44500);
    const e = c.carros.leva("calendar.casa", raw, nk, { ...raw, start: "2028-01-10", description: buildDescription(nk) }, true, AGORA);
    assert.deepEqual([e.start, c.posto()], ["2028-01-10", "2028-01-10@2028-01-10"]);
    Object.assign(raw, e);
    assert.deepEqual(await c.carros.acerta(AGORA), [], "fica onde o Pular pôs, não um ano depois da última vez");
    assert.equal(c.carros.conta(parseKind(raw.description), { cal: "calendar.casa", uid: "oleo", start: raw.start }, AGORA).tempo, "2028-01-10");
  });
  it("o calendário que demora a contar que o evento mudou não vira escolha da pessoa", async () => {
    const c = casa({ carros: [carro([l("2026-11-20", 44000)])] });
    await c.carros.acerta(AGORA);
    const conta = c.home.occurrences;
    let velho = null; // o calendário conta o dia de antes por uns instantes
    c.home.occurrences = () => velho || conta();
    const muda = c.home.moveRaw;
    c.home.moveRaw = async (cal, raw, event) => {
      velho = conta().map((o) => ({ ...o, raw: { ...o.raw } }));
      await muda(cal, evs(raw.uid), event);
      setTimeout(() => (velho = null), 150);
    };
    const evs = (uid) => c.evs.find((e) => e.uid === uid);
    await c.carros.anota("c1", { km: 46000 }, AGORA);
    assert.deepEqual([c.oleo().start, c.posto(), velho], ["2027-02-18", "2027-02-18", null], "a resposta espera o calendário");
    c.carros.movi.set("calendar.casa|oleo", { era: "2027-02-18", em: Date.now() });
    assert.deepEqual(await c.carros.acerta(AGORA), [], "enquanto ele não conta, nada muda");
    c.carros.movi.clear();
    await c.carros.tira("c1", HOJE, AGORA);
    assert.equal(c.oleo().start, "2027-05-22");
  });
  it("sem o carro ou desligado: só o tempo; o Feito não inventa quilômetros", () => {
    const sem = casa({ carros: [] });
    assert.deepEqual(sem.carros.feita(OLEO, 50000, new Date(AGORA), AGORA), { kmFeita: null });
    assert.deepEqual(sem.carros.feita({ kind: "manutencao" }, 5, new Date(AGORA)), {});
    const off = casa({ on: false });
    assert.deepEqual(off.carros.feita(OLEO, 99000, new Date(AGORA), AGORA), { kmFeita: 46000 });
    assert.equal(off.carros.de("c1").leituras.length, 2, "desligado, o número não vira leitura");
    const e = { start: "2027-12-20" };
    assert.equal(off.carros.leva("c", {}, OLEO, e), e);
    assert.deepEqual([off.carros.proxima(OLEO, "2027-12-20", AGORA), off.carros.indice([]), off.carros.publico([])], ["2027-12-20", null, []]);
  });
  it("uma que se repete no calendário, a de um calendário que não deixa e a que falhou ficam onde estão", async () => {
    const c = casa({ eventos: [{ uid: "serie", start: "2027-06-20", k: OLEO, rrule: "FREQ=YEARLY" }, { uid: "calha", start: "2027-06-20", k: { ...OLEO, km: 0 } }] });
    assert.deepEqual(await c.carros.acerta(AGORA), []);
    assert.deepEqual(await casa({ features: 1 }).carros.acerta(AGORA), []);
    const f = casa();
    f.falha = "sem rede";
    assert.deepEqual(await f.carros.acerta(AGORA), []);
    assert.equal(f.posto(), undefined);
    f.falha = "";
    assert.equal((await f.carros.acerta(AGORA)).length, 1);
    const q = casa();
    q.home.trocas.pendente = true;
    assert.deepEqual([await q.carros.acerta(AGORA), await casa({ on: false }).carros.acerta(AGORA)], [[], []]);
  });
  it("o cadastro: novo com os quilômetros de hoje, o nome repetido, o nome trocado, apagar e desfazer", async () => {
    const c = casa({ carros: [] });
    const a = await c.carros.salva({ nome: " Carro  da Ana ", km: "45.230", por_mes: 1500 }, AGORA);
    assert.deepEqual({ ...a, id: "x" }, { id: "x", nome: "Carro da Ana", sensor: "", por_mes: 1500, leituras: [l(HOJE, 45230)] });
    await assert.rejects(c.carros.salva({ nome: "carro da ana" }, AGORA), /Já existe um carro com o nome Carro da Ana/);
    await assert.rejects(c.carros.salva({ nome: "  " }, AGORA), /Escreva o nome do carro/);
    await assert.rejects(c.carros.salva(null, AGORA), /Escreva o nome/);
    await assert.rejects(c.carros.salva({ nome: "Solaris", km: "muitos" }, AGORA), /Escreva só o número/);
    assert.equal(c.carros.todos.length, 1);
    const b = await c.carros.salva({ id: a.id, nome: "Solaris" }, AGORA);
    assert.deepEqual([b.nome, b.antes, b.por_mes, b.leituras.length], ["Solaris", ["Carro da Ana"], 1500, 1]);
    assert.equal(acharCarro(c.carros.todos, "Carro da Ana").id, a.id, "as manutenções escritas com o nome de antes continuam dele");
    for (let i = 0; i < 7; i++) await c.carros.salva({ nome: `Carro ${i}` }, AGORA);
    await assert.rejects(c.carros.salva({ nome: "Mais um" }, AGORA), /Cabem até 8 carros/);
    assert.equal(c.carros.apaga(a.id).nome, "Solaris");
    assert.equal(c.carros.todos.length, 7);
    assert.equal(c.carros.volta(a.id).nome, "Solaris");
    assert.equal(c.carros.todos[0].nome, "Solaris", "volta para o lugar dele");
    assert.throws(() => c.carros.volta(a.id), /Não dá mais para desfazer/);
  });
  it("1.254.0: os que saíram ficam guardados por 30 dias, mais de um, com as leituras, e voltam em qualquer ordem", async () => {
    const c = casa({ carros: [carro([l("2026-12-20", 46000)]), carro([l("2026-11-01", 9000)], { id: "c2", nome: "Solaris" }), carro([], { id: "c3", nome: "Carro do Beto" })] });
    c.carros.apaga("c1", AGORA - 29 * DIA);
    c.carros.apaga("c2", AGORA);
    assert.deepEqual(c.carros.todos.map((x) => x.id), ["c3"]);
    assert.deepEqual(c.carros.saidos(AGORA).map((x) => [x.id, x.saiu, x.pos, x.leituras.length]), [["c1", new Date(AGORA - 29 * DIA).toISOString(), 0, 1], ["c2", new Date(AGORA).toISOString(), 0, 1]]);
    // o app reinicia: vem tudo do arquivo
    c.store.data = { ...c.store.data, carros_saidos: limpaSaidos(JSON.parse(JSON.stringify(c.store.data.carros_saidos)), AGORA) };
    const volta = new Carros({ ha: c.ha, store: c.store, log: c.log, home: c.home });
    assert.deepEqual(volta.volta("c1", AGORA), carro([l("2026-12-20", 46000)]), "como era, sem o que é da lixeira");
    assert.deepEqual([volta.todos.map((x) => x.id), volta.saidos(AGORA).map((x) => x.id)], [["c1", "c3"], ["c2"]]);
    // outro ficou com o nome dele; e a lista cheia
    await volta.salva({ nome: "Solaris" }, AGORA);
    assert.throws(() => volta.volta("c2", AGORA), /Já existe um carro com o nome Solaris/);
    volta.apaga(volta.todos.at(-1).id, AGORA);
    for (let i = 0; i < 6; i++) await volta.salva({ nome: `Carro ${i}` }, AGORA);
    assert.throws(() => volta.volta("c2", AGORA), /Cabem até 8 carros/);
    assert.equal(volta.saidos(AGORA).length, 2, "nenhum se perde quando não volta");
    // depois de 30 dias, o tique da hora limpa
    assert.throws(() => volta.volta("c2", AGORA + 31 * DIA), /Não dá mais para desfazer/);
    const salvou = c.salvou;
    await volta.tick(AGORA + 31 * DIA);
    assert.deepEqual([c.store.data.carros_saidos, c.salvou > salvou], [[], true]);
  });
  it("1.254.0: do que está gravado, só o que é carro, saiu há menos de 30 dias e uma vez cada", () => {
    const em = (n) => new Date(AGORA - n * DIA).toISOString();
    const lista = [null, "x", { ...carro(), saiu: "ontem" }, { ...carro(), saiu: em(31) }, { ...carro(), saiu: em(3), pos: 2 }, { ...carro([l("2026-12-01", 5)]), saiu: em(1), pos: 99 }, { id: "a b", nome: "X", saiu: em(1) }];
    assert.deepEqual(limpaSaidos(lista, AGORA), [{ ...carro([l("2026-12-01", 5)]), saiu: em(1), pos: 8 }]);
    assert.deepEqual(limpaSaidos({ a: 1 }), []);
    assert.equal(limpaSaidos(Array.from({ length: 30 }, (_, i) => ({ ...carro(), id: `x${i}`, saiu: em(1) })), AGORA).length, 20);
  });
  it("o carro ligado ao Home Assistant: uma leitura por dia, sem repetir o número parado", async () => {
    const st = (km) => [{ entity_id: "sensor.solaris_odometer", state: String(km), attributes: { unit_of_measurement: "km", friendly_name: "Solaris Odometer" } }];
    const c = casa({ carros: [], estados: st(18250) });
    assert.deepEqual(await c.carros.sensores(), [{ id: "sensor.solaris_odometer", nome: "Solaris Odometer", km: 18250 }]);
    const s = await c.carros.salva({ nome: "Solaris", sensor: "sensor.solaris_odometer" }, AGORA);
    assert.deepEqual(s.leituras, [l(HOJE, 18250, "carro")]);
    c.estados = st(18300);
    await c.carros.tick(AGORA + 60000);
    assert.equal(c.carros.todos[0].leituras.at(-1).km, 18250, "de hora em hora");
    await c.carros.tick(AGORA + 2 * 3600000);
    assert.deepEqual(c.carros.todos[0].leituras, [l(HOJE, 18300, "carro")], "a do dia fica com o último número");
    await c.carros.tick(AGORA + DIA);
    assert.equal(c.carros.todos[0].leituras.length, 1, "parado, não repete");
    await c.carros.tick(AGORA + 31 * DIA);
    assert.equal(c.carros.todos[0].leituras.length, 2, "um mês parado também é uma leitura");
    c.estados = st(20);
    await c.carros.tick(AGORA + 33 * DIA);
    assert.equal(c.carros.todos[0].leituras.length, 2, "o sensor que voltou para trás não entra");
    c.estados = null;
    await c.carros.tick(AGORA + 34 * DIA);
    assert.equal(c.carros.todos[0].leituras.length, 2);
    c.ha.send = async () => { throw new Error("sem rede"); };
    assert.equal((await c.carros.salva({ id: s.id, nome: "Solaris", sensor: "sensor.solaris_odometer" }, AGORA + 40 * DIA)).nome, "Solaris");
    const off = casa({ on: false });
    await off.carros.tick(AGORA);
    assert.equal(off.salvou, 0);
  });
  it("o que a tela e os outros apps recebem", () => {
    const c = casa({ carros: [carro([l("2026-10-20", 44000), l("2026-11-10", 45000)], { antes: ["Velho"] }), { id: "c2", nome: "Solaris" }] });
    const m = [{ summary: "Troca de óleo", due: "2027-02-18", carro: "Carro da Ana", every: { n: 1, unit: "anos" }, km: 10000, limite: 50000, por: "km" }, { summary: "Calha", due: "2027-01-01", every: { n: 6, unit: "meses" } }];
    const [a, b] = c.carros.indice(m, AGORA);
    assert.deepEqual([a.km, a.em, a.medido, a.pede, b.km, b.pede], [45000, "2026-11-10", true, true, null, false]);
    assert.equal(c.carros.indice([{ ...m[0], carro: "Solaris" }], AGORA)[1].pede, true, "sem leitura nenhuma também pede");
    const [p, q] = c.carros.publico(m);
    assert.deepEqual([p.nomes, p.km, p.em, p.manutencoes], [["Carro da Ana", "Velho"], 45000, "2026-11-10", [{ nome: "Troca de óleo", data: "2027-02-18", por: "km", cada_km: 10000, limite_km: 50000, cada: "1 ano ou 10.000\u00a0km" }]]);
    assert.deepEqual([q.km, q.manutencoes], [null, []]);
  });
});
