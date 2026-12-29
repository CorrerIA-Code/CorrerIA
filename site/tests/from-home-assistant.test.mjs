// Trazer as listas e as agendas do Home Assistant para o site: o que veio, os que se repetem (com uma vez tirada e outra mudada) e o que não coube.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { montar } from "../app/lib/apps.js";
import { Casa } from "../app/lib/house.js";
import { DoHomeAssistant, compromissosDe, itensDe } from "../app/lib/from-home-assistant.js";
import { Ponte } from "../app/lib/bridge.js";
import { TOKEN, ligarHA } from "./_ha.mjs";

process.env.TZ = "America/Sao_Paulo";
const ATE = Date.UTC(2027, 5, 1);
const vez = (dia, mais = {}) => ({ start: { dateTime: `${dia}T19:00:00-03:00` }, end: { dateTime: `${dia}T20:00:00-03:00` }, summary: "Natação", description: null, location: "Clube", uid: "u1", recurrence_id: `${dia.replaceAll("-", "")}T190000`, rrule: "FREQ=WEEKLY;COUNT=5", ...mais });

test("os itens da lista vêm com o código, o prazo e a situação de lá", () => {
  assert.deepEqual(itensDe([{ uid: "a", summary: " Pão ", status: "needs_action" }, { uid: "b", summary: "Conta", status: "completed", due: "2026-12-30", description: "R$ 10" }, { uid: "c", summary: "Dentista", due: "2026-12-30T17:00:00+00:00", status: "x" }, { uid: "d", summary: "" }, null]), [
    { uid: "a", summary: "Pão", status: "needs_action" }, { uid: "b", summary: "Conta", status: "completed", due: "2026-12-30", description: "R$ 10" }, { uid: "c", summary: "Dentista", status: "needs_action", due: "2026-12-30T14:00:00" }]);
  assert.match(itensDe([{ summary: "Sem código" }])[0].uid, /^[0-9a-f-]{36}$/);
});

test("o compromisso que se repete volta a ser um só, com a vez tirada e a mudada", () => {
  const l = [vez("2027-01-04"), vez("2027-01-11", { start: { dateTime: "2027-01-12T18:00:00-03:00" }, end: { dateTime: "2027-01-12T19:00:00-03:00" }, rrule: null }), vez("2027-01-25", { summary: "Natação (prova)" }), vez("2027-02-01")];
  assert.deepEqual(compromissosDe(l, ATE), { u1: { inicio: "2027-01-04T19:00:00", fim: "2027-01-04T20:00:00", summary: "Natação", location: "Clube", rrule: "FREQ=WEEKLY;COUNT=5", fora: ["20270118T190000"],
    mudadas: { "20270111T190000": { inicio: "2027-01-12T18:00:00", fim: "2027-01-12T19:00:00", summary: "Natação", location: "Clube" }, "20270125T190000": { inicio: "2027-01-25T19:00:00", fim: "2027-01-25T20:00:00", summary: "Natação (prova)", location: "Clube" } } } });
  // o dia inteiro, e a chave na hora de Londres
  const dia = (d) => ({ start: { date: d }, end: { date: d.replace(/\d\d$/, (x) => String(Number(x) + 1).padStart(2, "0")) }, summary: "Lixo", uid: "u2", recurrence_id: d.replaceAll("-", ""), rrule: "FREQ=DAILY;UNTIL=20270106" });
  assert.deepEqual(compromissosDe([dia("2027-01-05"), dia("2027-01-06")], ATE), { u2: { inicio: "2027-01-05", fim: "2027-01-06", summary: "Lixo", rrule: "FREQ=DAILY;UNTIL=20270106" } });
  assert.deepEqual(Object.values(compromissosDe([vez("2027-01-04", { recurrence_id: "20270104T220000Z", rrule: "FREQ=DAILY;COUNT=1" })], ATE)).map((e) => [e.inicio, e.fora, e.mudadas]), [["2027-01-04T19:00:00", undefined, undefined]]);
});

test("o que a regra não explica vem vez por vez, e o que não dá para ler fica de fora", () => {
  const solto = (dia, mais) => compromissosDe([vez(dia), vez("2027-01-06", mais)], ATE);
  for (const mais of [{}, { rrule: "FREQ=SECONDLY" }, { recurrence_id: "abc" }]) assert.deepEqual(Object.keys(solto("2027-01-04", mais)), ["u1", "u1-20270106T190000"]);
  assert.deepEqual(Object.keys(compromissosDe([vez("2027-01-04", { rrule: "FREQ=SECONDLY" }), vez("2027-01-11", { rrule: "FREQ=SECONDLY" })], ATE)), ["u1", "u1-20270111T190000"]);
  const todasMudadas = compromissosDe([vez("2027-01-04", { recurrence_id: "20270103T190000" })], ATE);
  assert.equal(todasMudadas.u1.rrule, undefined);
  assert.deepEqual(compromissosDe([{ uid: "x", start: { date: "nada" } }, null, { uid: "y", start: "2027-01-04", end: "2027-01-05" }], ATE), { y: { inicio: "2027-01-04", fim: "2027-01-05", summary: "Sem nome" } });
  assert.equal(Object.keys(compromissosDe([{ start: "2027-01-04", end: "2027-01-05", summary: "A" }, { start: "2027-01-04", end: "2027-01-05", summary: "B" }], ATE)).length, 2);
});

async function abrir(t, base) {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "doha-")), ha = await ligarHA(), registro = [];
  const casa = new Casa(pasta, { modo: () => ponte.modo() }), ponte = new Ponte({ ha: ha.url, token: TOKEN, base, chave: "chave-de-teste-com-mais-de-24", apps: montar({ segredo: "s" }), casa, log: () => {} });
  t.after(() => (casa.fechar(), ponte.ligar("", ""), ponte.servidor.close(), ha.fechar(), fs.rmSync(pasta, { recursive: true, force: true })));
  ha.estados.push({ entity_id: "todo.compras", state: "2", attributes: { friendly_name: "Compras" } }, { entity_id: "todo.reforma", state: "0", attributes: {} }, { entity_id: "calendar.familia", state: "off", attributes: { friendly_name: "Família" } }, { entity_id: "light.sala", state: "on", attributes: {} });
  ha.itens = { "todo.compras": [{ uid: "a", summary: "Pão", status: "needs_action" }] };
  ha.eventos = { "calendar.familia": [vez("2027-01-04"), vez("2027-01-11")] };
  return { pasta, ha, casa, ponte, registro, doHA: new DoHomeAssistant({ ponte, casa, agora: () => Date.UTC(2027, 0, 5), log: (...x) => registro.push(x.join(" ")) }) };
}

test("traz as escolhidas com o nome de lá, uma vez só, sem mexer no Home Assistant", async (t) => {
  const { ha, casa, ponte, doHA, registro, pasta } = await abrir(t, "site");
  casa.criar("lista", "Compras");
  assert.deepEqual(await doHA.lista(), [{ id: "calendar.familia", tipo: "agenda", nome: "Família", ja: false }, { id: "todo.compras", tipo: "lista", nome: "Compras", ja: false }, { id: "todo.reforma", tipo: "lista", nome: "reforma", ja: false }]);
  assert.deepEqual(await doHA.trazer(["todo.compras", "calendar.familia", "todo.reforma", "light.sala"]), { trazidas: ["Família", "Compras"], faltou: ["reforma"] }, "a que não veio inteira não entra");
  assert.deepEqual(casa.resumo().map((x) => [x.id, x.nome, x.quantos]), [["todo.site_compras", "Compras", 0], ["calendar.familia", "Família", 1], ["todo.compras", "Compras 2", 1]]);
  assert.equal(casa.estado("todo.compras").state, "1");
  casa.servico("update_item", "todo.compras", { item: "a", status: "completed" });
  assert.equal(casa.estado("todo.compras").state, "0", "daqui em diante, é a do site");
  assert.deepEqual(await doHA.trazer(["todo.compras"]), { trazidas: [], faltou: [] }, "a que já está não volta por cima");
  assert.ok((await doHA.lista()).find((x) => x.id === "todo.compras").ja);
  assert.throws(() => casa.receber({ id: "../x", tipo: "lista", nome: "X" }, []), /já está/);
  const url = ha.pedidos.find((p) => p.url.startsWith("/api/calendars/")).url;
  assert.match(url, /start=2017-01-.*end=2030-01-/);
  assert.ok(ha.pedidos.every((p) => p.metodo === "GET") && !ha.servicos.length);
  assert.ok(new Casa(pasta).tem("calendar.familia"), "guardada");
  // com a base no Home Assistant, a de lá é que vale
  ponte.ligar(ha.url, TOKEN, "ha");
  assert.deepEqual([casa.tem("todo.compras"), casa.tem("todo.site_compras"), doHA.pode], [false, true, false]);
  await assert.rejects(doHA.lista(), /Ligue o Home Assistant em Aparelhos da casa/);
  // ele não respondeu
  ponte.ligar("http://127.0.0.1:9", TOKEN, "site");
  await assert.rejects(doHA.lista(), /O Home Assistant não respondeu/);
  assert.ok(registro.length && !registro.join().includes(TOKEN));
});
