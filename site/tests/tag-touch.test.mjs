// O toque numa etiqueta de encostar, no site: de que app ela é, quem pode, o que vai adiante e quando o celular manda de novo.
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { abrir } from "../app/server.js";

const TAG = "etiqueta-de-teste-000a", TOUCH = { codigo: TAG, toque: "toque-de-teste-0001", idade_ms: 0 };

/** O site com a Ana, que administra, e o Beto, na frente de um CronologIA e de um InventarIA de mentira: answers[app] = [status, corpo]. */
async function site(t, answers) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "etiqueta-")), came = [], servers = [];
  const fake = async (id) => {
    const s = http.createServer(async (req, res) => {
      const parts = [];
      for await (const p of req) parts.push(p);
      came.push({ app: id, url: req.url, who: req.headers["x-remote-user-id"], cookie: req.headers.cookie, body: JSON.parse(Buffer.concat(parts).toString()) });
      const [status, body] = answers[id];
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
    });
    await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
    servers.push(s);
    return `http://127.0.0.1:${s.address().port}`;
  };
  const apps = { cronologia: await fake("cronologia"), inventario: await fake("inventario") };
  const log = console.log, lines = [];
  console.log = (...x) => lines.push(x.join(" "));
  const s = abrir({ SITE_DADOS: path.join(folder, "data"), SITE_SHARE: path.join(folder, "share"), SITE_MIDIA: path.join(folder, "media"), SITE_ENDERECO: "https://casa.exemplo", SITE_SEM_HTTPS: "1", SITE_CHAVE: "uma-chave-so-deste-site-de-teste",
    SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_QUAIS: "cronologia, inventario", SITE_APPS: JSON.stringify(apps) });
  await s.pronto;
  t.after(() => {
    console.log = log;
    s.fechar();
    for (const x of servers) {
      x.close();
      x.closeAllConnections();
    }
    fs.rmSync(folder, { recursive: true, force: true });
  });
  const ana = await s.pessoas.primeira(s.pessoas.convidar(), { nome: "Ana", senha: "uma frase da ana" });
  s.portao.casa.soSite();
  const beto = s.pessoas.cadastrar({ nome: "Beto" });
  await s.pessoas.aceitar(s.pessoas.convidar(beto, "Beto"), { nome: "Beto", senha: "uma frase do beto" });
  const touch = async (login, body = TOUCH, headers = {}) => {
    const r = await fetch(`http://127.0.0.1:${s.portao.servidor.address().port}/correria/-/api/etiqueta`, { method: "POST", headers: { "content-type": "application/json", ...(login ? { cookie: `correria=${s.pessoas.abrirSessao(login, "Aplicativo no Android")}` } : {}), ...headers }, body: JSON.stringify(body) });
    return [r.status, await r.json()];
  };
  return { came, touch, ana, beto, folder, lines, apps, servers };
}
const UNKNOWN = [200, { conhece: false }];

test("a do CronologIA marca, e o InventarIA nem fica sabendo", async (t) => {
  const { touch, ana, came } = await site(t, { cronologia: [200, { conhece: true, titulo: "💊 Dipirona", frase: "Tomado: a dose das 08:00." }], inventario: UNKNOWN });
  assert.deepEqual(await touch(ana, { ...TOUCH, idade_ms: 1200, pessoa: ana, mais: 1 }), [200, { titulo: "💊 Dipirona", frase: "Tomado: a dose das 08:00." }]);
  assert.deepEqual(came, [{ app: "cronologia", url: "/api/etiqueta/toque", who: ana, cookie: undefined, body: { ...TOUCH, idade_ms: 1200 } }], "só o que os apps usam vai adiante");
});

test("a do InventarIA abre o lugar no endereço do site; a que chega de novo e a de ninguém dizem isso", async (t) => {
  const answers = { cronologia: UNKNOWN, inventario: [200, { conhece: true, lugar: "/app/correria_inventario/comodo/sala/zona/Sof%C3%A1", nome: "Sofá" }] };
  const { touch, ana } = await site(t, answers);
  assert.deepEqual(await touch(ana), [200, { lugar: "/correria/inventaria/comodo/sala/zona/Sof%C3%A1" }]);
  answers.inventario = UNKNOWN;
  assert.deepEqual(await touch(ana), [200, { nada: true }]);
  answers.cronologia = [200, { conhece: true, repetido: true }];
  assert.deepEqual(await touch(ana), [200, { repetido: true }]);
  answers.cronologia = [200, { conhece: true }];
  assert.deepEqual(await touch(ana), [200, { titulo: "", frase: "" }], "o que foi para o Ler agora aberto em outro aparelho");
});

test("quem não abre um app não fica sabendo do que é dele", async (t) => {
  const { touch, beto, came, folder } = await site(t, { cronologia: [403, { error: "Este módulo não está liberado para você." }], inventario: [200, { conhece: true, lugar: "/app/correria_inventario/comodo/sala" }] });
  fs.mkdirSync(path.join(folder, "share", "inventario"), { recursive: true });
  fs.writeFileSync(path.join(folder, "share", "inventario", "acesso.json"), JSON.stringify({ versao: 1, todos: false, quem: [] }));
  assert.deepEqual(await touch(beto), [200, { nada: true }]);
  assert.deepEqual(came.map((x) => x.app), ["cronologia"]);
});

test("sem a sessão, de outra pessoa, de fora do site ou torto, nada vai adiante", async (t) => {
  const { touch, ana, beto, came } = await site(t, { cronologia: UNKNOWN, inventario: UNKNOWN });
  assert.equal((await touch(""))[0], 401);
  assert.equal((await touch(ana, { ...TOUCH, pessoa: beto }))[0], 409, "o toque que esperava era de outra pessoa");
  assert.equal((await touch(ana, TOUCH, { origin: "https://fora.exemplo" }))[0], 403);
  for (const wrong of [{ codigo: "x" }, { codigo: [TAG] }, { codigo: `${TAG}/` }, { toque: "" }, { toque: null }, { idade_ms: "0" }, { idade_ms: -1 }, { idade_ms: undefined }]) assert.equal((await touch(ana, { ...TOUCH, ...wrong }))[0], 400, JSON.stringify(wrong));
  assert.deepEqual(came, []);
});

test("um app que não responde: o que o outro conhece vale, e o resto o celular manda de novo", async (t) => {
  const answers = { cronologia: [503, { erro: "abrindo" }], inventario: [200, { conhece: true, lugar: "/app/correria_inventario/comodo/sala" }] };
  const { touch, ana, servers, lines } = await site(t, answers);
  assert.equal((await touch(ana))[1].lugar, "/correria/inventaria/comodo/sala");
  answers.inventario = UNKNOWN;
  assert.equal((await touch(ana))[0], 503);
  await new Promise((ok) => (servers[0].close(ok), servers[0].closeAllConnections()));
  assert.equal((await touch(ana))[0], 503);
  assert.ok(lines.some((l) => l.includes("CronologIA não respondeu à etiqueta")) && !lines.join().includes(TAG), "o código não vai para o registro");
});
