// Integração: os remédios da viagem contra o Home Assistant simulado: a conta de um compromisso e dos Dias fora, o que a pessoa muda (quem vai, a
// reserva, o que foi para a mala), o que fica no índice e nos dados, e o que é recusado. Tudo inventado.
import { startStack, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const [CAL, REM] = ["calendar.pessoal", "calendar.remedios"];
let stack;
let c;
let h;
before(async () => {
  stack = await startStack();
  c = await stack.client();
  h = await stack.home(c);
});
after(async () => {
  if (stack) await stack.stop();
});

describe("os remédios da viagem", () => {
  let ref;
  const daAna = (v) => v.itens.filter((x) => x.quem === "Ana").map((x) => [x.nome, x.doses, x.qtd, x.reserva[1], x.casa]);
  it("desligado, recusa; ligado, conta as doses da agenda e o que há em casa", async () => {
    await c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Viagem para a praia", start: day(12), end: day(20) } });
    for (const hora of ["08", "20"]) await c.call("calendar/event/create", { entity_id: REM, event: { summary: "Losartana", start: `${day(1)}T${hora}:00:00`, end: `${day(1)}T${hora}:15:00`, rrule: "FREQ=DAILY", description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana" } });
    const { events } = await c.call("cronologia/events/list", { entity_id: CAL, start: `${day(0)}T00:00:00-03:00`, end: `${day(60)}T00:00:00-03:00` });
    const raw = events.find((e) => e.summary === "Viagem para a praia");
    ref = { entity_id: CAL, uid: raw.uid, antes: { summary: raw.summary, start: raw.start, end: raw.end, description: "" } };
    await assert.rejects(c.call("cronologia/mala/ver", ref), { code: "mala_off" });
    await c.call("cronologia/prefs/set_app", { prefs: { mala_on: true } });
    await c.call("cronologia/estoque/save", { nome: "Losartana", quem: "Ana", tem: 30, sai: "" });
    await h.wait((x) => (x.estoque || []).some((e) => e.nome === "Losartana") && (x.catalog || []).filter((e) => e.summary === "Losartana").length === 2, "os remédios e o estoque");
    const v = await c.call("cronologia/mala/ver", ref);
    assert.deepEqual([v.chave, v.nome, v.dias, v.ultimo], [`${CAL}|${raw.uid}`, "Viagem para a praia", 8, day(19)]);
    assert.deepEqual(daAna(v), [["Losartana", 16, 16, [4, 4], { tem: 30, antes: 22, resto: 16 }]]);
    assert.deepEqual(v.mala, { quem: null, reserva: 2, na: {} });
    for (const ruim of [{ ...ref, uid: "" }, { ...ref, entity_id: "x" }]) await assert.rejects(c.call("cronologia/mala/ver", ruim), { code: "invalid_format" });
  });
  it("guarda com a viagem, e o índice e as outras telas veem", async () => {
    await c.call("cronologia/mala/guarda", { ...ref, item: "losartana|ana", total: 20 });
    await c.call("cronologia/mala/guarda", { ...ref, quem: ["Ana"] });
    const { mala } = await c.call("cronologia/mala/guarda", { ...ref, reserva: 3 });
    const guardada = { de: day(12), ate: day(19), quem: ["Ana"], reserva: 3, na: { "losartana|ana": 20 } };
    assert.deepEqual(mala, guardada);
    const chave = `${CAL}|${ref.uid}`;
    const ix = await h.wait((x) => x.malas && x.malas[chave] && x.malas[chave].reserva === 3, "a mala no índice");
    assert.deepEqual(ix.malas, { [chave]: guardada });
    assert.deepEqual((await c.call("cronologia/mala/ver", ref)).mala.quem, ["Ana"]);
    await assert.rejects(c.call("cronologia/mala/guarda", { ...ref, reserva: 99 }), { code: "invalid_format" });
    assert.deepEqual((await c.call("cronologia/mala/guarda", { ...ref, item: "losartana|ana", total: null })).mala.na, {});
  });
  it("os Dias fora: sem eles, recusa; com eles, a conta do período", async () => {
    await assert.rejects(c.call("cronologia/mala/ver", { fora: true }), { code: "not_found" });
    await c.call("cronologia/prefs/set_app", { prefs: { away: { from: day(2), to: day(4), ferias: true } } });
    const v = await c.call("cronologia/mala/ver", { fora: true });
    assert.deepEqual([v.chave, v.nome, v.dias, daAna(v)[0].slice(0, 3)], ["fora", "Férias", 3, ["Losartana", 6, 6]]);
    await c.call("cronologia/mala/guarda", { fora: true, item: "losartana|ana", total: 10 });
    await h.wait((x) => x.malas && x.malas.fora, "a mala das férias");
  });
  it("sai no Começar do zero", async () => {
    await c.call("cronologia/data/reset", {});
    await h.wait((x) => x.malas && !Object.keys(x.malas).length, "nenhuma mala");
  });
});
