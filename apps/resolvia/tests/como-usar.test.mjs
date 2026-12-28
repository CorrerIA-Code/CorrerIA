// A Conversa leva o manual só na pergunta de como usar, devolve as telas da resposta, e a tela as mostra com o Abrir; a ferramenta como_usar, para o
// CorrerIA; o caminho /ir/… do endereço.
import { test } from "node:test";
import assert from "node:assert/strict";
import { novaPagina } from "./_pagina.mjs";
import { AI } from "../rootfs/app/ai/ai.js";
import { Ferramentas, MANUAL } from "../rootfs/app/ai/ferramentas.js";

novaPagina();
await import("../frontend/src/shared/abrecaminho.js");
const { chatCaminhos } = await import("../frontend/src/shared/chat.js");
const { haLink } = await import("../frontend/src/core/deeplink.js");

const conversa = async (falas, resposta, mais = {}) => {
  const pedidos = [];
  const ai = new AI({ ha: { ready: true }, log: { info() {}, warn() {}, error() {}, debug() {} }, mediaDir: "." });
  ai.resolve = async () => ({ id: "ai_task.teste", name: "Teste" });
  ai._gerar = async (_e, corpo) => (pedidos.push(corpo.instructions), { data: { resposta } });
  Object.assign(ai, { manual: MANUAL, ligado: async () => '{"pontos":false}' }, mais);
  const out = await ai.chat({ messages: falas.map((text) => ({ role: "user", text })), context: { listas: [] } });
  return { out, pedido: pedidos[0] };
};

test("a pergunta de como usar leva o manual e o que está ligado; a resposta volta com as telas", async () => {
  const { out, pedido } = await conversa(["Como faço para receber aviso do que vence hoje?"], "Ligue em Mais › Configurações › Opções › Prazos.");
  assert.match(pedido, /Manual do ResolvIA:\n[\s\S]*Avisar o que vence hoje/);
  assert.match(pedido, /O que está ligado agora: \{"pontos":false\}/);
  assert.ok(pedido.indexOf("Manual do ResolvIA") < pedido.indexOf("Conversa até agora"), "a conversa vem por último");
  assert.deepEqual(out.caminhos, [["Mais", "Configurações", "Opções", "Prazos"]]);
  // sem as opções, o manual vai do mesmo jeito
  const sem = await conversa(["Onde ligo os pontos?"], "Não sei.", { ligado: async () => { throw new Error("fora"); } });
  assert.match(sem.pedido, /Manual do ResolvIA/);
  assert.ok(!sem.pedido.includes("ligado agora"));
  assert.ok(!("caminhos" in sem.out));
});

test("a pergunta dos dados não leva o manual, nem vira botão", async () => {
  const { out, pedido } = await conversa(["O que está atrasado?"], "Nada. Veja em Mais › Listas.");
  assert.ok(!pedido.includes("Manual do ResolvIA"));
  assert.ok(!("caminhos" in out));
  const sem = await conversa(["Como faço isso?"], "Assim.", { manual: null });
  assert.ok(!sem.pedido.includes("Manual do"));
});

test("na tela, só a tela que o app tem vira linha com o Abrir", () => {
  const mapa = { telas: [["/config", "Configurações"]], abas: [["opcoes", "Opções"]], config: "/config" };
  assert.deepEqual(chatCaminhos([["Mais", "Configurações", "Opções", "Prazos"], ["Mais", "Configurações", "Pessoas"], "x"], mapa), [
    { tipo: "abrir", caminho: ["Mais", "Configurações", "Opções", "Prazos"], label: "Prazos", note: "Mais › Configurações › Opções", icon: "map-pin", state: "todo" },
  ]);
  assert.deepEqual(chatCaminhos(undefined, mapa), []);
});

test("a ferramenta como_usar: o manual e as opções; sem a pergunta, diz o que falta", async () => {
  const f = new Ferramentas({ prefs: () => ({}), on: () => ({}), pessoas: () => [] });
  f.opcoes = async () => '{"pontos":true}';
  const r = await f.chamar("como_usar", { pergunta: "dividir as tarefas" });
  assert.match(r, /Dividir as tarefas/);
  assert.match(r, /O que está ligado agora: \{"pontos":true\}/);
  await assert.rejects(f.chamar("como_usar", { pergunta: " " }), /pergunta: o que a pessoa quer saber/);
});

test("o endereço /ir/<nome>/<nome> do CorrerIA", () => {
  assert.deepEqual(haLink(`/ir/${["Mais", "Configurações", "Opções"].map(encodeURIComponent).join("/")}`), { ir: ["Mais", "Configurações", "Opções"] });
  assert.equal(haLink("/ir/"), null);
});
