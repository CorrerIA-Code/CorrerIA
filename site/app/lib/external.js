// As agendas e as listas de fora (Google Agenda, Google Tasks e Outlook) ao lado das do site, com as mesmas regras para os apps.
// O que vale é o que está lá: aqui fica uma cópia, para ler na hora e também quando o serviço não responde. Mudar vai primeiro ao serviço e só
// depois à cópia; por isso nada é apagado lá sem alguém mandar, e uma leitura que voltou vazia não apaga nada.
//   fora.json            [{id, conta, tipo, la, nome, grava, chave}]: as escolhidas na tela do CorrerIA; la é o nome dela no serviço
//   casa/fora/<id>.json  a cópia: {eventos} ou {itens}, e a marca de onde a última leitura parou
// Quem entra na conta é o CorrerIA: ele traz as escolhidas e o acesso de uma hora (receber), que fica só na memória daqui.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { Calendar, INVALID, NOT_FOUND, refusal } from "./calendar.js";
import { googleCalendar, googleTasks } from "./google.js";
import { write, read } from "./safe-write.js";
import { ItemList } from "./todo-list.js";
import { outlookCalendar } from "./outlook.js";
import { apiVersion } from "./api-versions.js";
import { fetchWithKey } from "./key-domains.js";
import { refusalGroup } from "./service-errors.js";
import { NAME } from "./text-sizes.js";

const MINUTE = 60000, WAITING = 10000, TOGETHER = 4; // JUNTOS: o Outlook só aceita 4 pedidos de uma vez por conta
export const ACCOUNTS = {
  google: { nome: "O Google", base: "https://www.googleapis.com", tarefas: "https://tasks.googleapis.com", entrar: "Conta do Google", dono: "google" },
  outlook: { nome: "O Outlook", base: "https://graph.microsoft.com/{v}", entrar: "Conta do Outlook", dono: "microsoft" },
};
/** Cada tipo de cada conta: o nome da entidade, o que os apps podem fazer nela (os bits do Home Assistant), de quanto em quanto lê e quem conversa. */
const WAYS = {
  "google agenda": { prefixo: "calendar.google_", plataforma: "google", bits: 7, cada: 3 * MINUTE, faz: googleCalendar },
  "outlook agenda": { prefixo: "calendar.outlook_", plataforma: "ms365_calendar", bits: 7, cada: 5 * MINUTE, faz: outlookCalendar },
  "google lista": { prefixo: "todo.google_", plataforma: "google_tasks", bits: 95, cada: 5 * MINUTE, faz: googleTasks }, // 95: sem a hora do prazo
};
const KIND = { agenda: "Esta agenda", lista: "Esta lista" };

const noAccent = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
const manner = (x) => WAYS[`${x.conta} ${x.tipo}`];
const howMany = (d) => (d.itens ? d.itens.length : Object.keys(d.eventos || {}).length);

export class ExternalAccess {
  /** version(serviço): a versão da API dele agora. vale(): a base da casa é o site. mudou(id), entrou(id), saiu(id): avisam os apps. */
  constructor(folder, { vale: isValid = () => true, mudou: changed = () => {}, entrou: entered = () => {}, saiu: hasLeft = () => {}, enderecos: addresses = {}, version = apiVersion, agora: now = () => Date.now(), log = () => {} } = {}) {
    Object.assign(this, { pasta: folder, vale: isValid, mudou: changed, entrou: entered, saiu: hasLeft, enderecos: addresses, version, agora: now, log });
    this.arq = path.join(folder, "fora.json");
    this.itens = read(this.arq, []).filter(manner);
    this.vivos = new Map(); // id → o que só vale com o site ligado: a cópia aberta, a fila de quem muda, a leitura, o erro
    this.contas = Object.fromEntries(Object.keys(ACCOUNTS).map((c) => [c, { acesso: "", vale: 0, parou: false, espera: 0, abertos: 0, fila: [] }]));
    this.relogio = setInterval(() => this.minute(), MINUTE);
    this.relogio.unref();
  }

  fechar() {
    clearInterval(this.relogio);
    this.fechado = true;
  }

  // ---- as escolhidas
  _arquivo(x) {
    return path.join(this.pasta, "casa", "fora", `${x.id}.json`);
  }

  _alive(x) {
    if (!this.vivos.has(x.id)) this.vivos.set(x.id, { versao: 0, fila: Promise.resolve(), lendo: null, gravando: 0, em: 0, tentou: 0, proxima: 0, erro: "", pouco: 0, duvida: false, d: null, dentro: null, lida: fs.existsSync(this._arquivo(x)) });
    return this.vivos.get(x.id);
  }

  /** As que os apps veem: as que já foram lidas uma vez. Com a base no Home Assistant, nenhuma: as dele já chegam por lá. */
  get lista() {
    return this.vale() ? this.itens.filter((x) => this._alive(x).lida).map((x) => ({ ...x, de: manner(x).plataforma, bits: x.grava ? manner(x).bits : 0 })) : [];
  }

  _backup(x) {
    const v = this._alive(x);
    if (!v.d) v.d = read(this._arquivo(x), {});
    if (!v.dentro) v.dentro = x.tipo === "lista" ? new ItemList((v.d.itens ||= [])) : new Calendar((v.d.eventos ||= {}));
    return v;
  }

  /** A Lista ou a Agenda com a cópia. */
  dentro(id) {
    return this._backup(this.itens.find((y) => y.id === id)).dentro;
  }

  /** Alguém abriu esta: a que foi lida há mais de um minuto é lida de novo, sem ninguém esperar. */
  olhou(id) {
    const x = this.itens.find((y) => y.id === id);
    if (this.agora() - this._alive(x).tentou > MINUTE) this._read(x);
  }

  /** O que o CorrerIA traz: {google: {acesso, vale, parou, itens: [{la, tipo, nome, grava}]}}, com o acesso de uma hora (vale: até quando, em ms).
   *  parou: a pessoa precisa entrar de novo. Uma conta que não veio sai. */
  receber(accounts) {
    const newOne = [];
    for (const [account, c] of Object.entries(this.contas)) {
      const d = accounts[account] || {};
      if (d.acesso && d.acesso !== c.acesso) c.espera = 0;
      Object.assign(c, { acesso: String(d.acesso || ""), vale: Number(d.vale) || 0, parou: !!d.parou });
      for (const i of [].concat(d.itens || [])) {
        if (!i || !i.la || !WAYS[`${account} ${i.tipo}`] || newOne.some((x) => x.conta === account && x.tipo === i.tipo && x.la === i.la)) continue;
        newOne.push({ conta: account, tipo: i.tipo, la: String(i.la), nome: String(i.nome || "").trim().slice(0, NAME) || "Sem nome", grava: !!i.grava });
      }
    }
    const identical = (a, b) => a.conta === b.conta && a.tipo === b.tipo && a.la === b.la, before = this.itens;
    for (const x of before.filter((y) => !newOne.some((n) => identical(n, y)))) this._exits(x);
    let changed = this.itens.length !== before.length;
    for (const n of newOne) {
      const x = this.itens.find((y) => identical(y, n));
      if (!x) {
        this.itens.push({ id: this._id(n), ...n, chave: crypto.randomUUID().replaceAll("-", "") });
        changed = true;
      } else if (x.nome !== n.nome || x.grava !== n.grava) {
        Object.assign(x, { nome: n.nome, grava: n.grava });
        changed = true;
        if (this._alive(x).lida && this.vale()) this.entrou(x.id, true);
      }
    }
    if (changed) write(this.arq, this.itens);
    this.minute();
    return this.estado();
  }

  _id(n) {
    const base = manner(n).prefixo + (noAccent(n.nome).replace(/_do_(google|outlook)$/, "") || n.tipo);
    let id = base;
    for (let i = 2; this.itens.some((x) => x.id === id); i++) id = `${base}_${i}`;
    return id;
  }

  /** Desmarcada: a cópia daqui sai; o que está no serviço fica como está. */
  _exits(x) {
    const via = this.lista.some((y) => y.id === x.id);
    this.itens = this.itens.filter((y) => y !== x);
    this.vivos.delete(x.id);
    fs.rmSync(this._arquivo(x), { force: true });
    if (via) this.saiu(x.id);
  }

  /** Para a tela do CorrerIA. pede: o acesso desta conta acabou, e ele traz outro. */
  estado() {
    return {
      pede: Object.keys(this.contas).filter((c) => this.itens.some((x) => x.conta === c) && !this._access(c)),
      itens: this.itens.map((x) => ({ conta: x.conta, tipo: x.tipo, la: x.la, id: x.id, lida: this._alive(x).lida, em: this._alive(x).em, erro: this._alive(x).erro })),
    };
  }

  // ---- ler
  minute() {
    if (this.fechado || !this.vale()) return;
    for (const x of this.itens) if (this._alive(x).proxima <= this.agora()) this._read(x);
  }

  /** Lê o que mudou lá. Nunca falha: o erro fica no estado, e a cópia de antes continua valendo. */
  _read(x) {
    const v = this._alive(x);
    if (v.lendo || v.gravando) return v.lendo || Promise.resolve();
    if (!this._access(x.conta) || this.contas[x.conta].espera > this.agora()) return Promise.resolve();
    v.lendo = this._isReading(x, v).finally(() => (v.lendo = null));
    return v.lendo;
  }

  async _isReading(x, v) {
    const version = v.versao;
    Object.assign(v, { tentou: this.agora(), proxima: this.agora() + manner(x).cada });
    try {
      const { d } = this._backup(x), newItem = await manner(x).faz.ler({ ...this._conversation(x, d), duvida: v.duvida });
      if (!this.itens.includes(x)) return;
      if (v.versao !== version) return void (v.proxima = 0); // alguém mudou no meio: a leitura já nasceu velha
      Object.assign(v, { em: this.agora(), erro: "", duvida: false });
      if (!newItem) return;
      if (newItem.tudo && this._shrank(v, d, newItem)) return;
      delete newItem.tudo;
      const first = !v.lida, isEqual = !first && JSON.stringify(newItem.itens || newItem.eventos) === JSON.stringify(d.itens || d.eventos);
      if (isEqual && newItem.marca === d.marca) return void Object.assign(d, { inteira: newItem.inteira, longe: newItem.longe, velhas: newItem.velhas });
      write(this._arquivo(x), newItem);
      Object.assign(v, { d: newItem, dentro: null, lida: true });
      if (first) this.entrou(x.id);
      if (!isEqual) this.mudou(x.id);
    } catch (e) {
      if (!e.codigo) this.log(`Agendas de fora: ${x.id}:`, e.stack);
      v.erro = e.codigo ? e.message : "Não consegui ler.";
    }
  }

  /** Voltou sem nada, ou com menos da metade: só vale na terceira leitura igual, uma por minuto. */
  _shrank(v, d, newItem) {
    const existed = howMany(d), ha = howMany(newItem);
    v.pouco = (existed && !ha) || (existed >= 5 && ha < existed / 2) ? v.pouco + 1 : 0;
    if (!v.pouco || v.pouco >= 3) return (v.pouco = 0), false;
    v.proxima = this.agora() + MINUTE;
    return true;
  }

  // ---- mudar
  /** nome: criar, mudar, apagar (agenda); por, mudar, tirar, tirarFeitos, mover (lista), como na Agenda e na Lista. Uma mudança por vez em cada uma. */
  mudar(id, name, a) {
    const x = this.itens.find((y) => y.id === id);
    if (!x.grava) return Promise.reject(refusal("not_supported", `${KIND[x.tipo]} é só para ver: quem é dono dela não deixa mudar.`));
    const v = this._backup(x), occasion = v.fila.then(() => this._changing(x, v, name, a));
    v.fila = occasion.catch(() => {});
    return occasion;
  }

  async _changing(x, v, name, a) {
    v.versao++;
    v.gravando++;
    this._backup(x);
    try {
      const c = this._conversation(x, v.d, v.dentro), r = await manner(x).faz[name](c, ...a);
      if (!this.itens.includes(x)) return r;
      if (x.tipo === "lista") v.d.itens = v.dentro.itens;
      write(this._arquivo(x), v.d);
      if (c.reler) Object.assign(v, { proxima: 0, duvida: true });
      this.mudou(x.id);
      return r;
    } catch (e) {
      Object.assign(v, { d: null, dentro: null, proxima: 0, duvida: true }); // vale o que estava gravado, e lê de novo: pode ter mudado lá
      if (e.codigo) throw e;
      this.log(`Agendas de fora: ${x.id}:`, e.stack);
      throw refusal("unknown_error", "Não deu certo. Tente de novo.");
    } finally {
      v.versao++;
      v.gravando--;
      if (v.proxima === 0) setTimeout(() => this.itens.includes(x) && !this.fechado && this._read(x), 0).unref();
    }
  }

  // ---- a conversa com o serviço
  _access(account) {
    const c = this.contas[account];
    return c.acesso && c.vale > this.agora() ? c.acesso : "";
  }

  /** O que cada serviço recebe para conversar: {la, d, dentro, agora, log, pedir(metodo, endereço, corpo, {repete, cab})}. Ao ler, duvida: uma mudança
   *  daqui falhou ou mexeu numa série, e a cópia pode não ser mais o que está lá. */
  _conversation(x, d, inside) {
    const { base, tarefas: tasks } = { ...ACCOUNTS[x.conta], ...this.enderecos[x.conta] };
    return { la: x.la, d, dentro: inside, base: base.replace("{v}", this.version("microsoft_graph")), tarefas: tasks, version: this.version, agora: this.agora(), log: this.log, pedir: (...a) => this._askFor(x, ...a) };
  }

  async _askFor(x, method, url, body, { repete: repeats = method !== "POST", cab: hdr = {} } = {}) {
    const c = this.contas[x.conta];
    if (c.abertos >= TOGETHER) await new Promise((ok) => c.fila.push(ok));
    c.abertos++;
    try {
      try {
        return await this._oneRequest(x, method, url, body, hdr);
      } catch (e) {
        if (!e.mudo || !repeats) throw e;
        return await this._oneRequest(x, method, url, body, hdr);
      }
    } finally {
      c.abertos--;
      if (c.fila.length) c.fila.shift()();
    }
  }

  async _oneRequest(x, method, url, body, hdr) {
    const { nome: name, entrar: enter, dono: owner } = ACCOUNTS[x.conta], c = this.contas[x.conta], access = this._access(x.conta);
    const noAccess = () => refusal("fora_sem_acesso", c.parou ? `${name} pede para entrar de novo: no CorrerIA, em Configurações › Integrações › ${enter}.` : `${name} está sem acesso agora. Tente de novo em um minuto.`);
    if (!access) throw noAccess();
    if (c.espera > this.agora()) throw refusal("fora_espera", `${name} pediu para esperar. Tente de novo em um minuto.`);
    let r, text;
    try {
      r = await fetchWithKey(owner, url, { method: method, headers: { authorization: `Bearer ${access}`, ...(body === undefined ? {} : { "content-type": "application/json" }), ...hdr }, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(WAITING) });
      text = await r.text();
    } catch {
      throw refusal("fora_mudo", `${name} não respondeu. Tente de novo daqui a pouco.`, { mudo: true });
    }
    let d = null;
    try {
      d = JSON.parse(text);
    } catch {
      /* um DELETE volta sem nada */
    }
    if (r.ok) return d;
    const e = (d && d.error) || {}, ratio = String((e.errors && e.errors[0] && e.errors[0].reason) || e.code || ""), group = refusalGroup(e);
    this.log(`Agendas de fora: ${method} em ${x.id} voltou ${r.status} (${ratio || e.status || "sem motivo"})`);
    if (r.status >= 500) throw refusal("fora_mudo", `${name} não respondeu. Tente de novo daqui a pouco.`, { mudo: true });
    if (r.status === 401) {
      if (this._access(x.conta) === access) c.vale = 0;
      throw noAccess();
    }
    if (r.status === 429 || (r.status === 403 && group === "limite")) {
      c.espera = this.agora() + Math.min(15 * MINUTE, Math.max(MINUTE, (Number(r.headers.get("retry-after")) || 0) * 1000));
      throw refusal("fora_espera", `${name} pediu para esperar. Tente de novo em um minuto.`);
    }
    if (r.status === 403 && group === "desligada") throw refusal("fora_desligada", `Falta ativar isto no Google: no CorrerIA, em Configurações › Integrações › ${enter}.`);
    if (r.status === 403 && group === "permissao") throw refusal("fora_sem_acesso", `Falta permitir isto: no CorrerIA, em Configurações › Integrações › ${enter}.`);
    if (r.status === 403) throw refusal("fora_nao_pode", `${name} não deixa: só quem criou pode mudar.`);
    if (r.status === 404 || r.status === 410) throw refusal(NOT_FOUND, x.tipo === "lista" ? "Não está mais na lista." : "Este compromisso não existe mais.", { status: r.status });
    if (/CrossingBoundary/.test(ratio)) throw refusal(INVALID, "O Outlook não deixa um dia da repetição passar por cima de outro."); // ErrorOccurrenceCrossingBoundary
    throw refusal(INVALID, `${name} não aceitou esta mudança.`, { status: r.status, razao: ratio });
  }
}

