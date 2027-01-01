// O link que chega de fora (o painel do Home Assistant, o CorrerIA) com uma janela aberta: o que não foi salvo pergunta antes, e o link abre depois
// da resposta. Com as telas de verdade e o histórico do navegador. Uma casa inventada.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, text } from "./_lit.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";
import { OtherAppsMixin } from "../frontend/src/core/other-apps.js";

stopClock();
const HOUSE = {
  blocks: [{ id: "receitas01", name: "Receitas", periods: ["manha"] }],
  pages: [{ id: "bolofuba01", block: "receitas01", text: "Bolo de fubá" }],
};
const { _lookHaPath, _linkOpener } = OtherAppsMixin(class {}).prototype;
const asks = (c) => /Salvar as mudanças\?/.test(text(c._renderLeave()));
/** Escreve no nome do bloco, o primeiro campo da janela (sem aria-label). */
const rename = (c, value) => controls(c.dialog).find((x) => x.on.input).on.input({ target: { value } });
/** O tempo de a janela sair do histórico e o link abrir. */
const opened = async () => {
  for (let i = 0; i < 4; i++) {
    await settle();
    mock.timers.tick(30);
  }
  await settle();
};
const answer = async (c, name) => {
  click(c._renderLeave(), name); // sem esperar: o relógio parado anda no opened
  await opened();
};

/** O bloco aberto dentro do Home Assistant; c.link(endereço) é o que o painel passa. */
async function open() {
  const c = await openNotebook(HOUSE, "/bloco/receitas01");
  Object.assign(c, { _lookHaPath, _linkOpener });
  const was = { parent: window.parent, listens: window.addEventListener };
  let hears = null;
  window.parent = { postMessage() {} };
  window.addEventListener = (_, fn) => (hears = fn);
  c._lookHaPath();
  const home = window.parent;
  c.link = async (path) => {
    window.parent = home;
    hears({ source: home, data: { type: "home-assistant/properties", route: { path } } });
    window.parent = was.parent;
    await opened();
  };
  window.parent = was.parent;
  window.addEventListener = was.listens;
  return c;
}

describe("um link de fora com uma janela aberta", () => {
  it("sem nada escrito, a janela fecha e a tela abre", async () => {
    const c = await open();
    c._openBlockSheet(c._block("receitas01"));
    await c.link("/buscar");
    assert.deepEqual([c._sheet, c._path], [null, "/buscar"]);
  });

  it("com o nome mudado, pergunta; Descartar abre o link, e o Voltar sai da tela nova para o bloco", async () => {
    const c = await open();
    c._openBlockSheet(c._block("receitas01"));
    await settle();
    rename(c, "Receitas da Ana");
    await c.link("/buscar");
    assert.deepEqual([c._sheet, c._path, asks(c)], ["block", "/bloco/receitas01", true]);
    await answer(c, "Descartar");
    assert.deepEqual([c._sheet, c._path, c._block("receitas01").name], [null, "/buscar", "Receitas"]);
    history.back();
    await opened();
    assert.deepEqual([c._sheet, c._path], [null, "/bloco/receitas01"]);
  });

  it("Salvar guarda, e o link abre depois", async () => {
    const c = await open();
    c._openBlockSheet(c._block("receitas01"));
    await settle();
    rename(c, "Receitas da Ana");
    await c.link("/blocos");
    assert.equal(asks(c), true);
    await answer(c, "Salvar");
    assert.deepEqual([c._sheet, c._path, c._block("receitas01").name], [null, "/blocos", "Receitas da Ana"]);
  });

  it("o link escrito no Adicionar link, aberto de dentro do ⋯ da folha: Descartar volta para o ⋯, e o endereço de fora abre", async () => {
    const c = await open();
    c._setPad({ block: "receitas01", page: "bolofuba01" });
    await c.redraws();
    c._openPageMenu();
    await click(c.dialog, /^Adicionar link/);
    await settle();
    fire(c.dialog, "Link", "input", { target: { value: "exemplo.com.br/bolo" } });
    await c.link("/mais");
    assert.deepEqual([c._sheet, asks(c)], ["link", true]);
    await answer(c, "Descartar");
    assert.deepEqual([c._sheet, c._path], [null, "/mais"]);
  });

  it("o endereço da tela em que já se está não mexe na janela", async () => {
    const c = await open();
    await c.link("/buscar");
    c._openBlockSheet(null);
    await settle();
    rename(c, "Mercado");
    await c.link("/agora/nada");
    await c.link("/buscar");
    assert.deepEqual([c._sheet, asks(c)], ["block", false]);
  });
});
