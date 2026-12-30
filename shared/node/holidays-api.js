// Os feriados nacionais da BrasilAPI (GET /api/feriados/{versão}/{ano}), guardados por ano em /data/feriados.json: busca uma
// vez cada ano (o de hoje e, em dezembro, o que vem); falhou, espera RETRY_HOURS e segue com a conta do shared/holidays.js.
// Só o servidor usa (fs e fetch). O mesmo arquivo no CronologIA e no ResolvIA.
import fs from "node:fs";
import path from "node:path";
import { apiVersion } from "./api-versions.js";
import { assign, fromApiNow } from "./holidays.js";

export const RETRY_HOURS = 6;

/** {AAAA-MM-DD: nome} do ano, pela BrasilAPI (sem o nome do app no pedido, ela responde 403). */
export async function fromApi(year, { base, app = "CronologIA", timeout = 15000 } = {}) {
  const r = await fetch(`${base}/feriados/${apiVersion("brasilapi_holidays")}/${Number(year)}`, { headers: { accept: "application/json", "user-agent": `${app}/1.0 (Home Assistant)` }, signal: AbortSignal.timeout(timeout) });
  if (!r.ok) throw new Error(`BrasilAPI: ${r.status}`);
  const itemList = await r.json();
  const out = {};
  for (const x of Array.isArray(itemList) ? itemList : []) {
    const d = String((x && x.date) || "");
    const n = String((x && x.name) || "").trim();
    if (new RegExp(`^${Number(year)}-\\d\\d-\\d\\d$`).test(d) && n && !out[d]) out[d] = n.slice(0, 60);
  }
  if (Object.keys(out).length < 5) throw new Error("A BrasilAPI não trouxe os feriados.");
  return Object.fromEntries(Object.entries(out).sort(([a], [b]) => a.localeCompare(b)));
}

/** O ano de hoje e, em dezembro, o que vem. */
export const yearsNeeded = (today = new Date()) => [today.getFullYear(), ...(today.getMonth() === 11 ? [today.getFullYear() + 1] : [])];

export class HolidaysApi {
  /** address: () => o endereço da BrasilAPI de agora (a tabela service-addresses, que muda com o módulo ligado). */
  constructor({ dir, address, log = { info() {}, warn() {} }, app = "CronologIA" }) {
    this.arq = path.join(dir, "feriados.json");
    this.log = log;
    this.app = app;
    this.address = address;
    this.andando = null;
  }

  ler() {
    try {
      const c = JSON.parse(fs.readFileSync(this.arq, "utf8"));
      return c && typeof c === "object" && !Array.isArray(c) ? c : {};
    } catch {
      return {};
    }
  }

  gravar(c) {
    const tmp = `${this.arq}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(c));
    fs.renameSync(tmp, this.arq);
  }

  /** Põe os anos guardados no shared/holidays.js. */
  carregar() {
    const c = this.ler();
    return assign(c.anos);
  }

  /** Busca os anos que faltam; devolve os buscados agora. Uma busca de cada vez. */
  atualizar(today = new Date()) {
    if (!this.andando) this.andando = this._refresh(today).finally(() => (this.andando = null));
    return this.andando;
  }

  async _refresh(today) {
    const c = this.ler();
    const years = c.anos && typeof c.anos === "object" && !Array.isArray(c.anos) ? c.anos : {};
    const stillMissing = yearsNeeded(today).filter((a) => !years[a] || !Object.keys(years[a]).length);
    if (!stillMissing.length || (c.falhou_em && Date.now() - Date.parse(c.falhou_em) < RETRY_HOURS * 3600000)) return [];
    const done = [];
    let failed = false;
    for (const a of stillMissing) {
      try {
        years[a] = await fromApi(a, { base: this.address(), app: this.app });
        done.push(a);
      } catch (e) {
        failed = true;
        this.log.warn(`Feriados de ${a}: ${e.message}`);
      }
    }
    const newItem = { anos: Object.fromEntries(Object.keys(years).sort().slice(-6).map((a) => [a, years[a]])), buscado_em: new Date().toISOString() };
    if (failed) newItem.falhou_em = newItem.buscado_em;
    this.gravar(newItem);
    this.carregar();
    if (done.length) this.log.info(`Feriados da BrasilAPI: ${done.join(", ")}`);
    return done;
  }

  /** {ano: {data: nome}} do ano passado ao que vem, os que vieram da BrasilAPI (a tela calcula o resto). */
  toScreen(today = new Date()) {
    const allItems = fromApiNow();
    const a = today.getFullYear();
    return Object.fromEntries([a - 1, a, a + 1].filter((x) => allItems[x]).map((x) => [String(x), allItems[x]]));
  }
}
