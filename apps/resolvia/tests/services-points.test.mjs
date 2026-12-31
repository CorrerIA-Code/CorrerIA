// services/points.js com o servidor de verdade por perto (o store, o placar e os recados), sem o Home Assistant: o que vai para o CronologIA.
import { it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./_helpers.mjs";

const dir = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(dir, "data"), SHARE_DIR: path.join(dir, "share") });
fs.mkdirSync(process.env.DATA_DIR, { recursive: true });
fs.mkdirSync(path.join(process.env.SHARE_DIR, "cronologia"), { recursive: true });
fs.writeFileSync(path.join(process.env.SHARE_DIR, "cronologia", "integracao.json"), JSON.stringify({ app: "CronologIA", versao: "1.287.0", gravado_em: new Date().toISOString(), recados: true, placar: { ativo: true, participantes: ["Ana", "Beto"], usuarios: { "u-ana": "Ana" } } }));
const { pointsDone } = await import("../rootfs/app/services/points.js");
const { store, ha } = await import("../rootfs/app/services/context.js");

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
