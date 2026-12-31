// A central do CorrerIA (CorrerIA 1.131.0; o contrato: «Central do CorrerIA (v1)» no CONTRATO.md do CorrerIA): o Claude e
// o Gemini do CorrerIA nas caixas de seleção das IAs e o caminho único até a IA (shared/correria.js: centrais, gerar,
// generateData), contra um CorrerIA de mentira (um servidor HTTP local, sem rede). As partes do shared/correria.js, do
// shared/usage.js e do usage-panel.js são iguais no ResolvIA, na CronologIA e no MemorIA; a do fim é a IA deste app.
import "./_lit.mjs";
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import http from "node:http";
import { text } from "./_lit.mjs";
import { Correria, readCentral, hubAttachments, waitText, generateData, isCentral, hubLeft, HUB_AIS } from "../rootfs/app/shared/correria.js";
import { HA_DOWN } from "../rootfs/app/shared/ha.js";
import { AiUsage, resultOf } from "../rootfs/app/shared/usage.js";
import { usagePanel, aiLabel, usd } from "../frontend/src/shared/usage-panel.js";
import { AI } from "../rootfs/app/ai/ai.js";
import { CHAT_STRUCTURE } from "../rootfs/app/ai/chat.js";

const APP = "resolvia";
const ROUTE = "/api/central/gerar";

// tudo o que o teste grava fica nesta pasta, apagada no fim (mesmo se um teste falhar)
const ROOT = fs.mkdtempSync(path.join(os.tmpdir(), `${APP}-central-`));
const servers = [];
after(async () => {
  for (const s of servers) await s.close();
  fs.rmSync(ROOT, { recursive: true, force: true });
});

/**
 * O CorrerIA de mentira: `responder(req, corpo)` -> {status, json?, texto?, headers?, nunca?} (nada: 200 com um texto).
 * Guarda cada pedido ({url, method, headers, corpo}).
 */
async function fakeCorreria(answer = () => null) {
  const requests = [];
  const server = http.createServer((req, res) => {
    const parts = [];
    req.on("data", (p) => parts.push(p));
    req.on("end", () => {
      let body = null;
      try {
        body = JSON.parse(Buffer.concat(parts).toString("utf8"));
      } catch {
        /* sem corpo */
      }
      requests.push({ url: req.url, method: req.method, headers: req.headers, corpo: body });
      const r = answer(req, body) || { status: 200, json: { data: "Pronto.", ia: body && body.ia, modelo: "modelo-de-mentira", uso: { entrada: 1200, saida: 300, custo_usd: 0.0042 } } };
      if (r.nunca) return; // não responde: o tempo acaba
      res.writeHead(r.status, { "content-type": "application/json", ...(r.headers || {}) });
      res.end(r.texto !== undefined ? r.texto : JSON.stringify(r.json || {}));
    });
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const s = {
    url: `http://127.0.0.1:${server.address().port}`,
    pedidos: requests,
    close: () => new Promise((r) => (server.closeAllConnections(), server.close(() => r()))),
  };
  servers.push(s);
  return s;
}

/** Um endereço em que ninguém atende (a porta aberta e fechada). */
async function withoutAnyone() {
  const s = http.createServer();
  await new Promise((r) => s.listen(0, "127.0.0.1", r));
  const { port } = s.address();
  await new Promise((r) => s.close(r));
  return `http://127.0.0.1:${port}`;
}

const AIS = [
  { id: "correria.claude", nome: "Claude (pelo CorrerIA)", modelo: "claude-de-mentira" },
  { id: "correria.gemini", nome: "Gemini (pelo CorrerIA)", modelo: "gemini-de-mentira" },
];
const central = (url, ipUrl = null, more = {}) => ({ versao: 1, url, ip_url: ipUrl, gerar: { rota: ROUTE }, ia: AIS, gravado_em: "2026-12-14T08:00:00-03:00", ...more });

let homes = 0;
/** Uma casa: share/<app>, share/correria/central.json (quando dado) e /data, com a opção CorrerIA ligada ou não. */
function home({ ligado: isEnabled = true, arquivo: file } = {}) {
  const dir = path.join(ROOT, `casa-${++homes}`);
  const state = { ligado: isEnabled };
  const log = { avisos: [], info() {}, warn(m) { log.avisos.push(m); }, error() {} };
  const c = new Correria({ about: { app: APP, nome: "App", assunto: "teste" }, dir: path.join(dir, "share", APP), dataDir: path.join(dir, "data"), port: 8099, version: "1.0.0", log, enabled: () => state.ligado, url: "http://app.local:8099" });
  const centralJson = path.join(dir, "share", "correria", "central.json");
  if (file !== undefined) {
    fs.mkdirSync(path.dirname(centralJson), { recursive: true });
    fs.writeFileSync(centralJson, typeof file === "string" ? file : JSON.stringify(file));
  }
  return { c, estado: state, log, centralJson };
}

const REQUEST = { task_name: "Teste: conversa", instructions: "Responda oi.", structure: { resposta: { required: true, selector: { text: {} } } } };

describe("Central do CorrerIA: o arquivo e as caixas de seleção", () => {
  it("lerCentral: só o que o contrato diz, conferido", () => {
    const { centralJson } = home();
    assert.equal(readCentral(centralJson), null, "sem o arquivo (o CorrerIA sem chave nenhuma)");
    const writeOut = (v) => {
      fs.mkdirSync(path.dirname(centralJson), { recursive: true });
      fs.writeFileSync(centralJson, typeof v === "string" ? v : JSON.stringify(v));
      return readCentral(centralJson);
    };
    assert.equal(writeOut("{cortado"), null);
    assert.equal(writeOut([1]), null);
    assert.equal(writeOut("null"), null);
    assert.deepEqual(writeOut(central("http://correria.local:8099/", "http://10.0.0.9:8099")), { pedido_mb: 20, url: "http://correria.local:8099", ip_url: "http://10.0.0.9:8099", rota: ROUTE, ia: [
      { id: "correria.claude", nome: "Claude (pelo CorrerIA)", modelo: "claude-de-mentira" },
      { id: "correria.gemini", nome: "Gemini (pelo CorrerIA)", modelo: "gemini-de-mentira" },
    ] });
    // a chave «Os apps podem usar estas chaves» desligada lá: só versao, url e ip_url
    assert.deepEqual(writeOut({ versao: 1, url: "http://correria.local:8099", ip_url: null }).ia, []);
    assert.deepEqual(writeOut(central("ftp://x", "nada")).ia, [], "sem endereço que sirva");
    assert.deepEqual(writeOut(central("http://c:8099", null, { gerar: { rota: "sem barra" } })).ia, []);
    const otherOnes = writeOut(central("http://c:8099", null, { ia: [null, { id: "correria.openai", nome: "Outra" }, { id: "correria.gemini", nome: "  " }, { id: "correria.gemini", nome: "De novo" }, "x"] }));
    assert.deepEqual(otherOnes.ia, [{ id: "correria.gemini", nome: "Gemini pelo CorrerIA", modelo: "" }], "só os ids do contrato, uma vez, com o nome de reserva");
    assert.deepEqual(writeOut({ ...central("http://c:8099"), ia: "x" }).ia, []);
  });

  it("centrais(): só com a opção CorrerIA ligada aqui e o que o central.json lista", () => {
    const disabled = home({ ligado: false, arquivo: central("http://c:8099") });
    assert.deepEqual(disabled.c.centrais(), [], "a opção CorrerIA desligada aqui");
    assert.deepEqual(home().c.centrais(), [], "sem o central.json");
    const { c } = home({ arquivo: central("http://c:8099") });
    assert.deepEqual(c.centrais(), [
      { id: "correria.claude", name: "Claude (pelo CorrerIA)", images: true, available: true, central: true, modelo: "claude-de-mentira" },
      { id: "correria.gemini", name: "Gemini (pelo CorrerIA)", images: true, available: true, central: true, modelo: "gemini-de-mentira" },
    ]);
    assert.deepEqual(home({ arquivo: { ...central("http://c:8099"), ia: [AIS[1]] } }).c.centrais().map((x) => x.id), ["correria.gemini"], "só o que tem chave lá");
    const withChatgpt = home({ arquivo: { ...central("http://c:8099"), ia: [...AIS, { id: "correria.chatgpt", nome: "ChatGPT (pelo CorrerIA)", modelo: "gpt-de-mentira" }] } }).c.centrais();
    assert.deepEqual(withChatgpt[2], { id: "correria.chatgpt", name: "ChatGPT (pelo CorrerIA)", images: true, available: true, central: true, modelo: "gpt-de-mentira" });
    const noPhoto = { ...central("http://c:8099", null, { gerar: { rota: ROUTE, pesquisar: true } }), ia: [AIS[0], { id: "correria.openrouter", imagens: false, pesquisar: false }] };
    assert.deepEqual(home({ arquivo: noPhoto }).c.centrais().map((x) => [x.name, x.images, x.pesquisar === true]), [["Claude (pelo CorrerIA)", true, true], ["OpenRouter pelo CorrerIA", false, false]], "o que o CorrerIA diz que aquela não faz");
  });

  it("os ids, os nomes e o aviso de quando some", () => {
    assert.deepEqual(Object.keys(HUB_AIS), ["correria.claude", "correria.gemini", "correria.chatgpt", "correria.openrouter"]);
    assert.ok(isCentral("correria.claude") && isCentral("correria.gemini") && isCentral("correria.chatgpt"));
    for (const x of ["ai_task.claude", "correria.", "correria.toString", "", null, undefined]) assert.equal(isCentral(x), false, String(x));
    assert.equal(hubLeft("correria.claude"), "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA.");
    assert.match(hubLeft("x"), /^O CorrerIA não está mais disponível/);
  });

  it("esperaTexto: quanto falta para o CorrerIA aceitar de novo", () => {
    assert.deepEqual([45, 59.2, 60, 700, 3600, 12000, 86399].map(waitText), ["45 s", "1 min", "1 min", "12 min", "1 h", "3 h 20 min", "23 h 59 min"]);
    for (const x of [0, -5, "x", null, undefined]) assert.equal(waitText(x), "", String(x));
    assert.equal(waitText("90"), "2 min", "o Retry-After vem como texto");
  });

  it("anexosCentral: quantos couberem no tamanho que o CorrerIA diz, fotos e PDFs, em base64", () => {
    assert.deepEqual(hubAttachments(undefined), []);
    assert.deepEqual(hubAttachments([{ data: "data:image/png;base64,AAA A", mime: "image/png", nome: " nota.png " }, { data: "AQ==", mime: "application/pdf" }, { data: "AQ==" }, { data: "AQ==", mime: "image/webp" }]), [
      { nome: "nota.png", tipo: "image/png", base64: "AAAA" },
      { nome: "arquivo-2.pdf", tipo: "application/pdf", base64: "AQ==" },
      { nome: "arquivo-3.jpg", tipo: "image/jpeg", base64: "AQ==" },
      { nome: "arquivo-4.webp", tipo: "image/webp", base64: "AQ==" },
    ]);
    const limit = { code: "invalid_format", message: "Pelo CorrerIA vão fotos e PDFs, até 20 MB ao todo de cada vez." };
    assert.equal(hubAttachments(Array.from({ length: 60 }, () => ({ data: "AQ==", mime: "image/jpeg" }))).length, 60);
    assert.throws(() => hubAttachments([{ data: "AQ==", mime: "image/heic" }]), limit);
    const big = "A".repeat(14 * 1024 * 1024); // 10,5 MB cada
    assert.throws(() => hubAttachments([{ data: big, mime: "image/jpeg" }, { data: big, mime: "image/jpeg" }]), limit);
    assert.equal(hubAttachments([{ data: big, mime: "image/jpeg" }, { data: big, mime: "image/jpeg" }], 100).length, 2);
    assert.equal(hubAttachments([{ data: big, mime: "image/jpeg" }]).length, 1);
  });
});

describe("Central do CorrerIA: o pedido", () => {
  it("POST <url><rota> com a chave do correria.json deste app e o id dele; a resposta como a do ai_task", async () => {
    const correria = await fakeCorreria();
    const { c } = home({ arquivo: central(correria.url) });
    assert.equal(c.publish(), true);
    const key = JSON.parse(fs.readFileSync(c.file, "utf8")).chave;
    const out = await c.gerar("correria.claude", REQUEST, [{ data: "AQ==", mime: "image/jpeg", nome: "foto.jpg" }]);
    assert.deepEqual(out, { data: "Pronto.", ia: "correria.claude", modelo: "modelo-de-mentira", uso: { entrada: 1200, saida: 300, custo_usd: 0.0042 } });
    const [p] = correria.pedidos;
    assert.equal(p.method, "POST");
    assert.equal(p.url, ROUTE);
    assert.equal(p.headers.authorization, `Bearer ${key}`);
    assert.equal(p.headers["x-app"], APP);
    assert.match(p.headers["content-type"], /^application\/json/);
    assert.deepEqual(p.corpo, { ia: "correria.claude", task_name: "Teste: conversa", instructions: "Responda oi.", structure: REQUEST.structure, anexos: [{ nome: "foto.jpg", tipo: "image/jpeg", base64: "AQ==" }] });
    // sem structure e sem arquivos: nem a chave vai
    await c.gerar("correria.gemini", { task_name: "T", instructions: "I" });
    assert.deepEqual(correria.pedidos[1].corpo, { ia: "correria.gemini", task_name: "T", instructions: "I" });
  });

  it("a resposta: data em objeto, o uso que faltou vira zero, o ia e o modelo que não vieram", async () => {
    const correria = await fakeCorreria(() => ({ status: 200, json: { data: { resposta: "Oi", acoes: [] }, uso: { entrada: "x", saida: -3 } } }));
    const { c } = home({ arquivo: central(correria.url) });
    assert.deepEqual(await c.gerar("correria.gemini", REQUEST), { data: { resposta: "Oi", acoes: [] }, ia: "correria.gemini", modelo: "", uso: { entrada: 0, saida: 0, custo_usd: 0 } });
  });

  it("o url sem resposta: tenta o ip_url", async () => {
    const correria = await fakeCorreria();
    const { c } = home({ arquivo: central(await withoutAnyone(), correria.url) });
    assert.equal((await c.gerar("correria.claude", REQUEST)).data, "Pronto.");
    assert.equal(correria.pedidos.length, 1);
  });

  it("nenhum dos dois responde: «A IA pelo CorrerIA não respondeu. Tente de novo.», sem outra IA no lugar", async () => {
    const { c, log } = home({ arquivo: central(await withoutAnyone(), await withoutAnyone()) });
    await assert.rejects(c.gerar("correria.claude", REQUEST), { code: "central_fora", message: "A IA pelo CorrerIA não respondeu. Tente de novo." });
    assert.match(log.avisos.at(-1), /^CorrerIA: a central não respondeu/);
    assert.doesNotMatch(log.avisos.join(" "), new RegExp(c.chave()), "a chave nunca vai para o registro");
  });

  it("o tempo acabou: não pede de novo pelo outro endereço (o CorrerIA já pode estar gerando)", async () => {
    const slow = await fakeCorreria(() => ({ nunca: true }));
    const reserve = await fakeCorreria();
    const { c } = home({ arquivo: central(slow.url, reserve.url) });
    c.centralTimeout = 150;
    await assert.rejects(c.gerar("correria.claude", REQUEST), { code: "central_fora" });
    assert.equal(slow.pedidos.length, 1);
    assert.equal(reserve.pedidos.length, 0);
  });

  it("o Esperar a IA por até, do CorrerIA, vale aqui", () => {
    const dir = fs.mkdtempSync(path.join(ROOT, "espera-"));
    const c = Object.assign(Object.create(Correria.prototype), { centralFile: path.join(dir, "central.json") });
    assert.equal(c.patience(120000), 120000, "sem o casa.json");
    for (const [minutes, expected] of [[10, 630000], [0, 120000], [1, 120000], [99, 120000], ["10", 120000]]) {
      fs.writeFileSync(path.join(dir, "casa.json"), JSON.stringify({ ia_espera: minutes }));
      assert.equal(c.patience(120000), expected, String(minutes));
    }
  });

  it("os erros do contrato, curtos, em português", async () => {
    let response;
    const correria = await fakeCorreria(() => response);
    const { c } = home({ arquivo: central(correria.url) });
    const error = async (r) => {
      response = r;
      try {
        await c.gerar("correria.claude", REQUEST);
      } catch (err) {
        return [err.code, err.message, resultOf(err)];
      }
      return null;
    };
    assert.deepEqual(await error({ status: 429, json: { erro: "O limite do app acabou.", espera: 12000 }, headers: { "retry-after": "12000" } }), ["cota", "O limite do dia no CorrerIA acabou. Tente de novo em 3 h 20 min.", "cota"]);
    assert.deepEqual((await error({ status: 429, texto: "", headers: { "retry-after": "45" } })).slice(0, 2), ["cota", "O limite do dia no CorrerIA acabou. Tente de novo em 45 s."]);
    assert.deepEqual((await error({ status: 429, json: { erro: "espere" } })).slice(0, 2), ["cota", "O limite do dia no CorrerIA acabou. Tente de novo mais tarde."]);
    for (const status of [401, 403]) assert.deepEqual(await error({ status, json: { erro: "não" } }), ["central_negou", "O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA.", "erro"], String(status));
    assert.deepEqual((await error({ status: 400, json: { erro: "  Anexo   grande demais. " } })).slice(0, 2), ["central_recusou", "O CorrerIA recusou o pedido: Anexo grande demais."]);
    assert.deepEqual((await error({ status: 400, texto: "" })).slice(0, 2), ["central_recusou", "O CorrerIA recusou o pedido."]);
    for (const status of [502, 503, 404, 500]) assert.deepEqual((await error({ status, json: { erro: "fora do ar" } })).slice(0, 2), ["central_fora", "A IA pelo CorrerIA não respondeu. Tente de novo."], String(status));
    assert.deepEqual(await error({ status: 200, texto: "não é JSON" }), ["formato", "Não deu para ler a resposta da IA. Tente de novo.", "formato"]);
    assert.deepEqual((await error({ status: 200, json: { ia: "correria.claude" } })).slice(0, 2), ["formato", "Não deu para ler a resposta da IA. Tente de novo."]);
    assert.equal(correria.pedidos.length, 13, "um pedido por vez: nunca de novo, nunca por outra IA");
  });

  it("a escolhida saiu do central.json ou a opção CorrerIA foi desligada: não pede, diz o porquê", async () => {
    const correria = await fakeCorreria();
    const { c, estado: state } = home({ arquivo: { ...central(correria.url), ia: [AIS[1]] } });
    await assert.rejects(c.gerar("correria.claude", REQUEST), { code: "gone", message: hubLeft("correria.claude") });
    state.ligado = false;
    await assert.rejects(c.gerar("correria.gemini", REQUEST), { code: "gone", message: hubLeft("correria.gemini") });
    await assert.rejects(c.gerar("correria.gemini", REQUEST, Array.from({ length: 6 }, () => ({ data: "AQ==" }))), { code: "gone" }, "o porquê de antes dos arquivos");
    state.ligado = true;
    await assert.rejects(c.gerar("correria.gemini", REQUEST, [{ data: "AQ==", mime: "image/heic" }]), { code: "invalid_format" });
    assert.equal(correria.pedidos.length, 0);
  });
});

describe("Central do CorrerIA: gerarDados, o caminho único", () => {
  const fakeHa = (data) => {
    const calls = [];
    return { calls, send: async (msg, timeout) => (calls.push({ msg, timeout }), { response: { data } }) };
  };

  it("a tarefa de IA do Home Assistant: os arquivos na pasta media enquanto ela lê, apagados depois", async () => {
    const ha = fakeHa({ resposta: "Oi" });
    const dir = path.join(ROOT, "media", "app", "ia-temp");
    let seenItems = [];
    ha.send = async (msg) => {
      ha.calls.push({ msg });
      seenItems = msg.service_data.attachments.map((a) => fs.existsSync(path.join(dir, a.media_content_id.split("/").pop())));
      return { response: { data: { resposta: "Oi" } } };
    };
    const out = await generateData({ ha, correria: null, entity: "ai_task.casa", pedido: REQUEST, arquivos: [{ data: "AQ==", mime: "image/png" }], dir, rel: "app/ia-temp" });
    assert.deepEqual(out, { data: { resposta: "Oi" }, uso: null });
    const { msg } = ha.calls[0];
    assert.deepEqual([msg.type, msg.domain, msg.service, msg.return_response], ["call_service", "ai_task", "generate_data", true]);
    assert.deepEqual({ ...msg.service_data, attachments: undefined }, { task_name: "Teste: conversa", instructions: "Responda oi.", entity_id: "ai_task.casa", structure: REQUEST.structure, attachments: undefined });
    assert.match(msg.service_data.attachments[0].media_content_id, /^media-source:\/\/media_source\/local\/app\/ia-temp\/arq-[0-9a-f]{12}\.png$/);
    assert.deepEqual(seenItems, [true]);
    assert.deepEqual(fs.readdirSync(dir), [], "apagados depois");
  });

  it("sem structure nem arquivos, e sem resposta: data null; o tempo de espera de 120 s", async () => {
    const ha = { calls: [], send: async (msg, timeout) => (ha.calls.push({ msg, timeout }), null) };
    assert.deepEqual(await generateData({ ha, entity: "ai_task.casa", pedido: { task_name: "T", instructions: "I" } }), { data: null, uso: null });
    assert.deepEqual(ha.calls[0].msg.service_data, { task_name: "T", instructions: "I", entity_id: "ai_task.casa" });
    assert.equal(ha.calls[0].timeout, 120000);
  });

  it("o Claude ou o Gemini do CorrerIA: pela central, com os arquivos em base64; sem o CorrerIA, diz que saiu", async () => {
    const correria = await fakeCorreria();
    const { c } = home({ arquivo: central(correria.url) });
    const ha = fakeHa("nunca");
    const out = await generateData({ ha, correria: c, entity: "correria.gemini", pedido: REQUEST, arquivos: [{ data: "AQ==", mime: "application/pdf", nome: "conta.pdf" }] });
    assert.deepEqual(out, { data: "Pronto.", uso: { entrada: 1200, saida: 300, custo_usd: 0.0042 } });
    assert.deepEqual(correria.pedidos[0].corpo.anexos, [{ nome: "conta.pdf", tipo: "application/pdf", base64: "AQ==" }]);
    assert.equal(ha.calls.length, 0, "o Home Assistant fica de fora");
    await assert.rejects(generateData({ ha, correria: null, entity: "correria.claude", pedido: REQUEST }), { code: "gone" });
  });

  it("o arquivo da CronologIA 1.206.0 (o mesmo nos 3): Para pesquisar na internet pela central, sem anexos; um Assistente de conversa (conversation.*)", async () => {
    const correria = await fakeCorreria();
    const { c } = home({ arquivo: central(correria.url, null, { gerar: { rota: ROUTE, pesquisar: true } }) });
    assert.equal(c.centrais().find((x) => x.id === "correria.claude").pesquisar, true, "a central que pesquisa diz nas caixas");
    const ha = fakeHa("nunca");
    const out = await generateData({ ha, correria: c, entity: "correria.claude", pedido: REQUEST, arquivos: [{ data: "AQ==", mime: "image/png" }], pesquisar: true });
    assert.equal(out.data, "Pronto.");
    assert.deepEqual([correria.pedidos[0].corpo.pesquisar, correria.pedidos[0].corpo.anexos], [true, undefined], "pesquisa sem os anexos");
    const { c: without } = home({ arquivo: central(correria.url) });
    assert.equal(without.centrais()[0].pesquisar, undefined);
    await assert.rejects(generateData({ ha, correria: without, entity: "correria.claude", pedido: REQUEST, pesquisar: true }), { code: "gone" });
    // o Assistente de conversa do Home Assistant: o conversation.process, e a fala dele é a resposta
    const speech = (kind, text) => ({ response: { response: { response_type: kind, speech: { plain: { speech: text } } } } });
    const conv = { calls: [], send: async (msg) => (conv.calls.push(msg), speech("action_done", "Tome com água.")) };
    assert.deepEqual(await generateData({ ha: conv, entity: "conversation.perplexity", pedido: REQUEST }), { data: "Tome com água.", uso: null });
    assert.deepEqual([conv.calls[0].domain, conv.calls[0].service, conv.calls[0].service_data], ["conversation", "process", { text: REQUEST.instructions, agent_id: "conversation.perplexity" }]);
    // 4ª revisão: o erro dela (em inglês, com links) vai para o registro; a tela diz o que fazer
    const notices = [];
    const log = { warn: (m) => notices.push(m) };
    await assert.rejects(generateData({ ha: { log, send: async () => speech("error", "Sem   rede") }, entity: "conversation.perplexity", pedido: REQUEST }), { code: "ha_error", message: "A IA recusou o pedido. Resposta dela: «Sem rede»." });
    const quota = { log, send: async () => { throw new Error("429 RESOURCE_EXHAUSTED. You exceeded your current quota"); } };
    await assert.rejects(generateData({ ha: quota, entity: "ai_task.gemini", pedido: REQUEST }), { code: "cota", message: "A IA chegou ao limite de uso por agora. Tente de novo mais tarde." });
    assert.deepEqual(notices.map((a) => a.replace(/^.*?: /, "")), ["Sem rede", "429 RESOURCE_EXHAUSTED. You exceeded your current quota"]);
    // sem o Home Assistant, a frase é a dele: a IA nem foi chamada
    const outside = Object.assign(new Error("O Home Assistant não respondeu. Espere um pouco e tente de novo."), { code: "ha_fora" });
    await assert.rejects(generateData({ ha: { log, send: async () => { throw outside; } }, entity: "ai_task.gemini", pedido: REQUEST }), { code: "ha_fora", message: outside.message });
    assert.equal(notices.length, 2);
    // 500, 503 e 529: quem está fora do ar é a IA (o número no meio de outro, não)
    for (const m of ["Error generating content due to: 503 UNAVAILABLE. The model is overloaded.", "Error 529 overloaded_error", "HTTP 500: Internal server error", "model overloaded"])
      await assert.rejects(generateData({ ha: { log, send: async () => { throw new Error(m); } }, entity: "ai_task.gemini", pedido: REQUEST }), { code: "ha_error", message: "A IA está fora do ar ou sobrecarregada agora. Tente de novo daqui a pouco." }, m);
    await assert.rejects(generateData({ ha: { log, send: async () => { throw new Error("A lista tem 5000 itens"); } }, entity: "ai_task.gemini", pedido: REQUEST }), { code: "ha_error", message: "A IA recusou o pedido. Resposta dela: «A lista tem 5000 itens»." });
    // o que ela não disse não vai entre aspas como se fosse dela: a demora, o erro sem texto e o assistente que só disse que errou
    const late = async () => { throw Object.assign(new Error(HA_DOWN), { code: "timeout" }); };
    const silent = [["ai_task.gemini", late], ["conversation.perplexity", late], ["ai_task.gemini", async () => { throw new Error("Request failed"); }], ["conversation.perplexity", async () => speech("error", "")]];
    for (const [entity, send] of silent) await assert.rejects(generateData({ ha: { log, send }, entity, pedido: REQUEST }), { code: "ha_error", message: "A IA não respondeu. Tente de novo." });
    assert.deepEqual(await generateData({ ha: { send: async () => null }, entity: "conversation.perplexity", pedido: REQUEST }), { data: "", uso: null });
  });
});

describe("Central do CorrerIA: o Uso da IA", () => {
  it("guarda os tokens e o custo que vieram do CorrerIA; os outros continuam estimados", () => {
    const dir = path.join(ROOT, "uso");
    const usage = new AiUsage({ dir, sensor: "sensor.x_ia_hoje", label: "App", log: { warn() {} } });
    usage.record({ kind: "conversa", entity: "correria.claude", input: 4000, output: 400, uso: { entrada: 1200, saida: 300, custo_usd: 0.0042 } });
    usage.record({ kind: "fotos", entity: "correria.gemini", input: 10, output: 10, images: 1, uso: { entrada: 100, saida: 20, custo_usd: 0.0001 } });
    usage.record({ kind: "mensagem", entity: "ai_task.casa", input: 400, output: 400 });
    usage.record({ kind: "conversa", entity: "correria.claude", input: 40, result: "cota", uso: null });
    const r = usage.summary();
    assert.equal(r.hoje.tokens, 1500 + 120 + 200 + 10);
    assert.equal(r.hoje.custo_usd, 0.0043);
    assert.deepEqual(r.hoje.ias, { "correria.claude": 2, "correria.gemini": 1, "ai_task.casa": 1 });
    assert.deepEqual(r.ultimas.map((u) => [u.ia, u.tokens, u.custo_usd]), [["correria.claude", 10, undefined], ["ai_task.casa", 200, undefined], ["correria.gemini", 120, 0.0001], ["correria.claude", 1500, 0.0042]]);
    assert.equal(r.semana.custo_usd, 0.0043);
  });

  it("a tela: «Claude pelo CorrerIA», o custo da chamada e onde ver o consumo", () => {
    const u = {
      hoje: { chamadas: 2, tokens: 1620 },
      semana: { chamadas: 2, tokens: 1620, ias: { "correria.claude": 1, "correria.gemini": 1 } },
      mes: { chamadas: 2, tokens: 1620, ias: {} },
      dias: [],
      ultimas: [
        { tipo: "conversa", ia: "correria.claude", resultado: "ok", segundos: 2, tokens: 1500, custo_usd: 0.0042, quando: new Date().toISOString() },
        { tipo: "fotos", ia: "correria.gemini", resultado: "cota", segundos: 1, tokens: 120, custo_usd: 0.25, imagens: 1, quando: new Date().toISOString() },
      ],
    };
    const t = text(usagePanel({ u, head: "", names: { "correria.claude": "Claude (pelo CorrerIA)" } }));
    assert.match(t, /Conversa por chat Claude pelo CorrerIA 2 s · ≈ 1,5 mil tokens · US\$ 0,0042 · hoje/);
    assert.match(t, /Fotos Gemini pelo CorrerIA recusado pelo limite 1 s · ≈ 120 tokens · 1 imagem · US\$ 0,25 · hoje/);
    assert.match(t, /Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos\./);
    assert.doesNotMatch(t, /Claude Console|AI Studio/, "a chave é do CorrerIA: o painel do provedor não é daqui");
    const together = text(usagePanel({ u: { ...u, semana: { chamadas: 0, ias: { "ai_task.google": 1, "correria.claude": 1 } } }, head: "" }));
    assert.match(together, /Gemini: veja o consumo e o limite no Google AI Studio.*Claude, Gemini e ChatGPT pelo CorrerIA/);
    assert.deepEqual([aiLabel("correria.gemini"), aiLabel("correria.chatgpt")], ["Gemini pelo CorrerIA", "ChatGPT pelo CorrerIA"]);
    // a que saiu do Home Assistant: o código dela, escrito como um nome
    assert.deepEqual(["ai_task.casa", "ai_task.google_ai_task", "conversation.perplexity", "", undefined].map(aiLabel), ["Casa", "Google AI Task", "Perplexity", "", ""]);
    assert.deepEqual([0.0042, 0.25, 1.5].map(usd), ["US$\u00a00,0042", "US$\u00a00,25", "US$\u00a01,50"]);
  });
});

describe("ResolvIA: o Claude e o Gemini do CorrerIA na IA do app", () => {
  const HA_AIS = [{ entity_id: "ai_task.casa", state: "unknown", attributes: { friendly_name: "IA da casa", supported_features: 3 } }];
  // uma pasta media que não abre: o CorrerIA não precisa dela
  const locked = path.join(ROOT, "um-arquivo");
  fs.writeFileSync(locked, "");
  function build({ sel = "", fotos: photos = "", arquivo: file, ligado: isEnabled = true, semCorreria: noCorreria = false } = {}) {
    const h = home({ ligado: isEnabled, arquivo: file });
    const calls = [];
    const ha = {
      ready: true,
      calls,
      async send(msg) {
        calls.push(msg);
        if (msg.type === "get_states") return HA_AIS;
        if (msg.type === "ai_task/preferences/get") return { gen_data_entity_id: "ai_task.casa" };
        return { response: { data: { resposta: "Pela casa" } } };
      },
    };
    const logs = [];
    const ai = new AI({ ha, log: h.log, mediaDir: path.join(locked, "media"), selected: () => sel, selectedPhotos: () => photos, usage: { record: (r) => logs.push(r) }, correria: noCorreria ? null : h.c });
    return { ai, ha, registros: logs, ...h };
  }
  const service = (ha) => ha.calls.filter((m) => m.type === "call_service");

  it("as caixas de seleção: as IAs do Home Assistant e, com o CorrerIA, o Claude e o Gemini de lá", async () => {
    const without = await build({ ligado: false, arquivo: central("http://c:8099") }).ai.status();
    assert.deepEqual(without.entities.map((e) => e.id), ["ai_task.casa"], "a opção CorrerIA desligada: só as do Home Assistant");
    assert.deepEqual((await build().ai.status()).entities.map((e) => e.id), ["ai_task.casa"], "sem o central.json");
    const { ai } = build({ sel: "correria.claude", arquivo: central("http://c:8099") });
    const st = await ai.status();
    assert.deepEqual(st.entities, [
      { id: "ai_task.casa", name: "IA da casa", images: true, available: true },
      { id: "correria.claude", name: "Claude (pelo CorrerIA)", images: true, available: true },
      { id: "correria.gemini", name: "Gemini (pelo CorrerIA)", images: true, available: true },
    ]);
    assert.equal(st.ready, true);
    assert.deepEqual(st.using, { id: "correria.claude", name: "Claude (pelo CorrerIA)" });
    assert.equal(st.images, true, "lê fotos sem a pasta media do Home Assistant");
    assert.equal(st.reason, null);
  });

  it("a escolhida sumiu (a chave saiu do CorrerIA, ou a opção desligada aqui): o cartão diz, e o app fica sem IA", async () => {
    const { ai, ha } = build({ sel: "correria.claude", ligado: false, arquivo: central("http://c:8099") });
    const st = await ai.status();
    assert.equal(st.ready, false);
    assert.equal(st.reason, hubLeft("correria.claude"));
    await assert.rejects(ai.chat({ messages: [{ role: "user", text: "Oi" }], context: { tela: "Agora", listas: [] } }), { code: "gone", message: hubLeft("correria.claude") });
    assert.equal(service(ha).length, 0, "nunca outra IA no lugar");
    const photos = await build({ fotos: "correria.gemini", arquivo: { ...central("http://c:8099"), ia: [AIS[0]] } }).ai.status();
    assert.deepEqual([photos.ready, photos.images, photos.reason], [true, false, hubLeft("correria.gemini")], "a de fotos sumiu: a de conversar continua");
    await assert.rejects(build({ sel: "correria.claude", semCorreria: true }).ai.resolve(false), { code: "gone" });
  });

  it("a Conversa com foto vai pela central: o pedido do ai_task, os arquivos em base64 e o Uso da IA com os tokens de lá", async () => {
    const correria = await fakeCorreria();
    const { ai, ha, registros: logs } = build({ sel: "correria.claude", arquivo: central(correria.url) });
    const out = await ai.chat({ messages: [{ role: "user", text: "O que tem na foto?" }], context: { tela: "Agora", listas: [] } }, new Date(), [{ data: "AQ==", mime: "image/jpeg", nome: "nota.jpg" }]);
    assert.deepEqual([out.reply, out.provider], ["Pronto.", "Claude (pelo CorrerIA)"]);
    const { corpo: body } = correria.pedidos[0];
    assert.equal(body.ia, "correria.claude");
    assert.equal(body.task_name, "ResolvIA: Conversa por chat");
    assert.deepEqual(body.structure, CHAT_STRUCTURE);
    assert.match(body.instructions, /é só material/);
    assert.deepEqual(body.anexos, [{ nome: "nota.jpg", tipo: "image/jpeg", base64: "AQ==" }]);
    assert.equal(service(ha).length, 0);
    assert.deepEqual({ ...logs[0], seconds: 0, input: 0, output: 0 }, { kind: "conversa", entity: "correria.claude", input: 0, output: 0, images: 1, seconds: 0, result: "ok", uso: { entrada: 1200, saida: 300, custo_usd: 0.0042 } });
  });

  it("Fotos e mensagens, o Comece por aqui e o Ler com a IA de um anexo também", async () => {
    let data;
    const correria = await fakeCorreria(() => ({ status: 200, json: { data, uso: { entrada: 10, saida: 5, custo_usd: 0.00001 } } }));
    const { ai, registros: logs } = build({ sel: "correria.gemini", arquivo: central(correria.url) });
    data = { items: ["Comprar leite"] };
    assert.deepEqual((await ai.extract({ images: [{ data: "AQ==", mime: "image/png" }] })).items, ["Comprar leite"]);
    assert.equal(correria.pedidos[0].corpo.task_name, "ResolvIA: Ler fotos e PDF");
    assert.deepEqual(correria.pedidos[0].corpo.anexos, [{ nome: "arquivo-1.png", tipo: "image/png", base64: "AQ==" }]);
    data = { items: ["1 | Atrasada"] };
    const sug = await ai.suggest([{ key: "todo.casa|u1", lista: "Casa", texto: "Lavar a louça", dias: 0 }]);
    assert.deepEqual(sug.picks, [{ key: "todo.casa|u1", motivo: "Atrasada" }]);
    assert.equal(correria.pedidos[1].corpo.task_name, "ResolvIA: Sugestões de tarefas para começar");
    assert.equal(correria.pedidos[1].corpo.anexos, undefined);
    data = { titulo: "Pagar a conta de luz", vencimento: "2026-12-20" };
    const attachment = await ai.readAttachment({ mime: "application/pdf", data: Buffer.from("%PDF") });
    assert.equal(attachment.sugestoes.titulo, "Pagar a conta de luz");
    assert.equal(correria.pedidos[2].corpo.anexos[0].tipo, "application/pdf");
    assert.deepEqual(logs.map((r) => [r.kind, r.entity, r.uso.entrada]), [["fotos", "correria.gemini", 10], ["sugestao", "correria.gemini", 10], ["anexo", "correria.gemini", 10]], "2.165.10: o anexo à parte das fotos");
  });

  it("o limite do dia: a mensagem do CorrerIA, contada como sem cota, sem outra IA no lugar", async () => {
    const correria = await fakeCorreria(() => ({ status: 429, json: { erro: "O limite do app acabou.", espera: 600 } }));
    const { ai, ha, registros: logs } = build({ sel: "correria.claude", arquivo: central(correria.url) });
    await assert.rejects(ai.chat({ messages: [{ role: "user", text: "Oi" }], context: { tela: "Agora", listas: [] } }), { code: "cota", message: "O limite do dia no CorrerIA acabou. Tente de novo em 10 min." });
    assert.equal(logs[0].result, "cota");
    assert.equal(service(ha).length, 0);
  });
});
