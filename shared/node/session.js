// Uma tela aberta (o WebSocket dela): os pedidos que chegam, a resposta de cada um e o que ela acompanha. O que cada pedido faz
// está nas rotas do app (routes/), pelo nome: {"resolvia/novidades"(id, tipo, msg) {…}}, com a sessão no this.
import { parseUrl } from "./http.js";
import { acceptUpgrade } from "./ws.js";

/** O nome de quem abriu a tela. O Ingress manda em UTF-8 e o Node lê os cabeçalhos como latin-1: «José» chegava «JosÃ©». */
export function userName(headers) {
  const name = String(headers["x-remote-user-display-name"] || headers["x-remote-user-name"] || "").trim();
  if (/[^\u0000-\u00ff]/.test(name)) return name;
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(Buffer.from(name, "latin1"));
  } catch {
    return name;
  }
}

export class SessionBase {
  /** user: quem abriu; aoConectar: quem avisa a tela que acabou de abrir (o Home Assistant fora, os dados que não abriram). */
  constructor(ws, user, onConnect = []) {
    this.ws = ws;
    this.user = user;
    this.subs = new Map(); // client subscription id -> {unsubscribe}
    this.vigias = []; // os conjuntos de quem acompanha uma coisa ({session, id}): a tela que fecha sai deles
    ws.on("message", (text) => this.onMessage(text));
    ws.on("close", () => this.dispose());
    for (const who of onConnect) who.avisar(ws);
  }

  send(obj) {
    // (a screen that closed while the AI was thinking: the socket ignores it)
    this.ws.send(JSON.stringify(obj));
  }
  result(id, result = null) {
    this.send({ id, type: "result", success: true, result });
  }
  error(id, code, message, extra) {
    this.send({ id, type: "result", success: false, error: { code, message, ...(extra || {}) } });
  }
  event(id, event) {
    this.send({ id, type: "event", event });
  }

  async onMessage(text) {
    let msg;
    try {
      msg = JSON.parse(text);
    } catch {
      return;
    }
    const { id, type } = msg || {};
    if (!Number.isInteger(id)) return;
    try {
      await this.pedido(() => this.handle(id, type, msg));
    } catch (err) {
      this.falhou(id, type, err);
    }
  }
  /** Como o app faz um pedido da tela (o tempo do Home Assistant conta por ele). */
  pedido(fn) {
    return fn();
  }

  /** A rota de um pedido; o que não existe: unknown(id, tipo). */
  async handle(id, type, msg) {
    const no = await this.recusa(type, msg);
    if (no) return this.error(id, no.code, no.message);
    const route = typeof type === "string" && Object.hasOwn(this.rotas, type) ? this.rotas[type] : null;
    return route ? route.call(this, id, type, msg) : this.unknown(id, type);
  }
  /** Before anything else, also before the copy that restoring and erasing keep: who may not ask for it. */
  async recusa() {
    return null;
  }
  unknown(id, type) {
    this.error(id, "unknown_command", `Comando desconhecido: ${type}`);
  }

  watch(set, id) {
    const w = { session: this, id };
    set.add(w);
    this.subs.set(id, { unsubscribe: () => set.delete(w) });
    return w;
  }

  dispose() {
    for (const [, sub] of this.subs) sub.unsubscribe();
    this.subs.clear();
    for (const set of this.vigias) for (const w of set) if (w.session === this) set.delete(w);
  }
}

/** As telas que chegam no /ws: só as do ingress (permitido(req)) e de quem pode abrir o app (access.js). nova(ws, req): a sessão. */
export function listenScreens(server, { permitido: isAllowed, acesso: access, usuarioDe: accountOf, log, nova: newOne }) {
  server.on("upgrade", (req, socket, head) => {
    const url = parseUrl(req.url);
    if (!url || !isAllowed(req) || url.pathname !== "/ws") {
      socket.end("HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n");
      return;
    }
    access.ligar(socket, accountOf(req.headers), () => {
      const ws = acceptUpgrade(req, socket, head);
      if (ws) newOne(ws, req);
      return ws;
    }).catch((err) => (socket.destroy(), log.warn(`Tela: ${err.message}`)));
  });
}
