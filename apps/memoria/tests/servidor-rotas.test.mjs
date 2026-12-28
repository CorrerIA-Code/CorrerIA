// As rotas do servidor de verdade que nenhum outro teste pedia: quem não administra e o Baixar banco, o Importar e o Começar do zero; o PDF do
// Wi-Fi; corrigir o que a IA escreveu de uma foto; um pedido grande demais. Uma casa inventada.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { casa } from "./fixtures/home.mjs";
import { fechar, ligar } from "./_servidor.mjs";

let c, ana, beto;
const FERIAS = "pg000000005";
const pede = (rota, quem, resto = {}) => fetch(`${c.url}${rota}`, { ...resto, headers: { "x-remote-user-id": quem, ...resto.headers } });
before(async () => {
  c = await ligar(casa(Date.now()));
  [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
});
after(async () => {
  for (const t of [ana, beto]) if (t) t.ws.close();
  await fechar();
});

describe("só quem administra", () => {
  it("o Baixar banco: um banco que abre em outro programa, sem o bloco Só eu vejo dos outros nem a senha do Wi-Fi", async () => {
    await beto("block/save", { block: { name: "Presente da Ana", so: true } });
    await ana("wifi/save", { page_id: FERIAS, wifi: { rede: "Casa Aurora Visitas", senha: "cafe-quente" } });
    const nao = await pede("/api/export/banco", "u-beto");
    assert.equal(nao.status, 403);
    assert.match((await nao.json()).error, /administra/);
    const r = await pede("/api/export/banco", "u-ana");
    assert.equal(r.status, 200);
    assert.match(r.headers.get("content-disposition"), /filename="memoria-\d{4}-\d{2}-\d{2}\.db"/);
    const bytes = Buffer.from(await r.arrayBuffer());
    assert.equal(bytes.subarray(0, 15).toString(), "SQLite format 3");
    for (const segredo of ["cafe-quente", "Presente da Ana"]) assert.equal(bytes.includes(segredo), false, segredo);
    const arq = path.join(c.dir, "baixado.db");
    fs.writeFileSync(arq, bytes);
    const db = new DatabaseSync(arq, { readOnly: true });
    try {
      assert.ok(db.prepare("select count(*) n from sqlite_master where type in ('table','view')").get().n > 0);
    } finally {
      db.close();
    }
  });

  it("o Importar: recusado antes de ler o arquivo, e nada fica para trás", async () => {
    const antes = (await ana("bootstrap")).data.blocks.length;
    const r = await pede("/api/import", "u-beto", { method: "POST", body: JSON.stringify({ blocks: [] }), headers: { "x-file-name": "%E0%A4%A" } });
    assert.equal(r.status, 403);
    assert.equal((await ana("bootstrap")).data.blocks.length, antes);
    assert.deepEqual(fs.readdirSync(c.dir).filter((n) => n.startsWith("importar-")), []);
  });

  it("um arquivo que não é do MemorIA, com o nome quebrado: diz o que houve e nada muda", async () => {
    const r = await pede("/api/import", "u-ana", { method: "POST", body: "isto não é um backup", headers: { "x-file-name": "%E0%A4%A" } });
    assert.equal(r.status, 400);
    assert.ok((await r.json()).error.length > 10);
    assert.deepEqual(fs.readdirSync(c.dir).filter((n) => n.startsWith("importar-")), []);
  });
});

describe("o Wi-Fi da visita no papel", () => {
  it("o PDF da folha que tem; a que não tem, 404", async () => {
    await ana("wifi/save", { page_id: FERIAS, wifi: { rede: "Casa Aurora Visitas", senha: "cafe-quente" } });
    const r = await pede(`/wifi.pdf?folha=${FERIAS}`, "u-ana");
    assert.deepEqual([r.status, r.headers.get("content-type")], [200, "application/pdf"]);
    assert.equal(Buffer.from(await r.arrayBuffer()).subarray(0, 5).toString(), "%PDF-");
    for (const id of ["pg000000001", "constructor", ""]) {
      const x = await pede(`/wifi.pdf?folha=${id}`, "u-ana");
      assert.deepEqual([x.status, await x.text()], [404, "Esta folha não tem Wi-Fi."], id);
    }
  });
});

describe("corrigir o que a IA escreveu de uma foto", () => {
  it("a foto que não está na folha e a folha apagada em outro aparelho: a tela diz qual é", async () => {
    await assert.rejects(ana("page/foto", { page_id: FERIAS, foto: "abcd1234", texto: "O recibo" }), { code: "gone", message: "Esta foto não está mais na folha" });
    await assert.rejects(ana("page/foto", { page_id: "pg999999999", foto: "abcd1234", texto: "O recibo" }), { code: "gone", message: "Esta folha foi apagada em outro aparelho" });
  });
});

describe("um pedido que não é o esperado", () => {
  it("as figuras dos emojis: 3 MB é o limite, e o que não é JSON é recusado", async () => {
    const grande = await pede("/relatorio/emojis", "u-ana", { method: "POST", body: "x".repeat(3_000_001) });
    assert.deepEqual([grande.status, (await grande.json()).error], [413, "Grande demais"]);
    assert.ok((await pede("/relatorio/emojis", "u-ana", { method: "POST", body: "{quebrado" })).status >= 400);
  });

  it("um endereço e um método que não existem: 404, e o servidor segue de pé", async () => {
    for (const [rota, resto] of [["/api/export/xml", {}], ["/foto/abcd1234", {}], ["/nada", {}], ["/", { method: "DELETE" }]]) assert.equal((await pede(rota, "u-ana", resto)).status, 404, rota);
    assert.equal((await pede("/", "u-ana")).status, 200);
  });

  it("o Só eu vejo sem um login: diz para abrir pelo Home Assistant", async () => {
    const semLogin = await c.tela();
    try {
      await assert.rejects(semLogin("block/save", { block: { name: "Segredo", so: true } }), { code: "invalid_format", message: /com o seu login/ });
    } finally {
      semLogin.ws.close();
    }
  });
});
