import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { build } from "../app/lib/apps.js";
import { Home } from "../app/lib/house.js";
import { Bridge, withSite, ofMedia } from "../app/lib/bridge.js";
import { TOKEN, connectHA } from "./_ha.mjs";

const KEY = "chave-so-deste-site-de-teste", SITE = "https://casa.exemplo";

/** O que a ponte faz depois de responder (tirar a foto, fechar a outra ponta) leva um instante. */
async function until(serve) {
  for (let i = 0; i < 80 && !serve(); i++) await new Promise((ok) => setTimeout(ok, 25));
}

async function open(t, extra = {}) {
  const ha = await connectHA();
  const media = fs.mkdtempSync(path.join(os.tmpdir(), "midia-"));
  fs.mkdirSync(path.join(media, "memoria", "tmp"), { recursive: true });
  fs.writeFileSync(path.join(media, "memoria", "tmp", "a.jpg"), "foto");
  fs.writeFileSync(path.join(media, "memoria", "tmp", "b.pdf"), "pdf");
  const log = [], data = fs.mkdtempSync(path.join(os.tmpdir(), "casa-"));
  const home = new Home(data, { modo: () => bridge.modo(), gente: extra.gente, site: SITE });
  const bridge = new Bridge({ casa: home, ha: `${ha.url}/`, token: TOKEN, chave: KEY, site: SITE, midia: media, apps: build({ segredo: "s" }), ip: "192.168.1.5", log: (...x) => log.push(x.join(" ")), ...extra });
  await new Promise((ok) => bridge.servidor.listen(0, "127.0.0.1", ok));
  const base = `127.0.0.1:${bridge.servidor.address().port}`;
  t.after(() => {
    home.fechar();
    bridge.ligar("", ""); // encerra o que ficou aberto
    bridge.servidor.close();
    bridge.servidor.closeAllConnections();
    ha.fechar();
    fs.rmSync(data, { recursive: true, force: true });
    fs.rmSync(media, { recursive: true, force: true });
  });
  const askFor = (path, { chave: key = KEY, ...o } = {}) => fetch(`http://${base}${path}`, { ...o, headers: { authorization: `Bearer ${key}`, ...(o.headers || {}) } });
  return { ha, ponte: bridge, casa: home, pedir: askFor, base, midia: media, registro: log };
}

test("os endereços dos apps num aviso viram os do site", () => {
  const d = withSite({ data: { url: "/app/x_cronologia/evento/1", clickAction: "/app/x_resolvia?aba=prazos", actions: [{ action: "URI", uri: "/app/x_correria/rondas" }], image: "/local/a.png", n: 3, v: null }, message: "Veja [a lista](/app/x_ofertas_do_bairro) e [a zona](/config/zone)" }, SITE);
  assert.deepEqual(d.data, { url: `${SITE}/correria/cronologia/evento/1`, clickAction: `${SITE}/correria/resolvia?aba=prazos`, actions: [{ action: "URI", uri: `${SITE}/correria/rondas` }], image: "/local/a.png", n: 3, v: null });
  assert.equal(d.message, `Veja [a lista](${SITE}/correria/economia) e [a zona](/config/zone)`);
  assert.deepEqual(withSite({ url: "/app/x_cronologia" }, ""), { url: "/app/x_cronologia" });
});

test("as fotos de um pedido: só as da pasta de mídia, sem sair dela", () => {
  const m = "media-source://media_source/local/";
  assert.deepEqual([...ofMedia({ a: [{ media_content_id: `${m}x/a.jpg` }, { media_content_id: `${m}x/a.jpg` }, `${m}../data/segredo.jpg`, `${m}x//b.jpg`, `${m}x\\..\\b.jpg`, m, "https://x.exemplo/a.jpg"] })], ["x/a.jpg"]);
});

test("sem a chave deste site, nada passa; com ela, o Home Assistant recebe o token dele", async (t) => {
  const { ha, pedir: askFor } = await open(t);
  for (const key of ["", "outra", TOKEN]) assert.equal((await askFor("/core/api/states", { chave: key })).status, 401);
  assert.equal(ha.pedidos.length, 0);
  const r = await askFor("/core/api/qualquer?x=1", { method: "POST", body: "corpo", headers: { "x-speech-content": "format=wav" } });
  assert.deepEqual(await r.json(), { url: "/api/qualquer?x=1", corpo: "corpo" });
  assert.equal(r.headers.get("x-do-ha"), "sim");
  assert.equal(r.headers.get("set-cookie"), null);
  assert.equal(ha.pedidos[0].cab.authorization, `Bearer ${TOKEN}`);
  assert.equal(ha.pedidos[0].cab["x-speech-content"], "format=wav");
  assert.equal((await askFor("/core/api/states", { chave: "", headers: { authorization: "", "x-supervisor-token": KEY } })).status, 200);
});

test("um aviso sai com o endereço do site, e um corpo que não é JSON vai como veio", async (t) => {
  const { ha, pedir: askFor } = await open(t);
  const r = await askFor("/core/api/services/notify/mobile_app_da_ana", { method: "POST", body: JSON.stringify({ message: "Olá", data: { url: "/app/correria_cronologia" } }) });
  assert.equal(r.status, 200);
  assert.deepEqual(ha.servicos[0], { dominio: "notify", servico: "mobile_app_da_ana", dados: { message: "Olá", data: { url: `${SITE}/correria/cronologia` } }, midia: 0 });
  assert.equal((await askFor("/core/api/services/notify/x", { method: "POST", body: "" })).status, 200);
});

test("a foto para a IA sobe ao Home Assistant antes do pedido e sai depois; o PDF ele não aceita", async (t) => {
  const { ha, pedir: askFor, ponte: bridge } = await open(t);
  const id = "media-source://media_source/local/memoria/tmp/";
  await askFor("/core/api/services/ai_task/generate_data?return_response", { method: "POST", body: JSON.stringify({ attachments: [{ media_content_id: `${id}a.jpg` }, { media_content_id: `${id}b.pdf` }, { media_content_id: `${id}nao-tem.jpg` }] }) });
  assert.deepEqual(ha.subiu, [{ pasta: "media-source://media_source/local/memoria/tmp", nome: "a.jpg", tipo: "image/jpeg" }]);
  assert.equal(ha.servicos[0].midia, 1, "no pedido, a foto já estava lá");
  await until(() => ha.saiu.length);
  assert.deepEqual(ha.saiu, [`${id}a.jpg`]);
  assert.equal(bridge.noHA.size, 0);
  // dois pedidos com a mesma foto: ela sobe uma vez e só sai no fim do último
  const a = await bridge.doUpload(["memoria/tmp/a.jpg"]), b = await bridge.doUpload(["memoria/tmp/a.jpg"]);
  await a();
  assert.equal(ha.saiu.length, 1);
  await b();
  assert.deepEqual([ha.subiu.length, ha.saiu.length], [2, 2]);
});

test("o que os apps perguntam ao Supervisor", async (t) => {
  const { pedir: askFor, ponte: bridge } = await open(t);
  const echo = await (await askFor("/addons/correria_ofertas_do_bairro/info")).json();
  assert.equal(echo.data.ingress_url, `${bridge.apps.find((a) => a.id === "economia").tela}/`);
  assert.equal((await (await askFor("/network/info")).json()).data.interfaces[0].ipv4.address[0], "192.168.1.5/24");
  assert.equal((await askFor("/addons/correria_outro/info")).status, 404);
  assert.equal((await askFor("/backups")).status, 404);
  bridge.ip = "";
  assert.equal((await askFor("/network/info")).status, 404);
});

test("com o Home Assistant fora do ar, a resposta diz", async (t) => {
  const { pedir: askFor, registro: log, ponte: bridge } = await open(t);
  assert.equal((await askFor("/core/api/quebra")).status, 502);
  bridge.ha = "http://127.0.0.1:9";
  assert.equal((await askFor("/core/api/services/notify/x", { method: "POST", body: "{}" })).status, 502);
  await assert.rejects(bridge.command({ type: "x" }), /sem ligação|fechou/);
  assert.ok(log.some((l) => /não respondeu/.test(l)));
});

/** Um app ligado à ponte: manda e espera a mensagem que serve. */
function enable(base, path = "/core/websocket") {
  const w = new WebSocket(`ws://${base}${path}`), came = [], waits = [];
  w.binaryType = "arraybuffer";
  w.addEventListener("message", (e) => {
    const m = typeof e.data === "string" ? JSON.parse(e.data) : new Uint8Array(e.data);
    came.push(m);
    for (const x of [...waits]) if (x.serve(m)) (waits.splice(waits.indexOf(x), 1), x.ok(m));
  });
  const until = (serve) => new Promise((ok) => {
    const already = came.find(serve);
    if (already) ok(already);
    else waits.push({ serve, ok });
  });
  const end = new Promise((ok) => w.addEventListener("close", ok));
  return { w, veio: came, ate: until, fim: end, manda: (d) => w.send(typeof d === "string" || ArrayBuffer.isView(d) ? d : JSON.stringify(d)) };
}

test("a ligação dos apps: a chave é conferida, e o resto passa inteiro nos dois sentidos", async (t) => {
  const { ha, base } = await open(t);
  const a = enable(base);
  await a.ate((m) => m.type === "auth_required");
  a.manda({ type: "auth", access_token: KEY });
  a.manda({ id: 1, type: "antes/de/pronta" }); // mandada antes do auth_ok
  assert.equal((await a.ate((m) => m.type === "auth_ok")).ha_version, "2026.12.1");
  assert.deepEqual((await a.ate((m) => m.id === 1)).result, { veio: "antes/de/pronta" });
  a.manda(new Uint8Array([1, 2, 3]));
  assert.deepEqual([...(await a.ate((m) => m instanceof Uint8Array))], [9, 1, 2, 3]);
  a.manda({ id: 2, type: "x", texto: "ç".repeat(70000) });
  await a.ate((m) => m.id === 2);
  assert.equal(ha.comandos.find((c) => c.id === 2).texto.length, 70000);
  a.manda({ id: 3, type: "call_service", domain: "notify", service: "x", service_data: { data: { url: "/app/correria_resolvia" } } });
  await a.ate((m) => m.id === 3);
  assert.equal(ha.comandos.find((c) => c.id === 3).service_data.data.url, `${SITE}/correria/resolvia`);
  const photo = "media-source://media_source/local/memoria/tmp/a.jpg";
  a.manda({ id: 4, type: "call_service", domain: "ai_task", service_data: { attachments: [{ media_content_id: photo }] } });
  await a.ate((m) => m.id === 4);
  assert.equal(ha.comandos.find((c) => c.id === 4).midia, 1);
  await until(() => ha.saiu.length);
  assert.deepEqual(ha.saiu, [photo]);
  a.w.close();
  await a.fim;
  await until(() => !ha.ligadas.size);
  assert.equal(ha.ligadas.size, 0, "a ligação com o Home Assistant fecha junto");
});

test("a ligação sem a chave não chega ao Home Assistant", async (t) => {
  const { ha, base } = await open(t);
  for (const d of [{ type: "auth", access_token: TOKEN }, { type: "auth" }, { type: "outra" }, "não é json"]) {
    const a = enable(base);
    await a.ate((m) => m.type === "auth_required");
    a.manda(d);
    await a.ate((m) => m.type === "auth_invalid");
    await a.fim;
  }
  await enable(base, "/outra").fim;
  assert.equal(ha.ligadas.size, 0);
  assert.equal((await new Promise((ok) => http.get(`http://${base}/core/websocket`, { headers: { connection: "Upgrade", upgrade: "websocket" } }).on("response", ok))).statusCode, 400);
});

test("com o token do Home Assistant errado, o app fica sabendo", async (t) => {
  const { base, ponte: bridge } = await open(t, { token: "errado" });
  const a = enable(base);
  await a.ate((m) => m.type === "auth_required");
  a.manda({ type: "auth", access_token: KEY });
  await a.ate((m) => m.type === "auth_invalid");
  await a.fim;
  await assert.rejects(bridge.command({ type: "config/auth/list" }), /recusou o token/);
});

test("um comando daqui: a resposta, a recusa e a demora", async (t) => {
  const { ponte: bridge } = await open(t);
  assert.equal((await bridge.command({ type: "config/auth/list" })).length, 5);
  await assert.rejects(bridge.command({ type: "nao/existe" }), /Unknown command/);
  await assert.rejects(bridge.command({ type: "x" }, 0), /demorou/);
  assert.equal((await bridge.requestJson("POST", "/api/a", { b: 1 })).corpo, '{"b":1}');
  bridge.token = "errado";
  await assert.rejects(bridge.requestJson("GET", "/api/a"), /respondeu 401/);
});

test("quem foi cadastrado só no site é uma pessoa da casa para os apps", async (t) => {
  const id = "0123456789abcdef0123456789abcdef", folks = [{ id, nome: "Davi", admin: true }], who = { valor: folks };
  const { base, pedir: askFor } = await open(t, { gente: () => who.valor });
  const w = new WebSocket(`ws://${base}/core/websocket`), came = new Map();
  t.after(() => w.close());
  const ready = new Promise((ok) => w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: KEY }));
    else if (d.type === "auth_ok") ok();
    else came.set(d.id, d);
  }));
  await ready;
  const question = async (n, type) => {
    w.send(JSON.stringify({ id: n, type }));
    await until(() => came.has(n));
    return came.get(n);
  };
  const us = (await question(1, "config/auth/list")).result, davi = us.find((u) => u.id === id);
  assert.deepEqual([us.length > 1, davi.name, davi.group_ids, davi.is_active, davi.system_generated], [true, "Davi", ["system-admin"], true, false]);
  const ps = (await question(2, "person/list")).result;
  assert.deepEqual(ps.storage.map((p) => [p.name, p.user_id]), [["Beto", "u-beto"], ["Davi", id]]);
  const states = (await question(3, "get_states")).result;
  assert.deepEqual(states.map((e) => [e.entity_id, e.attributes.user_id]), [["person.ana", "u-ana"], ["person.site_01234567", id]]);
  assert.deepEqual((await question(4, "nao/existe")).success, false);
  assert.deepEqual((await question(5, "outra/coisa")).result, { veio: "outra/coisa" });
  assert.deepEqual((await (await askFor("/core/api/states")).json()).map((e) => e.entity_id), ["person.ana", "person.site_01234567"]);
  who.valor = [];
  assert.equal((await question(6, "get_states")).result.length, 1);
});

test("antes de ligar ao Home Assistant, os apps ficam sem resposta; ligado outro, as ligações de antes caem", async (t) => {
  const { ha, ponte: bridge, pedir: askFor, base, registro: log } = await open(t);
  const opens = () => {
    const w = new WebSocket(`ws://${base}/core/websocket`), e = { pronta: false, fechou: false };
    w.addEventListener("message", (ev) => {
      const d = JSON.parse(ev.data);
      if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: KEY }));
      if (d.type === "auth_ok") e.pronta = true;
    });
    w.addEventListener("close", () => (e.fechou = true));
    return e;
  };
  const a = opens();
  await until(() => a.pronta);
  bridge.ligar("", "");
  await until(() => a.fechou);
  assert.deepEqual([a.pronta, a.fechou], [true, true]);
  const before = log.length;
  assert.equal((await askFor("/core/api/states")).status, 502);
  const b = opens();
  await until(() => b.fechou);
  assert.deepEqual([b.pronta, b.fechou, log.length - before], [false, true, 0], "sem encher o registro");
  bridge.ligar(`${ha.url}/`, TOKEN);
  assert.equal((await askFor("/core/api/states")).status, 200);
});
