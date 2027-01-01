// frontend/src/shared/ai-memory.js (igual nos três apps em Lit): o AiMemoryMixin, o cartão Memória da IA das Integrações.
// Ler de novo só depois de meio minuto, o aviso quando gravar falha, a frase no cartão quando ler falha, o campo que
// esvazia depois de guardar e o que vem do servidor sem a lista. Frases inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage, draw, textOf, buttonsOf } from "./_page.mjs";

newPage(); // o Lit procura o document quando carrega
const render = draw;
const text = textOf;
const click = (view, label) => buttonsOf(view).find((b) => b.texto === label || b.aria === label).fn();

const { AiMemoryMixin, AI_MEMORY_REREAD_MS } = await import("../frontend/src/shared/ai-memory.js");

class Base {
  constructor(responses = {}) {
    this.respostas = responses;
    this.pedidos = [];
    this.avisos = [];
    this.desenhos = 0;
    this.campo = { value: "" };
    this.renderRoot = { querySelector: (s) => (s === "#mem-ia-texto" ? this.campo : null) };
  }
  async _aiMemoryCall(action, payload) {
    this.pedidos.push([action, payload]);
    const r = this.respostas[action];
    if (r instanceof Error) throw r;
    return typeof r === "function" ? r(payload) : r;
  }
  _showToast(t) {
    this.avisos.push(t);
  }
  requestUpdate() {
    this.desenhos++;
  }
  _secHead(_ic, title, lead) {
    return `${title} ${lead}`;
  }
}
const Card = AiMemoryMixin(Base);

describe("Memória da IA: o cartão (MemoriaIaMixin)", () => {
  it("lê ao mostrar e de novo só depois de meio minuto", async () => {
    const c = new Card({ get: { lista: [{ id: "f1", texto: "O café é o da marca azul" }], max: 1000 } });
    c._aiMemoryLoad(1000);
    assert.equal(c._memIa, null, "lendo: ainda nada");
    await new Promise((r) => setImmediate(r));
    assert.equal(c._memIa.lista.length, 1);
    c._aiMemoryLoad(1000 + AI_MEMORY_REREAD_MS - 1);
    assert.equal(c.pedidos.length, 1, "antes de meio minuto, não lê");
    c._aiMemoryLoad(1000 + AI_MEMORY_REREAD_MS);
    assert.equal(c.pedidos.length, 2, "depois, lê de novo");
    await new Promise((r) => setImmediate(r));
    assert.equal(c._memIa.lista.length, 1, "e o que já tinha fica enquanto lê");
  });

  it("ler que falha é dito no cartão, com o Tentar de novo; gravar que falha avisa", async () => {
    const c = new Card({ get: new Error("sem rede"), add: new Error("A memória está cheia"), del: new Error("") });
    assert.equal(await c._aiMemoryFrom("get"), false);
    assert.deepEqual([c.avisos, c.desenhos], [[], 1], "ler: sem aviso por cima da tela; o cartão diz");
    c.campo.value = "Beto não come glúten";
    await c._aiMemoryAdd();
    assert.equal(c.campo.value, "Beto não come glúten", "falhou: o texto fica no campo");
    await c._aiMemoryDel("f9");
    assert.deepEqual(c.avisos, ["A memória está cheia", "Não consegui salvar"]);
    assert.equal(c.desenhos, 1);
  });

  it("a lista que não veio: a frase da família, o botão lê de novo, e a que já tinha chegado continua", async () => {
    const c = new Card({ get: Object.assign(new Error("Failed"), { code: "disconnected" }) });
    c._aiMemoryLoad();
    await new Promise((r) => setImmediate(r));
    assert.match(text(c._renderAiMemory()), /Sem conexão com o Home Assistant\. ?Tentar de novo/);
    assert.equal(c.pedidos.length, 1, "desenhar de novo não pede de novo");
    c.respostas.get = { lista: [{ id: "f1", texto: "A feira é no sábado" }], max: 1000 };
    click(c._renderAiMemory(), "Tentar de novo");
    c._renderAiMemory();
    await new Promise((r) => setImmediate(r));
    const t = text(c._renderAiMemory());
    assert.match(t, /A feira é no sábado/);
    assert.doesNotMatch(t, /Tentar de novo/);
    c.respostas.get = new Error("o app não respondeu");
    await c._aiMemoryFrom("get");
    assert.match(text(c._renderAiMemory()), /A feira é no sábado/);
    assert.doesNotMatch(text(c._renderAiMemory()), /Tentar de novo|não respondeu/, "a lista de antes vale mais do que a frase");
  });

  it("guardar esvazia o campo e avisa; apagar avisa", async () => {
    const itemList = [];
    const c = new Card({
      add: ({ texto: text }) => (itemList.push({ id: "f" + itemList.length, texto: text }), { lista: itemList, max: 1000 }),
      del: () => ({ lista: [], max: 1000 }),
    });
    c.campo.value = "A Ana acorda às 6";
    await c._aiMemoryAdd();
    assert.deepEqual(c.pedidos[0], ["add", { texto: "A Ana acorda às 6" }]);
    assert.equal(c.campo.value, "");
    await c._aiMemoryDel("f0");
    assert.deepEqual(c.pedidos[1], ["del", { frase: "f0" }]);
    assert.deepEqual(c.avisos, ["A IA vai lembrar", "Apagado da memória"]);
    assert.equal(c.desenhos, 2);
  });

  it("sem o campo na tela, nada vai ao servidor", async () => {
    const c = new Card();
    c.renderRoot = null;
    await c._aiMemoryAdd();
    assert.deepEqual(c.pedidos, []);
  });

  it("a resposta sem lista vira uma lista vazia, sem supor um máximo", async () => {
    const c = new Card({ get: undefined });
    assert.equal(await c._aiMemoryFrom("get"), true);
    assert.deepEqual(c._memIa, { lista: [], max: 0 });
    c.respostas.get = { lista: "x", max: 10 };
    await c._aiMemoryFrom("get");
    assert.deepEqual(c._memIa, { lista: [], max: 10 });
  });

  it("desenha as frases (com a busca rápida e o filtro da casa) e o campo", async () => {
    const c = new Card({ get: { lista: [{ id: "f1", texto: "O café é o da marca azul", app: "MemorIA" }, { id: "f2", texto: "Beto não come glúten" }] } });
    c._aiMemoryLoad(1);
    await new Promise((r) => setImmediate(r));
    c._searchField = () => "[busca]";
    c._matches = (_k, text) => text.startsWith("Beto");
    const t = text(c._renderAiMemory());
    assert.match(t, /Memória da IA/);
    assert.match(t, /\[busca\]/);
    assert.match(t, /Beto não come glúten/);
    assert.doesNotMatch(t, /marca azul/, "a busca rápida esconde a que não casa");
    assert.match(render(c._renderAiMemory()).html, /Adicionar na memória/);
    c.respostas.add = { lista: [], max: 1000 };
    c.respostas.del = { lista: [], max: 1000 };
    c.campo.value = "Nova frase";
    click(c._renderAiMemory(), "Adicionar na memória");
    click(c._renderAiMemory(), "Apagar");
    await new Promise((r) => setImmediate(r));
    assert.deepEqual(c.pedidos.slice(-2).map((p) => p[0]), ["add", "del"], "os botões do cartão");
    c._memIa = { lista: [], max: 1000 };
    assert.doesNotMatch(text(c._renderAiMemory()), /\[busca\]/, "sem frases, sem a busca");
  });

  it("sem a lista ainda, sem o filtro da casa e com quem escreveu", async () => {
    const c = new Card({ get: new Error("sem rede") });
    assert.doesNotMatch(text(c._renderAiMemory()), /<li>/, "lendo: nenhuma frase");
    c._memIa = { lista: [{ id: "f1", texto: "A Ana acorda às 6", em: "2026-11-02T09:30:00-03:00", app: "ResolvIA", quem: "Ana" }, { id: "f2", texto: "Beto não come glúten" }], max: 1000 };
    const t = text(c._renderAiMemory());
    assert.match(t, /02\/11\/2026 09:30 · ResolvIA · Ana/);
    assert.match(t, /Beto não come glúten/, "sem o filtro da casa, todas");
    c.renderRoot = { querySelector: () => null };
    await c._aiMemoryAdd();
    assert.equal(c.pedidos.filter((p) => p[0] === "add").length, 0, "sem o campo, nada vai");
    c._aiMemoryCall = async () => { throw null; };
    assert.equal(await c._aiMemoryFrom("del", { frase: "f1" }), false);
    assert.equal(c.avisos.at(-1), "Não consegui salvar", "o erro sem mensagem");
  });
});
