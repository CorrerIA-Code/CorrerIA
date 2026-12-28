// A ligação (WebSocket) do lado do servidor, quadro por quadro: os três tamanhos, os pedaços, o que não presta e quem parou de responder.
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import http from "node:http";
import { test } from "node:test";
import { Ligacao, aceitar } from "../app/lib/ws.js";

/** Um quadro como o navegador manda: mascarado, a não ser que se peça o contrário. */
function quadro(tipo, dados, { fim = true, mascara = Buffer.from([1, 2, 3, 4]), tamanho = Buffer.byteLength(dados) } = {}) {
  const corpo = Buffer.from(dados), alto = [(fim ? 0x80 : 0) | tipo], m = mascara ? 0x80 : 0;
  let resto = Buffer.alloc(0);
  if (tamanho < 126) alto.push(m | tamanho);
  else if (tamanho < 65536) (resto = Buffer.alloc(2)).writeUInt16BE(tamanho), alto.push(m | 126);
  else (resto = Buffer.alloc(8)).writeBigUInt64BE(BigInt(tamanho)), alto.push(m | 127);
  return Buffer.concat([Buffer.from(alto), resto, mascara || Buffer.alloc(0), mascara ? corpo.map((b, i) => b ^ mascara[i & 3]) : corpo]);
}

/** Um fio de mentira: o que o servidor escreveu fica em `saiu`. */
function fio(head) {
  const s = new EventEmitter();
  Object.assign(s, { saiu: [], destroyed: false, acabou: false, setNoDelay() {}, write: (b) => s.saiu.push(b), end: () => (s.acabou = true), destroy: () => (s.destroyed = true) });
  const l = new Ligacao(s, head), veio = [];
  l.on("mensagem", (m) => veio.push(m));
  l.on("fim", () => veio.push("FIM"));
  return { s, l, veio, manda: (...x) => s.emit("data", quadro(...x)), codigo: () => (s.saiu.at(-1)[0] === 0x88 ? s.saiu.at(-1).readUInt16BE(2) : 0) };
}

test("uma mensagem de cada tamanho vai e volta igual, por um navegador de verdade", async (t) => {
  const srv = http.createServer();
  srv.on("upgrade", (req, socket, head) => {
    const l = aceitar(req, socket, head);
    if (l) l.on("mensagem", (m) => l.enviar(m));
  });
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  const w = new WebSocket(`ws://127.0.0.1:${srv.address().port}`), veio = [];
  t.after(() => (w.close(), srv.close(), srv.closeAllConnections()));
  w.binaryType = "arraybuffer";
  w.addEventListener("message", (e) => veio.push(e.data));
  await new Promise((ok) => w.addEventListener("open", ok));
  const textos = ["", "olá", "a".repeat(125), "ç".repeat(100), "b".repeat(65535), "é".repeat(50000)];
  for (const x of textos) w.send(x);
  w.send(new Uint8Array([0, 255, 7]));
  while (veio.length <= textos.length) await new Promise((ok) => setTimeout(ok, 5));
  assert.deepEqual(veio.slice(0, -1), textos);
  assert.deepEqual([...new Uint8Array(veio.at(-1))], [0, 255, 7], "o que é binário volta binário");
});

test("o que chega em pedaços se junta, e o ping no meio é respondido", async () => {
  const { s, veio, manda } = fio();
  manda(1, "bom ", { fim: false });
  manda(9, "vivo?");
  manda(0, "dia");
  assert.deepEqual([veio, s.saiu.at(-1)], [["bom dia"], Buffer.concat([Buffer.from([0x8a, 5]), Buffer.from("vivo?")])]);
  // o alto de um quadro que chega byte a byte espera o resto
  for (const x of ["c".repeat(300), "d".repeat(66000)]) for (const b of [quadro(1, x)]) {
    for (let i = 0; i < 14; i++) s.emit("data", b.subarray(i, i + 1));
    s.emit("data", b.subarray(14));
    assert.equal(veio.at(-1), x);
  }
  manda(3, "um tipo que não existe");
  assert.equal(veio.length, 3);
});

test("o que o navegador mandou junto com o pedido não se perde", async () => {
  const { veio } = fio(quadro(1, "primeira"));
  await new Promise((ok) => setImmediate(ok));
  assert.deepEqual(veio, ["primeira"]);
});

test("sem a máscara ou grande demais, a ligação fecha dizendo por quê", () => {
  const a = fio(), b = fio(), c = fio();
  a.manda(1, "oi", { mascara: null });
  assert.deepEqual([a.codigo(), a.s.acabou, a.veio], [1002, true, ["FIM"]]);
  b.manda(1, "", { tamanho: 65 * 1024 * 1024 });
  assert.equal(b.codigo(), 1009);
  // em pedaços, vale a soma
  c.l.tamanho = 64 * 1024 * 1024;
  c.manda(1, "x", { fim: false });
  assert.equal(c.codigo(), 1009);
  const antes = c.s.saiu.length;
  c.manda(1, "depois");
  c.l.enviar("nada");
  c.l.fechar();
  assert.deepEqual([c.veio, c.s.saiu.length], [["FIM"], antes], "fechada, nada mais entra nem sai");
});

test("quem fecha recebe o mesmo código de volta", () => {
  const { s, veio, manda } = fio();
  manda(8, Buffer.from([0x03, 0xe8, 65]));
  assert.deepEqual([s.saiu.at(-1), s.acabou, veio], [Buffer.from([0x88, 2, 0x03, 0xe8]), true, ["FIM"]]);
});

test("quem parou de responder é desligado, e quem responde fica", (t) => {
  t.mock.timers.enable({ apis: ["setInterval"] });
  const some = fio(), fica = fio();
  for (let i = 0; i < 6; i++) {
    t.mock.timers.tick(25000);
    fica.manda(10, "");
  }
  assert.deepEqual([some.s.destroyed, some.veio, some.s.saiu.length], [true, ["FIM"], 3]);
  assert.deepEqual([fica.s.destroyed, fica.veio], [false, []]);
  fica.s.emit("error", new Error("caiu"));
  fica.s.emit("close");
  assert.deepEqual(fica.veio, ["FIM"], "acaba uma vez só");
});

test("um pedido que não é de WebSocket não passa", () => {
  for (const headers of [{}, { upgrade: "h2c", "sec-websocket-key": "x", "sec-websocket-version": "13" }, { upgrade: "websocket", "sec-websocket-version": "13" }, { upgrade: "websocket", "sec-websocket-key": "x", "sec-websocket-version": "8" }]) {
    let disse = "";
    assert.equal(aceitar({ headers }, { end: (x) => (disse = x) }), null);
    assert.match(disse, /^HTTP\/1\.1 400 /);
  }
});
