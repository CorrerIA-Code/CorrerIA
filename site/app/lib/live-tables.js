// As tabelas que mudam por decisão de fora (lei, lista do governo): a original fica no GitHub (CorrerIA-Code/.github, pasta tables), e cada casa baixa uma cópia por dia
// para /data/tabelas. Vale a mais nova entre a baixada e a que veio com o módulo; sem internet, ou com uma tabela que não confere, fica a que estava. O mesmo
// que o shared/python/live_tables.py.
//
// Cada tabela: {name, updated: "AAAA-MM-DD", source, data}. Quem usa dá o que confere o data (lança um erro).
import fs from "node:fs";
import path from "node:path";

export const BASE = process.env.TABELAS_URL || "https://raw.githubusercontent.com/CorrerIA-Code/.github/main/tables";
const MAX_BYTES = 2 * 1024 * 1024;
const HOUR = 3600000;
const [EVERY, RETRY] = [23 * HOUR, 6 * HOUR]; // quem corrige a tabela não espera uma semana para as casas receberem

function check(table, name, valid, now) {
  if (!table || table.name !== name) throw new Error("não é esta tabela");
  const day = /^\d{4}-\d{2}-\d{2}$/.test(table.updated) ? Date.parse(`${table.updated}T12:00:00Z`) : NaN;
  if (!(day <= now + 3 * 24 * HOUR)) // now infinito: a que veio com o módulo vale sempre, mesmo com o relógio da máquina atrasado
    throw new Error("a data não vale");
  valid(table.data);
  return table;
}

export class LiveTables {
  /** valid: {nome: o que confere o data}. bundled: a pasta que vem com o módulo; saved: a das baixadas. */
  constructor({ valid, bundled, saved, log = { info() {}, warn() {} }, changed = () => {}, base = BASE, get = (...a) => fetch(...a), clock = () => Date.now() }) {
    Object.assign(this, { valid, bundled, saved, log, changed, base, get, clock });
    this.tables = new Map();
    this.tried = new Map(); // nome: [quando, deu certo]
  }

  read(folder, name) {
    return check(JSON.parse(fs.readFileSync(path.join(folder, `${name}.json`), "utf8")), name, this.valid[name], folder === this.bundled ? Infinity : this.clock());
  }

  /** A tabela que vale agora. */
  table(name) {
    if (!this.tables.has(name)) {
      let best = this.read(this.bundled, name);
      try {
        const saved = this.read(this.saved, name);
        if (saved.updated >= best.updated) best = saved;
      } catch {
        // nenhuma baixada, ou uma que não confere mais: vale a do módulo
      }
      this.tables.set(name, best);
    }
    return this.tables.get(name);
  }

  data(name) {
    return this.table(name).data;
  }

  async download(name) {
    const r = await this.get(`${this.base}/${name}.json`, { headers: { "user-agent": "CorrerIA", accept: "application/json" }, redirect: "error", signal: AbortSignal.timeout(20000) });
    if (!r.ok) throw new Error(`o GitHub respondeu ${r.status}`);
    const raw = await r.text();
    if (raw.length > MAX_BYTES) throw new Error("a tabela veio grande demais");
    return [raw, check(JSON.parse(raw), name, this.valid[name], this.clock())];
  }

  save(name, raw) {
    fs.mkdirSync(this.saved, { recursive: true });
    const file = path.join(this.saved, `${name}.json`);
    fs.writeFileSync(`${file}.tmp`, raw);
    fs.renameSync(`${file}.tmp`, file);
  }

  /** Uma vez por dia; falhou, de novo em 6 horas. O dia da última vez é o do arquivo, para um reinício não perguntar tudo de novo. */
  due(name) {
    let [when, ok] = this.tried.get(name) || [0, false];
    if (!when) {
      try {
        [when, ok] = [fs.statSync(path.join(this.saved, `${name}.json`)).mtimeMs, true];
      } catch {
        // nunca baixou
      }
    }
    return this.clock() - when >= (ok ? EVERY : RETRY);
  }

  /** Para a tela: [{nome, conferida, fonte}], com o nome que a pessoa lê, só das que estão em titles. */
  list(titles) {
    return Object.keys(titles).map((name) => ({ nome: titles[name], conferida: this.table(name).updated, fonte: this.table(name).source }));
  }

  /** Baixa as que estão na hora (force: todas); devolve os nomes das que mudaram e das que não vieram. */
  async refresh({ force = false } = {}) {
    const out = { changed: [], failed: [] };
    for (const name of Object.keys(this.valid)) {
      if (!force && !this.due(name)) continue;
      this.tried.set(name, [this.clock(), false]);
      const old = this.table(name), before = old.updated;
      try {
        const [raw, fresh] = await this.download(name);
        this.save(name, raw);
        this.tried.set(name, [this.clock(), true]);
        if (fresh.updated < before || (fresh.updated === before && JSON.stringify(fresh) === JSON.stringify(old))) continue; // corrigida duas vezes no mesmo dia também vale
        this.tables.set(name, fresh);
        this.log.info(`Tabela ${name}: nova, de ${fresh.updated}`);
        this.changed(name);
        out.changed.push(name);
      } catch (err) {
        out.failed.push(name);
        this.log.warn(`Tabela ${name}: fica a de ${before} (${err.message})`);
      }
    }
    return out;
  }
}
