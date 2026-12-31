// As opções do ⋯ da folha (frontend/src/screens/edit-page.js), com o caderno do servidor no meio: adicionar um link, limpar os marcados, copiar,
// mudar de bloco e apagar, cada uma com o Desfazer dela. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, labels, text } from "./_lit.mjs";
import { device } from "./_screen.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = {
  blocks: [{ id: "mercado", name: "Mercado", periods: ["manha"], times: ["19:00"] }, { id: "viagens", name: "Viagens" }],
  pages: [
    { id: "feira01", block: "mercado", text: "☐ Pão\n☑ Leite\n☑ Ovos", times: ["07:00"] },
    { id: "feira02", block: "mercado", text: "Outra lista" },
  ],
};
/** O Mercado aberto na folha da lista. */
async function openList(house = HOUSE) {
  const c = await openNotebook(house, "/bloco/mercado");
  c._setPad({ block: "mercado", page: "feira01" });
  await c.redraws();
  return c;
}
/** O ⋯ aberto, e um toque numa das opções. */
async function option(c, name) {
  c._openPageMenu();
  await click(c.dialog, name);
  await settle();
}
const kept = (c, id = "feira01") => c.server.store.page(id);
const type = (c, label, value) => fire(c.dialog, label, "input", { target: { value } });
const tap = async (c, name) => {
  await click(c.dialog, name);
  await settle();
};

describe("Adicionar link", () => {
  it("põe o link com o nome no fim da folha, e com o Adicionar e abrir outro os campos ficam limpos", async () => {
    const c = await openList();
    await option(c, /^Adicionar link/);
    type(c, "Link", "exemplo.com.br/bolo");
    type(c, "Nome do link", "Receita do bolo");
    await tap(c, "Adicionar e abrir outro");
    assert.deepEqual([c._sheet, c._form.url, c._form.name, c.toasts], ["link", "", "", ["Adicionado. Pode adicionar o próximo."]]);
    type(c, "Link", "https://exemplo.com.br/pao");
    await tap(c, "Adicionar");
    assert.deepEqual([c._sheet, c.toasts.at(-1)], [null, "Link adicionado"]);
    await c._flushSave("feira01");
    assert.deepEqual(kept(c).text.split("\n").slice(3), ["[Receita do bolo](https://exemplo.com.br/bolo)", "https://exemplo.com.br/pao"]);
  });

  it("de volta à janela da folha depois do Adicionar e abrir outro, ela ainda pergunta antes de fechar com mudança", async () => {
    const c = await openList();
    await option(c, /^Adicionar link/);
    type(c, "Link", "exemplo.com.br/bolo");
    await tap(c, "Adicionar e abrir outro");
    c._sheetBack();
    await settle();
    assert.deepEqual([c._sheet, c._hasChanged()], ["pagemenu", false]);
    c._setForm({ times: ["07:00", "20:00"] });
    assert.equal(c._hasChanged(), true);
  });

  it("vazio, pede o link; o que não abre, diz como é; e o Enter adiciona", async () => {
    const c = await openList();
    await option(c, /^Adicionar link/);
    await tap(c, "Adicionar");
    assert.match(text(c.dialog), /Escreva o link\./);
    type(c, "Link", "isto não é um link");
    await tap(c, "Adicionar");
    assert.match(text(c.dialog), /Esse link não abre\. Use um endereço como https:\/\/site\.com\.br/);
    type(c, "Link", "exemplo.com.br");
    assert.doesNotMatch(text(c.dialog), /não abre/);
    let stopped = 0;
    for (const label of ["Link", "Nome do link"]) fire(c.dialog, label, "keydown", { key: "a", preventDefault: () => stopped++ });
    fire(c.dialog, "Nome do link", "keydown", { key: "Enter", preventDefault: () => stopped++ });
    await settle();
    assert.deepEqual([stopped, c._sheet, c._page("feira01").text.split("\n").at(-1)], [1, null, "https://exemplo.com.br/"]);
    await option(c, /^Adicionar link/);
    type(c, "Link", "exemplo.com.br/2");
    fire(c.dialog, "Link", "keydown", { key: "Enter" });
    assert.match(c._page("feira01").text, /exemplo\.com\.br\/2$/);
  });

  it("numa folha que sumiu com a janela aberta, só fecha", async () => {
    const c = await openList();
    await option(c, /^Adicionar link/);
    type(c, "Link", "exemplo.com.br");
    c._removePage("feira01");
    await tap(c, "Adicionar");
    assert.deepEqual([c._sheet, c.toasts], [null, []]);
  });
});

describe("Limpar marcados", () => {
  it("tira os marcados; o Desfazer os traz com o que foi escrito depois", async () => {
    const c = await openList();
    await option(c, /^Limpar marcados/);
    assert.deepEqual([c._page("feira01").text, c.toasts], ["☐ Pão", ["2 itens tirados da folha"]]);
    c._putPage({ ...c._page("feira01"), text: "☐ Pão integral" });
    await c.undo();
    assert.deepEqual([c._page("feira01").text, c.toasts.at(-1)], ["☐ Pão integral\n☑ Leite\n☑ Ovos", "Itens de volta à folha"]);
    c._openPageMenu();
    c._closeSheet();
    c._clearMarked("feira02");
    assert.equal(c.toasts.length, 2, "sem nenhum marcado, nada a dizer");
  });

  it("sem mexer na folha, o Desfazer volta igual; com ela apagada no meio, diz que não deu", async () => {
    const c = await openList({ ...HOUSE, pages: [{ id: "feira01", block: "mercado", text: "☐ Pão\n☑ Leite" }] });
    await option(c, /^Limpar marcados/);
    assert.deepEqual(c.toasts, ["1 item tirado da folha"]);
    await c.undo();
    assert.equal(c._page("feira01").text, "☐ Pão\n☑ Leite");
    await option(c, /^Limpar marcados/);
    c._removePage("feira01");
    await c.undo();
    assert.equal(c.toasts.at(-1), "Não consegui desfazer. A folha mudou depois.");
  });
});

describe("Copiar texto", () => {
  it("copia a folha inteira, sem as marcas das fotos; sem poder, diz", async () => {
    const c = await openList();
    let copied = "";
    device({ clipboard: { writeText: async (t) => void (copied = t) } });
    c._putPage({ ...c._page("feira01"), text: "☐ Pão\n[Foto ab12cd3h]\nLevar a sacola" });
    await option(c, /^Copiar texto/);
    assert.deepEqual([copied, c._sheet, c.toasts], ["☐ Pão\nLevar a sacola", null, ["Texto copiado"]]);
    device({});
    await option(c, /^Copiar texto/);
    assert.equal(c.toasts.at(-1), "Não consegui copiar");
    await c._copyPage("sumiu01");
    assert.equal(c.toasts.length, 2);
  });
});

describe("mudar a folha de bloco", () => {
  it("a única folha do bloco deixa nele uma em branco", async () => {
    const c = await openList({ ...HOUSE, pages: HOUSE.pages.slice(0, 1) });
    c._openPageMenu();
    click(c.dialog, "Viagens");
    await tap(c, "Salvar");
    assert.deepEqual([c._pad, c._pagesOf("mercado")], [{ block: "mercado", page: "new" }, []]);
  });

  it("o aviso leva até ela no outro bloco", async () => {
    const c = await openList();
    c._openPageMenu();
    click(c.dialog, "Viagens");
    await tap(c, "Salvar");
    assert.deepEqual([kept(c).block, c._pad.page, c.toasts], ["viagens", "feira02", ["Folha movida para Viagens"]]);
    await c.undo();
    assert.deepEqual([c._path, c._pad], ["/bloco/viagens", { block: "viagens", page: "feira01" }]);
  });
});

describe("apagar a folha", () => {
  const asks = (c) => {
    c._openPageMenu();
    click(c.dialog, "Apagar folha");
    return text(c.dialog);
  };

  it("pergunta com o começo dela; o Desfazer a traz inteira, com o Wi-Fi da visita", async () => {
    const c = await openList({ ...HOUSE, wifi: { feira01: { rede: "Visitas", senha: "1234abcd" } } });
    assert.match(asks(c), /^Apagar esta folha\? “☐ Pão” será apagada\. .*senha/);
    await tap(c, "Apagar folha");
    assert.deepEqual([kept(c), c._pad.page, c.toasts], [undefined, "feira02", ["Folha apagada"]]);
    await c.undo();
    assert.deepEqual([kept(c).text, kept(c).times, c._pad.page], [HOUSE.pages[0].text, ["07:00"], "feira01"]);
    assert.equal(c.server.store.data.wifi.feira01.senha, "1234abcd");
  });

  it("a em branco e a que só tem o Wi-Fi têm a pergunta delas", async () => {
    const blank = { blocks: HOUSE.blocks, pages: [{ id: "feira01", block: "mercado", text: " ", times: ["07:00"] }] };
    assert.match(asks(await openList(blank)), /A folha em branco será apagada\./);
    assert.match(asks(await openList({ ...blank, wifi: { feira01: { rede: "Visitas" } } })), /A folha do Wi-Fi será apagada\./);
  });

  it("sem conexão, ela fica", async () => {
    const c = await openList();
    asks(c);
    c._online = false;
    await tap(c, "Apagar folha");
    assert.deepEqual([!!kept(c), !!c._page("feira01"), c.toasts], [true, true, ["Sem conexão: a folha não foi apagada"]]);
  });
});

describe("a janela da folha", () => {
  it("sem o último horário, o tempo do Fica no Agora sai junto", async () => {
    const c = await openList({ ...HOUSE, pages: [{ ...HOUSE.pages[0], dur: 60 }, HOUSE.pages[1]] });
    assert.equal(kept(c).dur, 60);
    c._openPageMenu();
    c._setForm({ times: [] });
    await tap(c, "Salvar");
    assert.deepEqual([kept(c).times || [], kept(c).dur || 0, c.toasts.at(-1)], [[], 0, "Folha salva"]);
  });

  it("mostra as opções que a folha tem, e o ⋯ de outra folha abre ela antes", async () => {
    const c = await openList();
    c._data.app = { view: "rolar" };
    c._openPageMenu();
    assert.match(text(c.dialog), /^Folha 1 de 2/);
    const options = () => controls(c.dialog).filter((x) => /menu-row/.test(x.attrs)).length;
    assert.equal(options(), 5);
    Object.assign(c, { hasTodo: true, hasShopping: true });
    assert.equal(options(), 7);
    await tap(c, /^O que fazer/);
    await tap(c, /^Pôr na lista de compras/);
    await tap(c, /^Versões desta folha/);
    assert.deepEqual(c.opened, [["_openMake", "feira01"], ["_openShoppingList", "feira01"], ["_openSheetVersions", "feira01"]]);
    await c._openPageMenu("feira02");
    assert.match(text(c.dialog), /^Folha 2 de 2/);
    assert.ok(!labels(c.dialog).some((x) => /^Limpar marcados/.test(x)));
    c._removePage("feira02");
    assert.equal(text(c.dialog), "Folha", "apagada em outro aparelho");
    await c._savePageMenu();
    assert.equal(c._sheet, null);
  });

  it("numa folha nova, ainda em branco, não abre; e a de um bloco arquivado diz o bloco dela", async () => {
    const c = await openList({ ...HOUSE, blocks: [{ ...HOUSE.blocks[0], archived: 5 }, HOUSE.blocks[1]] });
    c._openPageMenu();
    assert.ok(labels(c.dialog).includes("Mercado"));
    c._closeSheet();
    c._setPad({ block: "mercado", page: "new" });
    await c._openPageMenu();
    assert.equal(c._sheet, null);
  });

  it("quando o bloco abre: os períodos, os horários e as folhas com horário", async () => {
    const c = await openList();
    const parts = c._whenParts(c._block("mercado")).map((x) => [x.icon, x.label, x.time]);
    assert.deepEqual(parts, [["sunrise", "Manhã", "05:00"], ["clock", "19:00", "19:00"], ["pin", "1 folha com horário", undefined]]);
    assert.equal(c._whenParts(c._block("mercado"), false).length, 2);
    assert.deepEqual(c._whenParts({ id: "viagens", periods: ["sumiu"] }), []);
  });
});
