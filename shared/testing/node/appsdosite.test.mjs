// A lista de apps no site do CorrerIA (frontend/src/shared/appsdosite.js, igual em todos os apps): só aparece com a página do site em volta
// (window.correriaSite); a barra lateral mostra os apps que a pessoa abre, e o nome do app no alto da tela abre a lista.
import { test } from "node:test";
import assert from "node:assert/strict";
import { Raiz, novaPagina } from "./_pagina.mjs";

const registro = new Map();
let p = novaPagina();
globalThis.customElements = { define: (n, c) => registro.set(n, c), get: (n) => registro.get(n) };
globalThis.CSSStyleSheet = class {
  replaceSync(css) {
    this.css = css;
  }
};
Raiz.prototype.adoptedStyleSheets = [];
Object.defineProperty(Raiz.prototype, "innerHTML", { set(h) { p.html(h, this); } });
await import("../frontend/src/shared/appsdosite.js");
const { appsDoSite } = window;

/** A página do app; com o site em volta, o que ele pediu fica em `foi`. */
function pagina(site = true) {
  p = novaPagina();
  const foi = [];
  if (site) {
    p.win.parent = { correriaSite: {
      conta: "/correria/-/conta", pessoa: "Ana <a>", atual: "resolvia",
      apps: [{ id: "correria", nome: "CorrerIA", endereco: "/correria", icone: '<svg id="raio"></svg>' }, { id: "resolvia", nome: "ResolvIA", endereco: "/correria/resolvia" }],
      abrir: (id) => foi.push(id), escolher: () => foi.push("a lista"),
    } };
  }
  const el = new (registro.get("apps-do-site"))("apps-do-site");
  document.body.append(el);
  el.connectedCallback();
  return { el, foi, r: el.shadowRoot };
}

test("dentro do Home Assistant, ou sozinho, nada aparece e o nome do app continua como era", () => {
  const { el } = pagina(false);
  assert.equal(el.hidden, true);
  assert.equal(el.shadowRoot, null);
  p.win.parent = { get correriaSite() { throw new Error("outra origem"); } };
  assert.equal(appsDoSite.site(), null);
  p.html('<p class="eyebrow"><button class="brand">ResolvIA</button></p>');
  appsDoSite.ligar(document);
  assert.equal(p.evento("click", document.querySelector(".brand")).defaultPrevented, false);
});

test("o que a casa tem: sem o Home Assistant, ou só com os aparelhos de lá, a tela diz os passos daqui", () => {
  const tem = () => [appsDoSite.casa().ha, appsDoSite.casa().aparelhos];
  pagina(false);
  assert.deepEqual(tem(), [true, true], "dentro do Home Assistant");
  assert.match(appsDoSite.casa().comoLigar, /Home Assistant/);
  assert.match(appsDoSite.casa().camera, /app do Home Assistant/);
  pagina();
  const s = p.win.parent.correriaSite;
  assert.deepEqual(tem(), [true, true], "um site de antes, que não diz");
  s.base = "site";
  assert.deepEqual(tem(), [false, false]);
  s.aparelhos = true;
  assert.deepEqual(tem(), [false, true]);
  assert.doesNotMatch(JSON.stringify(appsDoSite.casa()), /Home Assistant/);
  assert.match(appsDoSite.casa().semCelular, /A sua conta/);
  assert.match(appsDoSite.casa().camera, /navegador/);
});

test("no site, a barra lateral mostra os apps da pessoa; um toque abre, o Ctrl fica com o navegador", () => {
  const { el, foi, r } = pagina();
  assert.equal(el.hidden, false);
  assert.deepEqual(r.querySelectorAll(".app").map((a) => [a.textContent.trim(), a.getAttribute("href"), a.getAttribute("aria-current")]), [["CorrerIA", "/correria", null], ["ResolvIA", "/correria/resolvia", "page"]]);
  assert.ok(r.querySelector("#raio"), "com a marca de cada um");
  assert.equal(r.querySelector(".conta").getAttribute("href"), "/correria/-/conta");
  assert.ok(p.evento("click", r.querySelector("#raio")).defaultPrevented);
  assert.deepEqual(foi, ["correria"]);
  assert.equal(p.evento("click", r.querySelector(".app"), { ctrlKey: true }).defaultPrevented, false);
  p.evento("click", r.querySelector(".so")); // a barra recolhida
  p.evento("click", r.querySelector(".alto"));
  assert.deepEqual(foi, ["correria", "a lista"]);
  el.connectedCallback(); // a tela desenhada de novo: a mesma lista
  assert.equal(el.shadowRoot, r);
});

test("no celular, o nome do app no alto abre a lista, também o que a tela desenhar depois", async () => {
  const { foi } = pagina();
  const raiz = p.html("<app-teste></app-teste>").attachShadow({ mode: "open" });
  p.html('<div class="tudo"><p class="eyebrow"><button class="brand marca" id="a"><b>Resolv</b></button></p><button class="side-brand marca" id="lado">ResolvIA</button></div>', raiz);
  let chegou = 0;
  raiz.querySelector(".tudo").addEventListener("click", () => chegou++);
  appsDoSite.ligar(raiz);
  appsDoSite.ligar(raiz); // uma vez só
  const nome = raiz.querySelector("#a");
  assert.deepEqual([nome.getAttribute("aria-label"), nome.classList.contains("com-lista")], ["Módulos", true]);
  assert.ok(p.evento("click", raiz.querySelector("#a b")).defaultPrevented);
  assert.deepEqual([foi, chegou], [["a lista"], 0], "sem ir ao Agora");
  p.evento("click", raiz.querySelector("#lado"));
  assert.deepEqual([foi, chegou], [["a lista"], 1], "o da barra lateral continua levando ao começo");
  p.html('<p class="eyebrow"><a class="brand-word" id="b">InventarIA</a></p>', raiz.querySelector(".tudo"));
  await new Promise((ok) => setTimeout(ok, 0));
  assert.ok(raiz.querySelector("#b").classList.contains("com-lista"));
});
