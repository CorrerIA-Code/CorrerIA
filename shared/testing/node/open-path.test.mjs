// O Abrir do «Como faço para…?» (frontend/src/shared/open-path.js, igual em todos os apps): o caminho do manual vira a tela, a aba, o cartão
// aberto e o lugar à vista; a tela que o app não tem não vira botão.
import { test } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";

const p = newPage();
await import("../frontend/src/shared/open-path.js");
const { abreCaminho: openPath } = window;

const mapData = (more = {}) => ({
  telas: [["/listas", "Listas"], ["/config", "Configurações"]],
  abas: [["integracoes", "Integrações"], ["opcoes", "Opções"]],
  config: "/config",
  abre: () => {},
  raiz: () => document,
  fora: ".side",
  cor: "red",
  ...more,
});

test("sabe: a tela, a aba e o que falta; null no que o app não tem", () => {
  const m = mapData();
  assert.deepEqual(openPath.sabe(["Mais", "Listas"], m), { tela: "/listas", aba: "", resto: [] });
  assert.deepEqual(openPath.sabe(["Mais", "configuracoes", "Opções", "Família"], m), { tela: "/config", aba: "opcoes", resto: ["Família"] });
  assert.deepEqual(openPath.sabe(["Mais", "Configurações"], m), { tela: "/config", aba: "", resto: [] });
  assert.equal(openPath.sabe(["Mais", "Configurações", "Pessoas"], m), null, "uma tela do Home Assistant");
  assert.equal(openPath.sabe(["Mais", "Foguetes"], m), null);
  assert.equal(openPath.sabe(["Mais"], m), null);
  assert.equal(openPath.sabe(null, m), null);
});

test("ir: abre a tela, o cartão fechado e mostra o lugar; o menu do lado não conta", async () => {
  document.body.innerHTML = "";
  p.html(`<div><nav class="side"><b>Família</b></nav><div class="panel"><button id="cab" aria-expanded="false"><h2>Família (3)</h2></button><label id="linha" pos="0 100 300 50"><b id="vac">Vacinas</b><input type="checkbox"></label></div></div>`);
  const hdr = document.querySelector("#cab"), wasDone = [], seenItems = [], animates = [];
  hdr.addEventListener("click", () => (hdr.setAttribute("aria-expanded", "true"), wasDone.push("abriu")));
  const row = document.querySelector("#linha");
  row.scrollIntoView = () => seenItems.push("linha");
  row.animate = (q, o) => animates.push([q[0].outline, o.duration]);
  const el = await openPath.ir(["Mais", "Configurações", "Opções", "Família", "Vacinas"], mapData({ abre: (t, a) => wasDone.push(`${t} ${a}`) }));
  assert.equal(el, document.querySelector("#vac"));
  assert.deepEqual(wasDone, ["/config opcoes", "abriu"]);
  assert.deepEqual(seenItems, ["linha"]);
  assert.deepEqual(animates, [["3px solid red", 2200]]);
});

test("ir: sem achar o nome, fica na tela; sem a tela, não faz nada", async () => {
  document.body.innerHTML = "";
  const m = mapData({ espera: 80 });
  assert.equal(await openPath.ir(["Mais", "Listas", "Nada disto"], m), null);
  assert.equal(await openPath.ir(["Mais", "Foguetes"], m), null);
});

test("ir: «Filmes e séries» acha «Filmes e séries (TMDB)»", async () => {
  document.body.innerHTML = "";
  p.html(`<section><h3 id="t">Filmes e séries (TMDB)</h3></section>`);
  const h = document.querySelector("#t");
  for (let e = h; e; e = e.parentElement) e.scrollIntoView = () => {};
  assert.equal(await openPath.ir(["Mais", "Listas", "Filmes e séries"], mapData()), h);
});

test("ir: o cartão vem antes do botão do mesmo nome; só com o botão, é ele", async () => {
  document.body.innerHTML = "";
  p.html(`<div><button id="alto"><span>Adicionar</span></button><section><h2 id="cartao">Adicionar</h2></section></div>`);
  for (const e of document.querySelectorAll("div, section, button, h2, span")) e.scrollIntoView = () => {};
  document.body.scrollIntoView = () => {};
  assert.equal(await openPath.ir(["Mais", "Listas", "Adicionar"], mapData()), document.querySelector("#cartao"));
  document.querySelector("section").remove();
  assert.equal((await openPath.ir(["Mais", "Listas", "Adicionar"], mapData())).closest("button"), document.querySelector("#alto"));
});
