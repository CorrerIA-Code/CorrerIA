// A lista de apps no site do CorrerIA (frontend/src/shared/site-apps.js, igual em todos os apps): só aparece com a página do site em volta
// (window.correriaSite); a barra lateral mostra os apps que a pessoa abre, e o nome do app no alto da tela abre a lista.
import { test } from "node:test";
import assert from "node:assert/strict";
import { Root, newPage } from "./_page.mjs";

const log = new Map();
let p = newPage();
globalThis.customElements = { define: (n, c) => log.set(n, c), get: (n) => log.get(n) };
globalThis.CSSStyleSheet = class {
  replaceSync(css) {
    this.css = css;
  }
};
Root.prototype.adoptedStyleSheets = [];
Object.defineProperty(Root.prototype, "innerHTML", { set(h) { p.html(h, this); } });
await import("../frontend/src/shared/site-apps.js");
const { appsDoSite: siteApps } = window;

/** A página do app; com o site em volta, o que ele pediu fica em `foi`. */
function page(site = true) {
  p = newPage();
  const wasDone = [];
  if (site) {
    p.win.parent = { correriaSite: {
      conta: "/correria/-/conta", pessoa: "Ana <a>", atual: "resolvia",
      apps: [{ id: "correria", nome: "CorrerIA", endereco: "/correria", icone: '<svg id="raio"></svg>' }, { id: "resolvia", nome: "ResolvIA", endereco: "/correria/resolvia" }],
      abrir: (id) => wasDone.push(id), escolher: () => wasDone.push("a lista"),
    } };
  }
  const el = new (log.get("apps-do-site"))("apps-do-site");
  document.body.append(el);
  el.connectedCallback();
  return { el, foi: wasDone, r: el.shadowRoot };
}

test("dentro do Home Assistant, ou sozinho, nada aparece e o nome do app continua como era", () => {
  const { el } = page(false);
  assert.equal(el.hidden, true);
  assert.equal(el.shadowRoot, null);
  p.win.parent = { get correriaSite() { throw new Error("outra origem"); } };
  assert.equal(siteApps.site(), null);
  p.html('<p class="eyebrow"><button class="brand">ResolvIA</button></p>');
  siteApps.ligar(document);
  assert.equal(p.evento("click", document.querySelector(".brand")).defaultPrevented, false);
});

test("o que a casa tem: sem o Home Assistant, ou só com os aparelhos de lá, a tela diz os passos daqui", () => {
  const has = () => [siteApps.casa().ha, siteApps.casa().aparelhos];
  page(false);
  assert.deepEqual(has(), [true, true], "dentro do Home Assistant");
  assert.match(siteApps.casa().comoLigar, /Home Assistant/);
  assert.match(siteApps.casa().camera, /app do Home Assistant/);
  page();
  const s = p.win.parent.correriaSite;
  assert.deepEqual(has(), [true, true], "um site de antes, que não diz");
  s.base = "site";
  assert.deepEqual(has(), [false, false]);
  s.aparelhos = true;
  assert.deepEqual(has(), [false, true]);
  assert.doesNotMatch(JSON.stringify(siteApps.casa()), /Home Assistant/);
  assert.match(siteApps.casa().semCelular, /A sua conta/);
  assert.match(siteApps.casa().camera, /navegador/);
});

test("de onde vem a IA: sem o Usar com o CorrerIA, as de lá não são citadas; sem o Home Assistant, diz o que ligar", () => {
  const source = () => [true, false].map((correria) => siteApps.casa().aiSource(correria));
  page(false);
  assert.deepEqual(source(), ["Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.", "Usa a IA do Home Assistant."]);
  page();
  p.win.parent.correriaSite.base = "site";
  assert.deepEqual(source(), ["Usa o Claude, o Gemini, o ChatGPT e o OpenRouter pelo CorrerIA.", "A IA vem do CorrerIA. Ligue o Usar com o CorrerIA, aqui em Integrações."]);
});

test("no site, a barra lateral mostra os apps da pessoa; um toque abre, o Ctrl fica com o navegador", () => {
  const { el, foi: wasDone, r } = page();
  assert.equal(el.hidden, false);
  assert.deepEqual(r.querySelectorAll(".app").map((a) => [a.textContent.trim(), a.getAttribute("href"), a.getAttribute("aria-current")]), [["CorrerIA", "/correria", null], ["ResolvIA", "/correria/resolvia", "page"]]);
  assert.ok(r.querySelector("#raio"), "com a marca de cada um");
  assert.equal(r.querySelector(".account").getAttribute("href"), "/correria/-/conta");
  assert.ok(p.evento("click", r.querySelector("#raio")).defaultPrevented);
  assert.deepEqual(wasDone, ["correria"]);
  assert.equal(p.evento("click", r.querySelector(".app"), { ctrlKey: true }).defaultPrevented, false);
  p.evento("click", r.querySelector(".only")); // a barra recolhida
  p.evento("click", r.querySelector(".upper"));
  assert.deepEqual(wasDone, ["correria", "a lista"]);
  el.connectedCallback(); // a tela desenhada de novo: a mesma lista
  assert.equal(el.shadowRoot, r);
});

test("no celular, o nome do app no alto abre a lista, também o que a tela desenhar depois", async () => {
  const { foi: wasDone } = page();
  const root = p.html("<app-teste></app-teste>").attachShadow({ mode: "open" });
  p.html('<div class="tudo"><p class="eyebrow"><button class="brand brand-mark" id="a"><b>Resolv</b></button></p><button class="side-brand brand-mark" id="sidebar">ResolvIA</button></div>', root);
  let arrived = 0;
  root.querySelector(".tudo").addEventListener("click", () => arrived++);
  siteApps.ligar(root);
  siteApps.ligar(root); // uma vez só
  const name = root.querySelector("#a");
  assert.deepEqual([name.getAttribute("aria-label"), name.classList.contains("with-list")], ["Módulos", true]);
  assert.ok(p.evento("click", root.querySelector("#a b")).defaultPrevented);
  assert.deepEqual([wasDone, arrived], [["a lista"], 0], "sem ir ao Agora");
  p.evento("click", root.querySelector("#sidebar"));
  assert.deepEqual([wasDone, arrived], [["a lista"], 1], "o da barra lateral continua levando ao começo");
  p.html('<p class="eyebrow"><a class="brand-word" id="b">InventarIA</a></p>', root.querySelector(".tudo"));
  await new Promise((ok) => setTimeout(ok, 0));
  assert.ok(root.querySelector("#b").classList.contains("with-list"));
});
