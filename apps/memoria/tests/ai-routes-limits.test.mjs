// A IA pedida pela tela (routes/ai.js), sem nenhuma IA: o arquivo grande demais, o pedido que não se lê, o que se conta no Uso da IA e o recado de cada
// erro. As funções de verdade, com a IA trocada por respostas prontas; uma casa inventada.
import { before, beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { home } from "./fixtures/home.mjs";
import { ask, openPieces, openScreen } from "./_pieces.mjs";

const MB = 1024 * 1024;
const coded = (code, message = "Não deu certo.") => Object.assign(new Error(message), { code });
let p;
let routes;
let counted;
before(async () => {
  p = await openPieces({ MEMORIA_SITE_TESTE: "1" });
  routes = await import("../rootfs/app/routes/ai.js");
  p.usage.record = (x) => counted.push(x);
});
beforeEach(() => {
  counted = [];
  p.store.replaceAll(home(Date.now()), "teste");
});
const posts = (route, body, headers = {}) => ask(route, { method: "POST", headers, body });

describe("um arquivo grande demais", () => {
  /** Manda pedaços de 1 MB: em qual deles veio a resposta, e em qual a ligação foi cortada. */
  function sends(route) {
    const req = Object.assign(new EventEmitter(), { headers: {}, destroyed: 0 });
    const out = { answered: 0, cut: 0 };
    let n = 0;
    req.destroy = () => void (out.cut ||= n);
    const res = { writeHead: (status) => ((out.status = status), (out.answered = n), res), end() {} };
    route(req, res);
    const piece = Buffer.alloc(MB); // sempre o mesmo: nada se junta na memória
    for (n = 1; n <= 490 && !out.cut; n++) req.emit("data", piece);
    return out;
  }

  it("passou de 120 MB, a tela ouve na hora; o resto é jogado fora, e só com quatro vezes isso a ligação cai", () => {
    for (const route of [routes.handleChat, routes.handleExtract]) assert.deepEqual(sends(route), { status: 413, answered: 121, cut: 481 }, route.name);
  });
});

it("um pedido que não se lê é recusado com o recado, na Conversa e na leitura", async () => {
  p.ai.chat = async () => ({ reply: "", actions: [] });
  p.ai.extract = async () => ({ text: "" });
  for (const route of [routes.handleChat, routes.handleExtract]) for (const body of ["{", "null", "5", '"texto"']) assert.deepEqual([(await posts(route, body)).status, (await posts(route, body)).body], [400, { error: "JSON inválido" }], `${route.name} ${body}`);
});

describe("a Conversa", () => {
  const messages = [{ role: "user", text: "O que falta comprar?" }];
  const context = { tela: "Agora", texto: "x".repeat(5000) };
  const actions = [{ tipo: "criar", bloco: "mercado0001", texto: "Pão" }];

  it("conta no Uso da IA o que foi e o que voltou: a resposta e as ações, com ou sem arquivo", async () => {
    const ana = await openScreen(p, "u-ana");
    for (const [answer, size] of [[{ reply: "Falta o pão.", actions, provider: "IA" }, 12 + JSON.stringify(actions).length], [{ reply: "Nada.", actions: [], provider: "IA" }, 5 + 2], [{ actions: [], provider: "IA" }, 2]]) {
      counted = [];
      p.ai.chat = async () => answer;
      assert.deepEqual(await ana("ai/chat", { messages, context }), answer);
      assert.deepEqual((await posts(routes.handleChat, { messages, context, files: [{}, {}] })).body, answer);
      const input = JSON.stringify([messages, context]).length;
      assert.deepEqual(counted.map((x) => [x.kind, x.input, x.output, x.images]), [["conversa", input, size, 0], ["conversa", input, size, 2]]);
    }
  });

  it("a falha da IA conta; o pedido que nem chegou nela, não; e a tela ouve o recado e o código", async () => {
    const ana = await openScreen(p, "u-ana");
    for (const [err, times, code, status] of [[coded("ia"), 1, "ia", 502], [coded("no_ai"), 0, "no_ai", 409], [coded("invalid_format"), 0, "invalid_format", 400]]) {
      p.ai.chat = async () => {
        throw err;
      };
      counted = [];
      assert.deepEqual([await ana("ai/chat", { messages }), counted.length], [{ code, message: "Não deu certo." }, times], code);
      counted = [];
      const r = await posts(routes.handleChat, { messages });
      assert.deepEqual([r.status, r.body, counted.length], [status, { error: "Não deu certo.", code }, times], code);
    }
  });

  it("com o Usar categorias desligado, a IA não vê as categorias", async () => {
    const seen = [];
    p.ai.chat = async (request, now, files, options) => (seen.push(options.categorias), { reply: "", actions: [] });
    const ana = await openScreen(p, "u-ana");
    for (const app of [{}, { cats_off: true }]) {
      p.store.data.app = app;
      await ana("ai/chat", { messages });
      await posts(routes.handleChat, { messages });
    }
    assert.deepEqual(seen, [true, true, false, false]);
  });
});

it("a lembrança escrita pela tela fica com o nome de quem escreveu", async () => {
  const ana = await openScreen(p, "u-ana");
  await ana("memoria_ia/add", { texto: "A Ana não come camarão" });
  const nobody = await openScreen(p);
  await nobody("memoria_ia/add", { texto: "O Beto gosta de café" });
  const kept = JSON.stringify(await ana("memoria_ia/get"));
  assert.ok(kept.includes("A Ana não come camarão") && kept.includes("O Beto gosta de café"), kept);
  assert.ok(kept.includes("u-ana"), "o nome do login");
  assert.equal(/\[object|undefined/.test(kept), false, kept);
});

describe("o que a tela ouve de um erro", () => {
  it("no Falar e na gravação, o código do que houve; num erro do programa, um recado para a pessoa", async () => {
    p.voice.text = async () => {
      throw coded("no_stt", "Escolha quem ouve.");
    };
    const talk = () => posts(routes.handleVoice, Buffer.alloc(3200));
    assert.deepEqual([(await talk()).status, (await talk()).body], [409, { error: "Escolha quem ouve.", code: "no_stt" }]);
    p.voice.text = async () => {
      throw new Error("Não ouvi.");
    };
    assert.deepEqual([(await talk()).status, (await talk()).body], [502, { error: "Não ouvi.", code: "failed" }]);
  });

  it("um pedaço do som de uma gravação que não é dela, ou que não chegou inteiro", async () => {
    const { log } = await import("../rootfs/app/shared/http.js");
    const was = log.warn;
    const warned = [];
    log.warn = (m) => warned.push(m);
    const send = (id, pos, user = "u-ana") => ask((req, res) => routes.handleWrite(new URL(`http://x/api/gravar?id=${id}&pos=${pos}`), req, res), { method: "POST", headers: { "x-remote-user-id": user }, body: Buffer.alloc(320) });
    try {
      p.voices.segundos = () => 60;
      p.recordings.livre = () => 1e12;
      const { id } = p.recordings.comecar({ bloco: "mercado0001", uid: "u-ana", quem: "Ana" });
      assert.deepEqual([(await send(id, 0)).body, (await send(id, 0, "u-beto")).status, (await send(id, 0, "u-beto")).body.code], [{ tem: 320 }, 410, "gone"]);
      const gap = await send(id, 640);
      assert.deepEqual([gap.status, gap.body], [409, { error: "Falta um pedaço do som.", code: "falta", tem: 320 }]);
      assert.deepEqual(warned.filter((m) => m.startsWith("Gravar conversa")), [], "nada disso é uma falha do app");
      p.recordings.som = () => {
        throw new Error("quebrou");
      };
      assert.deepEqual([(await send(id, 320)).status, warned.filter((m) => m.startsWith("Gravar conversa")).length], [500, 1]);
      assert.equal((await send(id, 320)).body.code, "failed");
    } finally {
      log.warn = was;
    }
  });
});

it("a receita lida pela IA conta o que voltou dela", async () => {
  const dados = { titulo: "Bolo", ingredientes: ["2 ovos"], passos: ["Misture."] };
  routes.pages.html = async () => ({ url: "https://exemplo.com.br/bolo", html: "<html><body><p>Ingredientes: 2 ovos. Misture.</p></body></html>" });
  p.ai.receita = async () => ({ dados, provider: "IA", entity: "ai_task.casa" });
  const r = await routes.recipeOf("https://exemplo.com.br/bolo");
  assert.equal(r.titulo, "Bolo");
  p.ai.receita = async () => ({ provider: "IA" });
  await assert.rejects(routes.recipeOf("https://exemplo.com.br/bolo"), (e) => e.code === "sem_receita");
  assert.deepEqual(counted.map((x) => [x.kind, x.entity, x.output]), [["receita", "ai_task.casa", JSON.stringify(dados).length], ["receita", "", 2]]);
});
