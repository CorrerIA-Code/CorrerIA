// O lado do servidor de um WebSocket (RFC 6455), sem dependência: texto e binário, ping e fechar. O outro lado (a ligação com o Home
// Assistant) é o WebSocket que já vem no Node.
import crypto from "node:crypto";
import { EventEmitter } from "node:events";

const GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
const MAXIMUM = 64 * 1024 * 1024;

/** Aceita o pedido de WebSocket; null (e o 400) quando o pedido não presta. */
export function accept(req, socket, head) {
  const key = req.headers["sec-websocket-key"];
  if (String(req.headers.upgrade || "").toLowerCase() !== "websocket" || !key || req.headers["sec-websocket-version"] !== "13") {
    socket.end("HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n");
    return null;
  }
  const acceptance = crypto.createHash("sha1").update(key + GUID).digest("base64");
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${acceptance}\r\n\r\n`);
  return new Connection(socket, head);
}

export class Connection extends EventEmitter {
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
    socket.on("close", () => this._end());
    socket.on("error", () => this._end());
    if (this.buffer.length) setImmediate(() => this._chegou(Buffer.alloc(0)));
    this.pulso = setInterval(() => {
      if (++this.sem > 3) {
        socket.destroy();
        return this._end();
      }
      this._board(0x9, Buffer.alloc(0));
    }, 25000);
    this.pulso.unref();
  }

  _end() {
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
      if (n > MAXIMUM) return this.fechar(1009);
      if (b.length < i + 4 + n) return;
      const mask = b.subarray(i, i + 4), data = Buffer.from(b.subarray(i + 4, i + 4 + n));
      for (let k = 0; k < n; k++) data[k] ^= mask[k & 3];
      this.buffer = b.subarray(i + 4 + n);
      this._received((b[0] & 0x80) !== 0, b[0] & 0x0f, data);
    }
  }

  _received(end, kind, data) {
    this.sem = 0;
    if (kind === 0x8) {
      this._board(0x8, data.subarray(0, 2));
      this.socket.end();
      return this._end();
    }
    if (kind === 0x9) return this._board(0xa, data);
    if (kind > 0x2) return;
    if (kind) this.binario = kind === 0x2;
    this.partes.push(data);
    this.tamanho += data.length;
    if (this.tamanho > MAXIMUM) return this.fechar(1009);
    if (!end) return;
    const everything = this.partes.length === 1 ? this.partes[0] : Buffer.concat(this.partes);
    this.partes = [];
    this.tamanho = 0;
    this.emit("mensagem", this.binario ? everything : everything.toString("utf8"));
  }

  _board(kind, data) {
    if (this.fechada || this.socket.destroyed) return;
    const n = data.length;
    let topEdge;
    if (n < 126) topEdge = Buffer.from([0x80 | kind, n]);
    else if (n < 65536) {
      topEdge = Buffer.alloc(4);
      topEdge[1] = 126;
      topEdge.writeUInt16BE(n, 2);
    } else {
      topEdge = Buffer.alloc(10);
      topEdge[1] = 127;
      topEdge.writeBigUInt64BE(BigInt(n), 2);
    }
    topEdge[0] = 0x80 | kind;
    this.socket.write(Buffer.concat([topEdge, data]));
  }

  enviar(m) {
    if (typeof m === "string") this._board(0x1, Buffer.from(m, "utf8"));
    else this._board(0x2, Buffer.from(m));
  }

  fechar(code = 1000) {
    if (this.fechada) return;
    const b = Buffer.alloc(2);
    b.writeUInt16BE(code, 0);
    this._board(0x8, b);
    this.socket.end();
    this._end();
  }
}
