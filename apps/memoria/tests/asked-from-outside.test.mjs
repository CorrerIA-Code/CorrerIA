// O que os outros apps pedem com a chave (routes/other-apps.js): quem é a pessoa que pede, quem fica como autor, o que se responde a um pedido que não
// se lê, e a casa com o Home Assistant fora do ar. As funções de verdade, sem abrir porta; uma casa inventada.
import { after, before, beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { home } from "./fixtures/home.mjs";
import { httpServer } from "./_helpers.mjs";
import { ask, openPieces, openScreen, person } from "./_pieces.mjs";

const GROCERY = "mercado0001";
let pieces;
let routes;
let site;
before(async () => {
  pieces = await openPieces({ MEMORIA_SITE_TESTE: "1" });
  routes = { ...(await import("../rootfs/app/routes/other-apps.js")), ...(await import("../rootfs/app/routes/data.js")) };
  const recipe = { "@type": "Recipe", name: "Bolo de fubá", recipeIngredient: ["2 ovos", "1 xícara de fubá"], recipeInstructions: ["Misture tudo.", "Asse por 40 minutos."], image: "/bolo.jpg" };
  site = await httpServer((req, res) => {
    if (req.url === "/bolo.jpg") return res.writeHead(200, { "content-type": "image/jpeg" }).end("isto não é uma foto");
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" }).end(`<html><script type="application/ld+json">${JSON.stringify(recipe)}</script></html>`);
  });
});
after(() => site.close());
beforeEach(() => {
  pieces.store.replaceAll(home(Date.now()), "teste");
  pieces.store.saveSettings({ app: { correria: true } });
  pieces.historyLog.zerar();
});

/** Uma ferramenta pedida pelo CorrerIA. */
const tool = (nome, argumentos = {}, pessoa = undefined) => ask(routes.handleTools, { method: "POST", headers: { authorization: `Bearer ${pieces.correria.chave()}` }, body: { nome, argumentos, ...(pessoa === undefined ? {} : { pessoa }) } });
const now = (query = "") => ask(routes.handleNow, { url: `/api/integracao/agora${query}`, headers: { authorization: `Bearer ${pieces.integration.key()}` } });
const writes = (pessoa) => tool("nova_folha", { bloco: GROCERY, texto: "Pão" }, pessoa);
const authors = () => pieces.historyLog.estado().edicoes.map(([, , who]) => who);

// Primeiro, antes de a lista das pessoas ser lida uma vez
describe("com o Home Assistant fora do ar desde que o app abriu", () => {
  before(() => {
    pieces.house.was = pieces.ha.sendNow;
    pieces.ha.sendNow = async () => Promise.reject(new Error("fora do ar"));
    pieces.ha.ready = false;
  });
  after(() => {
    pieces.ha.sendNow = pieces.house.was;
    pieces.ha.ready = true;
  });

  it("quem pede fica com o nome que veio, e a folha escrita é dele", async () => {
    const r = await tool("resumo", {}, { id: "person.ana", nome: " Ana " });
    assert.equal(r.status, 200);
    assert.equal(JSON.parse(r.body.texto).agora.pessoa, "Ana");
    assert.equal((await writes({ nome: "Ana" })).status, 200);
    assert.deepEqual(authors(), ["Ana"]);
  });

  it("a folha de agora responde com o nome que veio, mas não com o código de uma pessoa", async () => {
    assert.deepEqual([(await now("?pessoa=Ana")).body.pessoa, (await now("?pessoa=person.ana")).body.pessoa], ["Ana", ""]);
  });
});

describe("quem pede uma ferramenta", () => {
  it("sem dizer quem é, o pedido vale e ninguém fica como autor", async () => {
    for (const none of [undefined, null, "Ana", 5]) assert.equal((await writes(none)).status, 200, String(none));
    assert.deepEqual(authors(), [""]);
  });

  it("a pessoa da casa pelo código ou pelo nome fica como autora com o nome dela na casa, e não com o que veio", async () => {
    await writes({ id: "person.ana", nome: "Aninha" });
    await writes({ nome: "beto" });
    assert.deepEqual(authors().sort(), ["Ana", "Beto"]);
  });

  it("quem não é da casa fica como autor com o nome que veio, ou com o código, sem nome", async () => {
    await writes({ id: "555", nome: "Davi" });
    await writes({ id: "person.aurora" });
    assert.deepEqual(authors().sort(), ["Davi", "person.aurora"]);
    assert.equal(JSON.parse((await tool("resumo", {}, { nome: "Davi" })).body.texto).agora.pessoa, undefined, "mas o Agora é o da casa toda");
  });

  it("o Só eu vejo só liga para quem não se confunde com outra pessoa: pelo código, ou por um nome que é de uma só", async () => {
    const hide = async (pessoa) => {
      const r = await tool("novo_bloco", { nome: "Diário", so_eu_vejo: true }, pessoa);
      const block = pieces.store.data.blocks.find((b) => b.name === "Diário");
      if (block) pieces.store.deleteBlock(block.id);
      return [r.status, block && block.so];
    };
    assert.deepEqual(await hide({ id: "person.ana", nome: "Aninha" }), [200, "u-ana"]);
    assert.deepEqual(await hide({ nome: "Beto" }), [200, "u-beto"]);
    assert.deepEqual(await hide({ nome: "Davi" }), [400, undefined]);
    const was = pieces.house.list;
    pieces.house.list = [...was, person("ana_2", "Ana", "u-ana-2")];
    await pieces.people.peopleSafe(true);
    try {
      assert.deepEqual(await hide({ nome: "Ana" }), [400, undefined], "há duas pessoas com esse nome");
      assert.deepEqual(await hide({ id: "person.ana_2", nome: "Ana" }), [200, "u-ana-2"]);
    } finally {
      pieces.house.list = was;
      await pieces.people.peopleSafe(true);
    }
  });

  it("a receita de um link é escrita por quem pediu; a foto que não é uma foto fica de fora, e a folha nasce", async () => {
    pieces.store.saveSettings({ app: { receita_on: true } });
    const r = await tool("receita_do_link", { url: `${site.url}/bolo`, bloco: GROCERY }, { id: "person.ana", nome: "Aninha" });
    assert.equal(r.status, 200, JSON.stringify(r.body));
    assert.match(r.body.texto, / Sem a foto\./);
    const page = pieces.store.data.pages.at(-1);
    assert.match(page.text, /^Bolo de fubá\n/);
    assert.equal(page.text.includes("[Foto "), false);
    assert.deepEqual(authors(), ["Ana"]);
  });
});

describe("um pedido que não se lê", () => {
  const raw = (body) => ask(routes.handleTools, { method: "POST", headers: { authorization: `Bearer ${pieces.correria.chave()}` }, body });

  it("sem ser um pedido: diz que o JSON não vale; grande demais: diz que é grande", async () => {
    for (const body of ["{", "null", "5", '"texto"']) assert.deepEqual([(await raw(body)).status, (await raw(body)).body], [400, { erro: "JSON inválido." }], body);
    const big = await raw(Buffer.alloc(23 * 1024 * 1024, 32));
    assert.deepEqual([big.status, big.body], [413, { erro: "Pedido grande demais." }]);
  });

  it("sem a chave, ou com a de outra ligação, nada responde", async () => {
    const wrong = { authorization: `Bearer ${pieces.integration.key()}` };
    for (const headers of [{}, wrong]) assert.equal((await ask(routes.handleTools, { headers })).status, 401);
    for (const route of [routes.handleNow, routes.handleNotes, routes.handleSheets]) assert.equal((await ask(route, { headers: { authorization: `Bearer ${pieces.correria.chave()}` } })).status, 401);
  });
});

describe("a folha de agora, para a CronologIA", () => {
  it("é a de quem está olhando; com o Controle por pessoa desligado, a da casa toda", async () => {
    assert.deepEqual([(await now("?usuario=u-ana")).body.pessoa, (await now("?pessoa=person.beto")).body.pessoa, (await now()).body.pessoa, (await now("?usuario=u-tablet")).body.pessoa], ["Ana", "Beto", "", ""]);
    pieces.store.saveSettings({ app: { owners_off: true } });
    assert.equal((await now("?usuario=u-ana&pessoa=Ana")).body.pessoa, "");
  });

  it("os blocos todos só vão quando são pedidos", async () => {
    assert.equal("blocos" in (await now()).body, false);
    assert.equal("blocos" in (await now("?blocos=0")).body, false);
    assert.equal((await now("?blocos=1")).body.blocos.length, 4);
  });
});

describe("importar pela tela", () => {
  const sends = (body, headers = {}) => ask(routes.handleImport, { method: "POST", url: "/api/import", headers: { "x-remote-user-id": "u-ana", ...headers }, body });

  it("quem não administra não importa nada", async () => {
    const was = structuredClone(pieces.store.data.blocks);
    for (const user of ["u-beto", "u-tablet"]) assert.equal((await sends(JSON.stringify({ blocks: [], pages: [] }), { "x-remote-user-id": user })).status, 403, user);
    assert.deepEqual(pieces.store.data.blocks, was);
  });

  it("o arquivo que não é um backup é recusado com o recado e o código, e a casa fica como estava", async () => {
    const was = structuredClone(pieces.store.data.blocks);
    const r = await sends("isto não é um backup", { "x-file-name": "notas.json" });
    assert.deepEqual([r.status, r.body], [400, { error: "Este arquivo não é um backup do MemorIA. Escolha o arquivo de um Exportar ou de um backup.", code: "invalid_format" }]);
    assert.deepEqual(pieces.store.data.blocks, was);
  });

  it("o nome do arquivo que entrou fica no registro, e as telas recebem a casa nova", async () => {
    const beto = await openScreen(pieces, "u-beto");
    const { log } = await import("../rootfs/app/shared/http.js");
    const said = [];
    const was = log.info;
    log.info = (m) => said.push(m);
    try {
      const data = { blocks: [{ id: "festa000001", name: "Festa" }], pages: [] };
      assert.deepEqual((await sends(JSON.stringify(data), { "x-file-name": encodeURIComponent("cópia de março.json") })).body, { blocks: 1, pages: 0 });
    } finally {
      log.info = was;
    }
    assert.ok(said.some((m) => m.includes("importado de cópia de março.json")), said.join("\n"));
    assert.deepEqual(beto.news("reset").map((e) => e.data.blocks.map((b) => b.name)), [["Festa"]]);
  });
});
