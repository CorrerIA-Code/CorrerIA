// No servidor de verdade, com o Home Assistant de mentira (dev/fake-ha.mjs: a Ana administra e o Beto não):
//  - só quem administra o Home Assistant importa, restaura e apaga tudo. A tela esconde os botões dos outros, e quem decide é o servidor. Antes, uma criança ou uma
//    visita com usuário no Home Assistant tocava em Apagar tudo, e as folhas da casa sumiam;
//  - o Relatório e o PDF dizem quando os dados não abriram. Antes, saíam como os de uma casa sem nada.
// Uma casa inventada.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import path from "node:path";
import { home } from "./fixtures/home.mjs";
import { ROOT, tmpDir } from "./_helpers.mjs";
import { DONT_KNOW } from "../rootfs/app/shared/admin-only.js";
import { DID_NOT_OPEN } from "../rootfs/app/shared/data-notice.js";

const RESTORES = "Só quem administra restaura uma cópia.";
const DELETES = "Só quem administra apaga tudo.";
const CAN_IMPORT = "Só quem administra importa dados.";
const openItems = [];

const port = () =>
  new Promise((ok) => {
    const s = net.createServer();
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => ok(port));
    });
  });

/** Um programa do Node, pronto quando escreve `pronto`. */
function open(file, env, isReady) {
  const cleaned = { ...process.env };
  for (const k of ["SUPERVISOR_TOKEN", "NODE_TEST_CONTEXT", "NODE_OPTIONS"]) delete cleaned[k];
  const p = spawn(process.execPath, [path.join(ROOT, file)], { cwd: ROOT, env: { ...cleaned, ...env }, stdio: ["ignore", "pipe", "pipe"] });
  openItems.push(p);
  return new Promise((ok, failed) => {
    let exit = "";
    const end = setTimeout(() => failed(new Error(`${file} não abriu:\n${exit}`)), 15000);
    const read = (d) => {
      exit += d;
      if (!isReady.test(exit)) return;
      clearTimeout(end);
      ok(p);
    };
    p.stdout.on("data", read);
    p.stderr.on("data", read);
  });
}

/** O app aberto com este arquivo dos dados: a pasta, o endereço e as telas (cada uma, com o usuário dela). */
async function enable(data, fakeEnv = {}) {
  const dir = tmpDir("memoria-1120-");
  fs.mkdirSync(path.join(dir, "media"));
  fs.writeFileSync(path.join(dir, "memoria.json"), data);
  const [ha, portNumber] = [await port(), await port()];
  const connectHa = () => open("dev/fake-ha.mjs", { FAKE_HA_PORT: String(ha), FAKE_HA_TOKEN: "dev", FAKE_MEDIA_DIR: path.join(dir, "media"), ...fakeEnv }, /fake Home Assistant on/);
  let homeHa = await connectHa();
  await open(
    "rootfs/app/server.js",
    {
      MEMORIA_DEV: "1",
      PORT: String(portNumber),
      HA_WS_URL: `ws://127.0.0.1:${ha}/api/websocket`,
      HA_REST_URL: `http://127.0.0.1:${ha}/api`,
      HA_TOKEN: "dev",
      DATA_DIR: dir,
      SHARE_DIR: path.join(dir, "share", "memoria"),
      MEDIA_DIR: path.join(dir, "media"),
    },
    /ouvindo na porta/,
  );
  const s = { dir, port: portNumber, url: `http://127.0.0.1:${portNumber}`, telas: [] };
  /** O Home Assistant cai (e o app já sabe) e volta (e o app já o achou). */
  s.haCai = async () => {
    homeHa.kill("SIGKILL");
    await s.notified(false);
  };
  s.haVolta = async () => {
    homeHa = await connectHa();
    await s.notified(true);
  };
  /** Uma tela ouve que o Home Assistant está fora (up: false) ou voltou. */
  s.notified = (up) =>
    new Promise((ok) => {
      const ws = s.telas[0];
      const read = (m) => {
        const msg = JSON.parse(m.data);
        if (msg.type !== "ha" || msg.up !== up) return;
        ws.removeEventListener("message", read);
        ok();
      };
      ws.addEventListener("message", read);
    });
  s.tela = async (user = "") => {
    const ws = new WebSocket(`ws://127.0.0.1:${portNumber}/ws`, user ? { headers: { "x-remote-user-id": user } } : undefined);
    await new Promise((ok, failed) => ((ws.onopen = ok), (ws.onerror = failed)));
    s.telas.push(ws);
    const waits = new Map();
    ws.onmessage = (m) => {
      const msg = JSON.parse(m.data);
      const p = waits.get(msg.id);
      if (msg.type !== "result" || !p) return;
      if (msg.success) p.ok(msg.result);
      else p.falhou(Object.assign(new Error(msg.error.message), { code: msg.error.code }));
    };
    let n = 0;
    return (kind, rest = {}) =>
      new Promise((ok, failed) => {
        waits.set(++n, { ok, falhou: failed });
        ws.send(JSON.stringify({ id: n, type: `memoria/${kind}`, ...rest }));
      });
  };
  return s;
}

/** A casa inventada com um backup e uma versão anterior, e o que os testes comparam. */
async function withBackups(fakeEnv) {
  const s = await enable(JSON.stringify(home(Date.now())), fakeEnv);
  s.semNome = await s.tela(); // o modo de desenvolvimento, sem ninguém identificado
  s.backup = await s.semNome("backups/create");
  await s.semNome("backups/restore", { name: s.backup.name }); // e fica uma versão de antes
  s.versao = (await s.semNome("versions/list"))[0];
  s.json = await (await fetch(`${s.url}/api/export/json`)).text();
  s.importar = async (user, body = s.json) => {
    const res = await fetch(`${s.url}/api/import`, { method: "POST", body: body, headers: { "x-file-name": "memoria.json", ...(user ? { "x-remote-user-id": user } : {}) } });
    return { status: res.status, ...(await res.json()) };
  };
  /** O que não pode mudar: os blocos, as folhas, as versões e os backups. */
  s.snapshotView = async () => {
    const { data } = await s.semNome("bootstrap");
    return {
      blocos: data.blocks.map((b) => [b.id, b.name]),
      folhas: data.pages.map((p) => [p.id, p.text, p.updated]),
      versoes: (await s.semNome("versions/list")).map((v) => v.name),
      backups: (await s.semNome("backups/list")).backups.map((b) => b.name),
    };
  };
  return s;
}

/** Um arquivo grande mandado aos pedaços: a resposta do servidor, ou "caiu" (a conexão fechada no meio). */
const doSend = (s, mb, headers) =>
  new Promise((ok) => {
    const req = http.request({ host: "127.0.0.1", port: s.port, path: "/api/import", method: "POST", headers: { "content-length": mb * 1024 * 1024, ...headers } }, (res) => {
      let text = "";
      res.on("data", (c) => (text += c));
      res.on("end", () => ok(`${res.statusCode} ${text}`));
    });
    req.on("error", () => ok("caiu"));
    let n = 0;
    const part = Buffer.alloc(1024 * 1024, 32);
    const goes = () => {
      while (n < mb) {
        n++;
        if (!req.write(part)) return req.once("drain", goes);
      }
      req.end();
    };
    goes();
  });

const close = async (s) => {
  for (const ws of (s && s.telas) || []) ws.close();
};
after(() => Promise.all(openItems.map((p) => new Promise((ok) => (p.exitCode != null ? ok() : (p.once("exit", ok), p.kill("SIGKILL")))))));

describe("só quem administra importa, restaura e apaga tudo", () => {
  let s;
  before(async () => {
    s = await withBackups();
  });
  after(() => close(s));

  it("o Beto não importa, não restaura e não apaga: a frase diz por quê, e nada muda na casa", async () => {
    const beto = await s.tela("u-beto");
    const before = await s.snapshotView();
    assert.ok(before.blocos.length && before.folhas.length && before.versoes.length && before.backups.length, JSON.stringify(before));
    await assert.rejects(beto("versions/restore", { name: s.versao.name }), { code: "unauthorized", message: RESTORES });
    await assert.rejects(beto("backups/restore", { name: s.backup.name }), { code: "unauthorized", message: RESTORES });
    await assert.rejects(beto("data/erase"), { code: "unauthorized", message: DELETES });
    assert.deepEqual(await s.importar("u-beto"), { status: 403, error: CAN_IMPORT, code: "unauthorized" });
    // também com um arquivo grande: a resposta chega (a conexão não cai no meio)
    assert.equal(await doSend(s, 6, { "x-file-name": "grande.zip", "x-remote-user-id": "u-beto" }), `403 ${JSON.stringify({ error: CAN_IMPORT, code: "unauthorized" })}`);
    assert.deepEqual(await s.snapshotView(), before);
  });

  it("quem o Home Assistant não conhece também não", async () => {
    const who = await s.tela("u-que-saiu");
    await assert.rejects(who("data/erase"), { code: "unauthorized", message: DELETES });
    assert.equal((await s.importar("u-que-saiu")).status, 403);
  });

  it("o Beto exporta, cria um backup e vê o que há, como todos", async () => {
    const beto = await s.tela("u-beto");
    const newItem = await beto("backups/create");
    assert.ok(fs.existsSync(path.join(s.dir, "share", "memoria", newItem.name)));
    for (const f of ["json", "csv", "zip"]) assert.equal((await fetch(`${s.url}/api/export/${f}`, { headers: { "x-remote-user-id": "u-beto" } })).status, 200, f);
    assert.ok((await beto("versions/list")).length);
    assert.ok((await beto("block/delete", { block_id: "ideias00001" })) !== undefined, "e apaga um bloco, como sempre");
  });

  it("a Ana restaura a versão e o backup, importa e apaga tudo", async () => {
    const ana = await s.tela("u-ana");
    const has = async () => (await ana("bootstrap")).data.blocks.some((b) => b.id === "ideias00001");
    assert.equal(await has(), false, "o Beto apagou");
    await ana("versions/restore", { name: s.versao.name });
    assert.equal(await has(), true);
    await ana("block/delete", { block_id: "ideias00001" });
    assert.equal((await s.importar("u-ana")).status, 200);
    assert.equal(await has(), true);
    await ana("block/delete", { block_id: "ideias00001" });
    await ana("backups/restore", { name: s.backup.name });
    assert.equal(await has(), true);
    assert.deepEqual(await ana("data/erase"), { blocks: 0, pages: 0 });
  });
});

describe("só quem administra, sem a resposta do Home Assistant", () => {
  let s;
  before(async () => {
    s = await withBackups({ FAKE_HA_FAIL: "config/auth/list" });
  });
  after(() => close(s));

  it("na dúvida, ninguém importa, restaura nem apaga: a frase pede para tentar de novo, e nada muda", async () => {
    const ana = await s.tela("u-ana");
    const before = await s.snapshotView();
    for (const [kind, data] of [["versions/restore", { name: s.versao.name }], ["backups/restore", { name: s.backup.name }], ["data/erase", {}]])
      await assert.rejects(ana(kind, data), { code: "unavailable", message: DONT_KNOW }, kind);
    assert.deepEqual(await s.importar("u-ana"), { status: 503, error: DONT_KNOW, code: "unavailable" });
    assert.deepEqual(await s.snapshotView(), before);
  });
});

describe("com o Home Assistant fora, nada fica esperando para gravar quando ele voltar (1.121.0)", () => {
  let s;
  before(async () => {
    s = await withBackups();
  });
  after(() => close(s));
  /** A resposta, ou "esperou" quando ela não vem antes da volta do Home Assistant. */
  const alreadyAnswers = (p) => Promise.race([p.then((v) => ({ ok: v }), (e) => ({ code: e.code, message: e.message })), new Promise((ok) => setTimeout(() => ok("esperou"), 3000))]);

  it("dois toques no Restaurar, no Apagar tudo e no Importar dizem na hora que não deu; ele volta, e nada acontece sozinho", async () => {
    const ana = await s.tela("u-ana");
    const before = await s.snapshotView();
    await s.haCai();
    const no = { code: "unavailable", message: DONT_KNOW };
    const requests = [0, 1].flatMap(() => [ana("versions/restore", { name: s.versao.name }), ana("backups/restore", { name: s.backup.name }), ana("data/erase")]);
    const imports = [0, 1].map(() => s.importar("u-ana"));
    const r = await Promise.all([...requests.map(alreadyAnswers), ...imports.map(alreadyAnswers)]);
    await s.haVolta();
    assert.deepEqual(r, [...requests.map(() => no), ...imports.map(() => ({ ok: { status: 503, error: DONT_KNOW, code: "unavailable" } }))]);
    assert.deepEqual(await s.snapshotView(), before);
  });

  it("o que se escreve não depende dele: salva na hora, uma vez só", async () => {
    const ana = await s.tela("u-ana");
    const before = await s.snapshotView();
    await s.haCai();
    const block = await alreadyAnswers(ana("block/save", { block: { name: "Feira" } }));
    const cat = await alreadyAnswers(ana("category/save", { category: { name: "Compras" } }));
    const sheet = await alreadyAnswers(ana("page/save", { page: { id: "pgsemha00001", block: block.ok.id, text: "Pão" } }));
    assert.deepEqual([block.ok.name, cat.ok.name, sheet.ok.text], ["Feira", "Compras", "Pão"]);
    await s.haVolta();
    const after = await s.snapshotView();
    assert.deepEqual(after.blocos.filter(([, name]) => name === "Feira").length, 1);
    assert.deepEqual([after.blocos.length, after.folhas.length], [before.blocos.length + 1, before.folhas.length + 1]);
  });
});

describe("o Relatório e os dados que não abriram", () => {
  let s;
  before(async () => {
    s = await enable('{"cortado": [1, 2');
  });
  after(() => close(s));

  it("a página, a parte da tela e o PDF dizem que os dados não abriram; importado um arquivo, o relatório volta", async () => {
    for (const path of ["relatorio", "relatorio?parte=1&tema=claro", "relatorio.pdf"]) {
      const res = await fetch(`${s.url}/${path}`);
      assert.deepEqual([res.status, res.headers.get("content-type"), await res.text()], [502, "text/plain; charset=utf-8", DID_NOT_OPEN], path);
    }
    // também com uma folha escrita agora (ela não fica guardada): não é o relatório da casa
    const ana = await s.tela("u-ana");
    const b = await ana("block/save", { block: { name: "Feira" } });
    await ana("page/save", { page: { block: b.id, text: "Pão e leite" } });
    assert.equal((await fetch(`${s.url}/relatorio.pdf`)).status, 502);
    const res = await fetch(`${s.url}/api/import`, { method: "POST", body: JSON.stringify(home(Date.now())), headers: { "x-file-name": "memoria.json", "x-remote-user-id": "u-ana" } });
    assert.equal(res.status, 200);
    assert.equal((await fetch(`${s.url}/relatorio.pdf`)).headers.get("content-type"), "application/pdf");
    assert.match(await (await fetch(`${s.url}/relatorio`)).text(), /Mercado/);
  });
});
