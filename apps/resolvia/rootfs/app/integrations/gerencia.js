// O gasto de um conserto no GerencIA. O GerencIA deixa em /share/gerencia/integracao.json o endereço dele na rede interna dos apps e uma chave; aqui
// só lemos esse arquivo e chamamos /api/integracao/nova, quando a pessoa pede na janela.
import path from "node:path";
import { foldKeepSpaces } from "../shared/text.js";
import { readLink } from "../shared/app-link.js";
import { NAME, TEXT } from "../shared/text-sizes.js";

const coded = (code, message) => Object.assign(new Error(message), { code });
const NO_ANSWER = "O GerencIA não respondeu.";
// o pedido que nem chegou pode ir pelo outro endereço; o que chegou e demorou, não: seria outro gasto
const NEVER_ARRIVED = new Set(["ECONNREFUSED", "ENOTFOUND", "EAI_AGAIN", "EHOSTUNREACH", "ENETUNREACH"]);

const cut = (text, max) => (text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text);
/** «Trocar a borracha · Carla», no tamanho que o GerencIA guarda: o que foi feito encolhe, e quem fez fica. */
function describe(what, who) {
  const room = Math.max(60, NAME - who.length - 3);
  return cut(`${cut(what, room)} · ${who}`, NAME);
}

export class Gerencia {
  constructor({ shareDir, log, pedir: askFor = fetch }) {
    this.file = path.join(shareDir, "gerencia", "integracao.json");
    this.log = log;
    this.pedir = askFor;
  }

  /** O arquivo da ligação, ou null: sem o GerencIA, ou com a ligação desligada lá. */
  info() {
    return readLink(this.file, (j) => j.url && j.chave && j.recebimentos);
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

  /** Lança o gasto, já pago, no dia do conserto; na categoria de manutenção, se a casa tem uma. O que não coube no nome vai nas observações. Devolve o id de lá. */
  async postEntry(c, room = "") {
    let category = "";
    try {
      const { categorias: categories = [] } = await this.request("GET", `/api/integracao/contas?de=${c.data}&ate=${c.data}`);
      category = (categories.find((x) => /manuten|consert|reparo/.test(foldKeepSpaces(x.nome))) || {}).id || "";
    } catch (err) {
      if (err.code === "sem_gerencia") throw err;
    }
    const what = c.oque || "Conserto";
    const name = describe(what, c.nome);
    const notes = [name.startsWith(what) ? "" : what, room].filter(Boolean).join(" · ");
    const out = await this.request("POST", "/api/integracao/nova", { descricao: name, valor: c.valor, vencimento: c.data, pago: true, categoria: category, obs: cut(notes, TEXT) });
    return String(out.id || "sim");
  }
}
