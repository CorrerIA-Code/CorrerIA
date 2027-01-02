// Os Anexos, nas beiradas: o tipo pelos bytes, o tamanho, o índice estragado, o backup com um pedaço ruim e quando a faxina leva os arquivos.
import { afterEach, beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { makeLog, tmpDir } from "./helpers.mjs";
import { Files, MAX_BYTES, fileKind, hashOf, notebookStatus } from "../rootfs/app/data/attached-files.js";

const PDF = Buffer.from("%PDF-1.7 teste inventado");
const KEY = "calendar.casa|luz";
const OTHER = "calendar.casa|agua";
const NOW = Date.parse("2026-11-02T12:00:00Z");
const DAY = 86400000;
let root, files;
beforeEach(() => {
  root = tmpDir("cronologia-files-");
  files = new Files({ dir: path.join(root, "anexos"), log: makeLog() });
});
afterEach(() => fs.rmSync(root, { recursive: true, force: true }));
const add = (key = KEY, more = {}) => files.adicionar(key, { tipo: "conta", rotulo: "boleto", nome: "boleto.pdf", titulo: "Luz", buf: PDF, ...more });
const index = () => JSON.parse(fs.readFileSync(files.arq, "utf8"));
const code = (fn) => {
  try {
    fn();
    return "";
  } catch (e) {
    return e.code;
  }
};

describe("O arquivo que entra", () => {
  it("o tipo vem dos primeiros bytes, todos eles", () => {
    const bytes = (...b) => Buffer.concat([Buffer.from(b), Buffer.alloc(12 - b.length)]);
    const riff = (a, b) => Buffer.from(`${a}1234${b}`, "latin1");
    assert.equal(fileKind(bytes(0xff, 0xd8, 0xff)), "image/jpeg");
    for (const b of [[0xff, 0, 0xff], [0, 0xd8, 0xff], [0xff, 0xd8, 0]]) assert.equal(fileKind(bytes(...b)), null);
    assert.equal(fileKind(riff("RIFF", "WEBP")), "image/webp");
    assert.equal(fileKind(riff("RIFF", "WAVE")), null, "um som não é foto");
    assert.equal(fileKind(riff("XXXX", "WEBP")), null);
    assert.equal(fileKind(Buffer.from("%PDF-1.7 abc")), "application/pdf", "doze bytes bastam");
    assert.equal(fileKind(Buffer.from("%PDF-1.7 ab")), null);
    assert.equal(fileKind("%PDF-1.7 em texto"), null);
  });
  it("quinze megas exatos entram; um byte a mais, não", () => {
    assert.equal(MAX_BYTES, 15728640);
    const big = (n) => Buffer.concat([PDF, Buffer.alloc(n - PDF.length)]);
    assert.equal(add(KEY, { buf: big(15728640) }).tamanho, 15728640);
    assert.equal(code(() => add(KEY, { buf: big(15728641) })), "too_big");
  });
  it("o endereço de um anexo só com o formato certo", () => {
    const a = add();
    assert.equal(files.abrir(a.hash, a.id).buf.length, PDF.length);
    for (const [h, id] of [["../segredo", a.id], [a.hash, "../../x"], [a.hash, ""], ["", a.id]]) assert.equal(code(() => files.abrir(h, id)), "not_found");
  });
});

describe("O índice e o backup", () => {
  it("o índice com outra coisa dentro fica guardado ao lado, e o app continua", () => {
    for (const bad of ["null", "7", '"texto"', "{}", '{"itens":null}', '{"itens":3}']) {
      fs.mkdirSync(files.dir, { recursive: true });
      fs.writeFileSync(files.arq, bad);
      assert.deepEqual(files.ler(), { versao: 1, itens: {} }, bad);
      assert.equal(fs.existsSync(files.arq), false, bad);
    }
    assert.ok(fs.readdirSync(files.dir).some((f) => f.startsWith("indice.json.ilegivel-")));
  });
  it("do backup entram só os arquivos certos; cada linha ruim fica de fora sem levar as outras", () => {
    const h = hashOf(KEY);
    const a = (id, more = {}) => ({ id, arquivo: `${id}.pdf`, nome: "boleto.pdf", mime: "application/pdf", em: "2026-10-01T10:00:00.000Z", ...more });
    const item = (key, arquivos, more = {}) => ({ chave: key, tipo: "conta", arquivos, ...more });
    const good = "0123456789ab";
    const saved = { itens: {
      [h]: item(KEY, [a(good, { rotulo: "boleto" }), a("0123456789ac", { rotulo: "inventado" }), null, a("curto"), a("0123456789ad", { arquivo: "../fora.pdf" }), a("0123456789ae"), a("0123456789af"), a("0123456789b0", { mime: "image/png", arquivo: "0123456789b0.png" })]),
      "nao-e-hash": item(OTHER, [a(good)]),
      [hashOf("calendar.casa|nula")]: null,
      [hashOf("chave ruim")]: item("chave ruim", [a(good)]),
      [hashOf("calendar.casa|trocada")]: item(OTHER, [a(good)]),
      [hashOf("calendar.casa|aula")]: item("calendar.casa|aula", [a(good)], { tipo: "compromisso" }),
      [hashOf("calendar.casa|semlista")]: item("calendar.casa|semlista", "nada"),
    } };
    const exact = Buffer.concat([PDF, Buffer.alloc(MAX_BYTES - PDF.length)]);
    const bytes = { "0123456789ae": Buffer.alloc(0), "0123456789af": exact, "0123456789ac": PDF };
    files.preparar((name) => (name === "indice.json" ? Buffer.from(JSON.stringify(saved)) : name.includes("0123456789ae") ? null : bytes[name.split("/")[1].split(".")[0]] || PDF));
    assert.equal(files.entrar(), 3);
    assert.deepEqual(Object.keys(index().itens), [h]);
    assert.deepEqual(index().itens[h].arquivos.map((x) => [x.id, x.rotulo]), [[good, "boleto"], ["0123456789ac", undefined], ["0123456789af", undefined]]);
  });
  it("o backup sem lista de anexos não mexe nos de agora", () => {
    add();
    for (const bad of ["null", "{}", '{"itens":"nada"}']) {
      files.preparar(() => Buffer.from(bad));
      assert.equal(files.entrar(), 0);
      assert.equal(files.lista(KEY).length, 1, bad);
    }
  });
  it("o estado do Notebook: sem a última conversa, vazia", () => {
    const at = path.join(root, "correria", "notebook");
    fs.mkdirSync(at, { recursive: true });
    const read = (v) => (fs.writeFileSync(path.join(at, "estado.json"), JSON.stringify(v)), notebookStatus(root));
    assert.deepEqual(read({ conectado: true, ultimo: null }), { conectado: true, ultimo: {} });
    assert.deepEqual(read({ conectado: true, ultimo: { nome: "Casa" } }), { conectado: true, ultimo: { nome: "Casa" } });
  });
});

describe("A faxina", () => {
  const sweep = (ms, more = {}) => files.varrer({ vistas: {}, lidos: () => true, desde: "2026-10-01", now: NOW + ms, ...more });
  it("o que sumiu do calendário sai depois de 30 dias, e não no dia 30", () => {
    add();
    assert.equal(sweep(0), 0);
    assert.equal(sweep(30 * DAY), 0);
    assert.equal(files.lista(KEY).length, 1);
    assert.equal(sweep(30 * DAY + 1), 1);
    assert.equal(files.lista(KEY).length, 0);
  });
  it("a conta cujo último dia é o primeiro que o calendário traz sumiu mesmo; a de antes dele só envelheceu", () => {
    add(KEY, { dia: "2026-10-01" });
    add(OTHER, { dia: "2026-09-30", titulo: "Água" });
    sweep(0);
    sweep(31 * DAY);
    assert.deepEqual([files.lista(KEY).length, files.lista(OTHER).length], [0, 1]);
  });
  it("o nome que mudou no calendário é guardado, e sem nome o de antes fica", () => {
    add(KEY, { dia: "2026-11-01" });
    const seen = (titulo) => sweep(0, { vistas: { [KEY]: { dia: "2026-11-01", tipo: "conta", titulo } } });
    seen("Conta de luz");
    assert.equal(index().itens[hashOf(KEY)].titulo, "Conta de luz");
    const before = fs.statSync(files.arq).ino;
    seen("");
    seen("Conta de luz");
    assert.equal(index().itens[hashOf(KEY)].titulo, "Conta de luz");
    assert.equal(fs.statSync(files.arq).ino, before, "nada mudou: o índice não é gravado de novo");
  });
  it("a foto do documento apagado espera um dia", () => {
    const doc = "documento|dabcd1";
    add(doc, { tipo: "documento", rotulo: "" });
    files.scanDocuments(new Set(), NOW);
    files.scanDocuments(new Set(), NOW + DAY);
    assert.equal(files.lista(doc).length, 1);
    files.scanDocuments(new Set(), NOW + DAY + 1);
    assert.equal(files.lista(doc).length, 0);
  });
  it("os anexos que passam para outro item não trocam o nome nem o dia que ele já tem", () => {
    add(KEY, { dia: "2026-11-01", titulo: "Luz" });
    add(OTHER, { dia: "2026-10-05", titulo: "Água" });
    files.mover(KEY, OTHER);
    const { titulo, ultimo_dia } = index().itens[hashOf(OTHER)];
    assert.deepEqual([titulo, ultimo_dia], ["Água", "2026-10-05"]);
    const bare = "calendar.casa|gas";
    add(bare, { titulo: "", dia: "" });
    files.mover(OTHER, bare);
    assert.deepEqual([index().itens[hashOf(bare)].titulo, files.lista(bare).length], ["Água", 3]);
    files.mover(bare, "calendar.casa|nova");
    assert.equal(index().itens[hashOf("calendar.casa|nova")].ultimo_dia, "2026-10-05");
  });
});
