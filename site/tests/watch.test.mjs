// O aplicativo do relógio no site: o código que o põe na casa, a chave que só abre as rotas dele e tudo o que não pode passar por ali.
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { CODE_MIN, WAITING, People, ATTEMPTS } from "../app/lib/people.js";
import { open } from "../app/server.js";
import { TOKEN, connectHA } from "./_ha.mjs";

/** O site com a Ana e o Beto dentro, na frente de um CorrerIA de mentira, que devolve o que recebeu. */
async function site(t, base = "site") {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "relogio-")), ha = base === "ha" ? await connectHA() : null, came = [], how = { status: 200, corpo: null };
  const app = http.createServer(async (req, res) => {
    const parts = [];
    for await (const p of req) parts.push(p);
    came.push({ metodo: req.method, url: req.url, cab: req.headers, corpo: Buffer.concat(parts).toString() });
    res.writeHead(how.status, { "content-type": "application/json" });
    res.end(how.corpo ?? JSON.stringify({ quem: req.headers["x-remote-user-id"], url: req.url }));
  });
  await new Promise((ok) => app.listen(0, "127.0.0.1", ok));
  const log = console.log, logger = [];
  console.log = (...x) => logger.push(x.join(" "));
  const s = open({ SITE_DADOS: path.join(folder, "data"), SITE_SHARE: path.join(folder, "share"), SITE_MIDIA: path.join(folder, "media"), SITE_ENDERECO: "https://casa.exemplo", SITE_SEM_HTTPS: "1", SITE_CHAVE: "uma-chave-so-deste-site-de-teste",
    SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_QUAIS: "correria, economia", SITE_APPS: JSON.stringify({ correria: `http://127.0.0.1:${app.address().port}`, economia: `http://127.0.0.1:${app.address().port}` }), ...(ha ? { HA_ENDERECO: ha.url, HA_TOKEN: TOKEN } : {}) });
  await s.pronto;
  const where = `http://127.0.0.1:${s.portao.servidor.address().port}`;
  t.after(() => {
    console.log = log;
    s.fechar();
    if (ha) ha.fechar();
    app.close();
    app.closeAllConnections();
    fs.rmSync(folder, { recursive: true, force: true });
  });
  let ana = "u-ana";
  if (ha) await s.pessoas.accept(s.pessoas.convidar(ana, "Ana"), { nome: "Ana", senha: "uma frase da ana" });
  else {
    ana = await s.pessoas.primeira(s.pessoas.convidar(), { nome: "Ana", senha: "uma frase da ana" });
    s.portao.casa.soSite();
  }
  const cookie = `correria=${s.pessoas.openSession(ana, "Chrome no Android")}`;
  const askFor = async (route, d, hdr = {}, method = d ? "POST" : "GET") => {
    const r = await fetch(`${where}/correria/-/api/${route}`, { method: method, headers: { ...(d ? { "content-type": "application/json" } : {}), ...hdr }, body: d ? JSON.stringify(d) : undefined, redirect: "manual" });
    return { status: r.status, d: await r.json().catch(() => null) };
  };
  const code = async (c = cookie) => (await askFor("conta/relogio", {}, { cookie: c })).d.codigo;
  const enable = async () => (await askFor("relogio/entrar", { codigo: await code(), aparelho: "Relógio Exemplo" })).d.chave;
  const with_ = (key) => ({ authorization: `Bearer ${key}` });
  return { s, ana, cookie, pedir: askFor, codigo: code, ligar: enable, com: with_, veio: came, como: how, onde: where, registro: logger, ha, pasta: folder };
}

for (const base of ["site", "ha"]) test(`o relógio entra pelo código e fala como a pessoa (a base: ${base})`, async (t) => {
  const { pedir: askFor, codigo: code, com: with_, veio: came, ana, cookie, pasta: folder, registro: log } = await site(t, base);
  const c = await code(), r = await askFor("relogio/entrar", { codigo: c, aparelho: "Relógio\nExemplo" });
  assert.equal(r.status, 200);
  assert.equal(r.d.nome, "Ana");
  assert.match(r.d.chave, /^[\w-]{43}$/);
  assert.deepEqual((await askFor("relogio/hoje", null, with_(r.d.chave))).d, { quem: ana, url: "/api/relogio/hoje" });
  assert.equal((await askFor("relogio/feito", { id: "x", feito: true }, with_(r.d.chave))).status, 200);
  const [today, done] = came;
  assert.deepEqual([today.metodo, today.corpo, done.metodo, done.corpo], ["GET", "", "POST", '{"id":"x","feito":true}']);
  for (const v of came) assert.deepEqual([v.cab.authorization, v.cab.cookie, v.cab["x-remote-user-name"]], [undefined, undefined, "Ana"], "a chave do relógio não sai do site");
  const { aparelhos: devices } = (await askFor("conta", null, { cookie })).d, myOne = devices.find((a) => a.so === "relogio");
  assert.equal(myOne.aparelho, "Relógio Relógio Exemplo", "sem a quebra de linha");
  const kept = fs.readFileSync(path.join(folder, "data", "pessoas.json"), "utf8");
  assert.ok(!kept.includes(r.d.chave) && !kept.includes(c), "no arquivo, só o resumo");
  assert.ok(!log.join("\n").includes(r.d.chave) && !log.join("\n").includes(c), "e nada no registro");
});

test("a chave do relógio não abre mais nada, e a sessão da pessoa não abre as rotas dele", async (t) => {
  const { pedir: askFor, ligar: enable, com: with_, cookie, onde: where, s, veio: came } = await site(t);
  const key = await enable(), screen = (id) => s.apps.find((a) => a.id === id).tela;
  for (const hdr of [with_(key), { cookie: `correria=${key}` }, { ...with_(key), cookie: `correria=${key}` }]) {
    for (const route of ["conta", "avisos", "pessoas", "casa"]) assert.equal((await askFor(route, null, hdr)).status, 401, route);
    for (const route of ["conta/relogio", "conta/senha", "conta/desconectar", "aparelho", "pessoas/convidar"]) assert.equal((await askFor(route, {}, hdr)).status, 401, route);
    assert.equal((await fetch(`${where}${screen("correria")}/api/conversa`, { headers: hdr })).status, 401, "nem a tela do CorrerIA");
    assert.equal((await fetch(`${where}${screen("economia")}/api/dados`, { headers: hdr })).status, 401);
    assert.equal((await fetch(`${where}/correria`, { headers: hdr, redirect: "manual" })).status, 302, "vai para a página de entrar");
  }
  const w = new WebSocket(`${where.replace("http", "ws")}${screen("correria")}/ws`, { headers: { cookie: `correria=${key}` } });
  await new Promise((ok) => w.addEventListener("error", ok));
  for (const hdr of [{ cookie }, {}, with_(cookie.slice(9)), with_(`${key}x`), with_(""), { authorization: `Basic ${key}` }, { authorization: key }]) assert.equal((await askFor("relogio/hoje", null, hdr)).status, 401, JSON.stringify(hdr));
  assert.equal(came.length, 0, "nada disto chegou ao app");
});

test("só as rotas do relógio, com o método e o corpo de cada uma", async (t) => {
  const { pedir: askFor, ligar: enable, com: with_, onde: where, veio: came } = await site(t);
  const hdr = with_(await enable());
  for (const route of ["conversa", "../conversa", "hoje/../../conversa", "", "hoje/", "toString", "constructor", "__proto__"]) assert.notEqual((await askFor(`relogio/${route}`, null, hdr)).status, 200, route);
  assert.equal((await askFor("relogio/feito", null, hdr)).status, 405);
  assert.equal((await askFor("relogio/hoje", {}, hdr)).status, 405);
  assert.equal((await askFor("relogio/hoje", null, hdr, "DELETE")).status, 405);
  const uncooked = (method, hdrs, body) => new Promise((ok, error) => http.request(`${where}/correria/-/api/relogio/${method === "GET" ? "hoje" : "perguntar"}`, { method: method, headers: { ...hdr, ...hdrs } }, (r) => (r.resume(), ok(r.statusCode))).on("error", error).end(body));
  assert.equal(await uncooked("GET", { "content-length": 4 }, "abcd"), 400, "um GET não leva corpo");
  assert.equal(await uncooked("POST", {}, "x".repeat(20000)), 413);
  assert.equal(await uncooked("POST", {}, "[1"), 400);
  assert.equal(await uncooked("POST", { origin: "https://outro.exemplo" }, "{}"), 403, "uma página de fora não fala pelo relógio");
  assert.equal(await uncooked("GET", { "sec-fetch-site": "cross-site" }), 403);
  assert.equal(came.length, 0);
});

test("o código vale uma vez, por poucos minutos, e quem erra espera", async (t) => {
  const { s, pedir: askFor, codigo: code, cookie } = await site(t);
  let now = Date.now();
  s.pessoas.agora = () => now;
  assert.equal((await askFor("conta/relogio", {})).status, 401, "só quem entrou pede um código");
  const enter = async (c) => (await askFor("relogio/entrar", { codigo: c })).status;
  let c = await code();
  assert.equal(await enter(c), 200);
  assert.equal(await enter(c), 410, "a segunda vez não");
  c = await code();
  const other = await code();
  assert.equal(await enter(c), 410, "o pedido de novo toma o lugar do de antes");
  assert.equal(await enter(other), 200);
  c = await code();
  now += CODE_MIN * 60000 + 1;
  assert.equal(await enter(c), 410, "passou do tempo");
  for (const x of [undefined, "", {}, "nada"]) assert.equal(await enter(x), 410);
  c = await code();
  assert.equal(await enter(c), 429, `depois de ${ATTEMPTS} erradas, nem o certo`);
  now += WAITING + 1;
  assert.equal(await enter(await code()), 200);
  assert.equal((await askFor("conta", null, { cookie })).d.aparelhos.filter((a) => a.aparelho === "Relógio").length, 3);
});

test("o código não sobrevive a quem saiu", async (t) => {
  const { s, ana, pedir: askFor, codigo: code } = await site(t);
  const other = s.pessoas.openSession(ana, "Celular"), c = await code(`correria=${other}`);
  s.pessoas.sair(ana, s.pessoas.sessao(other).id);
  assert.equal((await askFor("relogio/entrar", { codigo: c })).status, 410);
});

test("o relógio sai com um toque, no Sair de todos, na senha nova e quando a pessoa é tirada", async (t) => {
  const { s, ana, pedir: askFor, ligar: enable, com: with_, cookie } = await site(t);
  const isValid = async (key) => (await askFor("relogio/hoje", null, with_(key))).status === 200;
  let key = await enable();
  const { id } = (await askFor("conta", null, { cookie })).d.aparelhos.find((a) => a.so);
  await askFor("conta/desconectar", { id }, { cookie });
  assert.ok(!(await isValid(key)), "tirado em A sua conta");
  key = await enable();
  assert.equal((await askFor("relogio/sair", {}, with_(key))).status, 200);
  assert.ok(!(await isValid(key)), "saiu pelo relógio");
  key = await enable();
  await askFor("conta/desconectar", {}, { cookie });
  assert.ok(!(await isValid(key)), "no Sair de todos");
  key = await enable();
  assert.equal((await askFor("conta/senha", { atual: "uma frase da ana", nova: "outra frase da ana" }, { cookie })).status, 200);
  assert.ok(!(await isValid(key)), "com a senha nova");
  key = await enable();
  assert.ok(await isValid(key));
  s.pessoas.tirar(ana);
  assert.ok(!(await isValid(key)), "a pessoa foi tirada");
});

test("quem saiu do Home Assistant não entra pelo relógio", async (t) => {
  const { s, ana, pedir: askFor, codigo: code, ligar: enable, com: with_ } = await site(t, "ha");
  const key = await enable(), c = await code(), before = s.pessoas.d.sessoes.length;
  s.portao.logins = async () => [{ id: "u-beto", nome: "Beto", admin: true }];
  assert.equal((await askFor("relogio/hoje", null, with_(key))).status, 401);
  assert.equal((await askFor("relogio/entrar", { codigo: c })).status, 403);
  assert.equal(s.pessoas.d.sessoes.length, before, "e a sessão que abriu some");
  assert.ok(s.pessoas.d.sessoes.every((x) => x.login === ana));
});

test("o que o CorrerIA responde chega como veio, e sem ele o relógio lê o porquê", async (t) => {
  const { s, pedir: askFor, ligar: enable, com: with_, como: how, registro: log } = await site(t);
  const key = await enable();
  Object.assign(how, { status: 403, corpo: '{"erro":"Você não abre o CorrerIA."}' });
  assert.deepEqual(await askFor("relogio/compras", null, with_(key)), { status: 403, d: { erro: "Você não abre o CorrerIA." } });
  how.corpo = "<html>";
  assert.deepEqual(await askFor("relogio/compras", null, with_(key)), { status: 502, d: { erro: "O CorrerIA não respondeu. Tente de novo." } });
  assert.ok(!log.join("\n").includes(key));
  s.portao.apps = [];
  assert.equal((await askFor("relogio/compras", null, with_(key))).status, 404);
});

test("sem uso por 90 dias, a chave não vale mais", () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "relogio-"));
  let now = Date.now();
  const p = new People(folder, { agora: () => now });
  p.d.pessoas.push({ login: "u-ana", nome: "Ana" });
  const key = p.openSession("u-ana", "Relógio", "relogio");
  assert.equal(p.sessao(key), null);
  assert.equal(p.sessao(key, "relogio").nome, "Ana");
  now += 80 * 86400000;
  assert.ok(p.sessao(key, "relogio"), "usada, vale mais 90");
  now += 80 * 86400000;
  assert.ok(p.sessao(key, "relogio"));
  now += 91 * 86400000;
  assert.equal(p.sessao(key, "relogio"), null);
  fs.rmSync(folder, { recursive: true, force: true });
});
