// O que a casa escolheu, como as peças do servidor leem (services/context.js): os sensores, a IA e a voz escolhidas, o que se conta no Uso da IA, o
// Gemini Notebook e o InventarIA. Sem abrir porta; uma casa inventada, sem nada configurado de fora.
import { before, beforeEach, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { openPieces } from "./_pieces.mjs";

let p;
before(async () => {
  for (const k of ["HA_REST_URL", "HA_WS_URL", "MEDIA_DIR", "MEMORIA_IA_ARQ"]) delete process.env[k];
  p = await openPieces();
});
beforeEach(() => void (p.store.data.app = {}));
/** O que fn() dá com cada conjunto de opções. */
const withApp = (fn, ...apps) => apps.map((app) => ((p.store.data.app = app), fn()));

it("sem nada dito de fora, fala com o Home Assistant do Supervisor, e a memória da IA é a da casa toda", () => {
  assert.equal(p.sensor.restUrl, "http://supervisor/core/api");
  assert.equal(p.ai.mediaDir, "/media");
  assert.equal(p.MEMORY_FILE, path.join(p.dir, "share", "familia", "memoria_ia.json"));
  assert.equal(p.accountOf({}), "");
  assert.equal(p.accountOf({ "x-remote-user-id": "u-ana" }), "u-ana");
});

it("os sensores nascem ligados, e o Criar sensores desliga todos; o da IA também pede o Usar IA", () => {
  const options = [{}, { sensor: true }, { sensor: false }, { ai_off: true }, { sensor: false, ai_off: true }];
  for (const fn of [p.sensorsOn, () => p.sensor.enabled(), () => p.sensor.outros.enabled()]) assert.deepEqual(withApp(fn, ...options), [true, true, false, true, false]);
  assert.deepEqual(withApp(() => p.usage.enabled(), ...options), [true, true, false, false, false]);
});

it("a IA, a IA das fotos e a voz são as escolhidas; sem escolha, a do Home Assistant", () => {
  const chosen = { ai_entity: "correria.claude", ai_photos: "correria.gemini", voice_engine: "stt.casa" };
  assert.deepEqual(withApp(() => [p.ai.selected(), p.ai.selectedPhotos(), p.voice.pick()], chosen, {}), [["correria.claude", "correria.gemini", "stt.casa"], ["", "", ""]]);
});

it("cada pedido à IA conta com a IA que respondeu (ou a escolhida) e os segundos que levou", () => {
  const was = p.usage.record;
  const got = [];
  p.usage.record = (x) => got.push(x);
  try {
    p.store.data.app = { ai_entity: "correria.claude" };
    const started = Date.now() - 5000;
    p.countAi("conversa", { entity: "correria.gemini", input: 10, output: 20, started });
    p.countAi("conversa", { started });
    p.store.data.app = {};
    p.countAi("conversa", { started });
  } finally {
    p.usage.record = was;
  }
  assert.deepEqual(got.map((x) => x.entity), ["correria.gemini", "correria.claude", ""]);
  for (const x of got) assert.ok(x.seconds >= 5 && x.seconds < 7, String(x.seconds));
  assert.deepEqual([got[0].kind, got[0].input, got[0].output, got[0].images], ["conversa", 10, 20, 0]);
});

it("o Gemini Notebook só vale com o CorrerIA ligado aqui e conectado lá", () => {
  const was = p.notebook.conectado;
  try {
    const on = (there) => ((p.notebook.conectado = () => there), withApp(p.nbOn, {}, { correria: true }));
    assert.deepEqual([on(true), on(false)], [[false, true], [false, false]]);
  } finally {
    p.notebook.conectado = was;
  }
});

it("os cômodos, os equipamentos e os bens do InventarIA nascem desligados, cada um com a sua chave", () => {
  const all = () => [p.roomsOn(), p.equipsOn(), p.assetsOn()];
  assert.deepEqual(withApp(all, {}, { rooms_on: true }, { equips_on: true }, { bens_on: true }), [[false, false, false], [true, false, false], [false, true, false], [false, false, true]]);
});

it("no Home Assistant, sem nada dito de fora, a casa que mudou de repositório é procurada nas pastas do módulo", async () => {
  const was = { DATA_DIR: process.env.DATA_DIR, SHARE_DIR: process.env.SHARE_DIR };
  const asked = [];
  for (const k of Object.keys(was)) delete process.env[k];
  const spy = mock.method(fs, "existsSync", (at) => (asked.push(at), false)); // nada é lido nem escrito nelas
  try {
    await import("../rootfs/app/receive.js");
  } finally {
    spy.mock.restore();
    Object.assign(process.env, was);
  }
  assert.deepEqual(asked, [path.join("/data", ".conferida"), path.join("/share/memoria", "mudanca", "mudanca.json")]);
});
