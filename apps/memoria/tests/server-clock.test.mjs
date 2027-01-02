// O que o server.js faz ao abrir e de tempos em tempos, sem abrir a porta e com os relógios na mão do teste: de quanto em quanto tempo cada coisa roda, o
// que as telas ouvem quando outro app chega, o fuso do Home Assistant e os blocos Só eu vejo que já estavam nos Apagados. Uma casa inventada.
import { before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { home } from "./fixtures/home.mjs";
import { stashes } from "./_helpers.mjs";
import { openPieces, openScreen } from "./_pieces.mjs";

const MINUTE = 60000;
const HOUR = 60 * MINUTE;
const NOW = Date.now();
const today = new Date(NOW).toLocaleDateString("sv-SE");
const DIARY = "diario00001";
let pieces;
/** Os relógios que o servidor ligou: [nome da função, de quanto em quanto tempo], os que repetem e os de uma vez só. */
const clocks = { every: [], once: [] };
const tick = (ms, i = 0) => clocks.every.filter((c) => c.ms === ms)[i].fn();

before(async () => {
  const deleted = (tipo, bloco, page) => ({ id: tipo === "bloco" ? bloco.id : page.id, tipo, em: NOW - HOUR, bloco, folhas: [page], marcas: {} });
  const page = (id, block) => ({ id, block, text: "Só meu", times: [], created: NOW, updated: NOW });
  pieces = await openPieces({}, (dir) => {
    stashes(dir, "dados", home(NOW));
    stashes(dir, "apagados", { versao: 1, itens: [deleted("bloco", { id: DIARY, name: "Diário da Ana", so: "u-ana" }, page("diario00002", DIARY))] });
    stashes(dir, "historico_edicoes", { versao: 1, desde: today, dias: { [today]: { [`${DIARY}|Ana`]: 3, "mercado0001|Beto": 1 } }, marcas: {}, vistos: {} });
  });
  pieces.ha.start = () => {};
  const was = { setInterval, setTimeout, listen: http.Server.prototype.listen };
  const fake = (list) => (fn, ms) => (list.push({ fn, ms }), { unref() {} });
  Object.assign(globalThis, { setInterval: fake(clocks.every), setTimeout: fake(clocks.once) });
  http.Server.prototype.listen = function () {
    return this;
  };
  try {
    await import("../rootfs/app/server.js");
  } finally {
    Object.assign(globalThis, { setInterval: was.setInterval, setTimeout: was.setTimeout });
    http.Server.prototype.listen = was.listen;
  }
});

describe("os relógios", () => {
  it("cada coisa roda de quanto em quanto tempo se espera: nada pergunta ao Home Assistant a toda hora", () => {
    const named = (list, name) => list.filter((c) => c.fn.name === name).map((c) => c.ms);
    assert.deepEqual(named(clocks.every, "nbLook"), [15000], "o Gemini Notebook, as compras e a gravação que parou");
    assert.deepEqual([named(clocks.every, "nbReview"), named(clocks.once, "nbReview")], [[HOUR], [MINUTE]]);
    assert.deepEqual([named(clocks.every, "autoBackup"), named(clocks.once, "autoBackup")], [[HOUR], [MINUTE]]);
    assert.deepEqual([named(clocks.every, "refreshTables"), named(clocks.once, "refreshTables")], [[HOUR], [MINUTE]]);
    assert.deepEqual(named(clocks.every, "cleanDeleted"), [HOUR]);
    assert.equal(clocks.every.filter((c) => c.ms === 5 * MINUTE).length, 1, "os sensores que o Home Assistant esqueceu");
    for (const c of [...clocks.every, ...clocks.once]) assert.ok(Number.isInteger(c.ms) && c.ms >= 500, `${c.fn.name || c.fn}: ${c.ms}`);
  });

  it("os sensores que sumiram voltam, com o do Uso da IA só se ele está ligado", async () => {
    const { sensor, usage } = pieces;
    const was = { check: sensor.check, enabled: usage.enabled, publish: usage.publish };
    let sent = 0;
    usage.publish = async () => void sent++;
    const passes = async (cameBack, on) => {
      sent = 0;
      sensor.check = async () => cameBack;
      usage.enabled = () => on;
      await tick(5 * MINUTE);
      return sent;
    };
    try {
      assert.deepEqual([await passes(true, true), await passes(true, false), await passes(false, true), await passes(false, false)], [1, 0, 0, 0]);
    } finally {
      sensor.check = was.check;
      Object.assign(usage, { enabled: was.enabled, publish: was.publish });
    }
  });
});

describe("ao abrir", () => {
  it("o que foi escrito num bloco Só eu vejo já apagado continua só de quem o via", async () => {
    const blocks = async (user) => (await (await openScreen(pieces, user))("historico")).edicoes.map(([, b]) => b).sort();
    assert.deepEqual(await blocks("u-beto"), ["mercado0001"]);
    assert.deepEqual(await blocks("u-ana"), [DIARY, "mercado0001"]);
  });

  it("o fuso é o do Home Assistant; sem ele, fica o que estava", async () => {
    const { ha } = pieces;
    const was = process.env.TZ;
    const { log } = await import("../rootfs/app/shared/http.js");
    const warn = log.warn;
    const warned = [];
    log.warn = (m) => warned.push(m);
    const connects = async (config) => {
      ha.send = async () => config;
      ha.emit("ready");
      await new Promise((ok) => setImmediate(ok));
      return process.env.TZ;
    };
    try {
      process.env.TZ = "America/Sao_Paulo";
      for (const config of [null, {}, { time_zone: "" }]) assert.equal(await connects(config), "America/Sao_Paulo", JSON.stringify(config));
      assert.equal(await connects({ time_zone: "America/Manaus", country: "BR" }), "America/Manaus");
      assert.deepEqual(warned.filter((m) => m.includes("get_config")), []);
    } finally {
      log.warn = warn;
      if (was === undefined) delete process.env.TZ;
      else process.env.TZ = was;
    }
  });

  it("uma folha escrita com o Procurar nas fotos ligado espera o tempo de sempre antes de ir à IA", () => {
    const { lookAt, store } = pieces;
    const was = lookAt.logo;
    const waits = [];
    lookAt.logo = (ms) => waits.push(ms);
    try {
      store.savePage({ block: "mercado0001", text: "sem as fotos ligadas" });
      store.data.app.fotos_ia = NOW;
      store.savePage({ block: "mercado0001", text: "com as fotos ligadas" });
      assert.deepEqual(waits, [undefined], "sem dizer quanto: os 20 segundos do próprio leitor");
    } finally {
      lookAt.logo = was;
      delete store.data.app.fotos_ia;
    }
  });
});

describe("o outro app que chega", () => {
  const puts = (file, data) => {
    const at = path.join(pieces.dir, "share", file);
    fs.mkdirSync(path.dirname(at), { recursive: true });
    fs.writeFileSync(at, JSON.stringify(data));
  };
  const look = () => tick(15000);

  it("as telas ouvem uma vez o que mudou, e nada enquanto nada muda; o CorrerIA só recebe o arquivo de novo quando muda o que está ligado", async () => {
    const { correria, store } = pieces;
    let published = 0;
    correria.publish = () => void published++;
    const ana = await openScreen(pieces, "u-ana");
    const heard = () => ["compras", "notebook", "gravacoes"].map((kind) => ana.news(kind).length);
    look();
    look();
    assert.deepEqual([heard(), published], [[0, 0, 0], 0]);

    puts("economia/integracao.json", { app: "economia", url: "http://economia.exemplo:8099", chave: "chave-inventada", compras: "/api/integracao/compras", compras_de: ["MemorIA"] });
    look();
    look();
    assert.deepEqual([heard(), ana.news("compras")[0].on, published], [[1, 0, 0], true, 0], "com a opção CorrerIA desligada, nada vai para ele");

    store.data.app.correria = true;
    look();
    assert.deepEqual([heard(), published], [[1, 0, 0], 0]);
    puts("correria/notebook/estado.json", { conectado: true });
    look();
    look();
    assert.deepEqual([heard(), ana.news("notebook")[0].notebook.conectado, published], [[1, 1, 0], true, 1]);

    puts("correria/central.json", { url: "http://correria.exemplo:8099", chave: "chave-inventada", transcrever: { rota: "/api/central/transcrever", vozes: 360 } });
    look();
    look();
    assert.deepEqual([heard(), ana.news("gravacoes")[0].da, published], [[1, 1, 1], true, 1]);
  });
});
