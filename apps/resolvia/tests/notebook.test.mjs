// integrations/notebook.js, Mandar ao Gemini Notebook um anexo: a cópia na pasta de entrada do share (o contrato do CorrerIA) e o estado que ele
// escreve. Documentos inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { Notebook } from "../rootfs/app/integrations/notebook.js";
import { when } from "../rootfs/app/shared/notebook-inbox.js";
import { tmpDir, fakeLog } from "./_helpers.mjs";

const P = "0123456789abcdef.pdf";
const J = "fedcba9876543210.jpg";
const PDF = Buffer.from("%PDF-1.4\n% Orçamento inventado da pintura\n%%EOF\n");
const NOW = new Date(2026, 11, 13, 21, 40).getTime();

function build({ estado: state, log = fakeLog() } = {}) {
  const share = tmpDir();
  const data = tmpDir();
  const nbDir = path.join(share, "correria", "notebook");
  const writeOut = (e) => {
    fs.mkdirSync(nbDir, { recursive: true });
    const f = path.join(nbDir, "estado.json");
    fs.writeFileSync(f, typeof e === "string" ? e : JSON.stringify(e));
    const t = new Date(Date.now() + Math.random() * 100000); // a new mtime each time: read again
    fs.utimesSync(f, t, t);
  };
  if (state !== undefined) writeOut(state);
  const nb = new Notebook({ shareRoot: share, appDir: path.join(share, "resolvia"), dataDir: data, log, agora: () => NOW });
  return { nb, share, data, escrever: writeOut, log, entrada: path.join(share, "resolvia", "notebook", "entrada") };
}

describe("Gemini Notebook: connected or not", () => {
  it("without the file of the CorrerIA, broken, or saying no: not connected; saying yes: connected", () => {
    const { nb, escrever: writeOut } = build();
    assert.equal(nb.conectado(), false);
    writeOut("{meio escrito");
    assert.equal(nb.conectado(), false);
    writeOut([1]);
    assert.equal(nb.conectado(), false);
    writeOut({ conectado: false });
    assert.equal(nb.conectado(), false);
    writeOut({ conectado: true });
    assert.equal(nb.conectado(), true);
    assert.equal(nb.conectado(), true, "the same file: not read again");
  });
});

describe("Gemini Notebook: Mandar", () => {
  it("the title first, then the file, in the drop folder of the app, by the name of the file in the app and the day", () => {
    const { nb, entrada: inputData, data } = build({ estado: { conectado: true } });
    assert.deepEqual(nb.doSend(P, PDF, "Pintar a sala — orcamento.pdf"), { slug: "0123456789abcdef-20261213" });
    assert.deepEqual(fs.readdirSync(inputData).sort(), ["0123456789abcdef-20261213.json", "0123456789abcdef-20261213.pdf"]);
    assert.ok(fs.readFileSync(path.join(inputData, "0123456789abcdef-20261213.pdf")).equals(PDF));
    const j = JSON.parse(fs.readFileSync(path.join(inputData, "0123456789abcdef-20261213.json"), "utf8"));
    assert.deepEqual(Object.keys(j), ["titulo", "app", "pedido_em"]);
    assert.deepEqual([j.titulo, j.app], ["Pintar a sala — orcamento.pdf", "resolvia"]);
    assert.equal(j.pedido_em, "2026-12-13T21:40:00", "the time of the house, as MemorIA writes it");
    if (process.platform !== "win32") assert.equal(fs.statSync(path.join(data, "notebook.json")).mode & 0o777, 0o600);
    nb.doSend(J, PDF, "");
    assert.equal(JSON.parse(fs.readFileSync(path.join(inputData, "fedcba9876543210-20261213.json"), "utf8")).titulo, "Anexo do ResolvIA");
    assert.throws(() => nb.doSend("../x.pdf", PDF, "x"), /não existe mais/);
    assert.throws(() => nb.doSend(P, "x", "x"), /não existe mais/);
  });

  it("the state: in the queue, sent (the day), already there, an error (its reason); the one from before the request does not count", () => {
    const { nb, escrever: writeOut } = build({ estado: { conectado: true, ultimo: { "resolvia/0123456789abcdef-20261213": { estado: "enviado", em: "2026-12-12T10:00:00-03:00" } } } });
    assert.equal(nb.status(P), null, "never sent");
    nb.doSend(P, PDF, "x");
    assert.deepEqual(nb.status(P), { estado: "fila", texto: "Na fila do CorrerIA" }, "the same name, the same day: the old state does not count");
    writeOut({ conectado: true, ultimo: { "resolvia/0123456789abcdef-20261213": { estado: "enviado", em: "2026-12-13T21:45:00-03:00", fonte_id: "f1" } } });
    assert.deepEqual(nb.status(P), { estado: "enviado", em: Date.parse("2026-12-13T21:45:00-03:00"), motivo: "", texto: "Enviado ao Gemini Notebook em 13/12" });
    writeOut({ conectado: true, ultimo: { "resolvia/0123456789abcdef-20261213": { estado: "repetido", em: 1 } } });
    assert.equal(nb.status(P).texto, "Já estava no Gemini Notebook");
    writeOut({ conectado: true, ultimo: { "resolvia/0123456789abcdef-20261213": { estado: "erro", motivo: "A cota de fontes acabou." } } });
    assert.deepEqual([nb.status(P).estado, nb.status(P).texto], ["erro", "Não foi enviado: A cota de fontes acabou."]);
    writeOut({ conectado: true, ultimo: { "resolvia/0123456789abcdef-20261213": { estado: "erro" } } });
    assert.equal(nb.status(P).texto, "Não foi enviado: o CorrerIA não disse o motivo");
    writeOut({ conectado: true, ultimo: { "resolvia/0123456789abcdef-20261213": { estado: "outro" } } });
    assert.equal(nb.status(P).estado, "fila");
    writeOut({ conectado: true, ultimo: [] });
    assert.equal(nb.status(P).estado, "fila");
  });

  it("for the screen: only the ones in use; forgotten when they leave; kept after a restart", () => {
    const { nb, share, data, log } = build({ estado: { conectado: true } });
    nb.doSend(P, PDF, "x");
    nb.doSend(J, PDF, "y");
    assert.deepEqual(nb.toScreen(new Set([P])), { conectado: true, anexos: { [P]: { estado: "fila", texto: "Na fila do CorrerIA" } } });
    nb.forget([J, "outro.pdf"]);
    nb.forget([]);
    const onceMore = new Notebook({ shareRoot: share, appDir: path.join(share, "resolvia"), dataDir: data, log });
    assert.deepEqual(Object.keys(onceMore.reg.anexos), [P]);
    assert.deepEqual(onceMore.toScreen(new Set([P, J]), false).conectado, false);
  });

  it("a registry that does not open: a warning, and it starts empty; one that cannot be written: a warning", () => {
    const data = tmpDir();
    fs.writeFileSync(path.join(data, "notebook.json"), "{quebrado");
    const log = fakeLog();
    const nb = new Notebook({ shareRoot: tmpDir(), appDir: tmpDir(), dataDir: data, log });
    assert.deepEqual(nb.reg.anexos, {});
    assert.equal(log.of("warn").length, 1);
    nb.arq = path.join(data, "nao", "existe", "notebook.json");
    nb.doSend(P, PDF, "x");
    assert.equal(log.of("warn").length, 2);
    fs.writeFileSync(path.join(data, "notebook.json"), JSON.stringify({ anexos: [] }));
    assert.deepEqual(new Notebook({ shareRoot: tmpDir(), appDir: tmpDir(), dataDir: data, log }).reg.anexos, {});
  });

  it("when: ms, seconds or a date; anything else, nothing", () => {
    assert.deepEqual([when(1_800_000_000), when(1_800_000_000_000), when("2026-12-13T21:40:00-03:00"), when("x"), when(null), when(-1)], [1_800_000_000_000, 1_800_000_000_000, Date.parse("2026-12-13T21:40:00-03:00"), null, null, null]);
  });
});
