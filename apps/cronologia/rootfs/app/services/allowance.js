// A mesada pelos pontos: Mais › Configurações › Opções › Placar › Mesada pelos pontos diz, para cada pessoa, um valor fixo por período e quanto vale
// cada ponto. Quando o placar fecha, o valor vai para o cofrinho da pessoa no GerencIA (POST /api/integracao/cofrinho, GerencIA 1.209.0). Este app
// não guarda dinheiro: lê de lá quanto cada um tem.
import { foldText, formatMoney } from "./kinds.js";
import { periodLabel, tally } from "./score.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

const RECURRING_MAX = 1_000_000;
const POINT_MAX = 100_000;
const QUEUE_MAX = PLENTY;

const centsBr = (v) => Math.round((Number(v) || 0) * 100) / 100;
const days = (a, b) => Math.round((Date.parse(`${b}T12:00:00Z`) - Date.parse(`${a}T12:00:00Z`)) / 86400000);

/** O que se guarda no app.score: {on, pessoas: {Nome: {fixo, ponto}}} (só quem participa e só valores que contam), ou null. */
export function cleanAllowance(raw, participants) {
  if (!raw || typeof raw !== "object") return null;
  const peopleList = {};
  for (const n of participants) {
    const r = raw.pessoas && raw.pessoas[n];
    if (!r || typeof r !== "object") continue;
    const recurring = Math.min(RECURRING_MAX, Math.max(0, centsBr(r.fixo)));
    const point = Math.min(POINT_MAX, Math.max(0, centsBr(r.ponto)));
    if (recurring || point) peopleList[n] = { fixo: recurring, ponto: point };
  }
  return raw.on || Object.keys(peopleList).length ? { on: !!raw.on, pessoas: peopleList } : null;
}

/** A fila das mesadas que ainda não chegaram ao GerencIA, como foi guardada. */
export function cleanQueue(raw) {
  return (Array.isArray(raw) ? raw : [])
    .filter((m) => m && typeof m === "object" && typeof m.ref === "string" && m.ref && typeof m.pessoa === "string" && m.pessoa && centsBr(m.valor) > 0)
    .map((m) => ({ ref: m.ref.slice(0, 120), pessoa: m.pessoa.slice(0, NAME), valor: centsBr(m.valor), nome: String(m.nome || "Mesada").slice(0, 80), data: /^\d{4}-\d{2}-\d{2}$/.test(m.data || "") ? m.data : "" }))
    .slice(-QUEUE_MAX);
}

/** Quanto dá: o fixo (a parte dele, se o período já foi pago em parte) e os pontos; nunca abaixo de zero. */
export const amountOf = (ruleDef, pointList, part = 1) => Math.max(0, centsBr(ruleDef.fixo * part + pointList * ruleDef.ponto));

const nameOf = (p) => {
  const l = periodLabel(p.start, p.end);
  return `Mesada de ${/^\d/.test(l) ? l : l.toLowerCase()}`;
};

export class Allowance {
  constructor({ store, log, gerencia }) {
    this.store = store;
    this.log = log;
    this.gerencia = gerencia;
    this.abrir = new Set(); // quem ganhou uma mesada agora e ainda não tem cofrinho
    this.indo = null;
    this.ultimo = "";
  }

  /** Os cofrinhos do GerencIA ligado, ou null (desligado, sem resposta ainda, ou de antes da 1.209.0). */
  cofrinhos() {
    const g = this.gerencia && this.gerencia.state;
    return g && g.ligado && Array.isArray(g.cofrinhos) ? g.cofrinhos : null;
  }

  safeBox(name) {
    return (this.cofrinhos() || []).find((c) => foldText(c.nome) === foldText(name)) || null;
  }

  /** Ligada aqui, com a integração do GerencIA ligada: [[nome, {fixo, ponto}]] de quem participa. */
  regras() {
    const app = this.store.data.app || {};
    const m = app.score && app.score.mesada;
    if (!m || !m.on || app.gerencia_on !== true) return [];
    return (app.score.participants || []).filter((n) => m.pessoas[n]).map((n) => [n, m.pessoas[n]]);
  }

  /**
   * [{nome, pontos, valor}] de um período. O que já foi pago (o placar fechava toda semana e passou para o mês) não entra de novo:
   * os pontos contam do fim do último pagamento, e o fixo, os dias que faltam pagar.
   */
  contas(p) {
    const ruleList = this.regras();
    if (!ruleList.length) return [];
    const sc = this.store.data.score;
    const src = sc.mesada_ate && sc.mesada_ate > p.start ? (sc.mesada_ate < p.end ? sc.mesada_ate : p.end) : p.start;
    const part = src === p.start ? 1 : days(src, p.end) / days(p.start, p.end);
    const rows = tally(sc.entries, ruleList.map(([n]) => n), src, p.end);
    return ruleList.map(([name, r]) => {
      const pointList = (rows.find((l) => l.name === name) || { points: 0 }).points;
      return { nome: name, pontos: pointList, valor: amountOf(r, pointList, part) };
    });
  }

  /** O que a tela mostra do período de agora: cada pessoa com o que já dá e o cofrinho dela no GerencIA. */
  indice(p) {
    return this.contas(p).map(({ nome: name, valor: value }) => {
      const c = this.safeBox(name);
      return { nome: name, valor: value, ...(c ? { saldo: c.saldo, ...(c.quer ? { quer: c.quer, custa: c.custa, falta: c.falta } : {}) } : {}) };
    });
  }

  /** O período fechou: o que cada um ganhou vai para a fila (o GerencIA pode estar fechado agora). {Nome: valor}, ou null. */
  fechar(p) {
    const accounts = this.contas(p);
    if (!accounts.length) return null;
    const newList = accounts.filter((c) => c.valor > 0).map((c) => ({ ref: `${p.start}|${p.end}|${c.nome}`, pessoa: c.nome, valor: c.valor, nome: nameOf(p), data: p.end }));
    this.store.storeAllowances(newList, p.end);
    return Object.fromEntries(accounts.map((c) => [c.nome, c.valor]));
  }

  /** Os ajustes mudaram: quem ganhou uma mesada agora já abre o cofrinho lá (para dizer o que quer comprar). */
  mudou() {
    this.abrir = new Set(this.regras().map(([n]) => n));
    return this.submit();
  }

  /** Manda o que está esperando. A mesma mesada mandada de novo não soma lá (o ref), então o que ficou sem resposta vai de novo. */
  submit() {
    if (this.indo) return this.indo;
    const queue = [...this.store.data.score.mesadas];
    if ((!queue.length && !this.abrir.size) || !this.cofrinhos()) return Promise.resolve(false);
    this.indo = (async () => {
      let wasDone = false;
      const doSend = async (body, after) => {
        try {
          await this.gerencia.request("POST", "/api/integracao/cofrinho", body);
          after();
          wasDone = true;
          this.ultimo = "";
        } catch (err) {
          if (err.message !== this.ultimo) this.log.warn(`Mesada: ${err.message}`);
          this.ultimo = err.message;
        }
      };
      for (const name of [...this.abrir]) {
        if (this.safeBox(name)) this.abrir.delete(name);
        else await doSend({ pessoa: name, valor: 0 }, () => this.abrir.delete(name));
      }
      for (const { ref, pessoa: person, valor: value, nome: name, data } of queue) {
        await doSend({ ref, pessoa: person, valor: value, nome: name, data }, () => {
          this.store.allowanceSent(ref);
          this.log.info(`Mesada no cofrinho do GerencIA: ${person}, ${formatMoney(value)}`);
        });
      }
      if (wasDone) await this.gerencia.refresh();
      return wasDone;
    })().finally(() => {
      this.indo = null;
    });
    return this.indo;
  }
}
