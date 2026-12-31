// Contas a pagar do GerencIA (o app de finanças da mesma família), quando ele
// está instalado no mesmo Home Assistant. O GerencIA deixa em
// /share/gerencia/integracao.json o endereço dele na rede interna dos apps e
// uma chave; aqui só lemos esse arquivo e chamamos /api/integracao/*.
import path from "node:path";
import { again } from "../shared/retry.js";
import { toIsoDay } from "../shared/dates.js";
import { readLink } from "../shared/app-link.js";

const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);

const coded = (code, message, more) => Object.assign(new Error(message), { code }, more);
// o pedido nem saiu daqui: o GerencIA fechado, ou o nome dele que a rede não acha
const NEVER_ARRIVED = new Set(["ECONNREFUSED", "ENOTFOUND", "EAI_AGAIN", "EHOSTUNREACH", "ENETUNREACH", "UND_ERR_CONNECT_TIMEOUT"]);

/**
 * O corpo do pagar de lá: {id, valor?, data?}. data: a conta foi paga num dia que já passou, só com o GerencIA que guarda
 * o dia (o paga_com_data do integracao.json): o de antes daria baixa hoje, sem avisar. Até a 1.253, ele só aceitava os últimos 60 dias (paga_sem_prazo: qualquer dia até hoje).
 */
export function payWith(state, { id, valor: value, data }, now = new Date()) {
  const body = { id };
  if (Number(value) > 0) body.valor = Number(value);
  if (!data) return body;
  const today = toIsoDay(now);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(data) || data > today) throw coded("invalid_format", "O dia do pagamento é hoje ou um dia que já passou.");
  if (state.paga_com_data && !state.paga_sem_prazo && data < toIsoDay(addDays(now, -60))) throw coded("invalid_format", "Este GerencIA só aceita um pagamento de até 60 dias atrás. Atualize o GerencIA.");
  if (state.paga_com_data) body.data = data;
  else if (data !== today) throw coded("gerencia_error", "Este GerencIA não guarda o dia do pagamento. Atualize o GerencIA.");
  return body;
}

export class Gerencia {
  /** enabled(): Mais › Configurações › Integrações › Contas do GerencIA › Usar a integração (off by default). */
  constructor({ shareDir, log, onChange, enabled = () => true }) {
    this.file = path.join(shareDir, "gerencia", "integracao.json");
    this.log = log;
    this.onChange = onChange;
    this.enabled = enabled;
    this.state = { ligado: false, contas: [], categorias: [], erro: null, versao: null, at: null };
    this.timer = null;
    this.busy = null;
    this.lastLog = "";
    this.deNovo = again(() => this.refresh().catch(() => {}));
  }

  /** The connection file, or null when the GerencIA is not installed (or turned the connection off). */
  info() {
    return readLink(this.file);
  }

  async request(method, route, body) {
    if (!this.enabled()) throw coded("gerencia_off", "A integração com o GerencIA está desligada em Mais › Configurações › Integrações.");
    const info = this.info();
    if (!info) throw Object.assign(new Error("GerencIA não encontrado no Home Assistant"), { code: "no_gerencia" });
    const urls = [info.url, info.ip_url].filter(Boolean);
    let reason = ""; // o erro do programa: só no registro
    for (const base of urls) {
      try {
        const res = await fetch(`${base}${route}`, {
          method,
          headers: { authorization: `Bearer ${info.chave}`, "x-app": "CronologIA", ...(body ? { "content-type": "application/json" } : {}) },
          body: body ? JSON.stringify(body) : undefined,
          signal: AbortSignal.timeout(15000),
        });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) throw Object.assign(new Error(out.erro || `O GerencIA respondeu ${res.status}`), { code: res.status === 401 ? "gerencia_off" : "gerencia_error", http: true });
        return out;
      } catch (err) {
        if (err.http) throw err; // it answered: no point trying the other address
        reason = (err.cause && err.cause.code) || err.message;
        // A gravação que chegou lá e demorou, ou foi cortada no meio, pode ter sido feita: pelo outro endereço seria outra
        if (method !== "GET" && !NEVER_ARRIVED.has(reason)) throw coded("gerencia_error", "O GerencIA não respondeu a tempo. Confira lá se foi feito antes de pedir de novo.", { motivo: reason });
      }
    }
    throw coded("gerencia_error", "O GerencIA não respondeu. Confira se ele está ligado.", { motivo: reason });
  }

  /** Reads the bills again (2 months back, 4 ahead) and tells the screens when something changed. */
  refresh() {
    if (this.busy) return this.busy;
    this.busy = (async () => {
      const before = JSON.stringify(this.state);
      let noResponse = false; // it did not answer (still opening, after a power cut): soon again
      if (!this.enabled()) {
        // turned off here: nothing is read; desligado tells the screen why, encontrado whether it is installed
        this.state = { ligado: false, desligado: true, encontrado: !!this.info(), contas: [], categorias: [], erro: null, versao: null, at: null };
        this.lastLog = "";
      } else if (!this.info()) {
        this.state = { ligado: false, contas: [], categorias: [], erro: null, versao: null, at: null };
      } else {
        try {
          const t = new Date();
          const out = await this.request("GET", `/api/integracao/contas?de=${toIsoDay(addDays(t, -62))}&ate=${toIsoDay(addDays(t, 124))}`);
          // avisos (GerencIA 1.61.0): os do Início de lá, sem as contas (já estão aqui); painel: /app/<slug> de lá paga_com_data (GerencIA 1.199.0):
          // lá, uma conta pode ser paga num dia que já passou cofrinhos (GerencIA 1.209.0): o dinheiro de cada criança, para a mesada pelos pontos
          // (services/allowance.js) no_mes: ela pode cair no último dia do mês ou no último dia útil, se ele diz que sabe (como o repete)
          this.state = { ligado: true, ...Object.fromEntries(["paga_com_data", "paga_sem_prazo"].filter((k) => (this.info() || {})[k] === true).map((k) => [k, true])), contas: out.contas || [], categorias: out.categorias || [], ...(Array.isArray(out.cofrinhos) ? { cofrinhos: out.cofrinhos.filter((c) => c && typeof c.nome === "string").slice(0, 20) } : {}), repete: Array.isArray(out.repete) ? out.repete.filter((r) => typeof r === "string").slice(0, 10) : [], ...(Array.isArray(out.no_mes) && ["ultimo_dia", "ultimo_dia_util"].every((x) => out.no_mes.includes(x)) ? { no_mes: ["ultimo_dia", "ultimo_dia_util"] } : {}), avisos: Array.isArray(out.avisos) ? out.avisos.slice(0, 20) : [], painel: typeof out.painel === "string" && /^\/app\/[a-z0-9_]+$/.test(out.painel) ? out.painel : null, erro: null, versao: out.versao || null, at: new Date().toISOString() };
        } catch (err) {
          this.state = { ...this.state, ligado: true, erro: err.message };
          noResponse = !err.http;
          if (this.lastLog !== err.message) this.log.warn(`GerencIA: ${err.message}${err.motivo ? ` (${err.motivo})` : ""}`);
          this.lastLog = err.message;
        }
      }
      if (this.state.ligado && !this.state.erro && this.lastLog !== "ok") {
        this.log.info(`GerencIA ${this.state.versao || ""} conectado: ${this.state.contas.length} contas`);
        this.lastLog = "ok";
      }
      this.deNovo(noResponse);
      const now = JSON.stringify({ ...this.state, at: null });
      if (now !== JSON.stringify({ ...JSON.parse(before), at: null })) this.onChange();
    })().finally(() => {
      this.busy = null;
    });
    return this.busy;
  }

  /** Every minute while someone has the app open, every 10 minutes otherwise. */
  start(isWatched) {
    let last = 0;
    const tick = () => {
      const every = isWatched() ? 60000 : 600000;
      if (Date.now() - last >= every) {
        last = Date.now();
        this.refresh().catch(() => {});
      }
    };
    tick();
    this.timer = setInterval(tick, 15000);
  }

  async act(action, body) {
    const out = await this.request("POST", `/api/integracao/${action}`, body).catch((err) => {
      if (err.motivo) this.log.warn(`GerencIA: ${action} sem resposta (${err.motivo})`);
      if (err.motivo) this.deNovo(true); // a leitura de daqui a 5 segundos mostra se foi feito
      throw err;
    });
    await this.refresh();
    return out;
  }
}
