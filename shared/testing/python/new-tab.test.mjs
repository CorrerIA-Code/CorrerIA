// A tela numa aba nova pelo botão do meio do mouse (frontend/src/new-tab.js, igual em todos os apps): o endereço vem do
// painel do app na página em volta. Pela barra lateral do Home Assistant o painel é /<slug>; pelos links dos avisos, /app/<slug>:
// os dois valem.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import vm from "node:vm";

const WHERE = ["../app/www", "../app/web", "../page"].map((p) => new URL(`${p}/new-tab.js`, import.meta.url)).find((u) => existsSync(u));
const SOURCE = readFileSync(WHERE, "utf8");

// o app num quadro dentro de `paginas` (de cima para baixo: a página do Home Assistant, ...); null = outra origem
function onBoard(...pages) {
  const dialogs = pages.map((p) => {
    if (p === null) return { get location() { throw new Error("outra origem"); } };
    const u = new URL(p);
    return { location: { origin: u.origin, pathname: u.pathname } };
  });
  const win = { location: { origin: "http://casa:8123", pathname: "/api/hassio_ingress/tok/" } };
  win.top = dialogs[0] || win;
  win.parent = dialogs[dialogs.length - 1] || win;
  const openOnes = [];
  win.open = (u, target, extra) => { openOnes.push([u, target, extra]); return null; };
  vm.runInNewContext(SOURCE, { window: win });
  return { abaNova: win.abaNova, abertas: openOnes };
}

test("pela barra lateral do Home Assistant (/<slug>): o mesmo painel, com o caminho", () => {
  const { abaNova: newTab } = onBoard("http://casa:8123/a1b2c3d4_correria");
  assert.equal(newTab.endereco("/buscar"), "http://casa:8123/a1b2c3d4_correria/buscar");
  assert.equal(newTab.endereco("/"), "http://casa:8123/a1b2c3d4_correria");
  assert.equal(newTab.endereco(""), "http://casa:8123/a1b2c3d4_correria");
  assert.equal(onBoard("http://casa:8123/a1b2c3d4_correria/buscar/comodo/Sala").abaNova.endereco("mais"),
    "http://casa:8123/a1b2c3d4_correria/mais", "o caminho de agora não vai junto");
  assert.equal(onBoard("https://x.ui.nabu.casa/local_correria").abaNova.endereco("/mais"), "https://x.ui.nabu.casa/local_correria/mais");
});

test("pelo painel geral (/app/<slug>) e pelo de antes (/hassio/ingress/<slug>)", () => {
  assert.equal(onBoard("http://casa:8123/app/a1b2c3d4_correria/prazos").abaNova.endereco("/buscar"), "http://casa:8123/app/a1b2c3d4_correria/buscar");
  assert.equal(onBoard("http://casa:8123/hassio/ingress/a1b2c3d4_correria").abaNova.endereco("/buscar"), "http://casa:8123/hassio/ingress/a1b2c3d4_correria/buscar");
});

test("fora de um painel de app: nada abre", () => {
  assert.equal(onBoard().abaNova.endereco("/buscar"), null, "o app sozinho, fora do Home Assistant");
  assert.equal(onBoard("http://casa:8123/lovelace/0").abaNova.endereco("/buscar"), null, "num painel do Home Assistant");
  assert.equal(onBoard("http://casa:8123/config/dashboard").abaNova.endereco("/buscar"), null);
  assert.equal(onBoard(null).abaNova.endereco("/buscar"), null, "outra origem");
});

test("dentro de outro app (a Tela cheia do CorrerIA): não abre o outro app", () => {
  const { abaNova: newTab } = onBoard("http://casa:8123/a1b2c3d4_correria", "http://casa:8123/api/hassio_ingress/outro/");
  assert.equal(newTab.endereco("/buscar"), null);
});

test("um quadro a mais em volta (a página de cima tem o painel)", () => {
  const { abaNova: newTab } = onBoard("http://casa:8123/a1b2c3d4_correria", "http://casa:8123/");
  assert.equal(newTab.endereco("/buscar"), "http://casa:8123/a1b2c3d4_correria/buscar");
});

// os eventos: o botão do meio e o Ctrl + clique numa linha com data-caminho abrem a aba; o clique comum, não
function root() {
  const listeners = {};
  return { ouvintes: listeners, addEventListener: (kind, fn, capture) => { assert.equal(capture, true); listeners[kind] = fn; } };
}
function event(extra, path = "/buscar") {
  const row = { nodeType: 1, hasAttribute: (a) => a === "data-caminho" && path != null, getAttribute: () => path };
  const e = { button: 0, ctrlKey: false, metaKey: false, parado: false, semPadrao: false, ...extra };
  e.composedPath = () => [{ nodeType: 3 }, row, { nodeType: 1, hasAttribute: () => false }];
  e.preventDefault = () => { e.semPadrao = true; };
  e.stopPropagation = e.stopImmediatePropagation = () => { e.parado = true; };
  return e;
}

test("o botão do meio e o Ctrl + clique abrem a aba; o clique comum fica no app", () => {
  const { abaNova: newTab, abertas: openOnes } = onBoard("http://casa:8123/a1b2c3d4_correria");
  const r = root();
  newTab.ligar(r);
  newTab.ligar(r); // uma vez só
  const low = event({ button: 1 });
  r.ouvintes.mousedown(low);
  assert.ok(low.semPadrao, "sem a rolagem automática");
  const middle = event({ button: 1 });
  r.ouvintes.auxclick(middle);
  assert.deepEqual(openOnes, [["http://casa:8123/a1b2c3d4_correria/buscar", "_blank", "noopener"]]);
  assert.ok(middle.semPadrao && middle.parado);
  r.ouvintes.auxclick(event({ button: 2 }));
  const common = event({});
  r.ouvintes.click(common);
  assert.ok(!common.semPadrao && !common.parado, "o clique comum continua no app");
  const ctrl = event({ ctrlKey: true });
  r.ouvintes.click(ctrl);
  assert.ok(ctrl.semPadrao && ctrl.parado);
  r.ouvintes.click(event({ metaKey: true }, null)); // fora de uma linha: nada
  assert.equal(openOnes.length, 2);
});

test("fora do Home Assistant, o botão do meio fica com o navegador", () => {
  const { abaNova: newTab, abertas: openOnes } = onBoard();
  const r = root();
  newTab.ligar(r);
  const low = event({ button: 1 });
  r.ouvintes.mousedown(low);
  r.ouvintes.auxclick(event({ button: 1 }));
  assert.ok(!low.semPadrao);
  assert.equal(openOnes.length, 0);
});
