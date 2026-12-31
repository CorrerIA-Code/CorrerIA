// As marcações (Tomei, Paguei, Feito) e os pontos que passaram do tempo em que o Agora, os gráficos e o Relatório contam por eles. Antes saíam; agora
// ficam aqui, por mês, num documento à parte (data/tables.js): o app lê só quando alguém pede (a folha do médico, um período antigo do placar), e o
// dia a dia continua leve.
import { followKey, msOfTurn } from "./series.js";
import { toIsoDay } from "../shared/dates.js";

export const KEEP_CHECKS_DAYS = 120; // as marcações de Feito e de Pular nos dados de todo dia; o Relatório conta por elas e, antes disso, pelo histórico
const KEEP_POINTS_DAYS = 400; // e os pontos
const LOG_AT_HAND = 3000; // e as linhas do Extrato
const DAY = 86400000;
const MONTH_RE = /^\d{4}-\d{2}$/;
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const READ_FOR = 60000; // quanto o que foi lido fica na memória: quem abre um mês antigo costuma pedir o seguinte
const object = (v) => !!v && typeof v === "object" && !Array.isArray(v);
const monthOf = (ms) => toIsoDay(new Date(ms)).slice(0, 7);
const endOfMonth = (month) => new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 1).getTime();
const counts = (l) => l.type !== "fechou";

/** Quando a marcação conta: o dia em que foi feita ou, feita antes, o dia dela, que está no fim da chave. */
export const markTime = (key, mark) => Math.max(Date.parse(mark && mark.at) || 0, msOfTurn(key.slice(key.lastIndexOf("|") + 1)) || 0);

/** O documento lido, só com o que vale. */
export function cleanOld(raw) {
  const out = { desde: "", marcas: {}, extrato: {}, pontos: {} };
  if (!object(raw)) return out;
  if (DAY_RE.test(raw.desde || "")) out.desde = raw.desde;
  const months = (v) => Object.entries(object(v) ? v : {}).filter(([m]) => MONTH_RE.test(m));
  for (const [m, marks] of months(raw.marcas)) if (object(marks)) out.marcas[m] = Object.fromEntries(Object.entries(marks).filter(([, v]) => object(v) && Number.isFinite(Date.parse(v.at))));
  for (const key of ["extrato", "pontos"]) for (const [m, list] of months(raw[key])) if (Array.isArray(list)) out[key][m] = list.filter((x) => object(x) && Number.isFinite(Date.parse(x.at)));
  return out;
}

export class OldRecords {
  constructor({ banco, log }) {
    this.banco = banco;
    this.log = log;
    this.kept = null;
    this.lineTimes = {}; // {mês: as horas das linhas do extrato}, para contar um período sem abrir o documento
    this.desde = "";
    try {
      this._remember(this._read());
    } catch (err) {
      log.warn(`Não consegui ler as marcações antigas: ${err.message}`);
    }
  }

  _read() {
    if (this.kept) return this.kept;
    this.kept = cleanOld(this.banco.lerSe("antigas"));
    clearTimeout(this.timer);
    this.timer = setTimeout(() => (this.kept = null), READ_FOR);
    this.timer.unref();
    return this.kept;
  }

  _remember(d) {
    this.desde = d.desde;
    this.lineTimes = Object.fromEntries(Object.entries(d.extrato).map(([m, list]) => [m, list.filter(counts).map((l) => Date.parse(l.at))]));
  }

  _write(d) {
    this.kept = null;
    this.banco.gravar("antigas", d);
    this._remember(d);
  }

  /** O primeiro dia com todas as marcações guardadas: até a versão que passou a guardar, elas saíam depois de uns 4 meses. */
  begin(day) {
    if (this.desde) return;
    this._write({ ...this._read(), desde: day });
  }

  /** Põe aqui o que sai dos dados de todo dia. Levanta o erro quando não gravou: quem chama só tira de lá depois. */
  keep({ marks = {}, log = [], points = [] }) {
    const d = this._read();
    const add = (group, at) => (d[group][monthOf(at)] ||= group === "marcas" ? {} : []);
    for (const [k, v] of Object.entries(marks)) add("marcas", markTime(k, v))[k] = v;
    const seen = new Map(); // o que já está em cada mês: o app fechou depois de gravar aqui e antes de tirar de lá
    const put = (group, x, mark) => {
      const list = add(group, Date.parse(x.at));
      if (!seen.has(list)) seen.set(list, new Set(list.map(mark)));
      if (seen.get(list).has(mark(x))) return;
      seen.get(list).add(mark(x));
      list.push(x);
    };
    for (const l of log) put("extrato", l, (o) => `${o.id}|${o.at}`);
    for (const e of points) put("pontos", e, (o) => `${o.key}|${o.at}`);
    this._write(d);
  }

  /** Traz para cá o que passou do tempo nos dados de todo dia (data/store.js). Sem conseguir gravar aqui, fica tudo lá. Diz se tirou alguma coisa. */
  retire({ data, nova: isNew, arquivo: file }, now) {
    const sc = data.score;
    // os pontos do período de agora ficam: o placar pode ir até 2 anos
    const since = Math.min(now - KEEP_POINTS_DAYS * DAY, sc.current ? new Date(`${sc.current.start}T00:00:00`).getTime() : Infinity);
    const isOld = (x) => !(Date.parse(x.at) >= since);
    const marks = Object.fromEntries(Object.entries(data.checks).filter(([k, v]) => !(now - markTime(k, v) < KEEP_CHECKS_DAYS * DAY)));
    const points = sc.entries.filter(isOld);
    const log = sc.log.filter((l, i) => isOld(l) || i < sc.log.length - LOG_AT_HAND);
    const some = points.length > 0 || log.length > 0 || Object.keys(marks).length > 0;
    try {
      if (some) this.keep({ marks, log, points });
      const d = new Date(now);
      if (!isNew && !file.ruim) this.begin(toIsoDay(new Date(d.getFullYear(), d.getMonth(), d.getDate() - KEEP_CHECKS_DAYS + 1)));
    } catch (err) {
      this.log.warn(`As marcações antigas ficaram onde estavam: ${err.message}`);
      return false;
    }
    for (const k of Object.keys(marks)) delete data.checks[k];
    const gone = new Set([...points, ...log]);
    sc.entries = sc.entries.filter((e) => !gone.has(e));
    sc.log = sc.log.filter((l) => !gone.has(l));
    return some;
  }

  /** As marcações dos meses que chegam a ms ou depois. */
  marksFrom(ms) {
    return Object.assign({}, ...Object.entries(this._read().marcas).filter(([m]) => endOfMonth(m) > ms).map(([, marks]) => marks));
  }

  /** Os pontos de ms em diante que já saíram dos dados de todo dia. */
  pointsFrom(ms) {
    if (Date.now() - ms < KEEP_POINTS_DAYS * DAY) return []; // todos ainda estão lá
    return Object.entries(this._read().pontos).filter(([m]) => endOfMonth(m) > ms).flatMap(([, list]) => list).filter((x) => Date.parse(x.at) >= ms);
  }

  /** Quantas linhas do extrato há de from até antes de to (ms). */
  countLines(from, to) {
    return Object.entries(this.lineTimes).reduce((n, [m, times]) => n + (endOfMonth(m) > from ? times.filter((t) => t >= from && t < to).length : 0), 0);
  }

  /** As linhas do extrato de um período, da mais nova para a mais velha, antes da beforeId. */
  lines(beforeId, limit, from, to) {
    if (limit <= 0 || !this.countLines(from, to)) return [];
    return Object.values(this._read().extrato).flat().filter((l) => counts(l) && Date.parse(l.at) >= from && Date.parse(l.at) < to && !(beforeId && l.id >= beforeId)).sort((a, b) => b.id - a.id).slice(0, limit);
  }

  /** Um evento voltou com outro uid: o que é dele segue (data/series.js). */
  follow(swaps, follows = (k) => followKey(k, swaps)) {
    if (!swaps || !swaps.size || !this.desde) return;
    const olds = [...swaps.keys()];
    const his = (k) => olds.some((o) => String(k || "").includes(o));
    const d = this._read();
    let changed = false;
    for (const marks of Object.values(d.marcas)) {
      for (const k of Object.keys(marks).filter(his)) {
        const to = follows(k);
        if (to === k) continue;
        marks[to] = marks[k];
        delete marks[k];
        changed = true;
      }
    }
    for (const x of [...Object.values(d.extrato), ...Object.values(d.pontos)].flat()) {
      if (!his(x.key)) continue;
      const to = follows(x.key);
      changed ||= to !== x.key;
      x.key = to;
    }
    if (changed) this._write(d);
  }

  /** Tudo, para o Exportar, o backup e a cópia de antes; sem conseguir ler, undefined, que não vai no arquivo. */
  all() {
    try {
      const { desde: since, marcas: marks, extrato: log, pontos: points } = this._read();
      return { desde: since, marcas: marks, extrato: log, pontos: points };
    } catch (err) {
      this.log.warn(`Não consegui ler as marcações antigas: ${err.message}`);
      return undefined;
    }
  }

  /** As de outro lugar (um backup, um arquivo) no lugar destas; sem elas, nenhuma. O banco que não grava não segura a troca dos dados. */
  replace(raw) {
    try {
      this._write(cleanOld(raw));
    } catch (err) {
      this.log.warn(`Não consegui trocar as marcações antigas: ${err.message}`);
    }
  }
}
