// O lado da página da etiqueta de encostar: o window.CorreriaNfc que o aplicativo do Android põe em cada quadro do site (android/phone, pagina.js).
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const PAGE = fs.readFileSync(new URL("../../android/phone/src/main/assets/pagina.js", import.meta.url), "utf8");

/** Uma página com o canal do aplicativo: sent, o que ela pediu; say(d), o que ele responde. */
function page(origin = "https://casa.exemplo") {
  const sent = [], channel = [], events = {};
  const win = { origin, navigator: {}, document: { addEventListener() {} }, HTMLAnchorElement: class { click() {} }, addEventListener: (name, f) => (events[name] ||= []).push(f), console };
  win.correriaCanal = { postMessage: (t) => sent.push(JSON.parse(t)), addEventListener: (_, f) => channel.push(f) };
  win.window = win;
  vm.runInNewContext(PAGE, win);
  return { win, sent, say: (d) => channel.forEach((f) => f({ data: JSON.stringify(d) })), leave: () => events.pagehide.forEach((f) => f()) };
}

test("cada pedido recebe só a resposta dele, e a de outro pedido da página não atrapalha", async () => {
  const { win, sent, say } = page();
  const read = win.CorreriaNfc.read({ known: ["a"], replace: true }), settings = win.CorreriaNfc.openSettings();
  assert.deepEqual(sent.map(({ n, ...d }) => d), [{ fazer: "ler-etiqueta", conhece: ["a"], trocar: true }, { fazer: "ajuste-nfc" }]);
  assert.equal(new Set(sent.map((d) => d.n)).size, 2);
  say({ n: 1, codigo: "do android-app.js" });
  say({ avisa: "calou", vez: 1 });
  say({ n: sent[1].n });
  say({ n: sent[0].n, codigo: "etiqueta-de-teste-000a" });
  assert.equal((await read).codigo, "etiqueta-de-teste-000a");
  assert.equal((await settings).codigo, undefined);
});

test("sair da página no meio da leitura solta o NFC; sem leitura, não pede nada", () => {
  const { win, sent, say, leave } = page();
  leave();
  assert.deepEqual(sent, []);
  win.CorreriaNfc.read();
  leave();
  assert.deepEqual(sent.map((d) => d.fazer), ["ler-etiqueta", "parar-etiqueta"]);
  for (const { n } of [...sent]) say({ n });
  leave();
  assert.equal(sent.length, 2);
});

test("na demonstração de dentro do aplicativo, não há etiqueta de verdade", () => {
  assert.equal(page("https://appassets.androidplatform.net").win.CorreriaNfc, undefined);
});
