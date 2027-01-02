// O que vai para a IA e o que se entende da resposta (ai/ai.js e ai/chat.js): as fotos, as listas, os pontos e a repetição de cada tarefa, e a casa com muitas.
// A IA aqui é de mentira: guarda o pedido e responde o que o teste diz. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { AI } from "../rootfs/app/ai/ai.js";
import { chatInstructions, cleanChat, parseChatActions } from "../rootfs/app/ai/chat.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

/** Uma IA que responde com answers, um por pedido; asked: o que foi perguntado. */
function fakeAI(...answers) {
  const ai = new AI({ ha: { ready: true }, log: fakeLog(), mediaDir: tmpDir() });
  const asked = [];
  ai._para = async () => ({ id: "ai_task.teste", name: "Teste" });
  ai._request = async (request, read) => (asked.push(request), read(answers.length > 1 ? answers.shift() : answers[0]));
  return { ai, asked };
}
const photo = { mime: "image/jpeg", data: "x" };

describe("ler uma lista com a IA", () => {
  const prompt = async (options) => {
    const { ai, asked } = fakeAI({ items: ["Leite"] });
    await ai.extract(options);
    return asked[0].prompt;
  };

  it("diz se é uma foto ou são várias, e pede a lista de cada item com duas ou mais", async () => {
    const one = await prompt({ images: [photo], lists: [{ id: "todo.casa", name: "Casa" }], listName: "Casa" });
    assert.match(one, /^Você recebe uma foto com/m);
    assert.match(one, /A lista de destino se chama "Casa"/);
    const two = await prompt({ images: [photo, photo], lists: [{ id: "todo.casa", name: "Casa" }, { id: "todo.mercado", name: "Mercado" }] });
    assert.match(two, /^Você recebe fotos com/m);
    assert.match(two, /Listas que existem: "Casa", "Mercado"\. Para cada item, escolha a lista/);
  });

  it("sem cômodos nem equipamentos, não fala deles", async () => {
    const plain = await prompt({ text: "Comprar leite", rooms: [], equips: [] });
    assert.doesNotMatch(plain, /Cômodos da casa|Equipamentos e móveis/);
    const full = await prompt({ text: "Comprar leite", rooms: [{ id: "coz", name: "Cozinha" }], equips: [{ id: "gel", name: "Geladeira" }] });
    assert.match(full, /Cômodos da casa: "Cozinha"/);
    assert.match(full, /Equipamentos e móveis da casa: "Geladeira"/);
  });
});

describe("por onde começar, pela IA", () => {
  const task = (n, more = {}) => ({ key: `todo.casa|u${n}`, lista: "Casa", texto: `Tarefa ${n}`, dias: 3, ...more });

  it("o ponto único e a repetição de todo dia também vão", async () => {
    const { ai, asked } = fakeAI({ items: ["1 | Rápida"] });
    await ai.suggest([task(1, { pontos: 1, repete: 1, prazo: -1 }), task(2, { prazo: 1 }), task(3, { pontos: 0, repete: 0, prazo: 0 })]);
    assert.deepEqual(asked[0].prompt.split("\n").filter((l) => /^\d \|/.test(l)), ["1 | Casa | Tarefa 1 | 3 dias na lista | 1 pontos | repete a cada 1 dias | atrasado há 1 dia", "2 | Casa | Tarefa 2 | 3 dias na lista | vence em 1 dia", "3 | Casa | Tarefa 3 | 3 dias na lista | vence hoje"]);
  });

  it("numa casa com 600 tarefas, duas partes e depois as escolhidas de cada uma", async () => {
    const { ai, asked } = fakeAI({ items: ["300 | Parada há muito tempo", "1 | Rápida"] }, { items: ["300 | Parada há muito tempo"] }, { items: ["3 | A mais velha"] });
    const { picks } = await ai.suggest(Array.from({ length: 600 }, (_, n) => task(n)));
    assert.deepEqual(asked.map((r) => r.prompt.split("\n").filter((l) => /^\d+ \|/.test(l)).length), [300, 300, 3]);
    assert.deepEqual(picks, [{ key: "todo.casa|u599", motivo: "A mais velha" }]);
  });
});

describe("a Conversa sobre as listas", () => {
  const house = (...lists) => cleanChat({ messages: [{ role: "user", text: "Oi" }], context: { listas: lists } });
  const list = (id, nome, itens = [], more = {}) => ({ id: `todo.${id}`, nome, itens, ...more });

  it("a tarefa que vale um ponto só continua valendo", () => {
    assert.deepEqual(house(list("casa", "Casa", [{ texto: "Varrer", pontos: 1 }, { texto: "Podar", pontos: 0 }])).context.listas[0].itens.map((i) => i.pontos), [1, 0]);
  });

  it("só diz quantas não couberam quando alguma não coube", () => {
    const says = (pendentes) => chatInstructions(house(list("casa", "Casa", [{ texto: "Varrer" }, { texto: "Podar" }], { pendentes })));
    assert.doesNotMatch(says(2), /não couberam/);
    assert.match(says(5), /… e mais 3 que não couberam aqui/);
  });

  it("o nome da lista escrito pela metade, ou com mais do que ele tem, ainda é ela", () => {
    const { context } = house(list("jardim", "Jardim da frente"), list("casa", "Casa"));
    const added = (name) => parseChatActions([`adicionar | ${name} | regar`], context).map((a) => a.lista);
    assert.deepEqual([added("Jardim"), added("Casa da Ana"), added("Mercado")], [["todo.jardim"], ["todo.casa"], []]);
  });
});
