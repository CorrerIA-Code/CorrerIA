// No servidor de verdade: dois itens juntados no InventarIA (o Juntar de lá). O bloco ligado ao que saiu aparece no que ficou, e as telas abertas
// sabem na hora; trazido de volta lá, o item tem o bloco dele de novo (a 1.129.7 trocava o id no arquivo, e o bloco não voltava). O InventarIA é de
// mentira; a casa, inventada.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { home } from "./fixtures/home.mjs";
import { kept, httpServer, tmpDir } from "./_helpers.mjs";
import { enable, close, until } from "./_server.mjs";

const answers = (res, body) => (res.writeHead(200, { "content-type": "application/json" }), res.end(JSON.stringify(body)));
const TV = { id: "tv", nome: "TV da sala", comodo: "sala" };
const STALE_ITEM = { id: "tv-2", nome: "Televisão", comodo: "sala" };
let items = [TV, STALE_ITEM];
let inv;
let app;
let asks;

const seenItems = async (n = 2) => (await asks("bootstrap")).data.blocks.slice(0, n).map((b) => b.equips);
/** O equips do bloco n no arquivo, gravado um pouco depois da resposta. */
const inArchive = async (n, correct, why) => {
  const le = () => kept(app.dir).blocks[n].equips || [];
  for (let i = 0; i < 60 && String(le()) !== String(correct); i++) await new Promise((r) => setTimeout(r, 50));
  assert.deepEqual(le(), correct, why);
};
/** Os blocos que os avisos trouxeram desde a última vez; a ida e volta garante que o do último pedido já chegou. */
const notices = async () => {
  await asks("rooms/get");
  return asks.avisos.splice(0).filter((a) => a.kind === "block").map((a) => a.block.equips);
};

before(async () => {
  inv = await httpServer((req, res) => answers(res, req.url.endsWith("/comodos") ? { versao: "1.226.1", comodos: [{ id: "sala", nome: "Sala", itens: 2 }] } : { itens: items }));
  const dir = tmpDir("memoria-juntados-");
  fs.mkdirSync(path.join(dir, "share", "inventario"), { recursive: true });
  fs.writeFileSync(path.join(dir, "share", "inventario", "integracao.json"), JSON.stringify({ url: inv.url, chave: "chave-de-teste" }));
  const data = home();
  data.app = { ...data.app, equips_on: true, rooms_on: true, correria: true };
  data.blocks[0].equips = ["tv-2", "fogao"];
  data.blocks[1].equips = ["tv", "tv-2"];
  delete data.blocks[2].equips;
  app = await enable(data, { dir });
  asks = await app.tela("u-ana");
});
after(async () => {
  await close();
  if (inv) await inv.close();
});

describe("os itens juntados no InventarIA", () => {
  it("o bloco aparece em quem ficou, sem repetir, e a tela aberta sabe uma vez", async () => {
    assert.deepEqual(await seenItems(), [["tv-2", "fogao"], ["tv", "tv-2"]], "os dois existem lá: nada muda");
    const before = (await asks("bootstrap")).data.blocks[0].updated;
    asks.avisos.length = 0;
    items = [{ ...TV, juntados: ["tv-2"] }];
    await asks("rooms/refresh");
    assert.deepEqual(await seenItems(), [["tv", "fogao"], ["tv"]]);
    assert.equal((await asks("bootstrap")).data.blocks[0].updated, before, "não conta como uma mudança do bloco");
    assert.deepEqual(await notices(), [["tv", "fogao"], ["tv"]]);
    await asks("rooms/refresh");
    assert.deepEqual(await notices(), []);
    await inArchive(0, ["tv-2", "fogao"], "o arquivo segue com os de antes");
    await inArchive(1, ["tv", "tv-2"]);
  });

  it("salvar o bloco na tela não perde o id de antes; o que a pessoa tira sai", async () => {
    const block = (await asks("bootstrap")).data.blocks[0];
    const wasSaved = await asks("block/save", { block: { ...block, equips: ["tv", "geladeira"] } });
    assert.deepEqual(wasSaved.equips, ["tv", "geladeira"], "a tela recebe como mandou");
    assert.deepEqual(await notices(), [["tv", "geladeira"]]);
    await inArchive(0, ["tv-2", "geladeira"]);
    const other = (await asks("bootstrap")).data.blocks[1];
    await asks("block/save", { block: { ...other, equips: [] } });
    await inArchive(1, [], "tirado na tela, os dois saem");
    await asks("block/save", { block: { ...other, equips: ["tv"] } });
    await inArchive(1, ["tv"]);
    assert.ok((await asks("block/save", { block: { name: "Receitas da Ana", equips: ["tv"] } })).id, "um bloco novo");
  });

  it("1.129.9: com muitos itens, tudo o que a pessoa põe fica", async () => {
    const block = (await asks("bootstrap")).data.blocks[2];
    const eight = Array.from({ length: 8 }, (_, i) => `item-${i}`);
    items = [TV, STALE_ITEM];
    await asks("rooms/refresh");
    assert.equal((await asks("block/save", { block: { ...block, equips: ["tv", "tv-2", ...eight] } })).equips.length, 10);
    items = [{ ...TV, juntados: ["tv-2"] }];
    await asks("rooms/refresh");
    assert.deepEqual((await seenItems(3))[2], ["tv", ...eight], "na tela, nove");
    assert.deepEqual((await asks("block/save", { block: { ...block, equips: ["tv", ...eight, "novo"] } })).equips, ["tv", ...eight, "novo"]);
    await inArchive(2, ["tv", "tv-2", ...eight, "novo"]);
    await asks("block/save", { block: { ...block, equips: [] } });
    await inArchive(2, []);
  });

  it("1.129.9: a ficha do InventarIA recebe as anotações de todos pelo item que ficou", async () => {
    const { chave: key, anotacoes: annotations } = JSON.parse(fs.readFileSync(path.join(app.share, "integracao.json"), "utf8"));
    const src = async (item) => (await (await fetch(`${app.url}${annotations}?item=${item}`, { headers: { authorization: `Bearer ${key}` } })).json()).anotacoes.length;
    assert.deepEqual([await src("tv"), await src("tv-2"), await src("geladeira")], [3, 0, 1]);
  });

  it("trazido de volta lá, o item tem o bloco dele de novo", async () => {
    await notices();
    items = [TV, STALE_ITEM];
    await asks("rooms/refresh");
    assert.deepEqual(await seenItems(), [["tv-2", "geladeira"], ["tv"]]);
    assert.deepEqual(await notices(), [["tv-2", "geladeira"]]);
  });
});

describe("1.129.11: o item cadastrado agora no InventarIA", () => {
  const tool = async (name, arguments_) => {
    const { chave: key } = JSON.parse(fs.readFileSync(path.join(app.share, "correria.json"), "utf8"));
    const r = await fetch(`${app.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: arguments_ }) });
    return { status: r.status, ...(await r.json()) };
  };
  it("a ferramenta lê o InventarIA de novo antes de dizer que não existe", async () => {
    items = [TV, STALE_ITEM, { id: "cafeteira", nome: "Cafeteira", comodo: "sala" }];
    const r = await tool("novo_bloco", { nome: "Manual da cafeteira", equipamentos: ["Cafeteira"] });
    assert.equal(r.status, 200, JSON.stringify(r));
    assert.deepEqual((await asks("bootstrap")).data.blocks.find((b) => b.name === "Manual da cafeteira").equips, ["cafeteira"]);
    const nothingVal = await tool("resumo", { equipamento: "Batedeira" });
    assert.match(JSON.stringify(nothingVal), /Equipamento não encontrado: Batedeira/);
  });
});

describe("as opções que vêm no backup valem na hora", () => {
  it("numa instalação nova, os cômodos aparecem e o InventarIA fica sabendo das anotações; com os sensores desligados no arquivo, eles saem", async () => {
    const dir = tmpDir("memoria-volta-");
    fs.cpSync(path.join(app.dir, "share", "inventario"), path.join(dir, "share", "inventario"), { recursive: true });
    const data = home();
    data.app = { ...data.app, sensor: true, rooms_on: false, equips_on: false };
    const newOne = await enable(data, { dir });
    const screen = await newOne.tela("u-ana");
    const sensorThere = async () => (await fetch(`${newOne.ha}/states/sensor.memoria_agora`, { headers: { authorization: "Bearer dev" } })).status === 200;
    const inFile = () => JSON.parse(fs.readFileSync(path.join(newOne.share, "integracao.json"), "utf8")).anotacoes;
    const wait = async (fn) => {
      for (let i = 0; i < 100 && !(await fn()); i++) await new Promise((r) => setTimeout(r, 50));
      return fn();
    };
    assert.ok(await wait(sensorThere), "o sensor de antes");
    assert.equal(inFile(), undefined);
    const backup = { ...data, app: { ...data.app, sensor: false, rooms_on: true, equips_on: true } };
    const res = await fetch(`${newOne.url}/api/import`, { method: "POST", body: JSON.stringify(backup), headers: { "x-file-name": "casa.json", "x-remote-user-id": "u-ana" } });
    assert.equal(res.status, 200);
    await until(inFile);
    assert.ok(await wait(async () => (await screen("bootstrap")).rooms.comodos.length === 1), "os cômodos, sem esperar a próxima leitura");
    assert.ok(await wait(async () => !(await sensorThere())), "o sensor sai do Home Assistant");
  });
});
