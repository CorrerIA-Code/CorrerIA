// As agendas e as listas de fora (Google Agenda, Google Tasks e Outlook) ao lado das do site, com as mesmas regras para os apps.
// O que vale é o que está lá: aqui fica uma cópia, para ler na hora e também quando o serviço não responde. Mudar vai primeiro ao serviço e só
// depois à cópia; por isso nada é apagado lá sem alguém mandar, e uma leitura que voltou vazia não apaga nada.
//   fora.json            [{id, conta, tipo, la, nome, grava, chave}]: as escolhidas na tela do CorrerIA; la é o nome dela no serviço
//   casa/fora/<id>.json  a cópia: {eventos} ou {itens}, e a marca de onde a última leitura parou
// Quem entra na conta é o CorrerIA: ele traz as escolhidas e o acesso de uma hora (receber), que fica só na memória daqui.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { Agenda, INVALIDO, NAO_ACHEI, recusa } from "./calendar.js";
import { agendaGoogle, tarefasGoogle } from "./google.js";
import { gravar, ler } from "./safe-write.js";
import { Lista } from "./todo-list.js";
import { agendaOutlook } from "./outlook.js";
import { bundledVersion } from "./api-versions.js";

const MINUTO = 60000, ESPERA = 10000, JUNTOS = 4; // JUNTOS: o Outlook só aceita 4 pedidos de uma vez por conta
const MAX_ITENS = 40;
export const CONTAS = {
  google: { nome: "O Google", base: "https://www.googleapis.com", tarefas: "https://tasks.googleapis.com", entrar: "Conta do Google" },
  outlook: { nome: "O Outlook", base: "https://graph.microsoft.com/{v}", entrar: "Conta do Outlook" },
};
/** Cada tipo de cada conta: o nome da entidade, o que os apps podem fazer nela (os bits do Home Assistant), de quanto em quanto lê e quem conversa. */
const JEITOS = {
  "google agenda": { prefixo: "calendar.google_", plataforma: "google", bits: 7, cada: 3 * MINUTO, faz: agendaGoogle },
  "outlook agenda": { prefixo: "calendar.outlook_", plataforma: "ms365_calendar", bits: 7, cada: 5 * MINUTO, faz: agendaOutlook },
  "google lista": { prefixo: "todo.google_", plataforma: "google_tasks", bits: 95, cada: 5 * MINUTO, faz: tarefasGoogle }, // 95: sem a hora do prazo
};
const TIPO = { agenda: "Esta agenda", lista: "Esta lista" };

const semAcento = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
const jeito = (x) => JEITOS[`${x.conta} ${x.tipo}`];
const quantos = (d) => (d.itens ? d.itens.length : Object.keys(d.eventos || {}).length);

export class Fora {
  /** version(serviço): a versão da API dele agora (tables.js). vale(): a base da casa é o site. mudou(id), entrou(id), saiu(id): avisam os apps. */
  constructor(pasta, { vale = () => true, mudou = () => {}, entrou = () => {}, saiu = () => {}, enderecos = {}, version = bundledVersion, agora = () => Date.now(), log = () => {} } = {}) {
    Object.assign(this, { pasta, vale, mudou, entrou, saiu, enderecos, version, agora, log });
    this.arq = path.join(pasta, "fora.json");
    this.itens = ler(this.arq, []).filter(jeito);
    this.vivos = new Map(); // id → o que só vale com o site ligado: a cópia aberta, a fila de quem muda, a leitura, o erro
    this.contas = Object.fromEntries(Object.keys(CONTAS).map((c) => [c, { acesso: "", vale: 0, parou: false, espera: 0, abertos: 0, fila: [] }]));
    this.relogio = setInterval(() => this.minuto(), MINUTO);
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

  _vivo(x) {
    if (!this.vivos.has(x.id)) this.vivos.set(x.id, { versao: 0, fila: Promise.resolve(), lendo: null, gravando: 0, em: 0, tentou: 0, proxima: 0, erro: "", pouco: 0, duvida: false, d: null, dentro: null, lida: fs.existsSync(this._arquivo(x)) });
    return this.vivos.get(x.id);
  }

  /** As que os apps veem: as que já foram lidas uma vez. Com a base no Home Assistant, nenhuma: as dele já chegam por lá. */
  get lista() {
    return this.vale() ? this.itens.filter((x) => this._vivo(x).lida).map((x) => ({ ...x, de: jeito(x).plataforma, bits: x.grava ? jeito(x).bits : 0 })) : [];
  }

  _copia(x) {
    const v = this._vivo(x);
    if (!v.d) v.d = ler(this._arquivo(x), {});
    if (!v.dentro) v.dentro = x.tipo === "lista" ? new Lista((v.d.itens ||= [])) : new Agenda((v.d.eventos ||= {}));
    return v;
  }

  /** A Lista ou a Agenda com a cópia. */
  dentro(id) {
    return this._copia(this.itens.find((y) => y.id === id)).dentro;
  }

  /** Alguém abriu esta: a que foi lida há mais de um minuto é lida de novo, sem ninguém esperar. */
  olhou(id) {
    const x = this.itens.find((y) => y.id === id);
    if (this.agora() - this._vivo(x).tentou > MINUTO) this._ler(x);
  }

  /** O que o CorrerIA traz: {google: {acesso, vale, parou, itens: [{la, tipo, nome, grava}]}}, com o acesso de uma hora (vale: até quando, em ms).
   *  parou: a pessoa precisa entrar de novo. Uma conta que não veio sai. */
  receber(contas) {
    const nova = [];
    for (const [conta, c] of Object.entries(this.contas)) {
      const d = contas[conta] || {};
      if (d.acesso && d.acesso !== c.acesso) c.espera = 0;
      Object.assign(c, { acesso: String(d.acesso || ""), vale: Number(d.vale) || 0, parou: !!d.parou });
      for (const i of [].concat(d.itens || []).slice(0, MAX_ITENS)) {
        if (!i || !i.la || !JEITOS[`${conta} ${i.tipo}`] || nova.some((x) => x.conta === conta && x.tipo === i.tipo && x.la === i.la)) continue;
        nova.push({ conta, tipo: i.tipo, la: String(i.la), nome: String(i.nome || "").trim().slice(0, 60) || "Sem nome", grava: !!i.grava });
      }
    }
    const mesma = (a, b) => a.conta === b.conta && a.tipo === b.tipo && a.la === b.la, antes = this.itens;
    for (const x of antes.filter((y) => !nova.some((n) => mesma(n, y)))) this._sai(x);
    let mudou = this.itens.length !== antes.length;
    for (const n of nova) {
      const x = this.itens.find((y) => mesma(y, n));
      if (!x) {
        this.itens.push({ id: this._id(n), ...n, chave: crypto.randomUUID().replaceAll("-", "") });
        mudou = true;
      } else if (x.nome !== n.nome || x.grava !== n.grava) {
        Object.assign(x, { nome: n.nome, grava: n.grava });
        mudou = true;
        if (this._vivo(x).lida && this.vale()) this.entrou(x.id, true);
      }
    }
    if (mudou) gravar(this.arq, this.itens);
    this.minuto();
    return this.estado();
  }

  _id(n) {
    const base = jeito(n).prefixo + (semAcento(n.nome).replace(/_do_(google|outlook)$/, "") || n.tipo);
    let id = base;
    for (let i = 2; this.itens.some((x) => x.id === id); i++) id = `${base}_${i}`;
    return id;
  }

  /** Desmarcada: a cópia daqui sai; o que está no serviço fica como está. */
  _sai(x) {
    const via = this.lista.some((y) => y.id === x.id);
    this.itens = this.itens.filter((y) => y !== x);
    this.vivos.delete(x.id);
    fs.rmSync(this._arquivo(x), { force: true });
    if (via) this.saiu(x.id);
  }

  /** Para a tela do CorrerIA. pede: o acesso desta conta acabou, e ele traz outro. */
  estado() {
    return {
      pede: Object.keys(this.contas).filter((c) => this.itens.some((x) => x.conta === c) && !this._acesso(c)),
      itens: this.itens.map((x) => ({ conta: x.conta, tipo: x.tipo, la: x.la, id: x.id, lida: this._vivo(x).lida, em: this._vivo(x).em, erro: this._vivo(x).erro })),
    };
  }

  // ---- ler
  minuto() {
    if (this.fechado || !this.vale()) return;
    for (const x of this.itens) if (this._vivo(x).proxima <= this.agora()) this._ler(x);
  }

  /** Lê o que mudou lá. Nunca falha: o erro fica no estado, e a cópia de antes continua valendo. */
  _ler(x) {
    const v = this._vivo(x);
    if (v.lendo || v.gravando) return v.lendo || Promise.resolve();
    if (!this._acesso(x.conta) || this.contas[x.conta].espera > this.agora()) return Promise.resolve();
    v.lendo = this._lendo(x, v).finally(() => (v.lendo = null));
    return v.lendo;
  }

  async _lendo(x, v) {
    const versao = v.versao;
    Object.assign(v, { tentou: this.agora(), proxima: this.agora() + jeito(x).cada });
    try {
      const { d } = this._copia(x), novo = await jeito(x).faz.ler({ ...this._conversa(x, d), duvida: v.duvida });
      if (!this.itens.includes(x)) return;
      if (v.versao !== versao) return void (v.proxima = 0); // alguém mudou no meio: a leitura já nasceu velha
      Object.assign(v, { em: this.agora(), erro: "", duvida: false });
      if (!novo) return;
      if (novo.tudo && this._encolheu(v, d, novo)) return;
      delete novo.tudo;
      const primeira = !v.lida, igual = !primeira && JSON.stringify(novo.itens || novo.eventos) === JSON.stringify(d.itens || d.eventos);
      if (igual && novo.marca === d.marca) return void (d.inteira = novo.inteira);
      gravar(this._arquivo(x), novo);
      Object.assign(v, { d: novo, dentro: null, lida: true });
      if (primeira) this.entrou(x.id);
      if (!igual) this.mudou(x.id);
    } catch (e) {
      if (!e.codigo) this.log(`Agendas de fora: ${x.id}:`, e.stack);
      v.erro = e.codigo ? e.message : "Não consegui ler.";
    }
  }

  /** Voltou sem nada, ou com menos da metade: só vale na terceira leitura igual, uma por minuto. */
  _encolheu(v, d, novo) {
    const havia = quantos(d), ha = quantos(novo);
    v.pouco = (havia && !ha) || (havia >= 5 && ha < havia / 2) ? v.pouco + 1 : 0;
    if (!v.pouco || v.pouco >= 3) return (v.pouco = 0), false;
    v.proxima = this.agora() + MINUTO;
    return true;
  }

  // ---- mudar
  /** nome: criar, mudar, apagar (agenda); por, mudar, tirar, tirarFeitos, mover (lista), como na Agenda e na Lista. Uma mudança por vez em cada uma. */
  mudar(id, nome, a) {
    const x = this.itens.find((y) => y.id === id);
    if (!x.grava) return Promise.reject(recusa("not_supported", `${TIPO[x.tipo]} é só para ver: quem é dono dela não deixa mudar.`));
    const v = this._copia(x), vez = v.fila.then(() => this._mudando(x, v, nome, a));
    v.fila = vez.catch(() => {});
    return vez;
  }

  async _mudando(x, v, nome, a) {
    v.versao++;
    v.gravando++;
    this._copia(x);
    try {
      const c = this._conversa(x, v.d, v.dentro), r = await jeito(x).faz[nome](c, ...a);
      if (!this.itens.includes(x)) return r;
      if (x.tipo === "lista") v.d.itens = v.dentro.itens;
      gravar(this._arquivo(x), v.d);
      if (c.reler) Object.assign(v, { proxima: 0, duvida: true });
      this.mudou(x.id);
      return r;
    } catch (e) {
      Object.assign(v, { d: null, dentro: null, proxima: 0, duvida: true }); // vale o que estava gravado, e lê de novo: pode ter mudado lá
      if (e.codigo) throw e;
      this.log(`Agendas de fora: ${x.id}:`, e.stack);
      throw recusa("unknown_error", "Não deu certo. Tente de novo.");
    } finally {
      v.versao++;
      v.gravando--;
      if (v.proxima === 0) setTimeout(() => this.itens.includes(x) && !this.fechado && this._ler(x), 0).unref();
    }
  }

  // ---- a conversa com o serviço
  _acesso(conta) {
    const c = this.contas[conta];
    return c.acesso && c.vale > this.agora() ? c.acesso : "";
  }

  /** O que cada serviço recebe para conversar: {la, d, dentro, agora, log, pedir(metodo, endereço, corpo, {repete, cab})}. Ao ler, duvida: uma mudança
   *  daqui falhou ou mexeu numa série, e a cópia pode não ser mais o que está lá. */
  _conversa(x, d, dentro) {
    const { base, tarefas } = { ...CONTAS[x.conta], ...this.enderecos[x.conta] };
    return { la: x.la, d, dentro, base: base.replace("{v}", this.version("microsoft_graph")), tarefas, version: this.version, agora: this.agora(), log: this.log, pedir: (...a) => this._pedir(x, ...a) };
  }

  async _pedir(x, metodo, url, corpo, { repete = metodo !== "POST", cab = {} } = {}) {
    const c = this.contas[x.conta];
    if (c.abertos >= JUNTOS) await new Promise((ok) => c.fila.push(ok));
    c.abertos++;
    try {
      try {
        return await this._umPedido(x, metodo, url, corpo, cab);
      } catch (e) {
        if (!e.mudo || !repete) throw e;
        return await this._umPedido(x, metodo, url, corpo, cab);
      }
    } finally {
      c.abertos--;
      if (c.fila.length) c.fila.shift()();
    }
  }

  async _umPedido(x, metodo, url, corpo, cab) {
    const { nome, entrar } = CONTAS[x.conta], c = this.contas[x.conta], acesso = this._acesso(x.conta);
    const semAcesso = () => recusa("fora_sem_acesso", c.parou ? `${nome} pede para entrar de novo: no CorrerIA, em Configurações › Integrações › ${entrar}.` : `${nome} está sem acesso agora. Tente de novo em um minuto.`);
    if (!acesso) throw semAcesso();
    if (c.espera > this.agora()) throw recusa("fora_espera", `${nome} pediu para esperar. Tente de novo em um minuto.`);
    let r, texto;
    try {
      r = await fetch(url, { method: metodo, headers: { authorization: `Bearer ${acesso}`, ...(corpo === undefined ? {} : { "content-type": "application/json" }), ...cab }, body: corpo === undefined ? undefined : JSON.stringify(corpo), signal: AbortSignal.timeout(ESPERA) });
      texto = await r.text();
    } catch {
      throw recusa("fora_mudo", `${nome} não respondeu. Tente de novo daqui a pouco.`, { mudo: true });
    }
    let d = null;
    try {
      d = JSON.parse(texto);
    } catch {
      /* um DELETE volta sem nada */
    }
    if (r.ok) return d;
    const e = (d && d.error) || {}, razao = String((e.errors && e.errors[0] && e.errors[0].reason) || e.code || ""), motivos = JSON.stringify(e.details || "");
    this.log(`Agendas de fora: ${metodo} em ${x.id} voltou ${r.status} (${razao || e.status || "sem motivo"})`);
    if (r.status >= 500) throw recusa("fora_mudo", `${nome} não respondeu. Tente de novo daqui a pouco.`, { mudo: true });
    if (r.status === 401) {
      if (this._acesso(x.conta) === acesso) c.vale = 0;
      throw semAcesso();
    }
    if (r.status === 429 || (r.status === 403 && /limit|quota/i.test(razao))) {
      c.espera = this.agora() + Math.min(15 * MINUTO, Math.max(MINUTO, (Number(r.headers.get("retry-after")) || 0) * 1000));
      throw recusa("fora_espera", `${nome} pediu para esperar. Tente de novo em um minuto.`);
    }
    if (r.status === 403 && (/accessNotConfigured/.test(razao) || /SERVICE_DISABLED/.test(motivos))) throw recusa("fora_desligada", `Falta ativar isto no Google: no CorrerIA, em Configurações › Integrações › ${entrar}.`);
    if (r.status === 403 && (/insufficientPermissions/.test(razao) || /ACCESS_TOKEN_SCOPE_INSUFFICIENT/.test(motivos))) throw recusa("fora_sem_acesso", `Falta permitir isto: no CorrerIA, em Configurações › Integrações › ${entrar}.`);
    if (r.status === 403) throw recusa("fora_nao_pode", `${nome} não deixa: só quem criou pode mudar.`);
    if (r.status === 404 || r.status === 410) throw recusa(NAO_ACHEI, x.tipo === "lista" ? "Este item não está mais na lista." : "Este compromisso não existe mais.", { status: r.status });
    if (/CrossingBoundary/.test(razao)) throw recusa(INVALIDO, "O Outlook não deixa um dia da repetição passar por cima de outro."); // ErrorOccurrenceCrossingBoundary
    throw recusa(INVALIDO, `${nome} não aceitou esta mudança.`, { status: r.status, razao });
  }
}

