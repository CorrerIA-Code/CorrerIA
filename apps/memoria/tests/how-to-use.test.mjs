// A Conversa leva o manual só na pergunta de como usar, devolve as telas da resposta, e a tela as mostra com o Abrir; a ferramenta como_usar, para o
// CorrerIA.
import { test } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";
import { AI } from "../rootfs/app/ai/ai.js";
import { callTool, MANUAL } from "../rootfs/app/ai/tools.js";

newPage();
await import("../frontend/src/shared/open-path.js");
const { chatPaths } = await import("../frontend/src/shared/chat.js");

const conversation = async (speeches, response, more = {}) => {
  const requests = [];
  const ai = new AI({ ha: { ready: true }, log: { info() {}, warn() {}, error() {}, debug() {} }, mediaDir: "." });
  ai.resolve = async () => ({ id: "ai_task.teste", name: "Teste" });
  ai._generate = async (_e, body) => (requests.push(body.instructions), { data: { resposta: response } });
  Object.assign(ai, { manual: MANUAL, ligado: async () => '{"pontos":false}' }, more);
  const out = await ai.chat({ messages: speeches.map((text) => ({ role: "user", text })), context: { listas: [] } });
  return { out, pedido: requests[0] };
};

test("a pergunta de como usar leva o manual e o que está ligado; a resposta volta com as telas", async () => {
  const { out, pedido: request } = await conversation(["Como faço para guardar uma receita da internet?"], "Ligue em Mais › Configurações › Opções › Nova folha › Receita da internet.");
  assert.match(request, /Manual do MemorIA:\n[\s\S]*Receita da internet/);
  assert.match(request, /O que está ligado agora: \{"pontos":false\}/);
  assert.ok(request.indexOf("Manual do MemorIA") < request.indexOf("Conversa até agora"), "a conversa vem por último");
  assert.deepEqual(out.caminhos, [["Mais", "Configurações", "Opções", "Nova folha", "Receita da internet"]]);
  // sem as opções, o manual vai do mesmo jeito
  const without = await conversation(["Onde ligo os pontos?"], "Não sei.", { ligado: async () => { throw new Error("fora"); } });
  assert.match(without.pedido, /Manual do MemorIA/);
  assert.ok(!without.pedido.includes("ligado agora"));
  assert.ok(!("caminhos" in without.out));
});

test("a pergunta dos dados não leva o manual, nem vira botão", async () => {
  const { out, pedido: request } = await conversation(["O que está atrasado?"], "Nada. Veja em Mais › Listas.");
  assert.ok(!request.includes("Manual do MemorIA"));
  assert.ok(!("caminhos" in out));
  const without = await conversation(["Como faço isso?"], "Assim.", { manual: null });
  assert.ok(!without.pedido.includes("Manual do"));
});

test("na tela, só a tela que o app tem vira linha com o Abrir", () => {
  const mapData = { telas: [["/config", "Configurações"]], abas: [["opcoes", "Opções"]], config: "/config" };
  assert.deepEqual(chatPaths([["Mais", "Configurações", "Opções", "Prazos"], ["Mais", "Configurações", "Pessoas"], "x"], mapData), [
    { tipo: "abrir", caminho: ["Mais", "Configurações", "Opções", "Prazos"], label: "Prazos", note: "Mais › Configurações › Opções", icon: "map-pin", state: "todo" },
  ]);
  assert.deepEqual(chatPaths(undefined, mapData), []);
});

test("a ferramenta como_usar: o manual e as opções; sem a pergunta, diz o que falta", () => {
  const store = { data: { app: { receita_on: true }, blocks: [], pages: [], cats: [] } };
  const { texto: text, events } = callTool("como_usar", { pergunta: "guardar uma receita da internet" }, { store });
  assert.match(text, /Receita da internet/);
  assert.match(text, /O que está ligado agora: \{.*"receita_da_internet":true/);
  assert.deepEqual(events, []);
  assert.throws(() => callTool("como_usar", { pergunta: " " }, { store }), /pergunta: o que a pessoa quer saber/);
});
