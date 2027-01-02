// services/points.js com o servidor de verdade por perto (o store, o placar e os recados), sem o Home Assistant: o que vai para o CronologIA.
import { it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./_helpers.mjs";
import { brand } from "../rootfs/app/shared/access.js";

const dir = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(dir, "data"), SHARE_DIR: path.join(dir, "share") });
fs.mkdirSync(process.env.DATA_DIR, { recursive: true });
fs.mkdirSync(path.join(process.env.SHARE_DIR, "cronologia"), { recursive: true });
const share = (name, data) => fs.writeFileSync(path.join(process.env.SHARE_DIR, "cronologia", name), JSON.stringify(data));
const BOARD = { ativo: true, participantes: ["Ana", "Beto"], usuarios: { "u-ana": "Ana" } };
const cronologia = (over = {}) => share("integracao.json", { app: "CronologIA", versao: "1.287.0", gravado_em: new Date().toISOString(), recados: true, placar: BOARD, ...over });
cronologia();
const { doneInAgenda, pointsDone, pointsState } = await import("../rootfs/app/services/points.js");
const { store, ha, scoreboard } = await import("../rootfs/app/services/context.js");

/** O CronologIA mudou, e o arquivo dele é lido de novo já. O que for para ele entra em sent. */
function house(over) {
  cronologia(over);
  scoreboard.cache = null;
  const sent = [];
  ha.send = async (msg) => void sent.push(msg.event_data);
  store.setAppPrefs({ points_on: true });
  return sent;
}

it("o nome comprido da tarefa vai inteiro para o Extrato do CronologIA", async () => {
  const sent = [];
  ha.send = async (msg) => void sent.push(msg);
  const summary = `Levar o carro na revisão ${"e conferir os pneus ".repeat(6)}`.trim();
  store.setAppPrefs({ points_on: true });
  store.setPoints("todo.casa", summary, 10);
  const r = await pointsDone({ entity_id: "todo.casa", uid: "u1", summary, done: true, userId: "u-ana" });
  assert.deepEqual([r.who, r.points], ["Ana", 10]);
  assert.ok(summary.length > 120);
  assert.equal(sent[0].event_data.titulo, summary);
});

it("a tarefa ou a rotina do CronologIA sem pontos, ou com os pontos desligados aqui: ninguém é perguntado, e nada vai; desfazer vai", async () => {
  const sent = house({ espelho: { "todo.casa": { "cr-1": { pontos: 0, tipo: "rotina" }, "cr-2": { pontos: 7, tipo: "rotina" } } } });
  const mark = (uid, more = {}) => pointsDone({ entity_id: "todo.casa", uid, summary: "Dar a ração", done: true, ...more });
  for (const who of [{}, { userId: "u-ana" }, { quem: "Beto" }]) assert.deepEqual(await mark("cr-1", who), { points: 0 });
  store.setAppPrefs({ points_on: false });
  for (const who of [{}, { userId: "u-ana" }, { quem: "Beto" }]) assert.deepEqual(await mark("cr-2", who), { points: 0 });
  store.setPoints("todo.casa", "Varrer", 5);
  const own = (summary) => pointsDone({ entity_id: "todo.casa", uid: "u3", summary, done: true, userId: "u-ana" });
  assert.deepEqual(await own("Varrer"), { points: 0 }, "uma tarefa daqui, com os pontos desligados");
  store.setAppPrefs({ points_on: true });
  assert.deepEqual(await own("Passar pano"), { points: 0 }, "uma tarefa daqui, sem pontos");
  assert.deepEqual(sent, []);
  await mark("cr-2", { done: false });
  assert.deepEqual(sent.map((x) => [x.acao, x.chave]), [["desfazer", "espelho|todo.casa|cr-2"]]);
});

it("o placar desligado, ou sem ninguém: os pontos não vão, e a resposta diz que é o placar", async () => {
  store.setPoints("todo.casa", "Varrer", 5);
  for (const placar of [{ ...BOARD, ativo: false }, { ...BOARD, participantes: [] }]) {
    const sent = house({ placar, espelho: { "todo.casa": { "cr-2": { pontos: 7, tipo: "rotina" } } } });
    assert.deepEqual(await pointsDone({ entity_id: "todo.casa", uid: "u2", summary: "Varrer", done: true, userId: "u-ana" }), { points: 0, reason: "placar" });
    assert.deepEqual(await pointsDone({ entity_id: "todo.casa", uid: "cr-2", summary: "Dar a ração", done: true, userId: "u-ana" }), { points: 0 });
    assert.deepEqual(sent, []);
  }
});

it("quem não está no placar é recusado, e os pontos não vão para quem tocou", async () => {
  const sent = house({ espelho: { "todo.casa": { "cr-2": { pontos: 7, tipo: "rotina" } } } });
  store.setPoints("todo.casa", "Varrer", 5);
  for (const [uid, summary] of [["u2", "Varrer"], ["cr-2", "Dar a ração"]]) await assert.rejects(pointsDone({ entity_id: "todo.casa", uid, summary, done: true, quem: "Carla", userId: "u-ana" }), { code: "invalid_format" });
  assert.deepEqual(sent, []);
});

it("a levada do CronologIA: só a que estava pendente e agora está feita avisa que foi feita", async () => {
  const sent = house({ espelho: { "todo.casa": Object.fromEntries(["cr-1", "cr-2", "cr-3"].map((uid) => [uid, { pontos: 0, tipo: "rotina" }])) } });
  const task = (uid, done) => ({ uid, summary: uid, status: done ? "completed" : "needs_action" });
  const now = [task("cr-1", true), task("cr-2", true), task("cr-3", false), task("daqui", true), task("cr-9", true)];
  doneInAgenda("todo.casa", [task("cr-1", false), task("cr-2", true), task("cr-3", false), task("daqui", false)], now);
  assert.deepEqual(sent.map((x) => [x.acao, x.chave]), [["feita", "espelho|todo.casa|cr-1"]]);
  doneInAgenda("todo.casa", null, now); // o app acabou de abrir: não se sabe quando foram feitas
  assert.equal(sent.length, 1);
});

it("o caminho para o CronologIA só vai para quem o abre", () => {
  house({ tela: "/api/hassio_ingress/abc" });
  share("acesso.json", { todos: false, quem: [brand("u-ana")] });
  assert.deepEqual(["u-ana", "u-beto", ""].map((u) => pointsState(u).placar.tela), ["/api/hassio_ingress/abc", "", ""]);
  fs.rmSync(path.join(process.env.SHARE_DIR, "cronologia", "acesso.json"));
  assert.equal(pointsState("u-beto").placar.tela, "/api/hassio_ingress/abc");
});
