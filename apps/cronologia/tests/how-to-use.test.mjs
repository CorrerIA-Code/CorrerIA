// A Conversa leva o manual só na pergunta de como usar, devolve as telas da resposta, e a tela as mostra com o Abrir; a ferramenta como_usar, para o
// CorrerIA; o caminho /ir/… do endereço.
import { test } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";
import { AI } from "../rootfs/app/ai/ai.js";
import { MANUAL } from "../rootfs/app/ai/manual.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { guideNumbers } from "../rootfs/app/services/cleaner-rules.js";

newPage();
await import("../frontend/src/shared/open-path.js");
const { chatPaths } = await import("../frontend/src/shared/chat.js");
const { haLink } = await import("../frontend/src/core/routes.js");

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
  const { out, pedido: request } = await conversation(["Como faço para achar um horário livre?"], "Ligue em Mais › Configurações › Opções › Adicionar.");
  assert.match(request, /Manual do CronologIA:\n[\s\S]*Achar um horário livre/);
  assert.match(request, /O que está ligado agora: \{"pontos":false\}/);
  assert.ok(request.indexOf("Manual do CronologIA") < request.indexOf("Conversa até agora"), "a conversa vem por último");
  assert.deepEqual(out.caminhos, [["Mais", "Configurações", "Opções", "Adicionar"]]);
  // sem as opções, o manual vai do mesmo jeito
  const without = await conversation(["Onde ligo os pontos?"], "Não sei.", { ligado: async () => { throw new Error("fora"); } });
  assert.match(without.pedido, /Manual do CronologIA/);
  assert.ok(!without.pedido.includes("ligado agora"));
  assert.ok(!("caminhos" in without.out));
});

test("o manual manda olhar em Tabelas, e a IA recebe o número de hoje", async () => {
  assert.equal(guideNumbers(new Date(2026, 10, 5)), "A guia do eSocial vence no dia 20 do mês seguinte (se não é dia útil, no dia útil de antes). Quem trabalha mais de 2 dias por semana na mesma casa é empregado doméstico.");
  assert.match(MANUAL.resposta("quando vence a guia do eSocial da diarista", "", guideNumbers), /\nOs números de hoje, das tabelas que o manual cita: A guia do eSocial vence no dia 20/);
  assert.ok(!MANUAL.resposta("contar os dias para a viagem", "", guideNumbers).includes("números de hoje"), "só quando o trecho fala de tabela");
  const { pedido: request } = await conversation(["Como faço para ver a guia do eSocial da diarista?"], "No Agora.", { numbers: guideNumbers });
  assert.match(request, /Os números de hoje, das tabelas que o manual cita: A guia do eSocial/);
});

test("quem pergunta por «evento» acha o que o manual diz do compromisso", () => {
  for (const question of ["como apago um evento que se repete?", "onde escolho o calendário dos eventos novos?"]) {
    const found = MANUAL.texto(question);
    assert.match(found, /[Cc]ompromisso/, question);
    assert.equal(found, MANUAL.texto(question.replace("evento", "compromisso")), question);
  }
  assert.match(MANUAL.texto("como apago um evento que se repete?"), /só este compromisso/);
});

test("a pergunta dos dados não leva o manual, nem vira botão", async () => {
  const { out, pedido: request } = await conversation(["O que está atrasado?"], "Nada. Veja em Mais › Listas.");
  assert.ok(!request.includes("Manual do CronologIA"));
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

test("a ferramenta como_usar: o manual e as opções; sem a pergunta, diz o que falta", async () => {
  const f = new Tools({ store: { data: { app: {} } }, home: { participant: () => "", placarOn: () => true } });
  f._opcoes = async () => '{"pontos":true}';
  const { texto: r, grava: writes } = await f.callFn("como_usar", { pergunta: "contar os dias para a viagem" });
  assert.match(r, /Contar os dias/);
  assert.equal(writes, false);
  assert.match(r, /O que está ligado agora: \{"pontos":true\}/);
  await assert.rejects(f.callFn("como_usar", { pergunta: " " }), /pergunta: o que a pessoa quer saber/);
});

test("o endereço /ir/<nome>/<nome> do CorrerIA", () => {
  assert.deepEqual(haLink(`/ir/${["Mais", "Configurações", "Opções"].map(encodeURIComponent).join("/")}`), { ir: ["Mais", "Configurações", "Opções"] });
  assert.equal(haLink("/ir/"), null);
});
