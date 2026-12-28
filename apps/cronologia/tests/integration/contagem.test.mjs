// Integração: os dias que faltam contra o Home Assistant simulado: o Contar os dias num compromisso, o compromisso que muda de dia e de nome, um que
// se repete (só aquela vez) e o apagado. Tudo inventado.
import { startStack, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const CAL = "calendar.pessoal";
let stack;
let c;
let h;
const praia = (n, nome = "Viagem para a praia") => ({ summary: nome, start: day(n), end: day(n + 5) });
const naAgenda = async (nome) => (await c.call("cronologia/events/list", { entity_id: CAL, start: `${day(0)}T00:00:00-03:00`, end: `${day(60)}T00:00:00-03:00` })).events.filter((e) => e.summary === nome);

before(async () => {
  stack = await startStack();
  c = await stack.client();
  h = await stack.home(c);
});
after(async () => {
  if (stack) await stack.stop();
});

describe("os dias que faltam", () => {
  let k;
  it("desligado, recusa; ligado, conta, e a figura vem do nome", async () => {
    await c.call("calendar/event/create", { entity_id: CAL, event: praia(12) });
    const [raw] = await naAgenda("Viagem para a praia");
    const pedido = { entity_id: CAL, uid: raw.uid, figura: "", antes: { summary: raw.summary, start: raw.start, description: "" } };
    await assert.rejects(c.call("cronologia/contagem/por", pedido), { code: "contagem_off" });
    await c.call("cronologia/prefs/set_app", { prefs: { contagem_on: true } });
    ({ chave: k } = await c.call("cronologia/contagem/por", pedido));
    assert.equal(k, `${CAL}|${raw.uid}`);
    const ix = await h.wait((x) => x.contagens && x.contagens.length === 1, "a contagem");
    assert.deepEqual(ix.contagens[0], { chave: k, cal: CAL, nome: "Viagem para a praia", data: day(12), figura: "praia" });
    await assert.rejects(c.call("cronologia/contagem/por", { ...pedido, uid: "" }), { code: "invalid_format" });
  });
  it("muda de dia e de nome: a contagem muda junto", async () => {
    await c.call("calendar/event/update", { entity_id: CAL, uid: k.split("|")[1], event: praia(20, "Praia, enfim") });
    const ix = await h.wait((x) => x.contagens[0] && x.contagens[0].data === day(20), "o dia novo");
    assert.equal(ix.contagens[0].nome, "Praia, enfim");
  });
  it("um que se repete: só aquela vez", async () => {
    await c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Jogo do time", start: day(3), end: day(4), rrule: "FREQ=WEEKLY" } });
    const [, segunda] = await naAgenda("Jogo do time");
    await c.call("cronologia/contagem/por", { entity_id: CAL, uid: segunda.uid, recurrence_id: segunda.recurrence_id, figura: "jogo", antes: { summary: segunda.summary, start: segunda.start } });
    const ix = await h.wait((x) => x.contagens.length === 2, "as duas");
    assert.deepEqual(ix.contagens.map((x) => [x.nome, x.data, x.figura]), [["Jogo do time", day(10), "jogo"], ["Praia, enfim", day(20), "praia"]]);
    await c.call("cronologia/contagem/tirar", { chave: ix.contagens[0].chave });
    await h.wait((x) => x.contagens.length === 1, "uma só");
    await assert.rejects(c.call("cronologia/contagem/tirar", { chave: "x" }), { code: "not_found" });
  });
  it("apagado, sai", async () => {
    await c.call("calendar/event/delete", { entity_id: CAL, uid: k.split("|")[1] });
    await h.wait((x) => !x.contagens.length, "nenhuma");
  });
});
