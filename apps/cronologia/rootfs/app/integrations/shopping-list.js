// O Pôr na lista do remédio que está acabando: a lista de compras do EconomIA (o app de compras da mesma família, 1.151.0 ou mais novo). Ele deixa
// em /share/economia/integracao.json o endereço, uma chave e de quais apps aceita pedidos (compras_de): só com o CronologIA ali (a chave Remédios do
// CronologIA, na Reposição de lá) o botão aparece. Só o nome do remédio vai; quem toma, a dose e quanto resta ficam aqui.
import fs from "node:fs";
import path from "node:path";
import { foldText } from "../services/kinds.js";

const coded = (code, message, more) => Object.assign(new Error(message), { code }, more);
export const DOES_NOT_SHARE = "O EconomIA não está compartilhando. Lá, ligue Mais › Configurações › Opções › Reposição › Remédios do CronologIA.";
const SILENCED = "O EconomIA não respondeu.";
export const IS_VALID = 10 * 60 * 1000;

export class Shopping {
  constructor({ shareDir, log, onChange = () => {}, prazo: dueDate = 8000 }) {
    this.file = path.join(shareDir, "economia", "integracao.json");
    this.log = log;
    this.onChange = onChange;
    this.prazo = dueDate;
    this.sabe = new Map(); // nome → {em, na}
    this.busy = null;
    this.dito = "";
    this.recusa = DOES_NOT_SHARE;
  }

  /** O que tem de estar no arquivo de lá para pedir. A Hora de sair olha outro campo (services/leave-notice.js). */
  isAccepted(j) {
    return String(j.compras || "").startsWith("/api/") && Array.isArray(j.compras_de) && j.compras_de.includes("CronologIA");
  }

  caminho(info) {
    return info.compras;
  }

  /** O endereço e a chave de lá; null sem o EconomIA ou quando ele não aceita pedidos daqui. */
  info() {
    try {
      const j = JSON.parse(fs.readFileSync(this.file, "utf8"));
      return j && j.chave && (j.url || j.ip_url) && this.isAccepted(j) ? j : null;
    } catch {
      return null;
    }
  }

  async pedir(method, query = "", body = null) {
    const info = this.info();
    if (!info) throw coded("economia_off", this.recusa);
    for (const base of [info.url, info.ip_url].filter(Boolean)) {
      let res;
      try {
        res = await fetch(`${String(base).replace(/\/+$/, "")}${this.caminho(info)}${query}`, {
          method,
          headers: { authorization: `Bearer ${info.chave}`, "x-app": "CronologIA", ...(body ? { "content-type": "application/json" } : {}) },
          body: body ? JSON.stringify(body) : undefined,
          signal: AbortSignal.timeout(this.prazo),
        });
      } catch {
        continue; // o outro endereço
      }
      const out = await res.json().catch(() => null);
      if (res.ok && out && typeof out === "object") return out;
      if (res.status === 401 || res.status === 403) throw coded("economia_off", this.recusa);
      throw coded("economia_error", res.status === 400 && out && out.erro ? String(out.erro).slice(0, 300) : "O EconomIA não aceitou o pedido. Atualize o EconomIA.");
    }
    throw coded("economia_error", SILENCED);
  }

  /** Se o remédio está na lista de lá, pelo que ele disse por último. */
  naLista(name) {
    return (this.sabe.get(foldText(name)) || {}).na === true;
  }

  guarda(name, na) {
    const changed = this.naLista(name) !== na;
    this.sabe.set(foldText(name), { em: Date.now(), na });
    return changed;
  }

  /** Pergunta de cada nome que não sabe, ou que soube há mais de 10 minutos (quem compra dá baixa por lá). Uma volta por vez. */
  olha(names) {
    if (this.busy) return this.busy;
    const stillMissing = [...new Set(names)].filter((n) => !(Date.now() - (this.sabe.get(foldText(n)) || { em: 0 }).em < IS_VALID));
    if (!stillMissing.length || !this.info()) return Promise.resolve();
    this.busy = (async () => {
      let changed = false;
      for (const name of stillMissing) {
        let na = this.naLista(name);
        try {
          na = (await this.pedir("GET", `?nome=${encodeURIComponent(name)}`)).na_lista === true;
          this.dito = "";
        } catch (err) {
          if (this.dito !== err.message) this.log.warn(`EconomIA: ${err.message}`);
          this.dito = err.message;
        }
        if (this.guarda(name, na)) changed = true;
      }
      if (changed) this.onChange();
    })().finally(() => {
      this.busy = null;
    });
    return this.busy;
  }

  /**
   * O Pôr na lista e o Tirar da lista: {na_lista, texto} (o texto é o de lá, com o nome da lista). Desfazer, no Pôr do Desfazer: o item que acabou
   * de sair volta como era (a quantidade, o setor e as listas). Um EconomIA de antes não conhece.
   */
  async muda(name, by, undo = false) {
    const out = await this.pedir("POST", "", { nome: name, acao: by ? "lista" : "tirar_lista", ...(by && undo ? { desfazer: true } : {}) });
    const na = out.na_lista === true;
    if (this.guarda(name, na)) this.onChange();
    return { na_lista: na, texto: typeof out.texto === "string" ? out.texto.slice(0, 300) : "" };
  }
}
