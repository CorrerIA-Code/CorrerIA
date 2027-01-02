// As conversas gravadas (data/recordings.js), nos cantos: onde o som é cortado, o espaço que tem de sobrar no disco, o que fica quando o app fecha e o
// Tentar de novo. Vozes e IA inventadas, sem rede e com o relógio na mão.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { BYTES_S, MAX_CHUNK, NOTHING_HEARD, Recordings, viaCorreria, whereToCut } from "../rootfs/app/data/recordings.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

/** Som de `s` segundos: um tom, com silêncio nos trechos [de, ate]. */
function sound(s, silences = []) {
  const b = Buffer.alloc(Math.round(s * 16000) * 2);
  for (let i = 0; i < b.length / 2; i++) {
    const t = i / 16000;
    if (!silences.some(([a, z]) => t >= a && t < z)) b.writeInt16LE(Math.round(Math.sin(i / 7) * 9000), i * 2);
  }
  return b;
}
const bytes = (s) => Math.round(s * 16000) * 2;
const coded = (code, message = "O Google não respondeu.") => Object.assign(new Error(message), { code });

/** As gravações numa pasta nova: asked são os segundos de cada pedaço que foi ouvido, sheets as folhas que nasceram. */
function build(change = {}) {
  const g = { dir: path.join(tmpDir("memoria-corte-"), "gravacoes"), asked: [], sheets: [], now: 1_800_000_000_000, hears: () => [{ voz: 0, texto: "Bom dia." }], sums: () => ({ titulo: "Consulta", resumo: "- Tudo bem.", nomes: {}, fazer: [] }) };
  g.opens = () =>
    (g.app = new Recordings({
      dir: g.dir, log: fakeLog(), livre: () => 1e12, esperas: [0], agora: () => g.now,
      vozes: { segundos: () => 10, escrever: async (pcm) => (g.asked.push(pcm.length / BYTES_S), g.hears(g.asked.length)) },
      resumir: async () => g.sums(),
      criar: (block, texts) => (g.sheets.push(texts), `folha${g.sheets.length}`),
      ...change,
    }));
  g.opens();
  g.card = (id) => JSON.parse(fs.readFileSync(path.join(g.dir, `${id}.json`), "utf8"));
  g.pcm = (id) => path.join(g.dir, `${id}.pcm`);
  g.records = (b) => {
    const { id } = g.app.comecar({ bloco: "b1", uid: "u-ana", quem: "Ana" });
    if (b) g.app.som(id, 0, b);
    return id;
  };
  g.writes = async (id) => {
    g.app.escrever(id);
    await g.app.fila;
    return g.app.lista().find((x) => x.id === id);
  };
  return g;
}

describe("onde o som é cortado", () => {
  it("no meio do trecho mais quieto, também quando ele está bem no fim do que cabe", () => {
    assert.equal(whereToCut(sound(60, [[20, 20.4]]), bytes(50)), bytes(20.2));
    assert.equal(whereToCut(sound(60, [[49.6, 50]]), bytes(50)), bytes(49.8));
  });

  it("só nos últimos 45 segundos da parte: um silêncio de antes disso faria uma parte curta demais", () => {
    assert.ok(whereToCut(sound(60, [[4.4, 4.8]]), bytes(50)) >= bytes(5));
  });

  it("o que cabe vai inteiro, e o corte nunca passa do que cabe nem parte uma amostra ao meio", () => {
    const b = sound(2);
    assert.equal(whereToCut(b, b.length), b.length);
    assert.equal(whereToCut(b, 1001), 1000);
  });
});

describe("gravar", () => {
  it("só começa com o espaço da gravação mais comprida e mais 170 MB livres", () => {
    const needs = 2 * 3600 * 32000 + 170 * 1048576; // 2 horas de 32.000 bytes por segundo
    assert.deepEqual(build({ livre: () => needs }).app.comecar({ bloco: "b1" }).max, 7200);
    assert.throws(() => build({ livre: () => needs - 1 }).app.comecar({ bloco: "b1" }), (e) => e.code === "sem_espaco" && /até 2 h\./.test(e.message));
  });

  it("a gravação para no limite de horas e mais um pedaço", () => {
    const g = build({ horas: () => 1 });
    const id = g.records();
    const limit = 3600 * BYTES_S + MAX_CHUNK;
    fs.truncateSync(g.pcm(id), limit); // um arquivo desse tamanho, sem ocupar o disco
    assert.deepEqual(g.app.som(id, limit - 2, Buffer.alloc(2)), { tem: limit });
    assert.throws(() => g.app.som(id, limit, Buffer.alloc(2)), (e) => e.code === "too_big" && e.message === "A gravação passou de 1 h.");
  });

  it("a ficha vai para o disco a cada minuto de som, e não a cada pedaço", () => {
    const g = build();
    const id = g.records(Buffer.alloc(bytes(59)));
    assert.equal(g.card(id).segundos, 0);
    g.app.som(id, bytes(59), Buffer.alloc(bytes(1)));
    assert.equal(g.card(id).segundos, 60);
    g.app.som(id, bytes(60), Buffer.alloc(bytes(1)));
    assert.deepEqual([g.card(id).segundos, g.app.lista()[0].segundos], [60, 61]);
  });

  it("um minuto sem som novo e ela parou; a pronta que ninguém abriu fica dois dias", async () => {
    const g = build();
    const id = g.records(sound(3));
    const state = (ms) => ((g.now += ms), g.app.olhar(), (g.app.lista()[0] || {}).estado);
    assert.deepEqual([state(60000), state(1)], ["gravando", "parada"]);
    assert.equal((await g.writes(id)).estado, "pronta");
    assert.deepEqual([state(2 * 86400000), state(1)], ["pronta", undefined]);
  });
});

describe("o app que fechou no meio", () => {
  it("as gravações voltam na ordem em que foram feitas, com o som delas; o som sem dona sai do disco", () => {
    const g = build();
    const card = (id, em) => fs.writeFileSync(path.join(g.dir, `${id}.json`), JSON.stringify({ id, bloco: "b1", uid: "u-ana", em, estado: "parada", segundos: 3 }));
    card("aaaaaaaaaaaa", 300);
    card("bbbbbbbbbbbb", 100);
    card("cccccccccccc", 200);
    for (const id of ["aaaaaaaaaaaa", "dddddddddddd"]) fs.writeFileSync(g.pcm(id), "som");
    g.opens();
    assert.deepEqual(g.app.lista().map((x) => x.em), [100, 200, 300]);
    assert.deepEqual(fs.readdirSync(g.dir).sort(), ["aaaaaaaaaaaa.json", "aaaaaaaaaaaa.pcm", "bbbbbbbbbbbb.json", "cccccccccccc.json"]);
  });
});

describe("escrever a folha", () => {
  it("o som vai em partes cortadas no silêncio; um resto de menos de meio segundo não vai, e o de um segundo vai", async () => {
    for (const [seconds, parts] of [[10.1, [9.8]], [10.8, [9.8, 1]]]) {
      const g = build();
      assert.equal((await g.writes(g.records(sound(seconds, [[9.6, 10]])))).estado, "pronta");
      assert.deepEqual(g.asked, parts, `${seconds} s`);
    }
  });

  it("a tela sabe quantas partes são, também no Tentar de novo, que continua da que falhou", async () => {
    const g = build();
    const seen = [];
    let breaks = true;
    g.hears = () => {
      const { parte, partes } = g.app.lista()[0];
      seen.push([parte, partes]);
      if (parte === 1 && breaks) throw coded("ia");
      return [{ voz: 0, texto: "Bom dia." }];
    };
    const id = g.records(sound(25, [[9.6, 10], [19.4, 19.8]]));
    assert.equal((await g.writes(id)).estado, "falhou");
    breaks = false;
    assert.equal((await g.writes(id)).estado, "pronta");
    assert.deepEqual(seen, [[0, 3], [1, 3], [1, 3], [2, 3]]);
  });

  it("o CorrerIA fora do ar tem mais uma chance; outra falha para na hora", async () => {
    for (const [code, times] of [["central_fora", 2], ["ia", 1]]) {
      const g = build();
      g.hears = () => {
        throw coded(code);
      };
      const r = await g.writes(g.records(sound(3)));
      assert.deepEqual([r.estado, r.erro, r.vazia, g.asked.length], ["falhou", "O Google não respondeu.", undefined, times], code);
    }
  });

  it("sem nenhuma fala, a tela sabe que a gravação está vazia", async () => {
    const g = build();
    g.hears = () => [];
    const r = await g.writes(g.records(sound(3)));
    assert.deepEqual([r.estado, r.erro, r.vazia], ["falhou", NOTHING_HEARD, true]);
  });

  it("tocar de novo numa que já virou folha não escreve outra", async () => {
    const g = build();
    const id = g.records(sound(3));
    await g.writes(id);
    assert.equal((await g.writes(id)).estado, "pronta");
    assert.equal(g.sheets.length, 1);
  });

  it("o som que sumiu do disco: a gravação fica como falhou, e o pedido da tela não cai", async () => {
    const g = build();
    const id = g.records(sound(3));
    fs.rmSync(g.pcm(id));
    assert.equal((await g.writes(id)).estado, "falhou");
  });
});

describe("o Gemini do CorrerIA que separa as vozes", () => {
  const hub = (vozes) => {
    const file = path.join(tmpDir("memoria-central-"), "central.json");
    fs.writeFileSync(file, JSON.stringify({ url: "http://correria.exemplo:8099", chave: "chave-inventada", transcrever: { rota: "/api/central/transcrever", vozes } }));
    return { enabled: () => true, centralFile: file, _askFor: async () => ({ vozes: [{ voz: 0, texto: " Bom dia. " }], uso: {} }) };
  };

  it("uma parte tem de 30 segundos a 15 minutos; fora disso, ou sem um número, não dá para gravar", () => {
    assert.deepEqual([29, 30, 900, 901, 45.5, "60", null].map((n) => viaCorreria(hub(n), {}).segundos()), [0, 30, 900, 900, 0, 0, 0]);
  });

  it("cada parte conta no Uso da IA com o tempo que levou", async () => {
    const got = [];
    assert.deepEqual(await viaCorreria(hub(60), { record: (x) => got.push(x) }).escrever(Buffer.alloc(100)), [{ voz: 0, texto: "Bom dia." }]);
    assert.ok(got[0].seconds >= 0 && got[0].seconds < 5, String(got[0].seconds));
  });
});
