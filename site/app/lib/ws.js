// O lado do servidor de um WebSocket (RFC 6455), sem dependência: texto e binário, ping e fechar. O outro lado (a ligação com o Home
// Assistant) é o WebSocket que já vem no Node.
import crypto from "node:crypto";
import { EventEmitter } from "node:events";

const GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
const MAXIMO = 64 * 1024 * 1024;

/** Aceita o pedido de WebSocket; null (e o 400) quando o pedido não presta. */
export function aceitar(req, socket, head) {
  const chave = req.headers["sec-websocket-key"];
  if (String(req.headers.upgrade || "").toLowerCase() !== "websocket" || !chave || req.headers["sec-websocket-version"] !== "13") {
    socket.end("HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n");
    return null;
  }
  const aceite = crypto.createHash("sha1").update(chave + GUID).digest("base64");
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${aceite}\r\n\r\n`);
  return new Ligacao(socket, head);
}

export class Ligacao extends EventEmitter {
  constructor(socket, head) {
    super();
    this.socket = socket;
    this.buffer = head && head.length ? Buffer.from(head) : Buffer.alloc(0);
    this.partes = [];
    this.tamanho = 0;
    this.binario = false;
    this.fechada = false;
    this.sem = 0;
    socket.setNoDelay(true);
    socket.on("data", (d) => this._chegou(d));
    socket.on("close", () => this._fim());
    socket.on("error", () => this._fim());
    if (this.buffer.length) setImmediate(() => this._chegou(Buffer.alloc(0)));
    this.pulso = setInterval(() => {
      if (++this.sem > 3) {
        socket.destroy();
        return this._fim();
      }
      this._quadro(0x9, Buffer.alloc(0));
    }, 25000);
    this.pulso.unref();
  }

  _fim() {
    if (this.fechada) return;
    this.fechada = true;
    clearInterval(this.pulso);
    this.emit("fim");
  }

  _chegou(d) {
    if (this.fechada) return;
    if (d.length) this.buffer = this.buffer.length ? Buffer.concat([this.buffer, d]) : d;
    while (!this.fechada) {
      const b = this.buffer;
      if (b.length < 2) return;
      let n = b[1] & 0x7f, i = 2;
      if (n === 126) {
        if (b.length < 4) return;
        n = b.readUInt16BE(2);
        i = 4;
      } else if (n === 127) {
        if (b.length < 10) return;
        n = Number(b.readBigUInt64BE(2));
        i = 10;
      }
      if (!(b[1] & 0x80)) return this.fechar(1002); // quem chama tem de mascarar
      if (n > MAXIMO) return this.fechar(1009);
      if (b.length < i + 4 + n) return;
      const mascara = b.subarray(i, i + 4), dados = Buffer.from(b.subarray(i + 4, i + 4 + n));
      for (let k = 0; k < n; k++) dados[k] ^= mascara[k & 3];
      this.buffer = b.subarray(i + 4 + n);
      this._recebeu((b[0] & 0x80) !== 0, b[0] & 0x0f, dados);
    }
  }

  _recebeu(fim, tipo, dados) {
    this.sem = 0;
    if (tipo === 0x8) {
      this._quadro(0x8, dados.subarray(0, 2));
      this.socket.end();
      return this._fim();
    }
    if (tipo === 0x9) return this._quadro(0xa, dados);
    if (tipo > 0x2) return;
    if (tipo) this.binario = tipo === 0x2;
    this.partes.push(dados);
    this.tamanho += dados.length;
    if (this.tamanho > MAXIMO) return this.fechar(1009);
    if (!fim) return;
    const tudo = this.partes.length === 1 ? this.partes[0] : Buffer.concat(this.partes);
    this.partes = [];
    this.tamanho = 0;
    this.emit("mensagem", this.binario ? tudo : tudo.toString("utf8"));
  }

  _quadro(tipo, dados) {
    if (this.fechada || this.socket.destroyed) return;
    const n = dados.length;
    let alto;
    if (n < 126) alto = Buffer.from([0x80 | tipo, n]);
    else if (n < 65536) {
      alto = Buffer.alloc(4);
      alto[1] = 126;
      alto.writeUInt16BE(n, 2);
    } else {
      alto = Buffer.alloc(10);
      alto[1] = 127;
      alto.writeBigUInt64BE(BigInt(n), 2);
    }
    alto[0] = 0x80 | tipo;
    this.socket.write(Buffer.concat([alto, dados]));
  }

  enviar(m) {
    if (typeof m === "string") this._quadro(0x1, Buffer.from(m, "utf8"));
    else this._quadro(0x2, Buffer.from(m));
  }

  fechar(codigo = 1000) {
    if (this.fechada) return;
    const b = Buffer.alloc(2);
    b.writeUInt16BE(codigo, 0);
    this._quadro(0x8, b);
    this.socket.end();
    this._fim();
  }
}
