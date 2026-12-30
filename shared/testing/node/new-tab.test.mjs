// A tela numa aba nova pelo botão do meio do mouse (frontend/src/shared/new-tab.js, igual em todos os apps): o endereço vem do
// painel do app na página em volta. Pela barra lateral do Home Assistant o painel é /<slug>; pelos links dos avisos, /app/<slug>:
// os dois valem.
// O arquivo roda pelo import, numa página de mentira (tests/_page.mjs), para a cobertura contar (o vm não conta).
import { test } from "node:test";
import assert from "node:assert/strict";
import { newPage, Event } from "./_page.mjs";

newPage();
await import("../frontend/src/shared/new-tab.js");
const { abaNova: newTab } = window;

// o app num quadro dentro de `paginas` (de cima para baixo: a página do Home Assistant, ...); null = outra origem
function onBoard(...pages) {
  const p = newPage();
  const dialogs = pages.map((u) => {
    if (u === null) return { get location() { throw new Error("outra origem"); } };
    const url = new URL(u);
    return { location: { origin: url.origin, pathname: url.pathname } };
  });
  p.win.location = { origin: "http://casa:8123", pathname: "/api/hassio_ingress/tok/" };
  p.win.top = dialogs[0] || p.win;
  p.win.parent = dialogs[dialogs.length - 1] || p.win;
  return p;
}
const address = (...pages) => (path) => (onBoard(...pages), newTab.endereco(path));

test("pela barra lateral do Home Assistant (/<slug>): o mesmo painel, com o caminho", () => {
  onBoard("http://casa:8123/a1b2c3d4_app");
  assert.equal(newTab.endereco("/buscar"), "http://casa:8123/a1b2c3d4_app/buscar");
  assert.equal(newTab.endereco("/"), "http://casa:8123/a1b2c3d4_app");
  assert.equal(newTab.endereco(""), "http://casa:8123/a1b2c3d4_app");
  assert.equal(newTab.endereco(" mais "), "http://casa:8123/a1b2c3d4_app/mais", "sem a barra, ela vem");
  assert.equal(address("http://casa:8123/a1b2c3d4_app/buscar/comodo/Sala")("mais"), "http://casa:8123/a1b2c3d4_app/mais", "o caminho de agora não vai junto");
  assert.equal(address("https://x.ui.nabu.casa/local_app")("/mais"), "https://x.ui.nabu.casa/local_app/mais");
});

test("pelo painel geral (/app/<slug>) e pelo de antes (/hassio/ingress/<slug>)", () => {
  assert.equal(address("http://casa:8123/app/a1b2c3d4_app/prazos")("/buscar"), "http://casa:8123/app/a1b2c3d4_app/buscar");
  assert.equal(address("http://casa:8123/hassio/ingress/a1b2c3d4_app")("/buscar"), "http://casa:8123/hassio/ingress/a1b2c3d4_app/buscar");
});

test("fora de um painel de app: nada abre", () => {
  assert.equal(address()("/buscar"), null, "o app sozinho, fora do Home Assistant");
  assert.equal(address("http://casa:8123/lovelace/0")("/buscar"), null, "num painel do Home Assistant");
  assert.equal(address("http://casa:8123/config/dashboard")("/buscar"), null);
  assert.equal(address(null)("/buscar"), null, "outra origem");
});

test("dentro de outro app (a Tela cheia do CorrerIA): não abre o outro app", () => {
  assert.equal(address("http://casa:8123/a1b2c3d4_correria", "http://casa:8123/api/hassio_ingress/outro/")("/buscar"), null);
});

test("um quadro a mais em volta (a página de cima tem o painel); a de cima de outra origem", () => {
  assert.equal(address("http://casa:8123/a1b2c3d4_app", "http://casa:8123/")("/buscar"), "http://casa:8123/a1b2c3d4_app/buscar");
  assert.equal(address(null, "http://casa:8123/a1b2c3d4_app")("/buscar"), "http://casa:8123/a1b2c3d4_app/buscar");
});

test("a janela em volta que nem deixa olhar (o parent e o top de outra origem): nada abre", () => {
  const p = newPage();
  for (const k of ["parent", "top"]) Object.defineProperty(p.win, k, { get() { throw new Error("outra origem"); } });
  assert.equal(newTab.endereco("/buscar"), null);
});

// os eventos, numa barra lateral dentro do Shadow DOM do app
function bar(...pages) {
  const p = onBoard(...pages);
  const host = p.html("<app-teste></app-teste>");
  const root = host.attachShadow({ mode: "open" });
  p.html('<nav class="lateral"><button id="buscar" data-caminho="/buscar"><span id="nome">Buscar</span></button><button id="agora">Agora</button></nav>', root);
  return { p, raiz: root, $: (s) => root.querySelector(s) };
}

test("o botão do meio e o Ctrl + clique abrem a aba; o clique comum fica no app", () => {
  const { p, raiz: root, $ } = bar("http://casa:8123/a1b2c3d4_app");
  newTab.ligar(root);
  newTab.ligar(root); // uma vez só
  const low = p.evento("mousedown", $("#nome"), { button: 1 });
  assert.ok(low.defaultPrevented, "sem a rolagem automática");
  const middle = p.evento("auxclick", $("#nome"), { button: 1 });
  assert.deepEqual(p.win.abertas, [["http://casa:8123/a1b2c3d4_app/buscar", "_blank", "noopener"]]);
  assert.ok(middle.defaultPrevented && middle._stopped);
  p.evento("auxclick", $("#nome"), { button: 2 });
  assert.equal(p.evento("mousedown", $("#nome"), { button: 0 }).defaultPrevented, false);
  const common = p.evento("click", $("#nome"), { button: 0 });
  assert.ok(!common.defaultPrevented && !common._stopped, "o clique comum continua no app");
  const ctrl = p.evento("click", $("#buscar"), { button: 0, ctrlKey: true });
  assert.ok(ctrl.defaultPrevented && ctrl._parouJa, "nem o app vê o clique");
  p.evento("click", $("#agora"), { button: 0, metaKey: true }); // fora de uma linha com caminho: nada
  p.evento("click", $("#buscar"), { button: 1, ctrlKey: true });
  assert.equal(p.win.abertas.length, 2);
  const stale = new Event("auxclick", { bubbles: true, composed: true, button: 1 });
  stale.composedPath = undefined; // um navegador sem o composedPath: nada
  $("#nome").dispatchEvent(stale);
  assert.equal(p.win.abertas.length, 2);
});

test("fora do Home Assistant, o botão do meio fica com o navegador; sem raiz, o documento", () => {
  const { p, $ } = bar();
  newTab.ligar();
  const low = p.evento("mousedown", $("#nome"), { button: 1 });
  const middle = p.evento("auxclick", $("#nome"), { button: 1 });
  assert.ok(!low.defaultPrevented && !middle.defaultPrevented);
  assert.equal(p.win.abertas.length, 0);
  assert.equal(p.doc.__abaNova, true, "ligado no documento");
});
