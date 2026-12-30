// O gasto de um conserto no GerencIA. O GerencIA deixa em /share/gerencia/integracao.json o endereço dele na rede interna dos apps e uma chave; aqui
// só lemos esse arquivo e chamamos /api/integracao/nova, quando a pessoa pede na janela.
import fs from "node:fs";
import path from "node:path";

const coded = (code, message) => Object.assign(new Error(message), { code });
const NO_ANSWER = "O GerencIA não respondeu.";
// o pedido que nem chegou pode ir pelo outro endereço; o que chegou e demorou, não: seria outro gasto
const NEVER_ARRIVED = new Set(["ECONNREFUSED", "ENOTFOUND", "EAI_AGAIN", "EHOSTUNREACH", "ENETUNREACH"]);
const noAccent = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export class Gerencia {
  constructor({ shareDir, log, pedir: askFor = fetch }) {
    this.file = path.join(shareDir, "gerencia", "integracao.json");
    this.log = log;
    this.pedir = askFor;
  }

  /** O arquivo da ligação, ou null: sem o GerencIA, ou com a ligação desligada lá. */
  info() {
    try {
      const j = JSON.parse(fs.readFileSync(this.file, "utf8"));
      return j && j.url && j.chave && j.recebimentos ? j : null;
    } catch {
      return null;
    }
  }

  async request(method, route, body) {
    const info = this.info();
    if (!info) throw coded("sem_gerencia", "O GerencIA não está ligado neste Home Assistant.");
    for (const base of [info.url, info.ip_url].filter(Boolean)) {
      try {
        const res = await this.pedir(`${base}${route}`, {
          method,
          headers: { authorization: `Bearer ${info.chave}`, "x-app": "ResolvIA", ...(body ? { "content-type": "application/json" } : {}) },
          body: body ? JSON.stringify(body) : undefined,
          signal: AbortSignal.timeout(15000),
        });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) throw Object.assign(coded("gerencia", out.erro || NO_ANSWER), { http: true });
        return out;
      } catch (err) {
        if (err.http) throw err;
        const reason = (err.cause && err.cause.code) || err.message;
        this.log.warn(`GerencIA: ${reason}`);
        if (method !== "GET" && !NEVER_ARRIVED.has(reason)) throw coded("gerencia", "O GerencIA demorou a responder. Confira lá se o gasto entrou.");
      }
    }
    throw coded("gerencia", NO_ANSWER);
  }

  /** Lança o gasto, já pago, no dia do conserto; na categoria de manutenção, se a casa tem uma. Devolve o id de lá. */
  async postEntry(c, room = "") {
    let category = "";
    try {
      const { categorias: categories = [] } = await this.request("GET", `/api/integracao/contas?de=${c.data}&ate=${c.data}`);
      category = (categories.find((x) => /manuten|consert|reparo/.test(noAccent(x.nome))) || {}).id || "";
    } catch (err) {
      if (err.code === "sem_gerencia") throw err;
    }
    const what = c.oque || "Conserto";
    const out = await this.request("POST", "/api/integracao/nova", { descricao: `${what} · ${c.nome}`.slice(0, 120), valor: c.valor, vencimento: c.data, pago: true, categoria: category, obs: room.slice(0, 200) });
    return String(out.id || "sim");
  }
}
