// O que chega do servidor com o app aberto (frontend/src/core/blocks.js): a folha, o bloco, a categoria e as opções mudadas em outro aparelho, os dados
// trocados, as pessoas da casa e os cômodos do InventarIA, e as opções que a tela guarda. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { offline, openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = {
  categories: [{ id: "catcasa", name: "Casa" }],
  blocks: [{ id: "treino", name: "Treino", times: ["08:00"], category: "catcasa" }, { id: "mercado", name: "Mercado", owner: "Ana" }],
  pages: [{ id: "corrida1", block: "treino", text: "Correr" }, { id: "feira01", block: "mercado", text: "Pão" }],
};
const open = (path = "", house = HOUSE) => openNotebook(house, path);
const event = async (c, kind, more) => {
  c._onEvent({ kind, ...more });
  await c.redraws();
};

describe("uma folha mudada em outro aparelho", () => {
  it("aparece na hora; em quem está escrevendo nela, fica o texto daqui, com o horário de lá", async () => {
    const c = await open();
    const page = { ...c._page("corrida1"), text: "Correr 5 km", updated: 9 };
    await event(c, "page", { page });
    assert.equal(c.ink().value, "Correr 5 km");
    c.ink().type(" devagar");
    await event(c, "page", { page: { ...page, text: "Correr 10 km", times: ["07:00"], updated: 10 } });
    assert.deepEqual([c.ink().value, c._page("corrida1").times], ["Correr 5 km devagar", ["07:00"]]);
    await event(c, "page", { page: { ...page, text: "Correr 5 km devagar", updated: 11 } });
    assert.equal(c._base.get("corrida1"), 11, "o mesmo texto lá: já é dali que se parte");
  });

  it("a que a pessoa apagou aqui não volta com um aviso atrasado; a apagada lá sai, e o que estava marcado também", async () => {
    const c = await open();
    const page = c._page("feira01");
    c._deletePage("feira01");
    await event(c, "page", { page });
    assert.equal(c._page("feira01"), undefined);
    await event(c, "marks", { id: "corrida1", marks: { at: "2026-05-12T08:00", lines: ["x"] } });
    assert.deepEqual([...c._marksOf("corrida1")], ["x"]);
    await event(c, "marks", { id: "corrida1", marks: null });
    assert.equal(c._marksOf("corrida1").size, 0);
    await event(c, "page_deleted", { id: "corrida1" });
    assert.deepEqual([c._page("corrida1"), c._pad.page, c.toasts], [undefined, "new", ["Esta folha foi apagada em outro aparelho."]]);
  });

  it("o Wi-Fi da visita aparece no cartão da folha e sai dela", async () => {
    const c = await open();
    await event(c, "wifi", { id: "corrida1", wifi: { rede: "Visitas", senha: "1234abcd" } });
    assert.equal(c._wifiOf("corrida1").rede, "Visitas");
    await event(c, "wifi", { id: "corrida1", wifi: null });
    assert.equal(c._wifiOf("corrida1"), undefined);
  });
});

describe("um bloco mudado em outro aparelho", () => {
  it("o novo entra; o de agora que passa a ser de outra pessoa sai do Agora; o apagado, da tela", async () => {
    const c = await open();
    await event(c, "block", { block: { id: "diario", name: "Diário", order: 1, created: 9 } });
    assert.deepEqual(c._blocks().map((b) => b.name), ["Treino", "Mercado", "Diário"]);
    await event(c, "block", { block: { ...c._block("treino"), owner: "Beto" } });
    assert.equal(c._pad, null);
    c._data.app = { owners_off: true };
    c._enterView();
    assert.equal(c._pad.block, "treino", "sem o Controle por pessoa, é de todos");
    await event(c, "block_deleted", { id: "treino" });
    assert.deepEqual([c._block("treino"), c.toasts], [undefined, ["Este bloco foi apagado em outro aparelho."]]);
  });

  it("a categoria nova entra, a mudada muda, e a apagada sai também dos blocos", async () => {
    const c = await open("/categorias");
    await event(c, "category", { category: { id: "cattrab", name: "Trabalho", order: 0 } });
    assert.deepEqual(c._cats().map((x) => x.name), ["Casa", "Trabalho"], "no mesmo lugar, pela letra");
    await event(c, "category", { category: { id: "catcasa", name: "Lar", order: 4 } });
    assert.deepEqual(c._cats().map((x) => x.name), ["Trabalho", "Lar"]);
    await event(c, "category_deleted", { id: "catcasa" });
    assert.deepEqual([c._cats().length, "category" in c._block("treino")], [1, false]);
  });
});

describe("as opções e os outros módulos", () => {
  it("as opções mudadas valem na hora; a troca da IA e do CorrerIA lê de novo a IA e a voz", async () => {
    const c = await open();
    for (const name of ["_refreshAi", "_loadVoice"]) c[name] = () => c.opened.push(name);
    await event(c, "settings", { periods: { manha: "06:00" }, app: { hand: false } });
    assert.deepEqual([c._app("hand", true), c._data.periods.manha, c.opened], [false, "06:00", []]);
    await event(c, "settings", { periods: {}, app: { correria: true } });
    assert.deepEqual(c.opened, ["_refreshAi", "_loadVoice"]);
    await event(c, "settings", { periods: {}, app: { ai_off: true } });
    assert.deepEqual(c._aiEff(), { ready: false, images: false, entities: [], off: true });
    await event(c, "settings", { periods: {}, app: {} });
    assert.deepEqual([c.opened.at(-1), c._aiEff().ready], ["_loadVoice", true]);
  });

  it("o CorrerIA, o Gemini Notebook, as compras, as gravações e o InventarIA avisam o que mudou neles", async () => {
    const c = await open();
    c._data.app = { rooms_on: true, equips_on: true };
    await event(c, "correria", { ultimo: { cliente: "WhatsApp" } });
    await event(c, "notebook", { notebook: { conectado: true } });
    await event(c, "compras", { on: true });
    await event(c, "gravacoes", { lista: [] });
    assert.deepEqual([c._correria.ultimo.cliente, c._notebook.conectado, c._compras, c._recording.lista], ["WhatsApp", true, true, []]);
    await event(c, "rooms", { rooms: { comodos: [{ id: "coz", nome: "Cozinha", cor: "verde" }, { id: "sala", nome: "Sala" }], itens: [{ id: "tv1", nome: "Televisão", comodo: "sala" }, { id: "fog1", nome: "Fogão", comodo: "coz" }, { id: "x1", nome: "Escada", comodo: "sumiu" }] } });
    assert.deepEqual(c._invItems().map((i) => [i.nome, i.roomName]), [["Fogão", "Cozinha"], ["Televisão", "Sala"], ["Escada", ""]]);
    assert.deepEqual(c._equipNames({ equips: ["tv1", "saiu"] }), ["Televisão"]);
    assert.deepEqual([c._roomsOfBlock({ equips: ["tv1", "fog1"] }), c._roomsOfBlock({ rooms: ["coz"], equips: ["tv1"] })], [["sala", "coz"], ["coz"]]);
    assert.ok(c._roomColor("coz") && !c._roomColor("sala"));
    c._data.app = {};
    assert.deepEqual(c._equipNames({ equips: ["tv1"] }), []);
    for (const kind of ["correria", "notebook", "rooms"]) await event(c, kind, {});
    assert.deepEqual([c._correria.ultimo, c._notebook, c._invRooms(), c._invItems()], [null, null, [], []], "e o que saiu de lá sai daqui");
  });

  it("o que a tela liga fica guardado; sem conexão, volta como estava e diz", async () => {
    const c = await open();
    for (const name of ["_refreshAi", "_loadVoice"]) c[name] = () => c.opened.push(name);
    let reads = 0;
    c.api.rooms = async () => ({ comodos: [{ id: "coz", nome: `Cozinha ${++reads}` }] });
    await c._toggleInv("rooms_on", true);
    assert.deepEqual([c.server.store.data.app.rooms_on, c._invRooms()[0].nome, c._roomsBusy], [true, "Cozinha 1", false]);
    await c._toggleInv("rooms_on", false);
    assert.equal(c.server.store.data.app.rooms_on, undefined);
    c.api.rooms = async () => Promise.reject(offline());
    await c._refreshRooms();
    assert.equal(c._invRooms().length, 1, "os lidos antes continuam");
    await c._setAiOn(false);
    assert.deepEqual([c._aiOn(), c.opened], [false, []]);
    await c._setAiOn(true);
    assert.deepEqual([c._aiOn(), c.opened], [true, ["_refreshAi", "_loadVoice"]]);
    c.server.fails = offline();
    assert.equal(await c._saveSettings({ periods: { noite: "19:00" } }), false);
    assert.deepEqual([c._data.periods.noite, c.toasts], ["18:00", ["Não consegui salvar: Sem conexão com o MemorIA"]]);
    delete c.api.rooms;
    await c._refreshRooms();
    assert.equal(c._roomsBusy, false);
  });

  it("duas chaves mudadas em seguida sem conexão: as duas voltam, com o aviso", async () => {
    const c = await open();
    const answers = [];
    c.api.saveSettings = () => new Promise((_, no) => answers.push(() => no(offline())));
    const both = [c._saveSettings({ app: { rooms_on: true } }), c._saveSettings({ app: { hand: false }, periods: { noite: "19:00" } })];
    assert.deepEqual([c._app("rooms_on"), c._app("hand"), c._data.periods.noite], [true, false, "19:00"], "a tela muda no toque");
    answers[0]();
    assert.equal(await both[0], false);
    assert.deepEqual([c._app("rooms_on"), c._app("hand")], [undefined, false], "a primeira volta; a segunda ainda espera");
    answers[1]();
    assert.equal(await both[1], false);
    assert.deepEqual([c._app("rooms_on"), c._app("hand"), c._data.periods.noite, c.toasts.length], [undefined, undefined, "18:00", 2]);
  });
});

describe("os dados trocados e as pessoas da casa", () => {
  it("importados em outro aparelho, a tela fica com os novos, e o que faltava salvar daqui vira uma folha", async () => {
    const c = await open("/bloco/treino");
    c.ink().type(" devagar");
    const data = { ...HOUSE, blocks: [{ ...HOUSE.blocks[1], order: 0, created: 1, periods: [], times: [] }], pages: [] };
    c.server.store.replaceAll({ version: 1, ...data });
    await event(c, "reset", { data: JSON.parse(JSON.stringify(c.server.store.data)) });
    await settle();
    assert.deepEqual([c._path, c._blocks().map((b) => b.name), c._pagesOf("mercado").map((p) => p.text)], ["/blocos", ["Mercado"], ["Correr devagar"]]);
    assert.match(c.toasts.at(-1), /Os dados do MemorIA foram trocados em outro aparelho\./);
    c._path = "";
    await event(c, "reset", { data: { blocks: [], pages: [], periods: {}, app: {} } });
    assert.equal(c._pad, null);
  });

  it("quando se sabe quem está usando, o Agora vira o dessa pessoa", async () => {
    const c = await open("", { ...HOUSE, blocks: [{ id: "treino", name: "Treino", times: ["07:00"] }, { id: "mercado", name: "Mercado", times: ["07:30"], owner: "Beto" }] });
    assert.equal(c._pad.block, "treino");
    c.api.people = async () => ({ people: ["Ana", "Beto"], pessoas: [{ nome: "Beto", cor: "azul" }], person: "Beto" });
    await c._loadPeople();
    assert.deepEqual([c._me(), c._pad.block, c._whose(c._block("mercado")), !!c._personColor("Beto")], ["Beto", "mercado", "de Beto", true]);
    c.api.people = async () => Promise.reject(offline());
    await c._loadPeople();
    assert.deepEqual([c._me(), c._people.length], ["Beto", 2]);
    assert.equal(c._whose({ so: true }), "só eu vejo");
    c.api.people = async () => ({});
    await c._loadPeople();
    assert.deepEqual([c._me(), c._people.length, c._pad.block], ["", 2, "mercado"], "um login que não é de uma pessoa vê todos");
  });

  it("a cor do app é a do dia ou a escolhida", async () => {
    const c = await open();
    const today = c._accent().id;
    c._now += 86400000;
    assert.notEqual(c._accent().id, today);
    c._data.app = { accent_daily: false, accent: "verde" };
    assert.equal(c._accent().id, "verde");
    c._data.app = { accent_daily: false, accent: "sumiu" };
    assert.deepEqual([c._accent().id, c._colorOf({}).id], ["lilas", "lilas"], "a que não existe mais é a de início");
    assert.equal(c._manages(), true);
  });
});
