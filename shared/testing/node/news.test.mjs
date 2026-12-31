// As novidades da versão no Sobre (shared/release-notes.js): o que sai do CHANGELOG.md. Igual nos três em Node.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const { separate, read } = await import(new URL("../rootfs/app/shared/release-notes.js", import.meta.url));

const TEXT = `# Mudanças

## 1.2.0

- **Lista**: agora em duas
  colunas, com o \`código\` e o [guia](https://exemplo.com).
- **Fotos**: maiores.

Um parágrafo solto.

## 1.1.1

  - Um item recuado.

## 1.1.0

## 0.8.0 a 0.8.5

- As primeiras.
`;

describe("as novidades da versão", () => {
  it("cada versão com os itens, um por linha; a sem linhas não aparece", () => {
    const v = separate(TEXT);
    assert.deepEqual(v.map((x) => x.versao), ["1.2.0", "1.1.1", "0.8.0"]);
    assert.deepEqual(v[0].itens, ["**Lista**: agora em duas colunas, com o código e o guia.", "**Fotos**: maiores.", "Um parágrafo solto."]);
    assert.deepEqual(v[1].itens, ["Um item recuado."]);
  });
  it("o R$ não fica sozinho no fim da linha", () => {
    const [v] = separate("## 1.0.0\n\n- **Preço**: de R$ 1.250 por US$ 900, sem o R$ solto.\n");
    assert.deepEqual(v.itens, ["**Preço**: de R$\u00a01.250 por US$\u00a0900, sem o R$ solto."]);
  });
  it("só as seis últimas, também com o fim de linha do Windows", () => {
    const t = Array.from({ length: 20 }, (_, i) => `## 1.${20 - i}.0\r\n\r\n- item ${20 - i}\r\n`).join("\r\n");
    assert.deepEqual(separate(t).map((x) => x.versao), ["1.20.0", "1.19.0", "1.18.0", "1.17.0", "1.16.0", "1.15.0"]);
    assert.deepEqual(separate(t, 1), [{ versao: "1.20.0", itens: ["item 20"] }]);
  });
  it("sem o arquivo, ou vazio: nada", (c) => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "novidades-"));
    c.after(() => fs.rmSync(dir, { recursive: true, force: true }));
    assert.deepEqual([separate(null), read([path.join(dir, "nada.md")])], [[], []]);
    fs.writeFileSync(path.join(dir, "CHANGELOG.md"), TEXT);
    assert.equal(read([path.join(dir, "nada.md"), path.join(dir, "CHANGELOG.md")])[0].versao, "1.2.0");
  });
  it("o deste app começa pela versão que está rodando", () => {
    const version = /^version:\s*"?([\d.]+)/m.exec(fs.readFileSync(path.join(ROOT, "config.yaml"), "utf8"))[1];
    assert.equal(read()[0].versao, version);
  });
});
