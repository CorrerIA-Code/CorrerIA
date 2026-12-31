// A Memória da IA: uma memória só, da casa, compartilhada por todos os apps da família (share/familia/memoria_ia.json).
// shared/ai-memory.js lê, guarda e apaga as frases; a IA daqui as recebe logo depois da guarda, com ou sem o CorrerIA.
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { MATERIAL_ONLY, materialOnly, withMemories } from "../rootfs/app/ai/ai.js";
import * as M from "../rootfs/app/shared/ai-memory.js";

// cada teste num arquivo novo, numa pasta temporária que sai no fim (nada fica na pasta Temp)
const folders = [];
const newItem = () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "mem-ia-"));
  folders.push(d);
  return path.join(d, "familia", "memoria_ia.json");
};
after(() => {
  for (const d of folders) fs.rmSync(d, { recursive: true, force: true });
});

describe("Memória da IA: o arquivo da casa", () => {
  it("guarda, lê, não repete e apaga; o arquivo é só do dono", () => {
    const file = newItem();
    assert.deepEqual(M.read(file), [], "sem o arquivo");
    assert.equal(M.memoriaText(file), "");
    const itemList = M.remember("  O café é   sempre o da marca azul ", "ResolvIA", "Ana", file);
    assert.equal(itemList.length, 1);
    assert.deepEqual([itemList[0].texto, itemList[0].app, itemList[0].quem], ["O café é sempre o da marca azul", "ResolvIA", "Ana"]);
    assert.match(itemList[0].em, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4}$/);
    if (process.platform !== "win32") assert.equal(fs.statSync(file).mode & 0o777, 0o600);
    const written = JSON.parse(fs.readFileSync(file, "utf8"));
    assert.equal(written.versao, 1);
    assert.equal(written.lista[0].texto, "O café é sempre o da marca azul");
    assert.equal(M.remember("o CAFÉ é sempre o da marca azul", "ResolvIA", "", file).length, 1, "a mesma frase não entra duas vezes");
    assert.equal(M.remember("A feira é no sábado", "ResolvIA", "", file).length, 2);
    assert.equal("quem" in M.read(file, Date.now(), true)[1], false, "sem quem, sem o campo");
    assert.equal(M.memoriaText(file), `${M.TITLE}\n- O café é sempre o da marca azul\n- A feira é no sábado`);
    assert.equal(M.forget(itemList[0].id, file).length, 1);
    assert.equal(M.forget("não existe", file).length, 1);
    assert.deepEqual(M.state(file).lista.map((x) => x.texto), ["A feira é no sábado"]);
    assert.equal(M.state(file).max, M.MAX_SENTENCES);
  });

  it("diz o que vale: frase vazia, memória cheia, pasta que não grava", () => {
    const file = newItem();
    assert.throws(() => M.remember(" a ", "ResolvIA", "", file), (e) => e instanceof M.MemoryFailure && e.code === "invalid_format" && e.message === "Escreva o que é para lembrar.");
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify({ lista: Array.from({ length: 200 }, (_, i) => ({ texto: `frase número ${i}` })) }));
    assert.equal(M.read(file, Date.now(), true).length, 200, "eram só as 60 primeiras");
    assert.equal(M.remember("mais uma frase", "X", "", file).length, 201);
    fs.writeFileSync(file, JSON.stringify({ lista: Array.from({ length: 15 }, (_, i) => ({ texto: `${i}${"x".repeat(3990)}` })) }));
    assert.throws(() => M.remember("mais uma frase".padEnd(300, "y"), "ResolvIA", "", file), /A memória está cheia\. Apague alguma frase\./);
    const stuck = path.join(path.dirname(file), "arquivo.txt");
    fs.writeFileSync(stuck, "x");
    assert.throws(() => M.remember("não tem onde gravar", "ResolvIA", "", path.join(stuck, "memoria_ia.json")), { message: "Não consegui gravar a memória na pasta share. Veja o motivo no Registro do módulo." });
  });

  it("o que outro app escreveu vale aqui; o estragado é ignorado; a leitura fica guardada por meio minuto", () => {
    const file = newItem();
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify({ versao: 1, lista: [{ id: "r1", texto: "A feira é no sábado", em: "2026-11-02T09:30:00-0300", app: "InventarIA" }, null, "solta", { texto: "x" }, { texto: "a feira é no SÁBADO" }, { texto: "y".repeat(5000) }] }));
    const itemList = M.read(file, 1000);
    assert.deepEqual(itemList.map((x) => [x.id.length > 0, x.texto.length, x.app]), [[true, 19, "InventarIA"], [true, 4000, ""]]);
    fs.writeFileSync(file, "{estragado");
    assert.equal(M.read(file, 2000).length, 2, "ainda a de antes");
    assert.deepEqual(M.read(file, 40000), [], "depois de meio minuto, lê de novo");
    fs.writeFileSync(file, JSON.stringify(["não é objeto"]));
    assert.deepEqual(M.read(file, 0, true), []);
  });

  it("revisão: o arquivo que existe e não abre não é gravado por cima (lembrar não apaga as frases que estão nele)", (t) => {
    const file = newItem();
    fs.mkdirSync(path.dirname(file), { recursive: true });
    // o motivo (o código do programa) vai para o Registro, e não para a tela
    const iDidNotRead = "Não consegui ler a memória na pasta share. Nada mudou. Veja o motivo no Registro do módulo.";
    const log = [];
    const before = console.error;
    console.error = (t) => log.push(t);
    t.after(() => { console.error = before; });
    const clipped = '{"versao": 1, "lista": [{"id": "a1", "texto": "A feira é no sábado"}, {"id": "a2", "texto": "O ca';
    for (const bad of [clipped, "", JSON.stringify({ versao: 2, frases: ["outro formato"] }), "null"]) {
      fs.writeFileSync(file, bad);
      assert.deepEqual(M.read(file, Date.now(), true), [], "a leitura: nada (a IA segue sem a memória)");
      assert.throws(() => M.remember("O café é o da marca azul", "ResolvIA", "Ana", file), (e) => e instanceof M.MemoryFailure && e.message === iDidNotRead);
      assert.equal(log.at(-1), `[memória da IA] não abri ${file}: arquivo estragado`);
      assert.throws(() => M.forget("a1", file), /Nada mudou/);
      assert.throws(() => M.command("add", { texto: "O café é o da marca azul" }, "ResolvIA", "", file), M.MemoryFailure);
      assert.equal(fs.readFileSync(file, "utf8"), bad, "o arquivo fica como estava");
    }
    assert.deepEqual(fs.readdirSync(path.dirname(file)), ["memoria_ia.json"], "sem trava nem temporário");
    // uma pasta no lugar do arquivo (EISDIR): o código do erro, no Registro
    const folder = newItem();
    fs.mkdirSync(folder, { recursive: true });
    assert.throws(() => M.remember("O café é o da marca azul", "ResolvIA", "", folder), { message: iDidNotRead });
    assert.match(log.at(-1), /não abri .*: E[A-Z]+$/);
    // sem o arquivo, grava como sempre
    fs.rmSync(file);
    assert.equal(M.remember("O café é o da marca azul", "ResolvIA", "", file).length, 1);
  });

  it("os comandos da tela: get, add e del", () => {
    const file = newItem();
    assert.deepEqual(M.command("get", {}, "ResolvIA", "", file), { lista: [], max: 1000 });
    const r = M.command("add", { texto: "O café é sempre o da marca azul" }, "ResolvIA", "Ana", file);
    assert.equal(r.lista[0].quem, "Ana");
    assert.deepEqual(M.command("del", { frase: r.lista[0].id }, "ResolvIA", "", file).lista, []);
    assert.throws(() => M.command("add", null, "ResolvIA", "", file), M.MemoryFailure);
    assert.equal(M.nowIso(new Date(2026, 10, 2, 9, 30, 5)).slice(0, 19), "2026-11-02T09:30:05");
  });
});

describe("Memória da IA: a vez de gravar entre os apps", () => {
  it("quatro apps gravando no mesmo instante: nenhuma frase se perde, e nada fica para trás", async () => {
    const file = newItem();
    const lib = new URL("../rootfs/app/shared/ai-memory.js", import.meta.url).href;
    const code = `const M = await import(${JSON.stringify(lib)}); for (let i = 0; i < 15; i++) M.remember("frase " + process.argv[2] + " número " + i, "App" + process.argv[2], "", process.argv[1]);`;
    const exits = await Promise.all([0, 1, 2, 3].map((k) => new Promise((ok) => spawn(process.execPath, ["--input-type=module", "-e", code, file, String(k)], { stdio: "ignore", env: { ...process.env, NODE_TEST_CONTEXT: undefined } }).on("exit", ok))));
    assert.deepEqual(exits, [0, 0, 0, 0]);
    assert.equal(M.read(file, Date.now(), true).length, 60);
    assert.deepEqual(fs.readdirSync(path.dirname(file)), ["memoria_ia.json"], "sem trava nem arquivo temporário");
  });

  it("a trava de um app que caiu sai sozinha; a de outro app não é tirada por quem não a pôs", () => {
    const file = newItem();
    M.remember("a primeira frase", "ResolvIA", "", file);
    const lock = `${file}.trava`;
    fs.mkdirSync(lock);
    const stale = new Date(Date.now() - 60000);
    fs.utimesSync(lock, stale, stale);
    assert.equal(M.remember("depois da trava velha", "ResolvIA", "", file).length, 2);
    assert.equal(fs.existsSync(lock), false);
    assert.equal(M.forget(M.read(file, Date.now(), true)[0].id, file).length, 1);
  });

  it("a trava nova de outro app que não sai: espera a vez uns 3 s e grava assim mesmo, sem tirar a trava dele", () => {
    const file = newItem();
    M.remember("a primeira frase", "ResolvIA", "", file);
    const lock = `${file}.trava`;
    fs.mkdirSync(lock);
    const before = Date.now();
    assert.equal(M.remember("depois da espera", "ResolvIA", "", file).length, 2);
    const took = Date.now() - before;
    assert.ok(took >= 2900 && took < 10000, `esperou ${took} ms`);
    assert.equal(fs.existsSync(lock), true, "a trava do outro app fica");
  });
});

describe("Memória da IA: na IA e na tela", () => {
  it("vai logo depois da guarda, em toda instrução", () => {
    withMemories(() => `${M.TITLE}\n- A feira é no sábado`);
    assert.equal(materialOnly("Leia a lista."), `${MATERIAL_ONLY}\n\n${M.TITLE}\n- A feira é no sábado\n\nLeia a lista.`);
    assert.equal(materialOnly(materialOnly("Leia a lista.")), materialOnly("Leia a lista."), "uma vez só");
    withMemories(() => { throw new Error("fora"); });
    assert.equal(materialOnly("Leia a lista."), `${MATERIAL_ONLY}\n\nLeia a lista.`, "um erro ao ler não derruba a IA");
    withMemories(null);
    assert.equal(materialOnly("Leia a lista."), `${MATERIAL_ONLY}\n\nLeia a lista.`);
  });

  it("o servidor oferece sempre, sem depender do CorrerIA, e do arquivo da casa", () => {
    const src = fs.readFileSync(new URL("../rootfs/app/server.js", import.meta.url), "utf8");
    assert.match(src, /withMemories\(\(\) => aiMemory\.memoriaText\(MEMORY_FILE\)\);/);
    assert.match(src, /"familia", "memoria_ia\.json"\)/);
    assert.doesNotMatch(src, /lembrancas\.json/);
  });

  it("o cartão diz que a memória é compartilhada e vem logo depois do IA, só com Usar IA ligado", () => {
    const screen = fs.readFileSync(new URL("../frontend/src/shared/ai-memory.js", import.meta.url), "utf8");
    assert.match(screen, /AI_MEMORY_LEAD = "O que você escreve aqui a IA lembra em toda conversa, em todos os módulos\."/);
    // a lista é lida de novo quando a última leitura tem mais de meio minuto (outro app pode ter escrito)
    assert.match(screen, /AI_MEMORY_REREAD_MS = 30000;/);
    // o campo guarda o tamanho que a pessoa deixou (text-areas.js), como os outros campos de texto: nada de data-size="off"
    assert.doesNotMatch(screen, /<textarea[^>]*data-size="off"/);
    // e cresce com o texto, sem rolagem dentro dele (uma linha continua com 50 px)
    assert.match(screen, /height: auto; min-height: 50px; max-height: 40vh; field-sizing: content; resize: vertical;/);
    assert.match(screen, /if \(this\._memIaAt && now - this\._memIaAt < AI_MEMORY_REREAD_MS\) return;/);
    const app = fs.readdirSync(new URL("../frontend/src/", import.meta.url)).map((f) => fs.readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8")).join("\n");
    assert.match(app, /this\._renderAiPanel\(\)\} \$\{[^}]*this\._aiOn\(\)[^}]*\? this\._renderAiMemory\(\) : nothing\}/);
  });
});
