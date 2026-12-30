// Quem abre este app. Vir pelo Home Assistant não basta: cada pedido da tela traz quem é a pessoa (X-Remote-User-Id), e o app confere se ela pode,
// também na ligação /ws. Quem administra entra sempre. O que foi escolhido fica em /data/acesso.json, fora do backup: os logins são desta casa. Os
// outros apps leem em share/<app>/acesso.json quem pode (só o começo do sha256 de cada login), para não mostrar um caminho que a pessoa não abre.
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readRaw } from "./voice.js";

export const SO = "Só quem administra escolhe quem abre o módulo.";
export const DONT_KNOW = "Não consegui conferir quem administra. Espere um pouco e tente de novo.";
export const CANNOT = "Este módulo não está liberado para você.";
export const INGRESS = "172.30.32.2";
export const AGAIN = 20; // a lista de logins é lida de novo depois disto (s), para quem foi recusado e para a tela da escolha
export const NEWCOMER = 1; // e depois disto (s), para um login que a lista não tem: quem acabou de ser cadastrado entra logo
export const ROUTE = "/api/acesso";
const OF_HOME = "Escolha entre os logins da casa.";

export class AccessError extends Error {
  constructor(status, sentence) {
    super(sentence);
    this.status = status;
  }
}

const now = () => performance.now() / 1000;
const object = (d) => (d && typeof d === "object" && !Array.isArray(d) ? d : null);
const read = (file) => {
  try {
    return object(JSON.parse(fs.readFileSync(file, "utf8")));
  } catch {
    return null;
  }
};
const write = (file, d) => {
  fs.writeFileSync(`${file}.novo`, JSON.stringify(d));
  fs.renameSync(`${file}.novo`, file);
};

export const brand = (login) => crypto.createHash("sha256").update(String(login)).digest("hex").slice(0, 16);

/** A pessoa abre o outro app? share: a pasta share. Um app de antes não diz (sem o arquivo): sim. */
export function opens(share, app, login) {
  const d = read(path.join(share, app, "acesso.json"));
  if (!d || d.todos !== false || !Array.isArray(d.quem)) return true;
  return !!login && d.quem.includes(brand(login));
}

const html = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** A tela de quem não pode: só o nome do app e a frase, nenhum dado. */
export function page(name, sentence = CANNOT) {
  const help = sentence === CANNOT ? "Peça a quem administra para liberar, nas Opções do módulo." : "";
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark"><title>${html(name)}</title><style>
body { margin: 0; min-height: 100vh; display: grid; place-items: center; font: 400 16px/1.45 system-ui, sans-serif; background: #fff; color: #1c1c1e; }
main { max-width: 360px; padding: 24px; text-align: center; } h1 { margin: 0 0 12px; font-size: 23px; } p { margin: 0 0 8px; }
@media (prefers-color-scheme: dark) { body { background: #111; color: #f2f2f2; } }
</style></head><body><main><h1>${html(name)}</h1><p>${html(sentence)}</p><p>${html(help)}</p></main></body></html>`;
}

/**
 * nome: o da página de quem não pode. todos: como o app nasce (true, qualquer login da casa; false, só quem administra). ws(comando):
 * o Home Assistant, que devolve uma promessa com o resultado ou o erro. dev: a prévia e os testes, em que não há login.
 */
export class Access {
  constructor({ nome: name, dados: data, share, app, ws, todos: allItems = true, dev = false, maquina: machine = os.hostname() }) {
    this.nome = name;
    this.arq = path.join(data, "acesso.json");
    this.share = share;
    this.pasta = path.join(share, app);
    this.ws = ws;
    this.dev = dev;
    this.slug = String(machine).replaceAll("-", "_");
    this._lista = null;
    this._em = 0;
    this._didCheck = 0;
    this._isReading = null;
    this.ligacoes = new Set(); // as telas abertas: {ws, login, ip}
    const d = read(this.arq) || {};
    this.mexido = typeof d.todos === "boolean"; // alguém já escolheu
    this.todos = this.mexido ? d.todos : allItems || dev;
    this.quem = Array.isArray(d.quem) ? d.quem.map(String) : [];
    this.admins = Array.isArray(d.admins) ? d.admins.map(String) : []; // os últimos vistos, para o Home Assistant fora do ar
  }

  // -- os logins da casa
  /**
   * [{id, nome, admin}] dos logins ativos, com o nome da pessoa; null sem a resposta do Home Assistant. vale: a idade máxima da lista
   * guardada (s); sem ele, qualquer uma (o conferir lê de novo de tempos em tempos).
   */
  logins(isValid = Infinity) {
    if (this._lista && now() - this._em < isValid) return Promise.resolve(this._lista);
    this._isReading ||= this._read().finally(() => (this._isReading = null)); // os pedidos que chegam juntos esperam a mesma resposta
    return this._isReading;
  }

  async _read() {
    const question = async (type) => {
      try {
        return await this.ws({ type });
      } catch {
        return null;
      }
    };
    const us = await question("config/auth/list");
    if (!Array.isArray(us)) return null;
    const ps = object(await question("person/list")) || {};
    const names = new Map([...(ps.storage || []), ...(ps.config || [])].filter((p) => p.user_id && p.name).map((p) => [p.user_id, p.name]));
    const itemList = us
      .filter((u) => u && u.id && u.is_active !== false && !u.system_generated)
      .map((u) => ({ id: String(u.id), nome: String(names.get(u.id) || u.name || u.username || "Sem nome").slice(0, 60), admin: !!(u.is_owner || (u.group_ids || []).includes("system-admin")) }))
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    this._lista = itemList;
    this._em = now();
    const admins = itemList.filter((u) => u.admin).map((u) => u.id).sort();
    if (admins.join() !== this.admins.join()) {
      this.admins = admins;
      if (!this.todos) this._persist();
    }
    return itemList;
  }

  /** true, false ou, sem a resposta do Home Assistant, null. */
  async administra(login) {
    if (!login) return this.dev;
    const itemList = await this.logins();
    if (!itemList) return this.admins.includes(login) || null;
    return itemList.some((u) => u.id === login && u.admin);
  }

  /** A pessoa abre o app? true, false ou, sem dar para saber, null. */
  async pode(login) {
    if (this.todos) return true;
    login = String(login || "");
    if (login && this.quem.includes(login)) return true;
    const yes = await this.administra(login);
    if (yes !== false || !login) return yes;
    const knows = ((await this.logins()) || []).some((u) => u.id === login);
    await this.logins(knows ? AGAIN : NEWCOMER); // passou a administrar agora há pouco, ou acabou de ser cadastrado?
    return this.administra(login);
  }

  /** Um pedido da tela: null (entra) ou {status, frase}. O próprio aparelho, sem passar pelo Ingress, não tem login. */
  async barra(login, ip) {
    if (!login && String(ip).replace("::ffff:", "") !== INGRESS) return null;
    const yes = await this.pode(login);
    return yes ? null : yes === null ? { status: 503, frase: DONT_KNOW } : { status: 403, frase: CANNOT };
  }

  /** Um pedido da tela: segue() quando a pessoa pode; senão, a página só com o aviso ou, no resto, a recusa. */
  async entrar(req, res, login, headers, follows) {
    const no = await this.barra(login, req.socket.remoteAddress);
    if (!no) return follows();
    const screen = ["GET", "HEAD"].includes(req.method) && ["/", "/index.html"].includes(req.url.split("?")[0]);
    const body = screen ? page(this.nome, no.frase) : JSON.stringify({ error: no.frase, codigo: "sem_acesso" });
    req.resume(); // o que a pessoa mandou é jogado fora
    res.writeHead(no.status, { ...headers, "Content-Type": `${screen ? "text/html" : "application/json"}; charset=utf-8`, "Cache-Control": "no-store", "Content-Length": Buffer.byteLength(body) });
    res.end(req.method === "HEAD" ? undefined : body);
  }

  /** A ligação /ws de uma tela: aceita() devolve a conexão, que fecha na hora em que a pessoa perde o acesso. */
  async ligar(socket, login, isAccepted) {
    socket.on("error", () => socket.destroy()); // um erro enquanto o app pergunta não o derruba
    const ip = socket.remoteAddress;
    if (await this.barra(login, ip)) return socket.end("HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n");
    const ws = isAccepted();
    if (!ws) return;
    const l = { ws, login, ip };
    this.ligacoes.add(l);
    ws.on("close", () => this.ligacoes.delete(l));
  }

  /** Fecha as ligações de quem não abre mais; a tela ouve antes o porquê (o frontend/src/shared/access.js mostra a página com o aviso). */
  async fechar() {
    for (const l of [...this.ligacoes]) {
      const no = await this.barra(l.login, l.ip);
      if (!no || no.status !== 403) continue;
      l.ws.send(JSON.stringify({ type: "sem_acesso" }));
      l.ws.close();
    }
  }

  // -- a escolha
  /** O que a tela mostra a quem administra; aos outros, só que não administram. */
  async estado(login) {
    const itemList = await this.logins(AGAIN);
    const yes = await this.administra(login);
    if (yes === null || (yes && !itemList && !this.dev)) throw new AccessError(503, DONT_KNOW);
    if (!yes) return { administra: false };
    return { administra: true, todos: this.todos, logins: (itemList || []).map((u) => ({ ...u, pode: u.admin || this.quem.includes(u.id) })) };
  }

  /** {todos: true|false, quem: [ids]}. Só quem administra. */
  async mudar(login, body) {
    const before = await this.estado(login);
    if (!before.administra) throw new AccessError(403, SO);
    const { todos: allItems = this.todos, quem: who = this.quem } = object(body) || {};
    const has = before.logins.map((u) => u.id);
    if (typeof allItems !== "boolean" || !Array.isArray(who) || !who.every((x) => has.includes(x) || this.quem.includes(x))) throw new AccessError(400, OF_HOME);
    this.todos = allItems;
    this.quem = [...new Set(who)].filter((x) => has.includes(x));
    this.mexido = true;
    this._persist();
    await this.fechar();
    await this.painel();
    return this.estado(login);
  }

  /** GET e POST /api/acesso, o cartão Quem abre este app. */
  async rota(req, res, login, answer) {
    try {
      if (!["GET", "POST"].includes(req.method)) throw new AccessError(405, "Use GET ou POST.");
      if (req.method === "GET") return answer(res, 200, await this.estado(login));
      const body = await readRaw(req, 65536).then(JSON.parse).catch(() => {
        throw new AccessError(400, OF_HOME);
      });
      answer(res, 200, await this.mudar(login, body));
    } catch (err) {
      if (!(err instanceof AccessError)) throw err;
      answer(res, err.status, { error: err.message });
    }
  }

  _persist() {
    write(this.arq, { quem: this.quem, admins: this.admins, ...(this.mexido ? { todos: this.todos } : {}) });
    this.publish();
  }

  /** share/<app>/acesso.json, para os outros apps. Sem a pasta share, nada. */
  publish() {
    const who = this.todos ? [] : [...new Set([...this.quem, ...this.admins].map(brand))].sort();
    const newItem = { versao: 1, todos: this.todos, quem: who };
    const file = path.join(this.pasta, "acesso.json");
    try {
      if (JSON.stringify(read(file)) === JSON.stringify(newItem)) return;
      fs.mkdirSync(this.pasta, { recursive: true });
      write(file, newItem);
    } catch {
      /* sem a pasta share */
    }
  }

  /**
   * O nome do app no menu do Home Assistant: só para quem administra quando ninguém mais abre. Se ninguém mexeu num app de todos, fica
   * como está no Home Assistant.
   */
  async painel() {
    if (this.dev || !/^[a-z0-9]+_[a-z0-9_]+$/.test(this.slug) || (this.todos && !this.mexido)) return;
    const adminOnly = !this.todos && !this.quem.some((x) => !this.admins.includes(x));
    try {
      const p = ((await this.ws({ type: "get_panels" })) || {})[this.slug];
      if (p && !!p.require_admin !== adminOnly) await this.ws({ type: "frontend/update_panel", url_path: this.slug, require_admin: adminOnly || null });
    } catch {
      /* um Home Assistant de antes não esconde o nome; o app confere quem abre do mesmo jeito */
    }
  }

  /** De tempos em tempos (o laço do app chama): quem administra pode ter mudado, e o menu também. */
  async conferir(each = 600) {
    if (this._didCheck && now() - this._didCheck < each) return;
    this._didCheck = now();
    if (!this.todos) await this.logins(0);
    this.publish();
    await this.fechar();
    await this.painel();
  }
}
