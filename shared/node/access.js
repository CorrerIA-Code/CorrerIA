// Quem abre este app. Vir pelo Home Assistant não basta: cada pedido da tela traz quem é a pessoa (X-Remote-User-Id), e o app confere se ela pode,
// também na ligação /ws. Quem administra entra sempre. O que foi escolhido fica em /data/acesso.json, fora do backup: os logins são desta casa. Os
// outros apps leem em share/<app>/acesso.json quem pode (só o começo do sha256 de cada login), para não mostrar um caminho que a pessoa não abre.
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readRaw } from "./voice.js";

export const SO = "Só quem administra escolhe quem abre o módulo.";
export const NAO_SEI = "Não consegui conferir quem administra. Espere um pouco e tente de novo.";
export const NAO_PODE = "Este módulo não está liberado para você.";
export const INGRESS = "172.30.32.2";
export const DE_NOVO = 20; // a lista de logins é lida de novo depois disto (s), para quem foi recusado e para a tela da escolha
export const NOVATO = 1; // e depois disto (s), para um login que a lista não tem: quem acabou de ser cadastrado entra logo
export const ROTA = "/api/acesso";
const DA_CASA = "Escolha entre os logins da casa.";

export class ErroAcesso extends Error {
  constructor(status, frase) {
    super(frase);
    this.status = status;
  }
}

const agora = () => performance.now() / 1000;
const objeto = (d) => (d && typeof d === "object" && !Array.isArray(d) ? d : null);
const ler = (arq) => {
  try {
    return objeto(JSON.parse(fs.readFileSync(arq, "utf8")));
  } catch {
    return null;
  }
};
const gravar = (arq, d) => {
  fs.writeFileSync(`${arq}.novo`, JSON.stringify(d));
  fs.renameSync(`${arq}.novo`, arq);
};

export const marca = (login) => crypto.createHash("sha256").update(String(login)).digest("hex").slice(0, 16);

/** A pessoa abre o outro app? share: a pasta share. Um app de antes não diz (sem o arquivo): sim. */
export function abre(share, app, login) {
  const d = ler(path.join(share, app, "acesso.json"));
  if (!d || d.todos !== false || !Array.isArray(d.quem)) return true;
  return !!login && d.quem.includes(marca(login));
}

const html = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** A tela de quem não pode: só o nome do app e a frase, nenhum dado. */
export function pagina(nome, frase = NAO_PODE) {
  const ajuda = frase === NAO_PODE ? "Peça a quem administra para liberar, nas Opções do módulo." : "";
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark"><title>${html(nome)}</title><style>
body { margin: 0; min-height: 100vh; display: grid; place-items: center; font: 400 16px/1.45 system-ui, sans-serif; background: #fff; color: #1c1c1e; }
main { max-width: 360px; padding: 24px; text-align: center; } h1 { margin: 0 0 12px; font-size: 23px; } p { margin: 0 0 8px; }
@media (prefers-color-scheme: dark) { body { background: #111; color: #f2f2f2; } }
</style></head><body><main><h1>${html(nome)}</h1><p>${html(frase)}</p><p>${html(ajuda)}</p></main></body></html>`;
}

/**
 * nome: o da página de quem não pode. todos: como o app nasce (true, qualquer login da casa; false, só quem administra). ws(comando):
 * o Home Assistant, que devolve uma promessa com o resultado ou o erro. dev: a prévia e os testes, em que não há login.
 */
export class Acesso {
  constructor({ nome, dados, share, app, ws, todos = true, dev = false, maquina = os.hostname() }) {
    this.nome = nome;
    this.arq = path.join(dados, "acesso.json");
    this.share = share;
    this.pasta = path.join(share, app);
    this.ws = ws;
    this.dev = dev;
    this.slug = String(maquina).replaceAll("-", "_");
    this._lista = null;
    this._em = 0;
    this._conferiu = 0;
    this._lendo = null;
    this.ligacoes = new Set(); // as telas abertas: {ws, login, ip}
    const d = ler(this.arq) || {};
    this.mexido = typeof d.todos === "boolean"; // alguém já escolheu
    this.todos = this.mexido ? d.todos : todos || dev;
    this.quem = Array.isArray(d.quem) ? d.quem.map(String) : [];
    this.admins = Array.isArray(d.admins) ? d.admins.map(String) : []; // os últimos vistos, para o Home Assistant fora do ar
  }

  // -- os logins da casa
  /**
   * [{id, nome, admin}] dos logins ativos, com o nome da pessoa; null sem a resposta do Home Assistant. vale: a idade máxima da lista
   * guardada (s); sem ele, qualquer uma (o conferir lê de novo de tempos em tempos).
   */
  logins(vale = Infinity) {
    if (this._lista && agora() - this._em < vale) return Promise.resolve(this._lista);
    this._lendo ||= this._ler().finally(() => (this._lendo = null)); // os pedidos que chegam juntos esperam a mesma resposta
    return this._lendo;
  }

  async _ler() {
    const pergunta = async (type) => {
      try {
        return await this.ws({ type });
      } catch {
        return null;
      }
    };
    const us = await pergunta("config/auth/list");
    if (!Array.isArray(us)) return null;
    const ps = objeto(await pergunta("person/list")) || {};
    const nomes = new Map([...(ps.storage || []), ...(ps.config || [])].filter((p) => p.user_id && p.name).map((p) => [p.user_id, p.name]));
    const lista = us
      .filter((u) => u && u.id && u.is_active !== false && !u.system_generated)
      .map((u) => ({ id: String(u.id), nome: String(nomes.get(u.id) || u.name || u.username || "Sem nome").slice(0, 60), admin: !!(u.is_owner || (u.group_ids || []).includes("system-admin")) }))
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    this._lista = lista;
    this._em = agora();
    const admins = lista.filter((u) => u.admin).map((u) => u.id).sort();
    if (admins.join() !== this.admins.join()) {
      this.admins = admins;
      if (!this.todos) this._gravar();
    }
    return lista;
  }

  /** true, false ou, sem a resposta do Home Assistant, null. */
  async administra(login) {
    if (!login) return this.dev;
    const lista = await this.logins();
    if (!lista) return this.admins.includes(login) || null;
    return lista.some((u) => u.id === login && u.admin);
  }

  /** A pessoa abre o app? true, false ou, sem dar para saber, null. */
  async pode(login) {
    if (this.todos) return true;
    login = String(login || "");
    if (login && this.quem.includes(login)) return true;
    const sim = await this.administra(login);
    if (sim !== false || !login) return sim;
    const conhece = ((await this.logins()) || []).some((u) => u.id === login);
    await this.logins(conhece ? DE_NOVO : NOVATO); // passou a administrar agora há pouco, ou acabou de ser cadastrado?
    return this.administra(login);
  }

  /** Um pedido da tela: null (entra) ou {status, frase}. O próprio aparelho, sem passar pelo Ingress, não tem login. */
  async barra(login, ip) {
    if (!login && String(ip).replace("::ffff:", "") !== INGRESS) return null;
    const sim = await this.pode(login);
    return sim ? null : sim === null ? { status: 503, frase: NAO_SEI } : { status: 403, frase: NAO_PODE };
  }

  /** Um pedido da tela: segue() quando a pessoa pode; senão, a página só com o aviso ou, no resto, a recusa. */
  async entrar(req, res, login, cabecalhos, segue) {
    const nao = await this.barra(login, req.socket.remoteAddress);
    if (!nao) return segue();
    const tela = ["GET", "HEAD"].includes(req.method) && ["/", "/index.html"].includes(req.url.split("?")[0]);
    const corpo = tela ? pagina(this.nome, nao.frase) : JSON.stringify({ error: nao.frase, codigo: "sem_acesso" });
    req.resume(); // o que a pessoa mandou é jogado fora
    res.writeHead(nao.status, { ...cabecalhos, "Content-Type": `${tela ? "text/html" : "application/json"}; charset=utf-8`, "Cache-Control": "no-store", "Content-Length": Buffer.byteLength(corpo) });
    res.end(req.method === "HEAD" ? undefined : corpo);
  }

  /** A ligação /ws de uma tela: aceita() devolve a conexão, que fecha na hora em que a pessoa perde o acesso. */
  async ligar(socket, login, aceita) {
    socket.on("error", () => socket.destroy()); // um erro enquanto o app pergunta não o derruba
    const ip = socket.remoteAddress;
    if (await this.barra(login, ip)) return socket.end("HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n");
    const ws = aceita();
    if (!ws) return;
    const l = { ws, login, ip };
    this.ligacoes.add(l);
    ws.on("close", () => this.ligacoes.delete(l));
  }

  /** Fecha as ligações de quem não abre mais; a tela ouve antes o porquê (o frontend/src/shared/access.js mostra a página com o aviso). */
  async fechar() {
    for (const l of [...this.ligacoes]) {
      const nao = await this.barra(l.login, l.ip);
      if (!nao || nao.status !== 403) continue;
      l.ws.send(JSON.stringify({ type: "sem_acesso" }));
      l.ws.close();
    }
  }

  // -- a escolha
  /** O que a tela mostra a quem administra; aos outros, só que não administram. */
  async estado(login) {
    const lista = await this.logins(DE_NOVO);
    const sim = await this.administra(login);
    if (sim === null || (sim && !lista && !this.dev)) throw new ErroAcesso(503, NAO_SEI);
    if (!sim) return { administra: false };
    return { administra: true, todos: this.todos, logins: (lista || []).map((u) => ({ ...u, pode: u.admin || this.quem.includes(u.id) })) };
  }

  /** {todos: true|false, quem: [ids]}. Só quem administra. */
  async mudar(login, corpo) {
    const antes = await this.estado(login);
    if (!antes.administra) throw new ErroAcesso(403, SO);
    const { todos = this.todos, quem = this.quem } = objeto(corpo) || {};
    const tem = antes.logins.map((u) => u.id);
    if (typeof todos !== "boolean" || !Array.isArray(quem) || !quem.every((x) => tem.includes(x) || this.quem.includes(x))) throw new ErroAcesso(400, DA_CASA);
    this.todos = todos;
    this.quem = [...new Set(quem)].filter((x) => tem.includes(x));
    this.mexido = true;
    this._gravar();
    await this.fechar();
    await this.painel();
    return this.estado(login);
  }

  /** GET e POST /api/acesso, o cartão Quem abre este app. */
  async rota(req, res, login, responder) {
    try {
      if (!["GET", "POST"].includes(req.method)) throw new ErroAcesso(405, "Use GET ou POST.");
      if (req.method === "GET") return responder(res, 200, await this.estado(login));
      const corpo = await readRaw(req, 65536).then(JSON.parse).catch(() => {
        throw new ErroAcesso(400, DA_CASA);
      });
      responder(res, 200, await this.mudar(login, corpo));
    } catch (err) {
      if (!(err instanceof ErroAcesso)) throw err;
      responder(res, err.status, { error: err.message });
    }
  }

  _gravar() {
    gravar(this.arq, { quem: this.quem, admins: this.admins, ...(this.mexido ? { todos: this.todos } : {}) });
    this.publicar();
  }

  /** share/<app>/acesso.json, para os outros apps. Sem a pasta share, nada. */
  publicar() {
    const quem = this.todos ? [] : [...new Set([...this.quem, ...this.admins].map(marca))].sort();
    const novo = { versao: 1, todos: this.todos, quem };
    const arq = path.join(this.pasta, "acesso.json");
    try {
      if (JSON.stringify(ler(arq)) === JSON.stringify(novo)) return;
      fs.mkdirSync(this.pasta, { recursive: true });
      gravar(arq, novo);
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
    const soAdmin = !this.todos && !this.quem.some((x) => !this.admins.includes(x));
    try {
      const p = ((await this.ws({ type: "get_panels" })) || {})[this.slug];
      if (p && !!p.require_admin !== soAdmin) await this.ws({ type: "frontend/update_panel", url_path: this.slug, require_admin: soAdmin || null });
    } catch {
      /* um Home Assistant de antes não esconde o nome; o app confere quem abre do mesmo jeito */
    }
  }

  /** De tempos em tempos (o laço do app chama): quem administra pode ter mudado, e o menu também. */
  async conferir(cada = 600) {
    if (this._conferiu && agora() - this._conferiu < cada) return;
    this._conferiu = agora();
    if (!this.todos) await this.logins(0);
    this.publicar();
    await this.fechar();
    await this.painel();
  }
}
