// O Abrir do «Como faço para…?» (frontend/src/shared/abrecaminho.js, igual em todos os apps): o caminho do manual vira a tela, a aba, o cartão
// aberto e o lugar à vista; a tela que o app não tem não vira botão.
import { test } from "node:test";
import assert from "node:assert/strict";
import { novaPagina } from "./_pagina.mjs";

const p = novaPagina();
await import("../frontend/src/shared/abrecaminho.js");
const { abreCaminho } = window;

const mapa = (mais = {}) => ({
  telas: [["/listas", "Listas"], ["/config", "Configurações"]],
  abas: [["integracoes", "Integrações"], ["opcoes", "Opções"]],
  config: "/config",
  abre: () => {},
  raiz: () => document,
  fora: ".side",
  cor: "red",
  ...mais,
});

test("sabe: a tela, a aba e o que falta; null no que o app não tem", () => {
  const m = mapa();
  assert.deepEqual(abreCaminho.sabe(["Mais", "Listas"], m), { tela: "/listas", aba: "", resto: [] });
  assert.deepEqual(abreCaminho.sabe(["Mais", "configuracoes", "Opções", "Família"], m), { tela: "/config", aba: "opcoes", resto: ["Família"] });
  assert.deepEqual(abreCaminho.sabe(["Mais", "Configurações"], m), { tela: "/config", aba: "", resto: [] });
  assert.equal(abreCaminho.sabe(["Mais", "Configurações", "Pessoas"], m), null, "uma tela do Home Assistant");
  assert.equal(abreCaminho.sabe(["Mais", "Foguetes"], m), null);
  assert.equal(abreCaminho.sabe(["Mais"], m), null);
  assert.equal(abreCaminho.sabe(null, m), null);
});

test("ir: abre a tela, o cartão fechado e mostra o lugar; o menu do lado não conta", async () => {
  document.body.innerHTML = "";
  p.html(`<div><nav class="side"><b>Família</b></nav><div class="panel"><button id="cab" aria-expanded="false"><h2>Família (3)</h2></button><label id="linha" pos="0 100 300 50"><b id="vac">Vacinas</b><input type="checkbox"></label></div></div>`);
  const cab = document.querySelector("#cab"), foi = [], vistos = [], anima = [];
  cab.addEventListener("click", () => (cab.setAttribute("aria-expanded", "true"), foi.push("abriu")));
  const linha = document.querySelector("#linha");
  linha.scrollIntoView = () => vistos.push("linha");
  linha.animate = (q, o) => anima.push([q[0].outline, o.duration]);
  const el = await abreCaminho.ir(["Mais", "Configurações", "Opções", "Família", "Vacinas"], mapa({ abre: (t, a) => foi.push(`${t} ${a}`) }));
  assert.equal(el, document.querySelector("#vac"));
  assert.deepEqual(foi, ["/config opcoes", "abriu"]);
  assert.deepEqual(vistos, ["linha"]);
  assert.deepEqual(anima, [["3px solid red", 2200]]);
});

test("ir: sem achar o nome, fica na tela; sem a tela, não faz nada", async () => {
  document.body.innerHTML = "";
  const m = mapa({ espera: 80 });
  assert.equal(await abreCaminho.ir(["Mais", "Listas", "Nada disto"], m), null);
  assert.equal(await abreCaminho.ir(["Mais", "Foguetes"], m), null);
});

test("ir: «Filmes e séries» acha «Filmes e séries (TMDB)»", async () => {
  document.body.innerHTML = "";
  p.html(`<section><h3 id="t">Filmes e séries (TMDB)</h3></section>`);
  const h = document.querySelector("#t");
  for (let e = h; e; e = e.parentElement) e.scrollIntoView = () => {};
  assert.equal(await abreCaminho.ir(["Mais", "Listas", "Filmes e séries"], mapa()), h);
});

test("ir: o cartão vem antes do botão do mesmo nome; só com o botão, é ele", async () => {
  document.body.innerHTML = "";
  p.html(`<div><button id="alto"><span>Adicionar</span></button><section><h2 id="cartao">Adicionar</h2></section></div>`);
  for (const e of document.querySelectorAll("div, section, button, h2, span")) e.scrollIntoView = () => {};
  document.body.scrollIntoView = () => {};
  assert.equal(await abreCaminho.ir(["Mais", "Listas", "Adicionar"], mapa()), document.querySelector("#cartao"));
  document.querySelector("section").remove();
  assert.equal((await abreCaminho.ir(["Mais", "Listas", "Adicionar"], mapa())).closest("button"), document.querySelector("#alto"));
});
