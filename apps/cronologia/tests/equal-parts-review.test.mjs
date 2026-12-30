// Os arquivos iguais da revisão completa (zip.js e ai-memory.js, iguais nos apps em Node): os mesmos testes do MemorIA,
// aqui, para a cobertura do que a revisão pôs neles (o zip bomb e o arquivo da memória que não abre).
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { makeZip, readZip } from "../rootfs/app/shared/zip.js";
import * as M from "../rootfs/app/shared/ai-memory.js";
import { tmpDir } from "./helpers.mjs";

/** O começo do diretório central (a 1ª entrada) de um zip. */
const central = (buf) => buf.readUInt32LE(buf.length - 22 + 16);
const newItem = () => path.join(tmpDir("mem-ia-"), "familia", "memoria_ia.json");

test("revisão: zip bomb: o que diz um tamanho pequeno e abre muito mais é recusado, sem abrir tudo na memória", () => {
  // 50 MB de zeros cabem em ~50 KB comprimidos; o cabeçalho diz 100 bytes (passa do limite do total declarado)
  const pump = makeZip([{ name: "memoria.json", data: Buffer.alloc(50 * 1024 * 1024) }]);
  assert.ok(pump.length < 200 * 1024);
  const p = central(pump);
  pump.writeUInt32LE(100, p + 24);
  assert.throws(() => readZip(pump), /^Error: O arquivo está danificado\. Exporte de novo e tente outra vez\.$/);
  // e o total: muitas entradas pequenas que, somadas, passam do limite
  const several = makeZip(Array.from({ length: 5 }, (_, i) => ({ name: `f${i}.txt`, data: "Ana ".repeat(100) })));
  assert.equal(readZip(several, { maxTotal: 2000 }).length, 5);
  assert.throws(() => readZip(several, { maxTotal: 1999 }), /o máximo para importar/);
  // o comprimido estragado: danificado (e não a mensagem do zlib, em inglês)
  const spoiled = makeZip([{ name: "memoria.json", data: JSON.stringify({ a: "Beto ".repeat(200) }) }]);
  spoiled.fill(0xff, 30 + "memoria.json".length, 30 + "memoria.json".length + 8);
  assert.throws(() => readZip(spoiled), /^Error: O arquivo está danificado\. Exporte de novo e tente outra vez\.$/);
  // o guardado (sem comprimir) com o tamanho diferente do que diz: danificado (várias entradas no mesmo pedaço)
  const kept = makeZip([{ name: "a.bin", data: Buffer.from([1, 2, 3]) }]);
  kept.writeUInt32LE(2, central(kept) + 24);
  assert.throws(() => readZip(kept), /danificado/);
  // o que abre no tamanho exato que diz continua abrindo
  const correct = makeZip([{ name: "x", data: "x".repeat(50) }]);
  assert.equal(readZip(correct)[0].data.toString(), "x".repeat(50));
});

test("revisão: o arquivo que existe e não abre não é gravado por cima (lembrar não apaga as frases que estão nele)", () => {
  const file = newItem();
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const clipped = '{"versao": 1, "lista": [{"id": "a1", "texto": "A feira é no sábado"}, {"id": "a2", "texto": "O ca';
  for (const bad of [clipped, "", JSON.stringify({ versao: 2, frases: ["outro formato"] }), "null"]) {
    fs.writeFileSync(file, bad);
    assert.deepEqual(M.read(file, Date.now(), true), [], "a leitura: nada (a IA segue sem a memória)");
    assert.throws(() => M.remember("O café é o da marca azul", "CronologIA", "Ana", file), (e) => e instanceof M.MemoryFailure && e.message === "Não consegui ler a memória na pasta share. Nada mudou. Veja o motivo no Registro do módulo.");
    assert.throws(() => M.forget("a1", file), /Nada mudou/);
    assert.throws(() => M.command("add", { texto: "O café é o da marca azul" }, "CronologIA", "", file), M.MemoryFailure);
    assert.equal(fs.readFileSync(file, "utf8"), bad, "o arquivo fica como estava");
  }
  assert.deepEqual(fs.readdirSync(path.dirname(file)), ["memoria_ia.json"], "sem trava nem temporário");
  // uma pasta no lugar do arquivo (EISDIR): o código do erro
  const folder = newItem();
  fs.mkdirSync(folder, { recursive: true });
  assert.throws(() => M.remember("O café é o da marca azul", "CronologIA", "", folder), /Não consegui ler a memória na pasta share\. Nada mudou\./);
  // sem o arquivo, grava como sempre
  fs.rmSync(file);
  assert.equal(M.remember("O café é o da marca azul", "CronologIA", "", file).length, 1);
});
