// Importar arquivos de texto. Cada arquivo vira um bloco e cada título ##, uma folha; o
// arquivo que o app exporta volta com a categoria, de quem é, os horários e a data de cada folha. Uma casa inventada.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import { readText, readTexts, textOf } from "../rootfs/app/services/text-files.js";
import { toMarkdown } from "../rootfs/app/data/data.js";
import { Store } from "../rootfs/app/data/store.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";
import { home } from "./fixtures/home.mjs";

after(close);
const newItem = () => new Store(tmpDir(), fakeLog());
const texts = (b) => b.folhas.map((f) => f.texto);

describe("ler um arquivo", () => {
  it("o nome vem do # ou do arquivo; cada ## é uma folha; as caixas do Markdown viram as do app", () => {
    const md = "\n# Receitas da Ana #\r\n\r\nAnotadas aos poucos.\r\n\r\n## Bolo de cenoura\r\n\r\n- [ ] Cenoura\n  * [x] Ovos\n### Cobertura\nChocolate\n\n## C#\n```\n## não é título\n```\n\n##  \n";
    const b = readText("notas/receitas.md", md);
    assert.equal(b.nome, "Receitas da Ana");
    assert.deepEqual(texts(b), ["Anotadas aos poucos.", "Bolo de cenoura\n☐ Cenoura\n  ☑ Ovos\n### Cobertura\nChocolate", "C#\n```\n## não é título\n```"]);
    const t = readText("C:\\notas\\Lista de compras.v2.txt", "Pão\nLeite\n");
    assert.deepEqual([t.nome, texts(t), t.categoria, t.arquivado], ["Lista de compras.v2", ["Pão\nLeite"], "", 0]);
    assert.equal(readText(".txt", "Oi").nome, "Sem nome");
    assert.equal(readText("Diário.md", "#  \nOi").nome, "Diário");
    for (const empty of ["", "  \n\n", "# Só o nome\n", null]) assert.equal(readText("x.md", empty), null);
  });

  it("um texto maior que a folha segue em outra, cortado no fim de uma linha", () => {
    const b = readText("diario.txt", `## Janeiro\n${"Uma linha do diário.\n".repeat(3000)}`);
    assert.equal(b.folhas.length, 2);
    assert.ok(b.folhas.every((f) => f.texto.length <= 50000));
  });

  it("as letras: UTF-8, UTF-16 e a antiga do Windows; um arquivo que não é texto é recusado", () => {
    assert.equal(textOf(Buffer.from("\ufeffPão", "utf8")), "Pão");
    assert.equal(textOf(Buffer.from("\ufeffPão", "utf16le")), "Pão");
    assert.equal(textOf(Buffer.from("\ufeffPão", "utf16le").swap16()), "Pão");
    assert.equal(textOf(Buffer.from([0x50, 0xe3, 0x6f])), "Pão");
    assert.equal(textOf(Buffer.from([0x25, 0x50, 0x00, 0x01])), null);
  });

  it("um nome que a casa já tem ganha um número, também entre os arquivos e com 200 letras", () => {
    const longText = "x".repeat(200);
    const homeOf = { blocks: [{ name: "Mercado" }, { name: "mercado 2" }, { name: longText }] };
    const names = readTexts([{ nome: "Mercado.txt", texto: "Pão" }, { nome: "mercado.md", texto: "Leite" }, { nome: "branco.txt", texto: "" }, null, { nome: `${longText}.txt`, texto: "Oi" }], homeOf).map((b) => b.nome);
    assert.deepEqual(names, ["Mercado 3", "mercado 4", `${"x".repeat(198)} 2`]);
  });
});

describe("o arquivo que o app exporta volta igual", () => {
  it("uma folha com um risco de «~~~~» ou um ``` sozinho não junta as seguintes nela; o --- do fim da última fica", () => {
    const now = new Date(2026, 10, 8, 10, 0).getTime();
    const texts = ["Treino\n~~~~~~~\ncorrida", "Receitas\n```\nbolo", "Contas\n---"];
    const data = { blocks: [], pages: texts.map((text, i) => ({ id: `pg00000000${i}`, block: "bloco000001", text, times: [], created: now + i * 60000, updated: now })) };
    assert.deepEqual(readText("a.md", toMarkdown(data, { id: "bloco000001", name: "Vários" }, {})).folhas.map((f) => f.texto), texts);
  });
  it("os textos, as datas na ordem, os horários, a categoria, de quem é e o arquivado", () => {
    const s = newItem();
    const cat = s.saveCategory({ name: "Casa" });
    const b = s.saveBlock({ name: "Reforma C#", category: cat.id, owner: "Ana", periods: ["noite", "manha"], times: ["07:30"] });
    const when = new Date(2026, 9, 3, 8, 15).getTime();
    const originals = ["Orçamentos\n\n☐ Piso\n☑ Tinta\n---", "## Um título no texto\nCategoria: nada disso", "Última\n\n---\nfim"];
    for (const [i, text] of originals.entries()) s.savePage({ block: b.id, text, created: when + i, times: i ? [] : ["09:00", "21:30"] });
    const white = s.savePage({ block: b.id, text: "", times: ["10:00"], created: when + 3 });
    const md = toMarkdown(s.data, b, s.data.periods);
    const [back] = s.bringTexts([{ nome: "Reforma C#.md", texto: md }]);
    assert.deepEqual([back.block.name, back.block.category, back.block.owner, back.block.periods.toSorted(), back.block.times], ["Reforma C# 2", cat.id, "Ana", ["manha", "noite"], ["07:30"]]);
    assert.deepEqual(back.pages.map((p) => p.text), [...originals, ""]);
    assert.deepEqual(back.pages.map((p) => p.times), [["09:00", "21:30"], [], [], white.times]);
    assert.deepEqual(back.pages.map((p) => p.created - when), [0, 1, 2, 3], "no mesmo minuto, na ordem do arquivo");
    assert.deepEqual(s.data.pages.filter((p) => p.block === back.block.id).length, 4);
    const archived = s.saveBlock({ id: b.id, archived: true });
    const ofArchived = toMarkdown(s.data, archived, s.data.periods);
    const [two] = s.bringTexts([{ nome: "x.md", texto: ofArchived.replace("Categoria: Casa", "Categoria: Outra") }]);
    assert.equal(new Date(two.block.archived).toDateString(), new Date().toDateString());
    assert.equal("category" in two.block, false);
    assert.deepEqual([two.block.periods.toSorted(), two.block.times, two.pages[0].times], [["manha", "noite"], ["07:30"], ["09:00", "21:30"]], "o arquivado volta com os horários");
    // o arquivo exportado antes, sem os horários do arquivado, continua abrindo
    const [old] = s.bringTexts([{ nome: "y.md", texto: ofArchived.replace(/Abre sozinho: .+\n\n/, "") }]);
    assert.deepEqual([!!old.block.archived, old.block.periods, old.block.times, old.pages.length], [true, [], [], 4]);
  });
});

describe("na casa", () => {
  it("os blocos novos ficam ao lado dos outros, com uma cópia guardada antes; os limites dizem o que fazer", () => {
    const s = newItem();
    const n = s.data.blocks.length;
    const [a, b] = s.bringTexts([{ nome: "Ideias.txt", texto: "## Uma\n## Outra" }, { nome: "Contas.txt", texto: "Luz" }]);
    assert.deepEqual([s.data.blocks.length, a.block.order, b.block.order], [n + 2, n, n + 1]);
    assert.notEqual(a.block.color, b.block.color);
    assert.ok(a.pages[0].created < a.pages[1].created && a.pages[1].created <= Date.now());
    const error = (itemList) => {
      try {
        s.bringTexts(itemList);
      } catch (err) {
        return err.message;
      }
      return "";
    };
    assert.equal(error([{ nome: "x.txt", texto: "" }]), "Nenhum texto nesses arquivos.");
    assert.equal(error("nada"), "Nenhum texto nesses arquivos.");
    while (s.data.blocks.length < 199) s.saveBlock({ name: "Cheio" });
    assert.equal(error([{ nome: "a.txt", texto: "a" }, { nome: "b.txt", texto: "b" }]), "");
    assert.equal(s.data.blocks.length, 201, "entram todos");
  });

  it("pelo Importar do servidor: só quem administra, e as telas recebem os blocos", async () => {
    const s = await enable(home(Date.now()));
    const beto = await s.tela("u-beto");
    const send = (body, who) => fetch(`${s.url}/api/import`, { method: "POST", headers: { "x-file-name": "textos.json", "x-remote-user-id": who }, body: JSON.stringify(body) });
    const r = await send({ textos: [{ nome: "Ideias.md", texto: "# Ideias da Ana\n## Uma\n☐ Fazer\n## Duas" }] }, "u-ana");
    assert.deepEqual([r.status, await r.json()], [200, { blocks: 1, pages: 2 }]);
    const notice = await until(() => beto.avisos.find((e) => e.kind === "block_restored"));
    assert.deepEqual([notice.block.name, notice.pages.map((p) => p.text)], ["Ideias da Ana", ["Uma\n☐ Fazer", "Duas"]]);
    const bad = await send({ textos: [] }, "u-ana");
    assert.deepEqual([bad.status, (await bad.json()).error], [400, "Nenhum texto nesses arquivos."]);
  });
});
