import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { montar } from "../app/lib/apps.js";
import { Casa } from "../app/lib/house.js";
import { Ponte, comSite, daMidia } from "../app/lib/bridge.js";
import { TOKEN, ligarHA } from "./_ha.mjs";

const CHAVE = "chave-so-deste-site-de-teste", SITE = "https://casa.exemplo";

/** O que a ponte faz depois de responder (tirar a foto, fechar a outra ponta) leva um instante. */
async function ate(serve) {
  for (let i = 0; i < 80 && !serve(); i++) await new Promise((ok) => setTimeout(ok, 25));
}

async function abrir(t, extra = {}) {
  const ha = await ligarHA();
  const midia = fs.mkdtempSync(path.join(os.tmpdir(), "midia-"));
  fs.mkdirSync(path.join(midia, "memoria", "tmp"), { recursive: true });
  fs.writeFileSync(path.join(midia, "memoria", "tmp", "a.jpg"), "foto");
  fs.writeFileSync(path.join(midia, "memoria", "tmp", "b.pdf"), "pdf");
  const registro = [], dados = fs.mkdtempSync(path.join(os.tmpdir(), "casa-"));
  const casa = new Casa(dados, { modo: () => ponte.modo(), gente: extra.gente, site: SITE });
  const ponte = new Ponte({ casa, ha: `${ha.url}/`, token: TOKEN, chave: CHAVE, site: SITE, midia, apps: montar({ segredo: "s" }), ip: "192.168.1.5", log: (...x) => registro.push(x.join(" ")), ...extra });
  await new Promise((ok) => ponte.servidor.listen(0, "127.0.0.1", ok));
  const base = `127.0.0.1:${ponte.servidor.address().port}`;
  t.after(() => {
    casa.fechar();
    ponte.ligar("", ""); // encerra o que ficou aberto
    ponte.servidor.close();
    ponte.servidor.closeAllConnections();
    ha.fechar();
    fs.rmSync(dados, { recursive: true, force: true });
    fs.rmSync(midia, { recursive: true, force: true });
  });
  const pedir = (caminho, { chave = CHAVE, ...o } = {}) => fetch(`http://${base}${caminho}`, { ...o, headers: { authorization: `Bearer ${chave}`, ...(o.headers || {}) } });
  return { ha, ponte, casa, pedir, base, midia, registro };
}

test("os endereços dos apps num aviso viram os do site", () => {
  const d = comSite({ data: { url: "/app/x_cronologia/evento/1", clickAction: "/app/x_resolvia?aba=prazos", actions: [{ action: "URI", uri: "/app/x_correria/rondas" }], image: "/local/a.png", n: 3, v: null }, message: "Veja [a lista](/app/x_ofertas_do_bairro) e [a zona](/config/zone)" }, SITE);
  assert.deepEqual(d.data, { url: `${SITE}/correria/cronologia/evento/1`, clickAction: `${SITE}/correria/resolvia?aba=prazos`, actions: [{ action: "URI", uri: `${SITE}/correria/rondas` }], image: "/local/a.png", n: 3, v: null });
  assert.equal(d.message, `Veja [a lista](${SITE}/correria/economia) e [a zona](/config/zone)`);
  assert.deepEqual(comSite({ url: "/app/x_cronologia" }, ""), { url: "/app/x_cronologia" });
});

test("as fotos de um pedido: só as da pasta de mídia, sem sair dela", () => {
  const m = "media-source://media_source/local/";
  assert.deepEqual([...daMidia({ a: [{ media_content_id: `${m}x/a.jpg` }, { media_content_id: `${m}x/a.jpg` }, `${m}../data/segredo.jpg`, `${m}x//b.jpg`, `${m}x\\..\\b.jpg`, m, "https://x.exemplo/a.jpg"] })], ["x/a.jpg"]);
});

test("sem a chave deste site, nada passa; com ela, o Home Assistant recebe o token dele", async (t) => {
  const { ha, pedir } = await abrir(t);
  for (const chave of ["", "outra", TOKEN]) assert.equal((await pedir("/core/api/states", { chave })).status, 401);
  assert.equal(ha.pedidos.length, 0);
  const r = await pedir("/core/api/qualquer?x=1", { method: "POST", body: "corpo", headers: { "x-speech-content": "format=wav" } });
  assert.deepEqual(await r.json(), { url: "/api/qualquer?x=1", corpo: "corpo" });
  assert.equal(r.headers.get("x-do-ha"), "sim");
  assert.equal(r.headers.get("set-cookie"), null);
  assert.equal(ha.pedidos[0].cab.authorization, `Bearer ${TOKEN}`);
  assert.equal(ha.pedidos[0].cab["x-speech-content"], "format=wav");
  assert.equal((await pedir("/core/api/states", { chave: "", headers: { authorization: "", "x-supervisor-token": CHAVE } })).status, 200);
});

test("um aviso sai com o endereço do site, e um corpo que não é JSON vai como veio", async (t) => {
  const { ha, pedir } = await abrir(t);
  const r = await pedir("/core/api/services/notify/mobile_app_da_ana", { method: "POST", body: JSON.stringify({ message: "Olá", data: { url: "/app/correria_cronologia" } }) });
  assert.equal(r.status, 200);
  assert.deepEqual(ha.servicos[0], { dominio: "notify", servico: "mobile_app_da_ana", dados: { message: "Olá", data: { url: `${SITE}/correria/cronologia` } }, midia: 0 });
  assert.equal((await pedir("/core/api/services/notify/x", { method: "POST", body: "" })).status, 200);
});

test("a foto para a IA sobe ao Home Assistant antes do pedido e sai depois; o PDF ele não aceita", async (t) => {
  const { ha, pedir, ponte } = await abrir(t);
  const id = "media-source://media_source/local/memoria/tmp/";
  await pedir("/core/api/services/ai_task/generate_data?return_response", { method: "POST", body: JSON.stringify({ attachments: [{ media_content_id: `${id}a.jpg` }, { media_content_id: `${id}b.pdf` }, { media_content_id: `${id}nao-tem.jpg` }] }) });
  assert.deepEqual(ha.subiu, [{ pasta: "media-source://media_source/local/memoria/tmp", nome: "a.jpg", tipo: "image/jpeg" }]);
  assert.equal(ha.servicos[0].midia, 1, "no pedido, a foto já estava lá");
  await ate(() => ha.saiu.length);
  assert.deepEqual(ha.saiu, [`${id}a.jpg`]);
  assert.equal(ponte.noHA.size, 0);
  // dois pedidos com a mesma foto: ela sobe uma vez e só sai no fim do último
  const a = await ponte.subir(["memoria/tmp/a.jpg"]), b = await ponte.subir(["memoria/tmp/a.jpg"]);
  await a();
  assert.equal(ha.saiu.length, 1);
  await b();
  assert.deepEqual([ha.subiu.length, ha.saiu.length], [2, 2]);
});

test("o que os apps perguntam ao Supervisor", async (t) => {
  const { pedir, ponte } = await abrir(t);
  const eco = await (await pedir("/addons/correria_ofertas_do_bairro/info")).json();
  assert.equal(eco.data.ingress_url, `${ponte.apps.find((a) => a.id === "economia").tela}/`);
  assert.equal((await (await pedir("/network/info")).json()).data.interfaces[0].ipv4.address[0], "192.168.1.5/24");
  assert.equal((await pedir("/addons/correria_outro/info")).status, 404);
  assert.equal((await pedir("/backups")).status, 404);
  ponte.ip = "";
  assert.equal((await pedir("/network/info")).status, 404);
});

test("com o Home Assistant fora do ar, a resposta diz", async (t) => {
  const { pedir, registro, ponte } = await abrir(t);
  assert.equal((await pedir("/core/api/quebra")).status, 502);
  ponte.ha = "http://127.0.0.1:9";
  assert.equal((await pedir("/core/api/services/notify/x", { method: "POST", body: "{}" })).status, 502);
  await assert.rejects(ponte.comando({ type: "x" }), /sem ligação|fechou/);
  assert.ok(registro.some((l) => /não respondeu/.test(l)));
});

/** Um app ligado à ponte: manda e espera a mensagem que serve. */
function ligar(base, caminho = "/core/websocket") {
  const w = new WebSocket(`ws://${base}${caminho}`), veio = [], espera = [];
  w.binaryType = "arraybuffer";
  w.addEventListener("message", (e) => {
    const m = typeof e.data === "string" ? JSON.parse(e.data) : new Uint8Array(e.data);
    veio.push(m);
    for (const x of [...espera]) if (x.serve(m)) (espera.splice(espera.indexOf(x), 1), x.ok(m));
  });
  const ate = (serve) => new Promise((ok) => {
    const ja = veio.find(serve);
    if (ja) ok(ja);
    else espera.push({ serve, ok });
  });
  const fim = new Promise((ok) => w.addEventListener("close", ok));
  return { w, veio, ate, fim, manda: (d) => w.send(typeof d === "string" || ArrayBuffer.isView(d) ? d : JSON.stringify(d)) };
}

test("a ligação dos apps: a chave é conferida, e o resto passa inteiro nos dois sentidos", async (t) => {
  const { ha, base } = await abrir(t);
  const a = ligar(base);
  await a.ate((m) => m.type === "auth_required");
  a.manda({ type: "auth", access_token: CHAVE });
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
  const foto = "media-source://media_source/local/memoria/tmp/a.jpg";
  a.manda({ id: 4, type: "call_service", domain: "ai_task", service_data: { attachments: [{ media_content_id: foto }] } });
  await a.ate((m) => m.id === 4);
  assert.equal(ha.comandos.find((c) => c.id === 4).midia, 1);
  await ate(() => ha.saiu.length);
  assert.deepEqual(ha.saiu, [foto]);
  a.w.close();
  await a.fim;
  await ate(() => !ha.ligadas.size);
  assert.equal(ha.ligadas.size, 0, "a ligação com o Home Assistant fecha junto");
});

test("a ligação sem a chave não chega ao Home Assistant", async (t) => {
  const { ha, base } = await abrir(t);
  for (const d of [{ type: "auth", access_token: TOKEN }, { type: "auth" }, { type: "outra" }, "não é json"]) {
    const a = ligar(base);
    await a.ate((m) => m.type === "auth_required");
    a.manda(d);
    await a.ate((m) => m.type === "auth_invalid");
    await a.fim;
  }
  await ligar(base, "/outra").fim;
  assert.equal(ha.ligadas.size, 0);
  assert.equal((await new Promise((ok) => http.get(`http://${base}/core/websocket`, { headers: { connection: "Upgrade", upgrade: "websocket" } }).on("response", ok))).statusCode, 400);
});

test("com o token do Home Assistant errado, o app fica sabendo", async (t) => {
  const { base, ponte } = await abrir(t, { token: "errado" });
  const a = ligar(base);
  await a.ate((m) => m.type === "auth_required");
  a.manda({ type: "auth", access_token: CHAVE });
  await a.ate((m) => m.type === "auth_invalid");
  await a.fim;
  await assert.rejects(ponte.comando({ type: "config/auth/list" }), /recusou o token/);
});

test("um comando daqui: a resposta, a recusa e a demora", async (t) => {
  const { ponte } = await abrir(t);
  assert.equal((await ponte.comando({ type: "config/auth/list" })).length, 5);
  await assert.rejects(ponte.comando({ type: "nao/existe" }), /Unknown command/);
  await assert.rejects(ponte.comando({ type: "x" }, 0), /demorou/);
  assert.equal((await ponte.pedirJson("POST", "/api/a", { b: 1 })).corpo, '{"b":1}');
  ponte.token = "errado";
  await assert.rejects(ponte.pedirJson("GET", "/api/a"), /respondeu 401/);
});

test("quem foi cadastrado só no site é uma pessoa da casa para os apps", async (t) => {
  const id = "0123456789abcdef0123456789abcdef", gente = [{ id, nome: "Davi", admin: true }], quem = { valor: gente };
  const { base, pedir } = await abrir(t, { gente: () => quem.valor });
  const w = new WebSocket(`ws://${base}/core/websocket`), veio = new Map();
  t.after(() => w.close());
  const pronta = new Promise((ok) => w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: CHAVE }));
    else if (d.type === "auth_ok") ok();
    else veio.set(d.id, d);
  }));
  await pronta;
  const pergunta = async (n, type) => {
    w.send(JSON.stringify({ id: n, type }));
    await ate(() => veio.has(n));
    return veio.get(n);
  };
  const us = (await pergunta(1, "config/auth/list")).result, davi = us.find((u) => u.id === id);
  assert.deepEqual([us.length > 1, davi.name, davi.group_ids, davi.is_active, davi.system_generated], [true, "Davi", ["system-admin"], true, false]);
  const ps = (await pergunta(2, "person/list")).result;
  assert.deepEqual(ps.storage.map((p) => [p.name, p.user_id]), [["Beto", "u-beto"], ["Davi", id]]);
  const estados = (await pergunta(3, "get_states")).result;
  assert.deepEqual(estados.map((e) => [e.entity_id, e.attributes.user_id]), [["person.ana", "u-ana"], ["person.site_01234567", id]]);
  assert.deepEqual((await pergunta(4, "nao/existe")).success, false);
  assert.deepEqual((await pergunta(5, "outra/coisa")).result, { veio: "outra/coisa" });
  assert.deepEqual((await (await pedir("/core/api/states")).json()).map((e) => e.entity_id), ["person.ana", "person.site_01234567"]);
  quem.valor = [];
  assert.equal((await pergunta(6, "get_states")).result.length, 1);
});

test("antes de ligar ao Home Assistant, os apps ficam sem resposta; ligado outro, as ligações de antes caem", async (t) => {
  const { ha, ponte, pedir, base, registro } = await abrir(t);
  const abre = () => {
    const w = new WebSocket(`ws://${base}/core/websocket`), e = { pronta: false, fechou: false };
    w.addEventListener("message", (ev) => {
      const d = JSON.parse(ev.data);
      if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: CHAVE }));
      if (d.type === "auth_ok") e.pronta = true;
    });
    w.addEventListener("close", () => (e.fechou = true));
    return e;
  };
  const a = abre();
  await ate(() => a.pronta);
  ponte.ligar("", "");
  await ate(() => a.fechou);
  assert.deepEqual([a.pronta, a.fechou], [true, true]);
  const antes = registro.length;
  assert.equal((await pedir("/core/api/states")).status, 502);
  const b = abre();
  await ate(() => b.fechou);
  assert.deepEqual([b.pronta, b.fechou, registro.length - antes], [false, true, 0], "sem encher o registro");
  ponte.ligar(`${ha.url}/`, TOKEN);
  assert.equal((await pedir("/core/api/states")).status, 200);
});
