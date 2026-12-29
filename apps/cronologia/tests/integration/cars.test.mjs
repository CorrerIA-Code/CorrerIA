// Integração: o carro pelos quilômetros contra o Home Assistant simulado: o carro que lê o painel sozinho, a leitura digitada que muda o dia da
// manutenção no calendário, o Feito com os quilômetros, o Desfazer, o Pular e o que vai para o InventarIA.
import fs from "node:fs";
import path from "node:path";
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const CAL = "calendar.casa";
let stack;
let c;
let h;
let ana;
const espera = (fn, what) => waitFor(fn, { what, timeout: 20000 });
const oleo = async () => {
  const { events } = await c.call("cronologia/events/list", { entity_id: CAL, start: `${day(-5)}T00:00:00-03:00`, end: `${day(380)}T00:00:00-03:00` });
  return events.find((e) => e.summary === "Troca de óleo");
};

before(async () => {
  stack = await startStack({ fakeEnv: { FAKE_CARRO: "1" }, data: { app: {}, carros: [{ id: "ana", nome: "Carro da Ana", por_mes: 1000, leituras: [{ em: day(-100), km: 40000 }, { em: day(-40), km: 44000 }] }] } });
  c = await stack.client();
  h = await stack.home(c);
});
after(async () => {
  if (stack) await stack.stop();
});

describe("o carro pelos quilômetros", () => {
  it("desligado, nada na tela; ligado, os carros chegam", async () => {
    assert.equal(h.home ? h.home.carros : null, null);
    await c.call("cronologia/prefs/set_app", { prefs: { carros_on: true } });
    const x = await h.wait((y) => y.carros && y.carros.length === 1, "os carros");
    ana = x.carros[0];
    assert.deepEqual([ana.nome, ana.km, ana.medido], ["Carro da Ana", 44000, true]);
  });
  it("a leitura muda o dia da manutenção, e tirar a leitura devolve", async () => {
    await c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Troca de óleo", start: day(265), end: day(266), description: `#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nFeito em: ${day(-100).split("-").reverse().join("/")}\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: 40.000 km` } });
    await h.wait((y) => (y.maint || []).some((m) => m.summary === "Troca de óleo" && m.por === "km"), "a manutenção");
    const r = await c.call("cronologia/carros/anota", { carro: "ana", km: "49.500", em: day(0) });
    assert.deepEqual([r.leitura.km, r.mudaram.map((m) => m.nome)], [49500, ["Troca de óleo"]]);
    const perto = (await oleo()).start;
    assert.ok(perto > day(0) && perto < day(15), perto);
    await assert.rejects(c.call("cronologia/carros/anota", { carro: "ana", km: 5, em: day(0) }), /o painel marcava 44\.000/);
    assert.equal((await c.call("cronologia/carros/tira", { carro: "ana", em: day(0) })).leitura.km, 49500);
    const longe = (await oleo()).start;
    assert.ok(longe > day(30), longe);
    await c.call("cronologia/carros/anota", { carro: "ana", km: 49500, em: day(0) });
  });
  it("o Feito guarda os quilômetros e marca a próxima por eles; o Desfazer devolve; o Pular conta de hoje", async () => {
    const e = await oleo();
    const r = await c.call("cronologia/maint/done", { entity_id: CAL, uid: e.uid, km: 49900 });
    assert.ok(r.next > day(60) && r.next < day(300), r.next);
    let agora = await oleo();
    assert.match(agora.description, /Feita com: 49\.900 km/);
    assert.equal(agora.start, r.next);
    await c.call("cronologia/maint/undo", { entity_id: CAL, uid: agora.uid });
    agora = await oleo();
    assert.deepEqual([agora.start, /Feita com: 40\.000 km/.test(agora.description)], [e.start, true]);
    const p = await c.call("cronologia/maint/skip", { entity_id: CAL, uid: agora.uid });
    assert.ok(p.next > day(60) && p.next < day(300), p.next);
    assert.match((await oleo()).description, /Feita com: 49\.900 km/);
  });
  it("o carro ligado ao Home Assistant lê o painel; apagar e desfazer; o InventarIA recebe tudo", async () => {
    assert.deepEqual((await c.call("cronologia/carros/sensores")).sensores, [{ id: "sensor.solaris_odometer", nome: "Solaris Odometer", km: 18250 }]);
    const { carro } = await c.call("cronologia/carros/salva", { carro: { nome: "Solaris", sensor: "sensor.solaris_odometer" } });
    assert.equal(carro.leituras[0].km, 18250);
    assert.equal((await c.call("cronologia/carros/apaga", { carro: carro.id })).carro.nome, "Solaris");
    assert.equal((await c.call("cronologia/carros/volta", { carro: carro.id })).carro.nome, "Solaris");
    const arq = path.join(stack.dirs.share, "cronologia", "integracao.json");
    const pub = await espera(() => {
      const x = JSON.parse(fs.readFileSync(arq, "utf8")).carros || [];
      return x.length === 2 && x[0].manutencoes.length && x;
    }, "os carros no integracao.json");
    assert.deepEqual([pub[0].nome, pub[0].km, pub[0].manutencoes[0].nome, pub[0].manutencoes[0].cada], ["Carro da Ana", 49900, "Troca de óleo", "1 ano ou 10.000\u00a0km"]);
    await c.call("cronologia/prefs/set_app", { prefs: { carros_on: null } });
    await espera(() => !(JSON.parse(fs.readFileSync(arq, "utf8")).carros || []).length, "desligado, nada vai");
  });
});
