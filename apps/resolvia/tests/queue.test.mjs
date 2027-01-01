// Sem conexão, o que foi anotado ou marcado fica guardado no aparelho (offline-queue.js) e vai uma vez só quando ela volta. Com as funções de verdade da tela
// e um servidor de mentira. Tarefas inventadas.
import { describe, it, beforeEach, afterEach, after } from "node:test";
import assert from "node:assert/strict";
import { Host, text, click, fire } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { Once } from "../rootfs/app/services/only-once.js";
import { NO_CONNECTION, NO_ANSWER, keyOf, number } from "../frontend/src/helpers/util.js";
import { QueueMixin } from "../frontend/src/core/offline-queue.js";
import { ChatMixin } from "../frontend/src/screens/chat-panel.js";
import { dashboard } from "./_panel.mjs";

const HOME = "todo.casa";
const ALEXA = "todo.alexa";
const QUEUE = "resolvia-fila";
const noNetwork = () => Object.assign(new Error(NO_CONNECTION), { code: "disconnected" });
const noResponse = () => Object.assign(new Error(NO_ANSWER), { code: "timeout" });

/** O localStorage do aparelho; null: um que não guarda (a aba anônima). */
let disco;
const stashes = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
const putDisk = (d) => {
  disco = d;
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: d && { getItem: (k) => (d.has(k) ? d.get(k) : null), setItem: (k, v) => d.set(k, String(v)) } });
};
const inLine = () => JSON.parse(disco.get(QUEUE) || "[]");
after(() => (stashes ? Object.defineProperty(globalThis, "localStorage", stashes) : delete globalThis.localStorage));

const openItems = [];
const error = console.error;
beforeEach(() => {
  putDisk(new Map());
  console.error = () => {}; // cada pedido que o teste derruba
});
afterEach(() => {
  console.error = error;
  for (const p of openItems.splice(0)) {
    clearTimeout(p._filaT);
    clearTimeout(p._perguntaT);
    for (const t of p._recent.values()) clearTimeout(t);
  }
});

/** A casa de mentira: as listas, os pontos e o que cada pedido faz. */
class Home {
  constructor() {
    this.itens = { [HOME]: [{ uid: "u1", summary: "Regar as plantas", status: "needs_action" }, { uid: "u2", summary: "Levar o lixo", status: "needs_action", due: "2026-12-21" }], [ALEXA]: [] };
    this.pontos = {};
    this.quem = "Ana"; // de quem são os pontos; "": a tela pergunta
    this.pedidos = new Once();
    this.n = 0;
  }
  ws(m) {
    if (m.type === "todo/item/list") return { items: structuredClone(this.itens[m.entity_id] || []) };
    if (m.type === "resolvia/points/get") return { on: true, points: { [HOME]: { "regar as plantas": 5 } }, placar: { ativo: true, participantes: ["Ana", "Beto"] }, espelho: {} };
    if (m.type === "resolvia/points/done") {
      const who = m.quem || this.quem;
      if (!m.done) return (delete this.pontos[m.uid], { points: 0 });
      if (!who) return { ask: true, points: 5, participantes: ["Ana", "Beto"] };
      this.pontos[m.uid] = who;
      return { points: 5, who: who, key: "k", participantes: ["Ana", "Beto", "Carla"] };
    }
    return {};
  }
  servico(s, d, target, more = {}) {
    const items = this.itens[target.entity_id];
    if (s === "add_item") return this.pedidos.faz(more.pedido, () => items.push({ uid: `n${++this.n}`, summary: d.item, status: "needs_action", ...(d.due_date ? { due: d.due_date } : {}) }));
    if (s === "update_item") Object.assign(items.find((i) => keyOf(i) === d.item), { status: d.status });
    return null;
  }
}

/** Um celular da casa. p.rede = false: a conexão caiu, e a tela sabe. */
function phone(home = new Home(), who = "Ana") {
  const p = dashboard();
  openItems.push(p);
  const states = {};
  for (const id of [HOME, ALEXA]) states[id] = { entity_id: id, state: "1", attributes: { friendly_name: id === HOME ? "Casa" : "Mercado", supported_features: 127 } };
  p.poeHass = (more = {}) =>
    (p.hass = { states, user: { name: who, is_admin: true }, connected: true, ha: true, resolvia: {}, callWS: async (m) => home.ws(m), callService: async (dom, s, d, target, more) => home.servico(s, d, target, more), ...more });
  p.poeHass();
  Object.assign(p, { _prefs: { lists: {}, app: { points_on: true } }, _pts: home.ws({ type: "resolvia/points/get" }), casa: home });
  Object.defineProperty(p, "rede", { set(v) { p.poeHass({ connected: v }); } });
  p.arrives = () => Object.keys(home.itens).forEach((id) => p._setItems(id, structuredClone(home.itens[id])));
  p.arrives();
  p.card = (itemList) => text(p._renderQueue(itemList));
  p.notesDown = async (summary, fields = {}, other = false) => {
    p._openAdd(fields.lista || HOME);
    p._setForm({ summary, ...fields });
    await p._saveItem(other);
  };
  p.marca = (name) => p._toggle(p._list(HOME), p._items.get(HOME).find((i) => i.summary === name));
  p.manda = async () => {
    clearTimeout(p._filaT);
    await p._sendQueue();
    p.arrives();
  };
  return p;
}
const names = (home, id = HOME) => home.itens[id].map((i) => i.summary);
const didSend = (p, kind) => p.pedidos.filter(([t]) => t === kind).length;

describe("o mesmo pedido mandado de novo vale uma vez (services/only-once.js)", () => {
  it("pelo número: uma vez, com a mesma resposta; sem número, ou com um que não serve, sempre", async () => {
    const u = new Once(2);
    let n = 0;
    const fn = () => ++n;
    const a = number();
    assert.match(a, /^[a-f0-9]{20}$/);
    assert.deepEqual([await u.faz(a, fn), await u.faz(a, fn), n], [1, 1, 1]);
    for (const x of [undefined, "", "curto", { a }, "X".repeat(20)]) await u.faz(x, fn);
    assert.equal(n, 6);
    await u.faz(number(), fn);
    await u.faz(number(), fn);
    assert.equal(u.feitos.size, 2, "guarda só os últimos");
  });

  it("o que não deu certo sai da conta: o de novo tenta de verdade", async () => {
    const u = new Once();
    const a = number();
    await assert.rejects(u.faz(a, () => Promise.reject(noResponse())), /não respondeu/);
    assert.equal(await u.faz(a, () => "foi"), "foi");
  });
});

describe("o item novo, sem conexão", () => {
  it("fica guardado com tudo, a janela fecha e o cartão mostra; de volta, entra uma vez só, com tudo", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás", { date: "2026-12-30", points: 10, description: "O de 13 kg", ext: "Entrega", rmodo: "depois", repeat: 30 });
    assert.equal(p._sheet, null);
    assert.deepEqual(p.toasts, ["Vai quando a conexão voltar"]);
    assert.deepEqual(p.pedidos, [], "nada é tentado: a tela sabe que não há conexão");
    assert.match(p.card(), /^Vai quando a conexão voltar 1 Comprar gás Casa Novo /);
    assert.match(p.card(HOME), /^Vai quando a conexão voltar 1 Comprar gás Novo /, "na lista dela, sem o nome da lista");
    assert.equal(p.card(ALEXA), "");
    assert.equal(p._nowAttention() > 0 && p._stuckQueue(), 0, "esperar a conexão não pede nada da pessoa");
    p.rede = true;
    await p.manda();
    assert.deepEqual(names(p.casa), ["Regar as plantas", "Levar o lixo", "Comprar gás"]);
    assert.equal(p.casa.itens[HOME][2].due, "2026-12-30");
    assert.deepEqual(p.pedidos.map(([t]) => t).filter((t) => /set$|add_item/.test(t)), ["add_item", "resolvia/recurring/set", "resolvia/points/set", "resolvia/external/set"]);
    assert.equal(p.toasts.at(-1), "Adicionado em Casa");
    assert.deepEqual([inLine(), p.card()], [[], ""]);
    await p.manda();
    assert.equal(didSend(p, "add_item"), 1);
  });

  it("os cômodos, os equipamentos e os anexos vão junto", async () => {
    const p = phone();
    Object.assign(p, { _rooms: { on: true, encontrado: true, comodos: [{ id: "sala", nome: "Sala" }], itens: [{ id: "tv", nome: "TV", comodo: "sala" }], map: {}, equips: {} } });
    Object.assign(p, { _roomsOn: () => true, _equipsOn: () => true, _formRooms: () => ["sala"] });
    p.rede = false;
    await p.notesDown("Limpar a tela", { equips: ["tv"], photos: ["a".repeat(32) + ".jpg"], passos: [{ t: " Tirar  o pó " }, { t: "" }], chegar: ["zone.home"] });
    assert.deepEqual(inLine()[0].dados, { points: 0, room: "sala", rooms: ["sala"], equips: ["tv"], ext: null, photos: ["a".repeat(32) + ".jpg"], passos: [{ t: "Tirar o pó", f: false }], chegar: ["zone.home"] });
    p.rede = true;
    await p.manda();
    for (const t of ["resolvia/rooms/set", "resolvia/equips/set", "resolvia/photos/set", "resolvia/passos/set", "resolvia/chegar/set"]) assert.equal(didSend(p, t), 1, t);
  });

  it("quanto tempo leva, de quem é e a folha de como se faz também vão junto, e continuam lá em quem abre a tarefa da fila", async () => {
    const p = phone();
    p.rede = false;
    const more = { tempo: { m: 30 }, dono: "Beto", folha: { id: "folha00001", titulo: "Como limpar a calha" } };
    await p.notesDown("Limpar a calha", more);
    p._openFromQueue(p._theQueue()[0]);
    assert.deepEqual([p._form.tempo, p._form.dono, p._form.folha], Object.values(more));
    await p._saveItem();
    p.rede = true;
    await p.manda();
    const went = p.pedidos.filter(([t]) => t === "resolvia/tarefa/set").map(([, m]) => [m.campo, m.itens]);
    const at = (valor) => [{ entity_id: HOME, summary: "Limpar a calha", valor }];
    assert.deepEqual(went, [["tempos", at(more.tempo)], ["quem", at("Beto")], ["folhas", at(more.folha)]]);
    assert.deepEqual([inLine(), p.toasts.at(-1)], [[], "Adicionado em Casa"]);
  });

  it("Adicionar e abrir outro: a janela limpa, na mesma lista", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Pão", { lista: ALEXA }, true);
    assert.deepEqual([p._sheet, p._form.summary, p._form.target], ["item", "", ALEXA]);
    assert.deepEqual(p.toasts, ["Vai quando a conexão voltar. Pode adicionar o próximo."]);
    p._setForm({ summary: "Leite" });
    await p._saveItem();
    assert.deepEqual(inLine().map((e) => e.nome), ["Pão", "Leite"]);
    p.rede = true;
    await p.manda();
    assert.deepEqual(names(p.casa, ALEXA), ["Pão", "Leite"]);
    assert.equal(p.toasts.at(-1), "2 enviados");
  });

  it("a conexão caiu no meio: a resposta que se perdeu não põe em dobro", async () => {
    const p = phone();
    p.recusa = (t) => (t === "add_item" ? "perdeu" : null);
    await p.notesDown("Trocar a lâmpada");
    assert.deepEqual([p._sheet, p.toasts], [null, ["Vai quando a conexão voltar"]]);
    assert.deepEqual(names(p.casa).filter((x) => x === "Trocar a lâmpada").length, 1, "tinha entrado");
    p.recusa = null;
    await p.manda();
    assert.equal(names(p.casa).filter((x) => x === "Trocar a lâmpada").length, 1);
    assert.equal(p.toasts.at(-1), "Adicionado em Casa");
  });

  it("outra pessoa apagou o que tinha entrado: o número do pedido também não deixa voltar", async () => {
    const p = phone();
    p.recusa = (t) => (t === "add_item" ? "perdeu" : null);
    await p.notesDown("Trocar a lâmpada");
    p.casa.itens[HOME].pop();
    p.recusa = null;
    await p.manda();
    assert.ok(!names(p.casa).includes("Trocar a lâmpada"));
  });

  it("entrou, e caiu antes do resto: a próxima vez manda só o que faltou", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás", { points: 10, ext: "Entrega" });
    p.rede = true;
    p.recusa = (t) => (t === "resolvia/points/set" ? noNetwork() : null);
    await p.manda();
    assert.equal(inLine()[0].posto, true);
    assert.equal(p.card(), "", "o item já está na lista");
    p.recusa = null;
    p.pedidos.length = 0;
    await p.manda();
    assert.deepEqual([didSend(p, "add_item"), didSend(p, "resolvia/points/set"), inLine()], [0, 1, []]);
  });

  it("o resto foi recusado: o aviso diz o que faltou, e o item não vai de novo", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás", { points: 10 });
    p.rede = true;
    p.recusa = (t) => (t === "resolvia/points/set" ? new Error("Hoje não.") : null);
    await p.manda();
    assert.equal(p.toasts.at(-1), "“Comprar gás” foi adicionado. Faltou salvar os pontos. Hoje não.");
    assert.deepEqual(inLine(), []);
  });

  it("recusado: fica no cartão com o motivo, conta no número do Agora, e o Tentar de novo manda", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás");
    const before = p._nowAttention();
    p.rede = true;
    p.recusa = (t) => (t === "add_item" ? new Error("A lista está cheia.") : null);
    await p.manda();
    assert.equal(p.toasts.at(-1), "Não deu para mandar “Comprar gás”. A lista está cheia.");
    assert.match(p.card(), /^Não deu para mandar 1 Comprar gás A lista está cheia\. Casa Novo .*Tentar de novo/);
    assert.equal(p._stuckQueue(), 1);
    assert.ok(p._nowAttention() >= 1 && before >= 0);
    await p.manda();
    assert.equal(didSend(p, "add_item"), 1, "não insiste sozinho");
    p.recusa = null;
    click(p._renderQueue(), "Tentar de novo");
    await p.manda();
    assert.ok(names(p.casa).includes("Comprar gás"));
    // dois recusados: um aviso só
    p.rede = false;
    await p.notesDown("Pão");
    await p.notesDown("Leite");
    p.rede = true;
    p.recusa = (t) => (t === "add_item" ? new Error("A lista está cheia.") : null);
    await p.manda();
    assert.equal(p.toasts.at(-1), "Não deu para mandar 2: o motivo está no Agora.");
  });

  it("o X tira, com o Desfazer; o toque abre a janela com tudo, e o que foi mudado vai no lugar", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás", { date: "2026-12-30", time: null, points: 10, rmodo: "ano", rdia: 30, rmes: 12 });
    click(p._renderQueue(), "Apagar Comprar gás");
    assert.deepEqual([inLine(), p.toasts.at(-1)], [[], "Tarefa apagada"]);
    p.undos.at(-1).run();
    assert.equal(inLine().length, 1);
    fire(p._renderQueue(), "Comprar gás");
    assert.deepEqual([p._sheet, p._form.summary, p._form.date, p._form.points, p._form.rmodo, p._form.rmes], ["item", "Comprar gás", "2026-12-30", 10, "ano", 12]);
    p.rede = true;
    await p.manda();
    assert.equal(didSend(p, "add_item"), 0, "o que está aberto na janela não vai");
    p._setForm({ summary: "Comprar gás e água" });
    await p._saveItem();
    assert.deepEqual([names(p.casa).slice(2), inLine()], [["Comprar gás e água"], []]);
    // mudado sem conexão: um só, o novo
    p.rede = false;
    await p.notesDown("Pão");
    fire(p._renderQueue(), "Pão");
    p._setForm({ summary: "Pão francês" });
    await p._saveItem();
    assert.deepEqual(inLine().map((e) => e.nome), ["Pão francês"]);
  });

  it("o aparelho que não guarda, a foto que ainda ia e a janela de outro app: como antes, a janela fica com o motivo", async () => {
    const p = phone();
    p.rede = false;
    putDisk(null);
    await p.notesDown("Comprar gás");
    assert.deepEqual([p._sheet, p.aviso, p.toasts], ["item", NO_CONNECTION, []]);
    putDisk(new Map());
    p._setForm({ photosBusy: 1 });
    await p._saveItem();
    assert.deepEqual([p._sheet, p.aviso, inLine()], ["item", NO_CONNECTION, []]);
    p._setForm({ photosBusy: 0 });
    p._dialog = { app: "correria" };
    p.recusa = () => noNetwork();
    await p._saveItem();
    assert.deepEqual([p._sheet, p.aviso, inLine(), p.card(), p._stuckQueue()], ["item", NO_CONNECTION, [], "", 0]);
  });
});

describe("marcar, sem conexão", () => {
  it("fica marcado por cima do que o servidor manda; de volta, vai uma vez, com os pontos", async () => {
    const p = phone();
    p.rede = false;
    await p.marca("Regar as plantas");
    assert.deepEqual([p.toasts.at(-1), p.undos.at(-1).label], ["Vai quando a conexão voltar", "Desfazer"]);
    assert.match(p.card(), /^Vai quando a conexão voltar 1 Regar as plantas Casa Concluído$/);
    p.arrives();
    assert.equal(p._items.get(HOME)[0].status, "completed");
    p.rede = true;
    await p.manda();
    assert.equal(p.casa.itens[HOME][0].status, "completed");
    assert.deepEqual([p.casa.pontos, p.toasts.at(-1), inLine()], [{ u1: "Ana" }, "Concluído por Ana · +5", []]);
    assert.equal(didSend(p, "update_item"), 1);
    // sem pontos
    p.rede = false;
    await p.marca("Levar o lixo");
    p.rede = true;
    await p.manda();
    assert.equal(p.toasts.at(-1), "Concluído: Levar o lixo");
  });

  it("a conexão cai no toque: guarda em vez de voltar atrás; a resposta perdida ainda dá os pontos", async () => {
    const p = phone();
    p.recusa = (t) => (t === "update_item" ? noNetwork() : null);
    await p.marca("Regar as plantas");
    assert.equal(inLine().length, 1);
    assert.equal(p._items.get(HOME)[0].status, "completed");
    p.recusa = (t) => (t === "update_item" ? "perdeu" : null);
    await p.marca("Levar o lixo");
    assert.deepEqual(inLine().map((e) => e.tentou), [false, true]);
    p.recusa = null;
    await p.manda();
    assert.deepEqual(p.casa.itens[HOME].map((i) => i.status), ["completed", "completed"]);
    assert.equal(p.toasts.at(-1), "2 enviados");
    // caiu depois de mandar o da fila: a próxima vez dá os pontos, sem mandar a marca de novo
    p.rede = false;
    p.casa.itens[HOME][0].status = "needs_action";
    p.casa.pontos = {};
    p.arrives();
    await p.marca("Regar as plantas");
    p.rede = true;
    p.recusa = (t) => (t === "update_item" ? "perdeu" : null);
    await p.manda();
    assert.deepEqual([p.casa.itens[HOME][0].status, p.casa.pontos, inLine()[0].tentou], ["completed", {}, true]);
    p.recusa = null;
    p.pedidos.length = 0;
    await p.manda();
    assert.deepEqual([didSend(p, "update_item"), p.casa.pontos, inLine()], [0, { u1: "Ana" }, []]);
  });

  it("o Desfazer e o desmarcar tiram da fila; o que já foi é desmarcado como sempre", async () => {
    const p = phone();
    p.rede = false;
    await p.marca("Regar as plantas");
    p.undos.at(-1).run();
    assert.deepEqual([inLine(), p._items.get(HOME)[0].status], [[], "needs_action"]);
    await p.marca("Regar as plantas");
    await p.marca("Regar as plantas");
    assert.deepEqual([inLine(), p._items.get(HOME)[0].status], [[], "needs_action"]);
    await p.marca("Regar as plantas");
    const undo = p.undos.at(-1);
    p.rede = true;
    await p.manda();
    await undo.run();
    assert.deepEqual([p.casa.itens[HOME][0].status, p.casa.pontos], ["needs_action", {}]);
    // o X da linha
    p.rede = false;
    await p.marca("Levar o lixo");
    click(p._renderQueue(), "Não mandar Levar o lixo");
    assert.deepEqual([inLine(), p._items.get(HOME)[1].status], [[], "needs_action"]);
  });

  it("reabrir sem conexão também espera, e tira os pontos", async () => {
    const p = phone();
    p.casa.itens[HOME][0].status = "completed";
    p.casa.pontos = { u1: "Ana" };
    p.arrives();
    p.rede = false;
    await p.marca("Regar as plantas");
    assert.match(p.card(), /Regar as plantas Casa Pendente$/);
    assert.equal(p.toasts.at(-1), "Vai quando a conexão voltar");
    p.rede = true;
    await p.manda();
    assert.deepEqual([p.casa.itens[HOME][0].status, p.casa.pontos, p.toasts.at(-1)], ["needs_action", {}, "Pendente: Regar as plantas"]);
  });

  it("outra pessoa fez antes, apagou, ou o que repete já voltou com outro prazo: nada é mandado", async () => {
    for (const touches of [(c) => (c.itens[HOME][1].status = "completed"), (c) => c.itens[HOME].pop(), (c) => (c.itens[HOME][1].due = "2026-12-28")]) {
      putDisk(new Map());
      const p = phone();
      p._rules = [{ entity_id: HOME, uid: "u2", summary: "Levar o lixo", tipo: "semana", dias: [1] }];
      p.rede = false;
      await p.marca("Levar o lixo");
      assert.equal(inLine()[0].volta, true);
      touches(p.casa);
      p.arrives();
      p.rede = true;
      await p.manda();
      assert.deepEqual([didSend(p, "update_item"), inLine(), p.casa.pontos], [0, [], {}]);
    }
  });

  it("recusado: a marca volta atrás, com o motivo; um toque novo toma o lugar", async () => {
    const p = phone();
    p.rede = false;
    await p.marca("Regar as plantas");
    p.rede = true;
    p.recusa = (t) => (t === "update_item" ? new Error("A Alexa recusou.") : null);
    await p.manda();
    await new Promise((r) => setImmediate(r));
    assert.equal(p._items.get(HOME)[0].status, "needs_action");
    assert.match(p.card(), /^Não deu para mandar 1 Regar as plantas A Alexa recusou\./);
    p._queueAgain();
    assert.equal(p._items.get(HOME)[0].status, "completed", "o Tentar de novo marca outra vez");
    await p.manda();
    p.recusa = null;
    await new Promise((r) => setImmediate(r));
    await p.marca("Regar as plantas");
    assert.deepEqual([inLine(), p.casa.itens[HOME][0].status], [[], "completed"]);
    // a lista que não responde
    p.rede = false;
    await p.marca("Levar o lixo");
    p.rede = true;
    p.recusa = (t) => (t === "todo/item/list" ? new Error("A integração caiu.") : null);
    await p.manda();
    assert.equal(inLine()[0].erro, "A integração caiu.");
    p.recusa = (t) => (t === "todo/item/list" ? noResponse() : null);
    p._queueAgain();
    await p.manda();
    assert.equal(inLine()[0].erro, "", "sem resposta, tenta depois");
  });

  it("quem não está no placar: a pergunta «Quem fez?» vem depois, nunca por cima de uma janela", async () => {
    const p = phone();
    p.casa.quem = "";
    p.rede = false;
    await p.marca("Regar as plantas");
    p.rede = true;
    p._sheet = "more";
    await p.manda();
    assert.equal(p._sheet, "more");
    p._sheet = null;
    p._askQueue();
    await new Promise((r) => setTimeout(r, 5));
    assert.equal(p._sheet, "who");
    p._form.run("Beto");
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual([p.casa.pontos, p.toasts.at(-1)], [{ u1: "Beto" }, "Concluído por Beto · +5"]);
  });

  it("os pontos que não foram: sem rede, ficam para depois; recusados, o aviso diz", async () => {
    const p = phone();
    p.rede = false;
    await p.marca("Regar as plantas");
    p.rede = true;
    p.recusa = (t) => (t === "resolvia/points/done" ? noNetwork() : null);
    await p.manda();
    assert.equal(inLine()[0].posto, true);
    p.recusa = (t) => (t === "resolvia/points/done" ? new Error("O placar fechou.") : null);
    await p.manda();
    assert.equal(p.toasts.at(-1), "Concluído: Regar as plantas. Os pontos não foram. O placar fechou.");
    assert.deepEqual(inLine(), []);
  });
});

describe("quem manda, e quando", () => {
  it("a lista que não aparece: espera, e só depois de muitas vezes diz", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás");
    p.rede = true;
    delete p.hass.states[HOME];
    await p.manda();
    assert.deepEqual([inLine()[0].vezes, inLine()[0].erro], [1, undefined]);
    for (let i = 0; i < 19; i++) await p.manda();
    assert.equal(inLine()[0].erro, "A lista não existe mais.");
    assert.match(p.card(), /Casa Novo/, "com o nome que ela tinha");
    // indisponível, e a que não aceita mais itens
    const q = phone(new Home(), "Beto");
    q.rede = false;
    await q.notesDown("Pão", { lista: ALEXA });
    q.rede = true;
    q.hass.states[ALEXA].state = "unavailable";
    q._changeInQueue(q._theQueue()[0].id, { vezes: 19 });
    await q.manda();
    assert.equal(q._theQueue()[0].erro, "A lista não está disponível agora.");
    q.hass.states[ALEXA].state = "1";
    q.hass.states[ALEXA].attributes.supported_features = 4;
    q._queueAgain();
    await q.manda();
    assert.equal(q._theQueue()[0].erro, "Esta lista não aceita itens novos.");
    // os itens da lista ainda chegando: espera, sem contar
    q.hass.states[ALEXA].attributes.supported_features = 127;
    q._queueAgain();
    q._items = new Map();
    clearTimeout(q._filaT);
    await q._sendQueue();
    assert.deepEqual([q._theQueue()[0].vezes, q._theQueue()[0].erro], [0, ""]);
  });

  it("cai de novo no meio: o resto espera; sem conexão, nem tenta", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Pão");
    await p.notesDown("Leite");
    await p.manda();
    assert.equal(didSend(p, "add_item"), 0);
    p.rede = true;
    p.recusa = (t) => (t === "add_item" ? noNetwork() : null);
    await p.manda();
    assert.deepEqual([didSend(p, "add_item"), inLine().length], [1, 2]);
    assert.ok(p._filaT, "e tenta de novo daqui a pouco");
  });

  it("duas telas do aparelho: uma só manda; a que parou no meio perde a vez", async () => {
    const home = new Home();
    const [p, q] = [phone(home), phone(home)];
    p.rede = false;
    await p.notesDown("Comprar gás");
    p.rede = true;
    await Promise.all([p.manda(), q.manda()]);
    assert.equal(names(home).filter((x) => x === "Comprar gás").length, 1);
    assert.equal(didSend(p, "add_item") + didSend(q, "add_item"), 1);
    p.rede = false;
    await p.notesDown("Pão");
    p.rede = true;
    disco.set("resolvia-fila-vez", JSON.stringify({ p: "outra", ate: Date.now() + 5000 }));
    await p.manda();
    assert.equal(inLine().length, 1);
    disco.set("resolvia-fila-vez", JSON.stringify({ p: "outra", ate: Date.now() - 1 }));
    await p.manda();
    assert.equal(inLine().length, 0);
  });

  it("num tablet da casa, o da Ana não aparece nem vai com o nome do Beto", async () => {
    const home = new Home();
    const ana = phone(home);
    ana.rede = false;
    await ana.marca("Regar as plantas");
    const beto = phone(home, "Beto");
    assert.equal(beto.card(), "");
    await beto.manda();
    assert.equal(didSend(beto, "update_item"), 0);
    assert.equal(inLine().length, 1);
  });

  it("a janela que a pessoa salva ao mesmo tempo não ouve o que a fila não mandou", async () => {
    const p = phone();
    p.rede = false;
    await p.notesDown("Comprar gás");
    p.rede = true;
    const account = { faltou: [] };
    p.recusa = (t) => {
      if (t !== "add_item") return null;
      p._salvando = account; // a pessoa tocou em Salvar no meio
      return new Error("A lista está cheia.");
    };
    await p.manda();
    assert.deepEqual([account.faltou, p._salvando], [[], account]);
    assert.equal(inLine()[0].erro, "A lista está cheia.");
  });

  it("o que está guardado e não é uma fila, e um erro do próprio app, não param a tela", async () => {
    disco.set(QUEUE, '{"a":1}');
    const p = phone();
    assert.equal(p.card(), "");
    disco.set(QUEUE, "[null, {}, 3]");
    p._fila = null;
    assert.equal(p.card(), "");
    p.rede = false;
    await p.notesDown("Comprar gás");
    p.rede = true;
    p._sendOne = () => {
      throw new Error("um erro daqui");
    };
    await p.manda();
    assert.deepEqual([p._mandando, inLine().length], [false, 1]);
  });

  it("manda ao abrir, quando a rede do aparelho volta e quando a outra tela mexe; ao sair, nada fica marcado", () => {
    const theyListen = new Map();
    const before = globalThis.window;
    globalThis.window = { addEventListener: (t, f) => theyListen.set(t, f), removeEventListener: (t, f) => theyListen.get(t) === f && theyListen.delete(t) };
    try {
      const p = new (QueueMixin(class extends Host { connectedCallback() {} disconnectedCallback() {} }))({ user: { name: "Ana" }, connected: true });
      const times = [];
      p._queueLater = (ms) => times.push(ms);
      p.connectedCallback();
      theyListen.get("online")({ type: "online" });
      p._fila = [];
      theyListen.get("storage")({ type: "storage", key: "outra" });
      assert.deepEqual([p._fila, p.updates], [[], 0]);
      theyListen.get("storage")({ type: "storage", key: QUEUE });
      assert.deepEqual([p._fila, p.updates, times], [null, 1, [1500, 1000]]);
      p.disconnectedCallback();
      assert.equal(theyListen.size, 0);
      p.hass = null;
      p.connectedCallback();
      assert.equal(times.length, 2);
      assert.deepEqual([p._noNetwork(), p._noSignal(), p._queueOf()], [false, false, ""]);
    } finally {
      globalThis.window = before;
    }
  });
});

describe("os cartões da Conversa", () => {
  const chats = (actions, home) => {
    const p = phone(home);
    const c = Object.assign(new (ChatMixin(p.constructor))(), p);
    openItems.push(c);
    c.poeHass = p.poeHass;
    c.hass = p.hass;
    c.casa = p.casa;
    for (const id of [HOME, ALEXA]) c._setItems(id, structuredClone(p.casa.itens[id]));
    globalThis.sessionStorage ??= { getItem: () => null, setItem() {} };
    if (actions) c._setChat({ messages: [{ role: "ia", text: "", actions }] });
    c.states = () => c._chatState().messages[0].actions.map((a) => [a.state, a.note]);
    return c;
  };

  it("o Adicionar que ficou sem resposta e foi tocado de novo põe a tarefa uma vez só", async () => {
    const c = chats([{ tipo: "adicionar", lista: HOME, nome: "Casa", item: "Comprar pão", prazo: null, state: "todo" }]);
    c.recusa = (t) => (t === "add_item" ? "perdeu" : null);
    await c._chatDo(0, 0);
    assert.deepEqual(c.states(), [["failed", "Não deu certo."]]);
    c.recusa = null;
    await c._chatDo(0, 0);
    assert.deepEqual([c.states(), names(c.casa).filter((x) => x === "Comprar pão").length], [[["done", ""]], 1]);
  });

  it("a página recarregada com o Adicionar no meio: o botão volta, e outro toque não põe a tarefa em dobro", async () => {
    const was = globalThis.sessionStorage;
    const tab = new Map();
    globalThis.sessionStorage = { getItem: (k) => tab.get(k) ?? null, setItem: (k, v) => tab.set(k, v), removeItem: (k) => tab.delete(k) };
    try {
      const c = chats([{ tipo: "adicionar", lista: HOME, nome: "Casa", item: "Comprar pão", prazo: null, state: "todo" }]);
      let onReload = null; // o que a aba tinha guardado quando o pedido saiu: é com isso que a página recarregada abre
      c.recusa = (t) => (t === "add_item" && (onReload = new Map(tab)), null);
      await c._chatDo(0, 0);
      tab.clear();
      for (const [k, v] of onReload) tab.set(k, v);
      const again = chats(null, c.casa);
      assert.deepEqual(again.states(), [["todo", ""]]);
      await again._chatDo(0, 0);
      assert.deepEqual([again.states(), names(c.casa).filter((x) => x === "Comprar pão").length], [[["done", ""]], 1]);
    } finally {
      globalThis.sessionStorage = was;
    }
  });

  it("o Concluir que o Home Assistant recusou não aparece como feito", async () => {
    const c = chats([{ tipo: "concluir", lista: HOME, nome: "Casa", item: "Regar as plantas", state: "todo" }, { tipo: "concluir", lista: HOME, nome: "Casa", item: "Levar o lixo", state: "todo" }]);
    c.recusa = (t, d) => (t === "update_item" && d.item === "u1" ? new Error("A lista não respondeu.") : null);
    await c._chatDo(0, 0);
    await c._chatDo(0, 1);
    assert.deepEqual(c.states(), [["failed", "Não deu certo."], ["done", ""]]);
    assert.deepEqual(c._items.get(HOME).map((i) => i.status), ["needs_action", "completed"]);
  });
});
