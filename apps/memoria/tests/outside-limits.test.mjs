// O que sai para os outros apps e o que se lê da internet, nos cantos: o bloco em partes para o Gemini Notebook (integrations/notebook.js), os trechos para
// a CronologIA e o InventarIA (shared-now.js), a lista de compras (shopping-list.js), a página de um site (web-page.js) e os desenhos dos emojis
// (reports/emojis.js). Os sites são deste computador, e a casa é inventada.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Notebook, blockMarkdown, partsOf } from "../rootfs/app/integrations/notebook.js";
import { Integration, clockOf, cutMarked, homeBlocks, itemAnnotations } from "../rootfs/app/integrations/shared-now.js";
import { Shopping } from "../rootfs/app/integrations/shopping-list.js";
import { Pages, validAddress } from "../rootfs/app/integrations/web-page.js";
import { Emojis, SIZE, oneEmoji } from "../rootfs/app/reports/emojis.js";
import { fakeLog, httpServer, tmpDir } from "./_helpers.mjs";

describe("o bloco para o Gemini Notebook", () => {
  const size = (t) => Buffer.byteLength(t);

  it("as folhas vão na ordem em que foram criadas, qualquer que seja a ordem em que estão guardadas", () => {
    const page = (id, created) => ({ id, block: "b1", text: `Folha ${id}\ntexto`, created });
    const md = blockMarkdown({ pages: [page("d", 30), page("b", 10), page("a", 20), page("c", 10)] }, { id: "b1", name: "Diário" });
    assert.deepEqual(md.match(/^## .*/gm), ["## Folha b", "## Folha c", "## Folha a", "## Folha d"]);
  });

  it("o texto que cabe vai inteiro, com o último byte; um a mais, e são duas partes", () => {
    const md = `# Diário\n\n${"bom dia\n".repeat(40)}`;
    assert.deepEqual(partsOf(md, "Diário", size(md)), [md]);
    assert.equal(partsOf(md, "Diário", size(md) - 1).length, 2);
  });

  it("cada parte enche até o último byte e nunca passa dele, com o título dela na conta", () => {
    const line = (n) => "x".repeat(n - 1); // n bytes, com a quebra de linha
    // a 1ª: «# N» e a linha vazia (5 bytes) e quatro de 100: 405. A 2ª: «# N (parte 2)» e a vazia (15), três de 100 e uma de 90: 405
    const text = (last) => ["# N", "", ...Array(7).fill(line(100)), line(last), "fim"].join("\n");
    const parts = partsOf(text(90), "N", 405);
    assert.deepEqual(parts.map((p) => p.split("\n").filter((l) => l.startsWith("x")).length), [4, 4, 0]);
    assert.deepEqual(parts.slice(0, 2).map(size), [405, 405]);
    const over = partsOf(text(91), "N", 405);
    assert.deepEqual(over.map((p) => p.split("\n").filter((l) => l.startsWith("x")).length), [4, 3, 1]);
    for (const p of [...parts, ...over]) assert.ok(size(p) <= 405, String(size(p)));
  });

  it("só uma linha que não cabe numa parte é cortada", () => {
    const lines = (n) => partsOf(["# N", "", "a".repeat(n), "b".repeat(150), "c".repeat(150)].join("\n"), "N", 405).join("").split("\n").filter((l) => /^a/.test(l)).map((l) => l.length);
    assert.deepEqual([lines(204), lines(205)], [[204], [51, 154]], "numa parte de 405, a linha vai até 205 bytes, com a quebra");
  });

  it("o que o CorrerIA escreveu pela metade não derruba o status: o bloco continua na fila", () => {
    const share = tmpDir("memoria-nb-");
    const nb = new Notebook({ shareRoot: share, appDir: path.join(share, "memoria"), dataDir: tmpDir("memoria-nb-dados-"), log: fakeLog(), textMax: () => 1e6 });
    const { slugs } = nb.doSend({ pages: [] }, { id: "b1", name: "Diário" });
    const says = (x) => {
      const file = path.join(share, "correria", "notebook", "estado.json");
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, JSON.stringify({ conectado: true, ultimo: { [`memoria/${slugs[0]}`]: x } }));
      fs.utimesSync(file, new Date(), new Date(Date.now() + says.n++ * 1000));
      return nb.status("b1").estado;
    };
    says.n = 1;
    assert.deepEqual([null, "texto", 5, {}, { estado: "outro" }, { estado: "repetido" }].map(says), ["fila", "fila", "fila", "fila", "fila", "repetido"]);
  });
});

describe("os trechos para os outros apps", () => {
  it("o relógio de quem olha só vale com uma hora e um dia que existem", () => {
    const server = new Date(2026, 11, 20, 10);
    for (const [h, d] of [["10:00", "2026-02-30"], ["10:00", "2026-13-05"], ["10:00", "2026-00-10"], ["24:00", "2026-12-20"], ["10:00", ""]]) assert.equal(clockOf(h, d, server), server, `${h} ${d}`);
    assert.equal(clockOf("23:45", "2026-12-31", server).getTime(), new Date(2026, 11, 31, 23, 45).getTime());
  });

  it("o texto com as marcas é cortado no fim de uma linha, e com as reticências nunca passa do tamanho", () => {
    assert.equal(cutMarked("**12345**\n6789", 10), "**12345**\n6789", "dez letras cabem em dez");
    assert.equal(cutMarked("**12345**\n789\nabc", 10), "**12345**\n789…");
    assert.equal(cutMarked("**12345**\n7890\nabc", 10), "**12345**…");
    assert.equal(cutMarked("**12345678901**\nabc", 10), null);
  });

  it("numa casa com texto demais, o bloco que passa do espaço vai só com o começo; o de 1.500 letras ainda vai inteiro", () => {
    const blocks = [];
    const pages = [];
    const add = (id, text) => (blocks.push({ id, name: id, order: blocks.length }), pages.push({ id: `p-${id}`, block: id, text, created: 1, updated: 1 }));
    for (let i = 0; i < 40; i++) add(`cheio${i}`, "x".repeat(50000)); // 2 milhões de letras: o espaço acabou
    add("cabe", "y".repeat(1500));
    add("não cabe", `${"z".repeat(1600)} **fim**`);
    const got = homeBlocks({ blocks, pages });
    const of = (id) => got.find((b) => b.bloco === id);
    assert.equal(of("cheio39").texto.length, 50000);
    assert.equal(of("cabe").texto, "y".repeat(1500));
    assert.equal(of("não cabe").texto, `${"z".repeat(1499)}…`);
    assert.equal("texto_formatado" in of("não cabe"), false, "o negrito ficou na parte que não foi");
    assert.equal("texto_formatado" in of("cabe"), false);
  });

  it("a anotação de um equipamento diz a última mudança, do bloco ou da folha, e o trecho tem até 140 letras", () => {
    const day = (n) => Date.UTC(2026, 11, n);
    const note = (block, pages) => itemAnnotations({ blocks: [{ id: "b1", name: "TV", equips: ["tv"], ...block }], pages: pages.map((p, i) => ({ id: `p${i}`, block: "b1", ...p })) }, "tv")[0];
    assert.equal(note({ updated: day(9) }, [{ text: "x", updated: day(5) }]).atualizada, "2026-12-09T00:00:00.000Z");
    assert.equal(note({ updated: day(5) }, [{ text: "x", updated: day(7) }, { text: "y", updated: day(6) }]).atualizada, "2026-12-07T00:00:00.000Z");
    assert.equal(note({ updated: day(5) }, []).atualizada, "2026-12-05T00:00:00.000Z");
    const excerpt = (n) => note({ updated: day(5) }, [{ text: `Título\n${"a".repeat(n)}`, updated: day(6) }]).trecho;
    assert.deepEqual([excerpt(140), excerpt(141)], ["a".repeat(140), `${"a".repeat(139)}…`]);
  });

  it("o endereço deste app que os outros leem é o que foi dito de fora, quando foi", () => {
    const was = process.env.MEMORIA_URL_INTERNA;
    process.env.MEMORIA_URL_INTERNA = "http://memoria.exemplo:8099/";
    try {
      const dir = tmpDir("memoria-endereco-");
      new Integration({ dataDir: dir, shareDir: path.join(dir, "share"), port: 8099, version: "1.0.0", log: fakeLog() }).publish();
      const said = JSON.parse(fs.readFileSync(path.join(dir, "share", "integracao.json"), "utf8"));
      assert.deepEqual([said.app, said.url], ["memoria", "http://memoria.exemplo:8099"]);
    } finally {
      if (was === undefined) delete process.env.MEMORIA_URL_INTERNA;
      else process.env.MEMORIA_URL_INTERNA = was;
    }
  });
});

describe("pela rede", () => {
  let site;
  let pages;
  before(async () => {
    site = await httpServer((req, res, body) => {
      const [, kind, n] = req.url.split("/");
      if (kind === "desvio") return Number(n) ? res.writeHead(302, { location: `/desvio/${n - 1}` }).end() : res.writeHead(200, { "content-type": "text/html" }).end("chegou");
      if (kind === "status") return res.writeHead(Number(n), { "content-type": "text/html", ...(req.url.endsWith("/com") ? { location: "/desvio/0" } : {}) }).end("corpo");
      if (kind === "tamanho") return res.writeHead(200, { "content-type": "text/html" }).end("x".repeat(Number(n)));
      const asked = JSON.parse(body.toString("utf8"));
      const items = [null, { nome: "Ovos", item: "Ovos brancos", na_lista: true }, { item: "sem nome" }, "texto"];
      return res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify(asked.acao === "saber_varios" ? { itens: items } : { postos: asked.nomes }));
    });
    pages = new Pages({ publico: () => true, porta: true });
  });
  after(() => site.close());

  const opens = (url, options) => pages.abre(`${site.url}/${url}`, options).then((r) => r.dados.toString("utf8"), (e) => e.code);

  it("um endereço com o nome de um usuário é recusado, com ou sem a senha", () => {
    for (const bad of ["https://ana@exemplo.com.br", "https://ana:x@exemplo.com.br", "https://:x@exemplo.com.br"]) assert.throws(() => validAddress(bad), (e) => e.code === "endereco", bad);
    assert.equal(validAddress("exemplo.com.br/bolo").href, "https://exemplo.com.br/bolo");
  });

  it("segue até cinco desvios; no sexto, desiste", async () => {
    assert.deepEqual([await opens("desvio/5"), await opens("desvio/6")], ["chegou", "site"]);
  });

  it("só um desvio de verdade é seguido: uma página que também traz um endereço é lida, e um erro continua um erro", async () => {
    assert.equal(await opens("status/200/com"), "corpo");
    assert.equal(await opens("status/300/com"), "chegou");
    for (const url of ["status/300", "status/304", "status/400/com", "status/401/com", "status/403"]) assert.equal(await opens(url), "barrou", url);
    assert.equal(await opens("status/404/com"), "sumiu");
  });

  it("a página do tamanho do limite é lida; um byte a mais, não", async () => {
    assert.equal((await opens("tamanho/1000", { max: 1000 })).length, 1000);
    assert.equal(await opens("tamanho/1001", { max: 1000 }), "grande");
  });

  it("na lista de compras, vai o nome de duas letras ou mais, e do que volta só vale o que tem nome", async () => {
    const share = tmpDir("memoria-compras-");
    fs.mkdirSync(path.join(share, "economia"), { recursive: true });
    fs.writeFileSync(path.join(share, "economia", "integracao.json"), JSON.stringify({ url: site.url, chave: "chave-inventada", compras: "/api/compras", compras_de: ["MemorIA"] }));
    const shop = new Shopping({ shareDir: share });
    assert.deepEqual((await shop.por([" Pó ", "x", "", null, "Ovos", "Ovos"])).postos, ["Pó", "Ovos"]);
    const { itens } = await shop.saber(["Ovos"]);
    assert.deepEqual(itens.map((x) => [x.nome, x.item, x.na_lista]), [["Ovos", "Ovos brancos", true]]);
  });
});

describe("os desenhos dos emojis", () => {
  const picture = (alpha) => Buffer.alloc(SIZE * SIZE * 4, Buffer.from([10, 20, 30, alpha])).toString("base64");

  it("um emoji é um só, e uma corrente comprida demais deles não vira o nome de um arquivo", () => {
    const chain = (n) => Array(n).fill("👩").join("\u200d"); // 3 letras de computador cada um, menos a ligação do último
    assert.deepEqual([oneEmoji("☕"), oneEmoji("☕☕"), oneEmoji("a"), oneEmoji(""), oneEmoji(5), oneEmoji(null)], [true, false, false, false, false, false]);
    assert.deepEqual([chain(13).length, oneEmoji(chain(13)), chain(14).length, oneEmoji(chain(14))], [38, true, 41, false]);
  });

  it("um desenho quase todo transparente não é guardado", () => {
    const e = new Emojis(tmpDir("memoria-emoji-"));
    assert.deepEqual([e.save({ "☕": picture(8) }), e.missing(["☕"]), e.save({ "☕": picture(9) }), e.missing(["☕"])], [0, ["☕"], 1, []]);
  });

  it("a pasta guarda até 800, e o que passa disso fica de fora", () => {
    const e = new Emojis(tmpDir("memoria-emoji-"));
    fs.mkdirSync(e.dir, { recursive: true });
    for (let i = 0; i < 799; i++) fs.writeFileSync(path.join(e.dir, `${i}.rgba`), "");
    assert.equal(e.save({ "☕": picture(255), "🍌": picture(255) }), 1);
    assert.equal(e.save({ "🍌": picture(255) }), 0);
  });
});
