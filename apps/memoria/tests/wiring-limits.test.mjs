// Os limites das ligações entre as peças: o que passa de um app para o outro, o tamanho exato de uma foto e da senha do Wi-Fi, os prazos que a casa
// escolhe e o que vai para o Uso da IA. O servidor não sobe: as peças abrem aqui mesmo, numa pasta vazia. Casa inventada (Ana).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { Readable } from "node:stream";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { tmpDir, fakeLog, ROOT } from "./_helpers.mjs";

const HOME = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(HOME, "data"), SHARE_DIR: path.join(HOME, "share", "memoria"), MEMORIA_DEV: "1", MEMORIA_URL_INTERNA: "http://exemplo:8099", MEMORIA_MAX_IMPORT: "200" });
for (const d of [process.env.DATA_DIR, process.env.SHARE_DIR]) fs.mkdirSync(d, { recursive: true });
const C = await import("../rootfs/app/services/context.js");
const W = await import("../rootfs/app/services/wiring.js");
const N = await import("../rootfs/app/integrations/notebook-screen.js");
const P = await import("../rootfs/app/routes/photos.js");
const { handleReport } = await import("../rootfs/app/routes/report.js");
const { handleImport } = await import("../rootfs/app/routes/data.js");
const { pages } = await import("../rootfs/app/routes/ai.js");
const { appsDialogs } = await import("../rootfs/app/integrations/app-windows.js");
const { needsBrowser, renderedPage } = await import("../rootfs/app/integrations/rendered-page.js");
const { checkTable } = await import("../rootfs/app/services/service-limits.js");
const { idleOk, dueOk, hoursOk } = await import("../rootfs/app/services/block-days.js");
const { wifiError } = await import("../rootfs/app/services/wifi.js");
const { appDatabase, untouched } = await import("../rootfs/app/data/tables.js");
const { day } = await import("../rootfs/app/ai/field-values.js");
const { MAX_PHOTO } = await import("../rootfs/app/data/photos.js");

/** Troca estes valores enquanto a função roda. */
const swapped = async (target, values, run) => {
  const before = Object.fromEntries(Object.keys(values).map((k) => [k, Object.getOwnPropertyDescriptor(target, k)]));
  Object.assign(target, values);
  try {
    return await run();
  } finally {
    for (const [k, d] of Object.entries(before)) d ? Object.defineProperty(target, k, d) : delete target[k];
  }
};
/** A resposta de um pedido, guardada: {code, body}. */
const answer = () => {
  const r = { headersSent: false };
  r.writeHead = (code) => ((r.code = code), r);
  r.end = (body) => ((r.body = String(body ?? "")), r.done && r.done(), r);
  r.setHeader = () => {};
  return r;
};

describe("os tamanhos e os prazos", () => {
  it("o primeiro e o último número de cada prazo valem, e um número quebrado não", () => {
    for (const [ok, first, last] of [[idleOk, 2, 3650], [dueOk, 1, 365], [hoursOk, 1, 24]]) {
      assert.deepEqual([first - 1, first, last, last + 1].map(ok), [false, true, true, false]);
      for (const bad of [first + 0.5, String(first), null, undefined, Infinity]) assert.equal(ok(bad), false, String(bad));
    }
  });

  it("o menor e o maior texto que o Gemini Notebook pode aceitar", () => {
    const table = (n) => () => checkTable({ notebook: { texto_bytes: n } });
    for (const n of [50_000, 20_000_000]) assert.doesNotThrow(table(n));
    for (const n of [49_999, 20_000_001]) assert.throws(table(n), /texto_bytes/);
  });

  it("a senha do Wi-Fi tem de 8 a 63 letras", () => {
    for (const [n, good] of [[7, false], [8, true], [63, true], [64, false]]) assert.equal(wifiError({ rede: "Casa", senha: "x".repeat(n) }) === null, good, String(n));
  });

  it("um dia que não existe no mês é recusado", () => {
    const now = new Date(2026, 11, 26);
    assert.deepEqual(day("2026-02-28", now, "dia"), new Date(2026, 1, 28));
    for (const bad of ["2026-02-30", "31/04/2026", "2026-13-26", "2026-00-10"]) assert.throws(() => day(bad, now, "dia"), /data inválida/, bad);
  });

  it("uma casa em que ninguém mexeu", () => {
    const x = (created, updated = created) => ({ created, updated });
    for (const [blocks, sheets, fresh] of [[[], [], true], [[x(1), x(1)], [x(1)], true], [[x(1), x(1, 2)], [], false], [[x(1), x(2)], [], false], [[x(1)], [x(1, 2)], false], [[x(1)], [x(2, 1)], false]]) {
      assert.equal(untouched({ blocks, pages: sheets }), fresh, JSON.stringify([blocks, sheets]));
    }
    const { nova: isNew } = appDatabase(tmpDir(), fakeLog()).docs.dados;
    assert.equal(isNew({ blocks: [], pages: [] }), true);
    for (const broken of [{ pages: [] }, { blocks: [] }, {}, { blocks: [x(1)], pages: [x(5)] }]) assert.equal(isNew(broken), false, JSON.stringify(broken));
  });
});

describe("os outros apps", () => {
  it("o que o app antigo guardou chega na pasta de dados deste", () => {
    const [data, share] = [tmpDir(), tmpDir()];
    const text = Buffer.from("o que a Ana escreveu");
    const from = path.join(share, "mudanca");
    fs.mkdirSync(path.join(from, "dados"), { recursive: true });
    fs.writeFileSync(path.join(from, "dados", "nota.txt"), text);
    const arquivos = { "nota.txt": { tamanho: text.length, sha256: crypto.createHash("sha256").update(text).digest("hex") } };
    fs.writeFileSync(path.join(from, "mudanca.json"), JSON.stringify({ app: "memoria", versao: "1.0.0", em: "2026-12-26", arquivos }));
    execFileSync(process.execPath, [path.join(ROOT, "rootfs", "app", "receive.js")], { env: { ...process.env, DATA_DIR: data, SHARE_DIR: share }, stdio: "pipe" });
    assert.equal(fs.readFileSync(path.join(data, "nota.txt"), "utf8"), "o que a Ana escreveu");
  });

  it("só vale a janela de um app que aceita o nome, a data e a hora", () => {
    const tela = "/api/hassio_ingress/AbC123_-xyz";
    const all = ["nome", "data", "hora"];
    for (const [card, goes] of [[{ tela, janela_com: all }, tela], [{ tela, janela_com: ["nome"] }, ""], [{ tela, janela_com: "nome data hora" }, ""], [{ tela }, ""], [{ janela_com: all }, ""],
      [{ tela: "https://fora.exemplo", janela_com: all }, ""]]) {
      const root = tmpDir();
      fs.mkdirSync(path.join(root, "cronologia"));
      fs.writeFileSync(path.join(root, "cronologia", "integracao.json"), JSON.stringify(card));
      assert.deepEqual(appsDialogs(root), { cronologia: goes, resolvia: "" }, JSON.stringify(card));
    }
  });

  it("a página com menos de 400 letras à vista ainda não se montou", () => {
    for (const [n, needs] of [[399, true], [400, false]]) assert.equal(needsBrowser(`<body><script src="x"></script><p>${"a".repeat(n)}</p></body>`), needs, String(n));
  });

  it("o Leitor de página que não responde nada vira uma frase", async () => {
    const file = path.join(tmpDir(), "central.json");
    fs.writeFileSync(file, JSON.stringify({ url: "http://127.0.0.1:9", chave: "c".repeat(40), pagina: { rota: "/api/central/pagina" } }));
    const reader = (r) => ({ enabled: () => true, centralFile: file, _askFor: async () => r });
    assert.deepEqual(await renderedPage(reader({ html: "<p>Oi</p>" }), "https://a.exemplo"), { url: "https://a.exemplo", html: "<p>Oi</p>" });
    for (const bad of [null, {}, { html: 5 }, { html: "" }]) await assert.rejects(renderedPage(reader(bad), "https://a.exemplo"), /Não deu para ler a resposta/);
  });

  it("o bloco vai ao Gemini Notebook com as categorias, a não ser que a casa não use", async () => {
    const sent = [];
    const nb = { doSend: (_d, b, o) => (sent.push(o.cats), { partes: 1 }), conectado: () => true, toScreen: () => ({}) };
    await swapped(C.notebook, nb, async () => {
      for (const off of [false, true]) await swapped(C.store.data.app, { correria: true, cats_off: off }, () => N.sendToNotebook({ id: "b1", name: "Casa" }));
    });
    assert.deepEqual(sent, [true, false]);
  });

  it("a tela que mudou de endereço avisa o InventarIA só quando ele está ligado", async () => {
    const told = [];
    await swapped(W.integration, { publish: () => told.push("inventaria") }, () =>
      swapped(W.correria, { publish: () => told.push("correria") }, async () => {
        for (const [on, where, says] of [[true, "um", ["inventaria"]], [true, "um", []], [false, "dois", []]]) {
          told.length = 0;
          await swapped(C.store.data.app, { equips_on: on, correria: false }, () => N.noteScreen({ headers: { "x-ingress-path": `/api/hassio_ingress/endereco-${where}` } }));
          assert.deepEqual(told, says, `${on} ${where}`);
        }
      }));
  });

  it("o endereço de dentro, as horas da gravação e as tentativas", async () => {
    assert.equal(W.correria.url, "http://exemplo:8099");
    assert.deepEqual(W.recordings.esperas, [15000, 60000]);
    for (const [chosen, hours] of [[5, 5], [undefined, 2]]) await swapped(C.store.data.app, { gravar_horas: chosen }, () => assert.equal(W.recordings.horas(), hours));
  });

  it("as fotos só são descritas com a opção e a IA ligadas", async () => {
    for (const [since, off, key] of [["2026-12-01", false, { desde: "2026-12-01", ate: undefined }], ["2026-12-01", true, null], [undefined, false, null]]) {
      await swapped(C.store.data.app, { fotos_ia: since, ai_off: off }, () => assert.deepEqual(W.lookAt.chave(), key));
    }
  });

  it("o resumo que falhou vai para o Uso da IA, menos quando não há IA nenhuma", async () => {
    for (const [code, counted] of [["failed", 1], ["no_ai", 0]]) {
      const noted = [];
      const fails = async () => { throw Object.assign(new Error("x"), { code }); };
      await swapped(C.usage, { record: (r) => noted.push(r.kind) }, () => swapped(C.ai, { gravada: fails }, () => assert.rejects(W.recordings.resumir("texto", 1))));
      assert.equal(noted.length, counted, code);
    }
  });

  it("o que a tela sabe da gravação", async () => {
    const free = (bytes, secs) => swapped(W.recordings, { livre: () => bytes }, () => swapped(W.recordings.vozes, { segundos: () => secs }, () => W.recordScreen()));
    assert.deepEqual([await free(3 * 1024 * 1024, 1), await free(3 * 1024 * 1024 - 1, 0)].map((r) => [r.livre, r.da]), [[3, true], [2, false]]);
    assert.equal((await free(50_000 * 1024 * 1024, 1)).livre, 50_000, "em megas de verdade");
  });
});

describe("as fotos e o relatório", () => {
  /** Um JPEG de mentira: só o cabeçalho, com 8 por 9 pontos, e o resto em zeros. */
  const jpeg = (size) => Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xc0, 0, 17, 8, 0, 9, 0, 8, 3]), Buffer.alloc(size - 12)]);

  it("a foto da receita: só um JPEG, e até o tamanho máximo", async () => {
    for (const [data, kept] of [[jpeg(MAX_PHOTO), true], [jpeg(MAX_PHOTO + 1), false], [Buffer.from("<html>"), false], [null, false]]) {
      await swapped(pages, { imagem: async () => data && { data: data.toString("base64") } }, () =>
        swapped(C.photos, { guardar: () => "ab12cd3h" }, async () => assert.equal(await P.recipePhoto("https://a.exemplo/x.jpg"), kept ? "ab12cd3h" : "", String(data && data.length))));
    }
    assert.equal(await P.recipePhoto(""), "");
  });

  const send = (size) => new Promise((done) => {
    const body = Buffer.from(JSON.stringify({ glifos: {} }).padEnd(size));
    const req = Readable.from([body]);
    const res = answer();
    res.done = () => done(res.code);
    P.handleEmojis(req, res);
  });
  it("os desenhos dos emojis: até três milhões de bytes", async () => {
    assert.deepEqual([await send(3_000_000), await send(3_000_001)], [200, 413]);
  });

  it("um arquivo importado do tamanho máximo ainda entra", async () => {
    const house = JSON.stringify({ blocks: [], pages: [], app: {} });
    for (const [size, code] of [[200, 200], [201, 413]]) {
      const res = answer();
      await handleImport(Object.assign(Readable.from([Buffer.from(house.padEnd(size))]), { headers: {} }), res);
      assert.equal(res.code, code, String(size));
    }
  });

  it("o relatório sai na cor da tela", () => {
    for (const [theme, attr] of [["claro", 'data-theme="light"'], ["escuro", 'data-theme="dark"'], ["outra", null], [null, null]]) {
      const res = answer();
      handleReport(new URL(`http://x/relatorio${theme ? `?tema=${theme}` : ""}`), res, false, "");
      const html = /<html[^>]*>/.exec(res.body)[0];
      assert.equal(/data-theme="\w+"/.exec(html)?.[0] ?? null, attr, String(theme));
    }
  });
});
