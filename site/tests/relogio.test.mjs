// O aplicativo do relógio no site: o código que o põe na casa, a chave que só abre as rotas dele e tudo o que não pode passar por ali.
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { CODIGO_MIN, ESPERA, Pessoas, TENTATIVAS } from "../app/lib/pessoas.js";
import { abrir } from "../app/servidor.js";
import { TOKEN, ligarHA } from "./_ha.mjs";

/** O site com a Ana e o Beto dentro, na frente de um CorrerIA de mentira, que devolve o que recebeu. */
async function site(t, base = "site") {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "relogio-")), ha = base === "ha" ? await ligarHA() : null, veio = [], como = { status: 200, corpo: null };
  const app = http.createServer(async (req, res) => {
    const partes = [];
    for await (const p of req) partes.push(p);
    veio.push({ metodo: req.method, url: req.url, cab: req.headers, corpo: Buffer.concat(partes).toString() });
    res.writeHead(como.status, { "content-type": "application/json" });
    res.end(como.corpo ?? JSON.stringify({ quem: req.headers["x-remote-user-id"], url: req.url }));
  });
  await new Promise((ok) => app.listen(0, "127.0.0.1", ok));
  const log = console.log, registro = [];
  console.log = (...x) => registro.push(x.join(" "));
  const s = abrir({ SITE_DADOS: path.join(pasta, "data"), SITE_SHARE: path.join(pasta, "share"), SITE_MIDIA: path.join(pasta, "media"), SITE_ENDERECO: "https://casa.exemplo", SITE_SEM_HTTPS: "1", SITE_CHAVE: "uma-chave-so-deste-site-de-teste",
    SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_QUAIS: "correria, economia", SITE_APPS: JSON.stringify({ correria: `http://127.0.0.1:${app.address().port}`, economia: `http://127.0.0.1:${app.address().port}` }), ...(ha ? { HA_ENDERECO: ha.url, HA_TOKEN: TOKEN } : {}) });
  await s.pronto;
  const onde = `http://127.0.0.1:${s.portao.servidor.address().port}`;
  t.after(() => {
    console.log = log;
    s.fechar();
    if (ha) ha.fechar();
    app.close();
    app.closeAllConnections();
    fs.rmSync(pasta, { recursive: true, force: true });
  });
  let ana = "u-ana";
  if (ha) await s.pessoas.aceitar(s.pessoas.convidar(ana, "Ana"), { nome: "Ana", senha: "uma frase da ana" });
  else {
    ana = await s.pessoas.primeira(s.pessoas.convidar(), { nome: "Ana", senha: "uma frase da ana" });
    s.portao.casa.soSite();
  }
  const cookie = `correria=${s.pessoas.abrirSessao(ana, "Chrome no Android")}`;
  const pedir = async (rota, d, cab = {}, metodo = d ? "POST" : "GET") => {
    const r = await fetch(`${onde}/correria/-/api/${rota}`, { method: metodo, headers: { ...(d ? { "content-type": "application/json" } : {}), ...cab }, body: d ? JSON.stringify(d) : undefined, redirect: "manual" });
    return { status: r.status, d: await r.json().catch(() => null) };
  };
  const codigo = async (c = cookie) => (await pedir("conta/relogio", {}, { cookie: c })).d.codigo;
  const ligar = async () => (await pedir("relogio/entrar", { codigo: await codigo(), aparelho: "Relógio Exemplo" })).d.chave;
  const com = (chave) => ({ authorization: `Bearer ${chave}` });
  return { s, ana, cookie, pedir, codigo, ligar, com, veio, como, onde, registro, ha, pasta };
}

for (const base of ["site", "ha"]) test(`o relógio entra pelo código e fala como a pessoa (a base: ${base})`, async (t) => {
  const { pedir, codigo, com, veio, ana, cookie, pasta, registro } = await site(t, base);
  const c = await codigo(), r = await pedir("relogio/entrar", { codigo: c, aparelho: "Relógio\nExemplo" });
  assert.equal(r.status, 200);
  assert.equal(r.d.nome, "Ana");
  assert.match(r.d.chave, /^[\w-]{43}$/);
  assert.deepEqual((await pedir("relogio/hoje", null, com(r.d.chave))).d, { quem: ana, url: "/api/relogio/hoje" });
  assert.equal((await pedir("relogio/feito", { id: "x", feito: true }, com(r.d.chave))).status, 200);
  const [hoje, feito] = veio;
  assert.deepEqual([hoje.metodo, hoje.corpo, feito.metodo, feito.corpo], ["GET", "", "POST", '{"id":"x","feito":true}']);
  for (const v of veio) assert.deepEqual([v.cab.authorization, v.cab.cookie, v.cab["x-remote-user-name"]], [undefined, undefined, "Ana"], "a chave do relógio não sai do site");
  const { aparelhos } = (await pedir("conta", null, { cookie })).d, meu = aparelhos.find((a) => a.so === "relogio");
  assert.equal(meu.aparelho, "Relógio Relógio Exemplo", "sem a quebra de linha");
  const guardado = fs.readFileSync(path.join(pasta, "data", "pessoas.json"), "utf8");
  assert.ok(!guardado.includes(r.d.chave) && !guardado.includes(c), "no arquivo, só o resumo");
  assert.ok(!registro.join("\n").includes(r.d.chave) && !registro.join("\n").includes(c), "e nada no registro");
});

test("a chave do relógio não abre mais nada, e a sessão da pessoa não abre as rotas dele", async (t) => {
  const { pedir, ligar, com, cookie, onde, s, veio } = await site(t);
  const chave = await ligar(), tela = (id) => s.apps.find((a) => a.id === id).tela;
  for (const cab of [com(chave), { cookie: `correria=${chave}` }, { ...com(chave), cookie: `correria=${chave}` }]) {
    for (const rota of ["conta", "avisos", "pessoas", "casa"]) assert.equal((await pedir(rota, null, cab)).status, 401, rota);
    for (const rota of ["conta/relogio", "conta/senha", "conta/desconectar", "aparelho", "pessoas/convidar"]) assert.equal((await pedir(rota, {}, cab)).status, 401, rota);
    assert.equal((await fetch(`${onde}${tela("correria")}/api/conversa`, { headers: cab })).status, 401, "nem a tela do CorrerIA");
    assert.equal((await fetch(`${onde}${tela("economia")}/api/dados`, { headers: cab })).status, 401);
    assert.equal((await fetch(`${onde}/correria`, { headers: cab, redirect: "manual" })).status, 302, "vai para a página de entrar");
  }
  const w = new WebSocket(`${onde.replace("http", "ws")}${tela("correria")}/ws`, { headers: { cookie: `correria=${chave}` } });
  await new Promise((ok) => w.addEventListener("error", ok));
  for (const cab of [{ cookie }, {}, com(cookie.slice(9)), com(`${chave}x`), com(""), { authorization: `Basic ${chave}` }, { authorization: chave }]) assert.equal((await pedir("relogio/hoje", null, cab)).status, 401, JSON.stringify(cab));
  assert.equal(veio.length, 0, "nada disto chegou ao app");
});

test("só as rotas do relógio, com o método e o corpo de cada uma", async (t) => {
  const { pedir, ligar, com, onde, veio } = await site(t);
  const cab = com(await ligar());
  for (const rota of ["conversa", "../conversa", "hoje/../../conversa", "", "hoje/", "toString", "constructor", "__proto__"]) assert.notEqual((await pedir(`relogio/${rota}`, null, cab)).status, 200, rota);
  assert.equal((await pedir("relogio/feito", null, cab)).status, 405);
  assert.equal((await pedir("relogio/hoje", {}, cab)).status, 405);
  assert.equal((await pedir("relogio/hoje", null, cab, "DELETE")).status, 405);
  const cru = (metodo, cabs, corpo) => new Promise((ok, erro) => http.request(`${onde}/correria/-/api/relogio/${metodo === "GET" ? "hoje" : "perguntar"}`, { method: metodo, headers: { ...cab, ...cabs } }, (r) => (r.resume(), ok(r.statusCode))).on("error", erro).end(corpo));
  assert.equal(await cru("GET", { "content-length": 4 }, "abcd"), 400, "um GET não leva corpo");
  assert.equal(await cru("POST", {}, "x".repeat(20000)), 413);
  assert.equal(await cru("POST", {}, "[1"), 400);
  assert.equal(await cru("POST", { origin: "https://outro.exemplo" }, "{}"), 403, "uma página de fora não fala pelo relógio");
  assert.equal(await cru("GET", { "sec-fetch-site": "cross-site" }), 403);
  assert.equal(veio.length, 0);
});

test("o código vale uma vez, por poucos minutos, e quem erra espera", async (t) => {
  const { s, pedir, codigo, cookie } = await site(t);
  let agora = Date.now();
  s.pessoas.agora = () => agora;
  assert.equal((await pedir("conta/relogio", {})).status, 401, "só quem entrou pede um código");
  const entrar = async (c) => (await pedir("relogio/entrar", { codigo: c })).status;
  let c = await codigo();
  assert.equal(await entrar(c), 200);
  assert.equal(await entrar(c), 410, "a segunda vez não");
  c = await codigo();
  const outro = await codigo();
  assert.equal(await entrar(c), 410, "o pedido de novo toma o lugar do de antes");
  assert.equal(await entrar(outro), 200);
  c = await codigo();
  agora += CODIGO_MIN * 60000 + 1;
  assert.equal(await entrar(c), 410, "passou do tempo");
  for (const x of [undefined, "", {}, "nada"]) assert.equal(await entrar(x), 410);
  c = await codigo();
  assert.equal(await entrar(c), 429, `depois de ${TENTATIVAS} erradas, nem o certo`);
  agora += ESPERA + 1;
  assert.equal(await entrar(await codigo()), 200);
  assert.equal((await pedir("conta", null, { cookie })).d.aparelhos.filter((a) => a.aparelho === "Relógio").length, 3);
});

test("o código não sobrevive a quem saiu", async (t) => {
  const { s, ana, pedir, codigo } = await site(t);
  const outro = s.pessoas.abrirSessao(ana, "Celular"), c = await codigo(`correria=${outro}`);
  s.pessoas.sair(ana, s.pessoas.sessao(outro).id);
  assert.equal((await pedir("relogio/entrar", { codigo: c })).status, 410);
});

test("o relógio sai com um toque, no Sair de todos, na senha nova e quando a pessoa é tirada", async (t) => {
  const { s, ana, pedir, ligar, com, cookie } = await site(t);
  const vale = async (chave) => (await pedir("relogio/hoje", null, com(chave))).status === 200;
  let chave = await ligar();
  const { id } = (await pedir("conta", null, { cookie })).d.aparelhos.find((a) => a.so);
  await pedir("conta/desconectar", { id }, { cookie });
  assert.ok(!(await vale(chave)), "tirado em A sua conta");
  chave = await ligar();
  assert.equal((await pedir("relogio/sair", {}, com(chave))).status, 200);
  assert.ok(!(await vale(chave)), "saiu pelo relógio");
  chave = await ligar();
  await pedir("conta/desconectar", {}, { cookie });
  assert.ok(!(await vale(chave)), "no Sair de todos");
  chave = await ligar();
  assert.equal((await pedir("conta/senha", { atual: "uma frase da ana", nova: "outra frase da ana" }, { cookie })).status, 200);
  assert.ok(!(await vale(chave)), "com a senha nova");
  chave = await ligar();
  assert.ok(await vale(chave));
  s.pessoas.tirar(ana);
  assert.ok(!(await vale(chave)), "a pessoa foi tirada");
});

test("quem saiu do Home Assistant não entra pelo relógio", async (t) => {
  const { s, ana, pedir, codigo, ligar, com } = await site(t, "ha");
  const chave = await ligar(), c = await codigo(), antes = s.pessoas.d.sessoes.length;
  s.portao.logins = async () => [{ id: "u-beto", nome: "Beto", admin: true }];
  assert.equal((await pedir("relogio/hoje", null, com(chave))).status, 401);
  assert.equal((await pedir("relogio/entrar", { codigo: c })).status, 403);
  assert.equal(s.pessoas.d.sessoes.length, antes, "e a sessão que abriu some");
  assert.ok(s.pessoas.d.sessoes.every((x) => x.login === ana));
});

test("o que o CorrerIA responde chega como veio, e sem ele o relógio lê o porquê", async (t) => {
  const { s, pedir, ligar, com, como, registro } = await site(t);
  const chave = await ligar();
  Object.assign(como, { status: 403, corpo: '{"erro":"Você não abre o CorrerIA."}' });
  assert.deepEqual(await pedir("relogio/compras", null, com(chave)), { status: 403, d: { erro: "Você não abre o CorrerIA." } });
  como.corpo = "<html>";
  assert.deepEqual(await pedir("relogio/compras", null, com(chave)), { status: 502, d: { erro: "O CorrerIA não respondeu. Tente de novo." } });
  assert.ok(!registro.join("\n").includes(chave));
  s.portao.apps = [];
  assert.equal((await pedir("relogio/compras", null, com(chave))).status, 404);
});

test("sem uso por 90 dias, a chave não vale mais", () => {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "relogio-"));
  let agora = Date.now();
  const p = new Pessoas(pasta, { agora: () => agora });
  p.d.pessoas.push({ login: "u-ana", nome: "Ana" });
  const chave = p.abrirSessao("u-ana", "Relógio", "relogio");
  assert.equal(p.sessao(chave), null);
  assert.equal(p.sessao(chave, "relogio").nome, "Ana");
  agora += 80 * 86400000;
  assert.ok(p.sessao(chave, "relogio"), "usada, vale mais 90");
  agora += 80 * 86400000;
  assert.ok(p.sessao(chave, "relogio"));
  agora += 91 * 86400000;
  assert.equal(p.sessao(chave, "relogio"), null);
  fs.rmSync(pasta, { recursive: true, force: true });
});
