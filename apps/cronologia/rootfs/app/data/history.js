// O histórico que os gráficos que importam pedem e o app não guardava. Cada dia fechado, por calendário: as rotinas e manutenções esperadas e
// feitas, quem fez cada uma, e as doses de remédio no horário, atrasadas (com os minutos) e esquecidas; e o contador de cada mês. Fica no banco
// (data/tables.js): os dias pelo prazo que a casa escolheu, os meses por três anos ou mais. Só números e os nomes de quem já está no app (quem fez), nunca o nome dos itens. O que
// não deu para ler nunca é gravado por cima. O dia fechado se acerta enquanto as marcações dele existem (acertado): o feito que veio depois do dia
// entra.
import { parseKind, occurrenceKey, awayOn, afterStuck, thousands, waitDevice } from "../services/kinds.js";
import { oneMany } from "../reports/report-texts.js";
import { holiday } from "../shared/holidays.js";
import { KEEP_CHECKS_DAYS } from "./old-records.js";
import { toIsoDay } from "../shared/dates.js";
import { daysOf } from "../shared/kept-copies.js";
import { NAME } from "../shared/text-sizes.js";

const MONTHS_KEPT = 36; // o contador de cada mês fica pelo menos três anos
export const DAYS_BACK = 90; // na primeira vez: os últimos 90 dias (as marcações ficam 120)
export const MIN_DAYS = 14; // com menos dias que isso, o gráfico diz quanto histórico falta
export const MIN_MONTHS = 2;
export const MARK_DAYS = KEEP_CHECKS_DAYS; // o dia de hoje menos (MARK_DAYS - 1): o primeiro com todas as marcações
const DAY = 86400000;
const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const LONG_MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const pad = (n) => String(n).padStart(2, "0");
const noon = (ymd) => new Date(`${ymd}T12:00:00`);
export const sumDays = (ymd, n) => toIsoDay(new Date(noon(ymd).getTime() + n * DAY));
const between = (a, b) => Math.round((noon(b) - noon(a)) / DAY);
const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || ""));
const isMonth = (s) => /^\d{4}-\d{2}$/.test(String(s || ""));
const nameOf = (s) => String(s || "").trim().slice(0, NAME) || "Sem nome";
const OLD_NAME = 40; // onde o nome de quem fez parava nos dias fechados por uma versão antiga

/** O nome inteiro de quem um dia antigo guardou cortado, quando uma pessoa só do histórico começa assim; os outros ficam como estão. */
export function wholeNames(h) {
  const byCut = new Map();
  for (const r of [h.dias, h.meses].flatMap((x) => Object.values(x || {})).flatMap((cals) => Object.values(cals || {})))
    for (const n of Object.keys((r || {}).pes || {})) {
      const cut = n.slice(0, OLD_NAME).trim();
      if (n.length > OLD_NAME) byCut.set(cut, byCut.has(cut) && byCut.get(cut) !== n ? "" : n);
    }
  return (name) => byCut.get(name.trim()) || name;
}
const short = (ymd) => `${Number(ymd.slice(8, 10))}/${Number(ymd.slice(5, 7))}`;
const pct = (a, b) => (b ? Math.round((a / b) * 100) : null);

const empty = () => ({ e: 0, f: 0, pes: {}, d: { t: 0, a: 0, p: 0, min: 0 } });

/** Soma o registro b em a (de um calendário, num dia ou num mês); com vezes = -1, tira (nunca abaixo de zero). */
function sum(a, b, times = 1) {
  const more = (x, y) => Math.max(0, x + times * (y || 0));
  a.e = more(a.e, b.e);
  a.f = more(a.f, b.f);
  for (const [n, x] of Object.entries(b.pes || {})) {
    const o = a.pes[n] || (a.pes[n] = { r: 0, m: 0 });
    o.r = more(o.r, x.r);
    o.m = more(o.m, x.m);
  }
  for (const k of ["t", "a", "p", "min"]) a.d[k] = more(a.d[k], b.d && b.d[k]);
  return a;
}

/** Um registro lido do arquivo, só com números (o que não for, sai). */
function log(r) {
  const n = (v) => (Number.isFinite(v) && v > 0 ? Math.round(v) : 0);
  const out = empty();
  if (!r || typeof r !== "object") return out;
  out.e = n(r.e);
  out.f = Math.min(n(r.f), out.e);
  for (const [name, x] of Object.entries(r.pes && typeof r.pes === "object" ? r.pes : {})) if (x && typeof x === "object") out.pes[nameOf(name)] = { r: n(x.r), m: n(x.m) };
  for (const k of ["t", "a", "p", "min"]) out.d[k] = n(r.d && r.d[k]);
  return out;
}

function cleaned(raw) {
  const h = { versao: 1, desde: "", fechado: "", dias: {}, meses: {} };
  if (!raw || typeof raw !== "object") return h;
  if (isDay(raw.desde)) h.desde = raw.desde;
  if (isDay(raw.fechado)) h.fechado = raw.fechado;
  for (const [k, cals] of Object.entries(raw.dias && typeof raw.dias === "object" ? raw.dias : {})) {
    if (!isDay(k) || !cals || typeof cals !== "object") continue;
    h.dias[k] = {};
    for (const [cal, r] of Object.entries(cals)) if (/^calendar\.[a-z0-9_]+$/.test(cal)) h.dias[k][cal] = log(r);
  }
  for (const [k, cals] of Object.entries(raw.meses && typeof raw.meses === "object" ? raw.meses : {})) {
    if (!isMonth(k) || !cals || typeof cals !== "object") continue;
    h.meses[k] = {};
    for (const [cal, r] of Object.entries(cals)) if (/^calendar\.[a-z0-9_]+$/.test(cal)) h.meses[k][cal] = log(r);
  }
  return h;
}

/** O dia de uma marcação pela chave dela (`cal|uid|2026-12-20…` ou `…|20261220T080000`). */
export function keyDay(key) {
  const p = String(key || "").split("|");
  const v = p[p.length - 1] || "";
  if (isDay(v.slice(0, 10))) return v.slice(0, 10);
  const m = /^(\d{4})(\d{2})(\d{2})/.exec(v);
  return m ? `${m[1]}-${m[2]}-${m[3]}` : "";
}

/**
 * O dia de um feito que mudou o evento de data (a rotina que volta depois de feita, a manutenção: o `moved` da marcação): o dia em que vencia (o
 * `due` da que o calendário deixou parada no dia em que foi feita; 1.220.1); feito antes de vencer, ou mais de 30 dias depois, o dia em que foi
 * feito. Sem `moved`, o da chave.
 */
export function markDay(key, chk) {
  const m = (chk && chk.moved) || {};
  const wasDue = String(m.due || m.start || "").slice(0, 10);
  if (!isDay(wasDue)) return keyDay(key);
  return isDay(m.day) && (m.day < wasDue || between(wasDue, m.day) > 30) ? m.day : wasDue;
}

/**
 * A marcação debaixo da chave de um evento é de outra vez? A rotina que volta depois de feita, feita antes da hora, cai de novo na mesma data (a
 * oneMoreTime do kinds.js): a marcação conta no dia dela, e esta vez ainda está por fazer.
 */
export const fromAnotherTime = (key, chk, ymd) => !!(chk && chk.moved) && markDay(key, chk) !== ymd;

/** A vez de antes ainda está na agenda? (a manutenção que alguém pôs de volta no dia dela: ela está por fazer) */
export const cameBack = (chk, sights) => !!chk.moved && sights.has(`${chk.moved.cal}|${chk.moved.uid}|${chk.moved.start}`);

/**
 * O dia que não conta para uma rotina, como no Agora: o das férias e, na que pula feriados, o feriado. E, na que espera um aparelho (dias: quando
 * ele terminou; integrations/devices.js), o dia em que ele não terminou.
 */
export const offDay = (k, day, { ferias: vacation = null, feriados: holidays = true, dias: days = null } = {}) => k.kind === "rotina" && (awayOn(vacation, day) || (holidays && !!k.skipHolidays && !!holiday(day)) || waitDevice({ espera: days }, day));

// os minutos da hora da dose até o fim do dia dela
const untilMidnight = (ms) => {
  const d = new Date(ms);
  return Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1) - d) / 60000);
};

/**
 * Os dias de `desde` a `ate` (os dois inclusive): {dia: {calendário: registro}}, das ocorrências dos calendários e das
 * marcações. Rotina e manutenção: esperada, e feita com a marcação (quem fez, pelo `by` dela); a que voltou depois de feita
 * (o evento já foi para a próxima data) conta pela marcação, no dia dela (markDay). Remédio: com a marcação, no horário
 * até `late` minutos depois da hora, atrasada depois disso (os minutos somam; a marcada noutro dia, até a meia-noite do dia
 * dela); sem ela, esquecida. O Pular não conta em nada, nem a rotina não feita num dia que não conta (offDay: ferias, o
 * Dias fora já limpo, e feriados, a opção), nem a cópia antiga que ficou no calendário (`copias`, as chaves, do índice;
 * 1.220.1).
 */
export function daysSummary({ calendars = [], checks = {}, desde: since, ate: until, late = 30, ferias: vacation = null, feriados: holidays = true, copias: backups = [], espera: waits = () => null }) {
  const leftovers = new Set(backups);
  const out = {};
  const reg = (ymd, cal) => {
    const day = out[ymd] || (out[ymd] = {});
    return day[cal] || (day[cal] = empty());
  };
  const did = (r, by, kind) => {
    r.f += 1;
    const o = r.pes[nameOf(by)] || (r.pes[nameOf(by)] = { r: 0, m: 0 });
    o[kind === "rotina" ? "r" : "m"] += 1;
  };
  const sights = new Set();
  const cals = new Set();
  for (const cal of calendars) {
    cals.add(cal.entity_id);
    for (const ev of cal.events || []) {
      const ymd = String(ev.start || "").slice(0, 10);
      if (!isDay(ymd) || ymd < since || ymd > until) continue;
      const k = parseKind(ev.description);
      if (!k || !["rotina", "manutencao", "remedio"].includes(k.kind)) continue;
      const key = occurrenceKey(cal.entity_id, ev);
      const another = fromAnotherTime(key, checks[key], ymd);
      const chk = another ? null : checks[key];
      // a cópia antiga e a que o calendário deixou parada no dia em que já foi feita não são uma vez por fazer
      if (!chk && (leftovers.has(key) || (another && afterStuck(ev, k)))) continue;
      if (!another) sights.add(key);
      if ((chk && chk.skipped) || (!chk && offDay(k, ymd, { ferias: vacation, feriados: holidays, dias: waits(ev) }))) continue;
      const r = reg(ymd, cal.entity_id);
      if (k.kind === "remedio") {
        if (!chk) r.d.p += 1;
        else {
          const time = isDay(ev.start) ? NaN : Date.parse(ev.start);
          const delay = Number.isFinite(time) ? Math.round((Date.parse(chk.at) - time) / 60000) : 0;
          if (delay > late) {
            r.d.a += 1;
            r.d.min += Math.min(delay, Math.max(late + 1, untilMidnight(time)));
          } else r.d.t += 1;
        }
      } else {
        r.e += 1;
        if (chk) did(r, chk.by, k.kind);
      }
    }
  }
  // a que voltou depois de feita: o evento foi para a próxima data, fica a marcação
  for (const [key, chk] of Object.entries(checks)) {
    if (sights.has(key) || !chk || chk.skipped || !["rotina", "manutencao"].includes(chk.kind) || cameBack(chk, sights)) continue;
    const cal = (chk.moved && chk.moved.cal) || key.split("|")[0];
    const ymd = markDay(key, chk);
    if (!cals.has(cal) || !ymd || ymd < since || ymd > until) continue;
    const r = reg(ymd, cal);
    r.e += 1;
    did(r, chk.by, chk.kind);
  }
  return out;
}

/** O registro de um dia fechado com o que as marcações dizem agora, ou null (nada a mais do que já estava). */
function best(stale, newItem) {
  const names = (p) => JSON.stringify(Object.entries(p).sort(([a], [b]) => a.localeCompare(b)));
  const doneList = newItem.f > stale.f || (newItem.f > 0 && newItem.f === stale.f && names(newItem.pes) !== names(stale.pes));
  const [before, now] = [stale.d, newItem.d];
  const outlets = now.t + now.a;
  const doses = outlets > before.t + before.a;
  if (!doneList && !doses) return null;
  return {
    e: doneList ? Math.max(stale.e, newItem.f) : stale.e,
    f: doneList ? newItem.f : stale.f,
    pes: doneList ? newItem.pes : stale.pes,
    d: doses ? { t: now.t, a: now.a, p: Math.max(0, before.t + before.a + before.p - outlets), min: now.min } : before,
  };
}

/**
 * 1.221.0 (o Relatório não contava a manutenção nem a rotina feitas depois do dia delas): os dias já fechados com o que as
 * marcações dizem agora. `dias`: o daysSummary dos mesmos dias. Só para mais: um dia nunca perde um feito nem um esperado
 * (a série que mudou ou saiu do calendário não apaga o que foi feito); o contador do mês anda junto. Devolve outro
 * histórico (o de antes fica como está) ou, sem nada novo, o mesmo.
 */
export function matched(h, days) {
  let out = h;
  for (const [d, byCal] of Object.entries(days)) {
    if (!h.dias[d]) continue;
    for (const [cal, newItem] of Object.entries(byCal)) {
      const stale = log(h.dias[d][cal]);
      const r = best(stale, newItem);
      if (!r) continue;
      if (out === h) out = { ...h, dias: { ...h.dias }, meses: { ...h.meses } };
      out.dias[d] = { ...out.dias[d], [cal]: r };
      const month = out.meses[d.slice(0, 7)] || {};
      const total = sum(sum(sum(empty(), month[cal] || {}), stale, -1), r);
      for (const [n, x] of Object.entries(total.pes)) if (!x.r && !x.m) delete total.pes[n];
      out.meses[d.slice(0, 7)] = { ...month, [cal]: total };
    }
  }
  return out;
}

export class History {
  constructor({ banco: bank, log = null, options = () => ({}) }) {
    this.options = options; // o que a casa escolheu (shared/kept-copies.js)
    this.banco = bank; // shared/database.js
    this.log = log;
    this.dados = null;
    bank.aoRefazer.push(() => this.dados && this._trySave());
  }

  _trySave() {
    try {
      this.gravar();
    } catch (err) {
      this._notifies("gravar", err);
    }
  }

  _notifies(whatItIs, err) {
    if (this.log) this.log.warn(`Não consegui ${whatItIs} o histórico dos gráficos: ${err.message}`);
  }

  /** O histórico de antes de mudar: sem ler, o erro sobe, e nada é gravado por cima. */
  _open() {
    if (!this.dados) this.dados = cleaned(this.banco.lerSe("historico"));
    return this.dados;
  }

  /** Para mostrar: o que não deu para ler agora fica vazio, e a próxima vez tenta de novo. */
  ler() {
    try {
      return this._open();
    } catch (err) {
      this._notifies("ler", err);
      return cleaned(null);
    }
  }

  /** Para o backup, o Exportar e a cópia de antes de uma troca. O que não deu para ler fica de fora (null), e o resto da cópia sai. */
  copia() {
    try {
      const h = this._open();
      return h.fechado ? h : null;
    } catch (err) {
      this._notifies("ler", err);
      return null;
    }
  }

  /**
   * O histórico de uma cópia volta (Importar, Restaurar): até o último dia fechado nela vale o da cópia; dali em diante, o daqui, e também o que é de
   * antes do primeiro dia dela. Uma cópia sem histórico não muda nada. Devolve se mudou.
   */
  restaurar(backup) {
    const c = cleaned(backup);
    if (!c.fechado) return false;
    const h = this._open();
    const first = [c.desde, ...Object.keys(c.dias)].filter(Boolean).sort()[0] || c.fechado;
    const fromHere = (d) => d > c.fechado || d < first;
    const dias = { ...Object.fromEntries(Object.entries(h.dias).filter(([d]) => fromHere(d))), ...c.dias };
    // o mês em que a cópia parou: o dela e os dias daqui depois dela
    const month = c.fechado.slice(0, 7);
    const meses = { ...h.meses, ...Object.fromEntries(Object.entries(c.meses).filter(([m]) => m <= month)) };
    if (c.meses[month]) {
      meses[month] = Object.fromEntries(Object.entries(c.meses[month]).map(([cal, r]) => [cal, sum(empty(), r)]));
      for (const [d, byCal] of Object.entries(h.dias)) {
        if (d <= c.fechado || !d.startsWith(month)) continue;
        for (const [cal, r] of Object.entries(byCal)) sum(meses[month][cal] || (meses[month][cal] = empty()), r);
      }
    }
    const [desde] = [h.desde, first].filter(Boolean).sort();
    this.dados = { versao: 1, desde, fechado: h.fechado > c.fechado ? h.fechado : c.fechado, dias, meses };
    this._trySave();
    return true;
  }

  /** Começar do zero. */
  zerar() {
    this.dados = cleaned(null);
    this._trySave();
  }

  /** De que dia até que dia fechar agora: [desde, ate] ou null (já está em dia). Na primeira vez, os últimos 90 dias. */
  falta(today) {
    const h = this._open();
    const until = sumDays(today, -1);
    const since = h.fechado ? sumDays(h.fechado, 1) : sumDays(today, -DAYS_BACK);
    const limit = sumDays(today, -DAYS_BACK);
    const src = since < limit ? limit : since;
    return src <= until ? [src, until] : null;
  }

  /** Fecha os dias de `desde` a `ate` com o que daysSummary deu: cada um no mês dele; guarda e poda o velho. */
  fechar(days, since, until) {
    const h = this._open();
    for (let d = since; d <= until; d = sumDays(d, 1)) {
      if (h.fechado && d <= h.fechado) continue;
      const byCal = days[d] || {};
      h.dias[d] = byCal;
      const month = h.meses[d.slice(0, 7)] || (h.meses[d.slice(0, 7)] = {});
      for (const [cal, r] of Object.entries(byCal)) sum(month[cal] || (month[cal] = empty()), r);
    }
    if (!h.desde || since < h.desde) h.desde = since;
    if (!h.fechado || until > h.fechado) h.fechado = until;
    const keep = daysOf(this.options(), "historico_dias");
    if (keep !== Infinity) {
      const cutoffDay = sumDays(until, -keep);
      for (const d of Object.keys(h.dias)) if (d <= cutoffDay) delete h.dias[d];
      if (h.desde <= cutoffDay) h.desde = sumDays(cutoffDay, 1);
      const months = Object.keys(h.meses).sort();
      for (const m of months.slice(0, Math.max(0, months.length - Math.max(MONTHS_KEPT, Math.ceil(keep / 30))))) delete h.meses[m];
    }
    this.gravar();
  }

  /** Acerta os dias já fechados (o acertado) e guarda; devolve quantos dias mudaram. */
  acertar(days) {
    const h = this._open();
    const newItem = matched(h, days);
    if (newItem === h) return 0;
    this.dados = newItem;
    this.gravar();
    return Object.keys(newItem.dias).filter((d) => newItem.dias[d] !== h.dias[d]).length;
  }

  gravar() {
    this.banco.gravar("historico", this.dados);
  }
}

// ------------------------------------------------------------------ os gráficos, do histórico

// de um calendário (cal) ou de todos, menos os de `fora` (os ocultos, que o Relatório também não lista)
export const ofCalendar = (byCal, cal, outside = null) => {
  const out = empty();
  for (const [c, r] of Object.entries(byCal || {})) if ((!cal || c === cal) && !(outside && outside.has(c))) sum(out, r);
  return out;
};

/** A soma dos dias fechados de `de` a `ate`, com o primeiro que tem registro (desde; "" sem nenhum). */
export function sumOfDays(h, { de: src, ate: until, cal = "", fora: outside = null }) {
  const out = empty();
  let since = "";
  for (let d = h.desde && src < h.desde ? h.desde : src; d <= until; d = sumDays(d, 1)) {
    if (!h.dias[d]) continue;
    if (!since) since = d;
    sum(out, ofCalendar(h.dias[d], cal, outside));
  }
  return { ...out, desde: since };
}

/** Os calendários que não responderam, pelo nome, numa frase: é o que segura o fechamento dos dias. */
export const silentCalendars = (names) =>
  names.length === 1 ? `o calendário ${names[0]} não respondeu` : `os calendários ${names.slice(0, -1).join(", ")} e ${names.at(-1)} não responderam`;

/**
 * Até onde o histórico conta quando um calendário que não responde segura os dias: "" em dia, ou num período que acabou antes. quem: a frase do
 * silentCalendars; ate: o último dia que o período pede.
 */
export function stoppedAt(h, quem, until, today) {
  if (!quem || (h.fechado && until <= h.fechado)) return "";
  if (!h.fechado) return `Os dias ainda não foram contados: ${quem}.`;
  const year = h.fechado.slice(0, 4);
  return `Conta só até ${short(h.fechado)}${year === today.slice(0, 4) ? "" : `/${year}`}: ${quem}. O resto entra quando voltar a responder.`;
}

/** As semanas, os dias ou os meses do período (até 13 colunas, ou os dias com até 14). */
function buckets(start, end) {
  const n = between(start, end) + 1;
  const out = [];
  if (n <= 14) {
    for (let d = start; d <= end; d = sumDays(d, 1)) out.push({ de: d, ate: d, rotulo: short(d) });
  } else if (n <= 100) {
    for (let until = end; until >= start; until = sumDays(until, -7)) {
      const src = sumDays(until, -6) < start ? start : sumDays(until, -6);
      out.unshift({ de: src, ate: until, rotulo: short(src) });
    }
  } else {
    let m = end.slice(0, 7);
    while (`${m}-31` >= start && out.length < 13) {
      const src = `${m}-01` < start ? start : `${m}-01`;
      const last = toIsoDay(new Date(Number(m.slice(0, 4)), Number(m.slice(5, 7)), 0));
      out.unshift({ de: src, ate: last > end ? end : last, rotulo: MONTHS[Number(m.slice(5, 7)) - 1] });
      const y = Number(m.slice(0, 4));
      const mm = Number(m.slice(5, 7));
      m = mm === 1 ? `${y - 1}-12` : `${y}-${pad(mm - 1)}`;
    }
  }
  return out;
}

/**
 * Os três gráficos que vêm do histórico, no período (os dias fechados: até ontem) e no calendário escolhido:
 * quemFaz (por pessoa e ao longo do tempo), doses (o calendário dos dias) e mensal (feito × esperado dos últimos 12
 * meses). Cada um com a frase que diz se a notícia é boa ou ruim (sinal: bom, ruim, neutro) e `ainda` quando falta
 * histórico. fora: os calendários que não entram (os ocultos).
 */
export function historyCharts(h, { inicio: start, fim: end, cal = "", hoje: today, fora: outside = null, parado: silent = "" }) {
  const yesterday = sumDays(today, -1);
  const until = end > yesterday ? yesterday : end;
  const src = h.desde && start < h.desde ? h.desde : start;
  const hasDays = h.fechado && h.desde ? between(h.desde, h.fechado) + 1 : 0;
  const days = [];
  if (h.desde && src <= until) for (let d = src; d <= until; d = sumDays(d, 1)) if (h.dias[d]) days.push([d, ofCalendar(h.dias[d], cal, outside)]);
  // um calendário que não responde segura os dias: cada gráfico diz até onde conta, em vez de mostrar menos calado
  const stop = stoppedAt(h, silent, until, today);
  const withStop = (f) => (stop && !still ? { ...f, frase: `${f.frase} ${stop}` } : f);
  const still = stop && !days.length ? stop : hasDays < MIN_DAYS ? `O gráfico aparece com 2 semanas de histórico.${hasDays ? ` Até agora, ${oneMany(hasDays, "dia", "dias")}.` : ""}${stop ? ` ${stop}` : ""}` : "";

  // quem faz o quê
  const whole = wholeNames(h);
  const peopleList = new Map();
  for (const [, r] of days) {
    for (const [n, x] of Object.entries(r.pes)) {
      const name = whole(n);
      const p = peopleList.get(name) || { nome: name, rotinas: 0, manutencoes: 0, total: 0 };
      p.rotinas += x.r;
      p.manutencoes += x.m;
      p.total += x.r + x.m;
      peopleList.set(name, p);
    }
  }
  const itemList = [...peopleList.values()].sort((a, b) => b.total - a.total || a.nome.localeCompare(b.nome, "pt-BR"));
  const namedList = itemList.filter((p) => p.nome !== "Todos" && p.nome !== "Sem nome");
  const totNamed = namedList.reduce((s, p) => s + p.total, 0);
  for (const p of itemList) p.pct = totNamed && namedList.includes(p) ? Math.round((p.total / totNamed) * 100) : null;
  const series = src <= until ? buckets(src, until).map((b) => {
    const values = {};
    for (const [d, r] of days) if (d >= b.de && d <= b.ate) for (const [n, x] of Object.entries(r.pes)) values[whole(n)] = (values[whole(n)] || 0) + x.r + x.m;
    return { ...b, valores: values };
  }) : [];
  let qf;
  if (still) qf = { frase: still, sinal: "neutro" };
  else if (!itemList.length) qf = { frase: "Ninguém marcou rotina ou manutenção feita no período.", sinal: "ruim" };
  else if (namedList.length < 2) qf = { frase: namedList.length ? `Só ${namedList[0].nome} marcou feito no período.` : "Os feitos do período não dizem quem fez.", sinal: "neutro" };
  else {
    const [a, b] = namedList;
    qf = a.pct >= 70
      ? { frase: `${a.nome} fez ${a.pct}% do que foi feito: a casa está pesando para ${a.nome}.`, sinal: "ruim" }
      : { frase: `Bem dividido: ${a.nome} fez ${a.pct}% e ${b.nome}, ${b.pct}%.`, sinal: "bom" };
  }
  const whoMakes = { pessoas: itemList, serie: series, ...withStop(qf), ainda: !!still };
  const expectedList = days.reduce((s, [, r]) => ({ e: s.e + r.e, f: s.f + r.f }), { e: 0, f: 0 });

  // as doses
  const t = days.reduce((s, [, r]) => ({ t: s.t + r.d.t, a: s.a + r.d.a, p: s.p + r.d.p, min: s.min + r.d.min }), { t: 0, a: 0, p: 0, min: 0 });
  const total = t.t + t.a + t.p;
  const media = t.a ? Math.round(t.min / t.a) : 0;
  let df;
  if (still) df = { frase: still, sinal: "neutro" };
  else if (!total) df = { frase: "Nenhuma dose de remédio no período.", sinal: "neutro" };
  else if (t.p) df = { frase: `${oneMany(t.p, "dose esquecida", "doses esquecidas")}${t.a ? ` e ${oneMany(t.a, "atrasada", "atrasadas")}` : ""} de ${thousands(total)}: veja em Remédios.`, sinal: "ruim" };
  else if (t.a) df = { frase: `Nenhuma esquecida, mas ${oneMany(t.a, "dose tomada", "doses tomadas")} com atraso (em média ${media} min).`, sinal: t.a * 10 > total ? "ruim" : "neutro" };
  else df = { frase: `Todas as ${thousands(total)} doses no horário.`, sinal: "bom" };
  const doseDays = [];
  if (src <= until) for (let d = src; d <= until; d = sumDays(d, 1)) {
    const r = h.dias[d] ? ofCalendar(h.dias[d], cal, outside).d : null;
    doseDays.push({ dia: d, t: r ? r.t : 0, a: r ? r.a : 0, p: r ? r.p : 0, sem: !r });
  }
  const doses = { dias: doseDays, ...t, total, media, ...withStop(df), ainda: !!still };

  // feito × esperado por mês (os 12 últimos, com o de agora até ontem)
  const months = Object.keys(h.meses).sort().slice(-12).map((m) => {
    const r = ofCalendar(h.meses[m], cal, outside);
    const dt = r.d.t + r.d.a + r.d.p;
    return { mes: m, rotulo: MONTHS[Number(m.slice(5, 7)) - 1], esperado: r.e, feito: r.f, pct: pct(r.f, r.e), doses: dt, tomadas: r.d.t + r.d.a, dosesPct: pct(r.d.t + r.d.a, dt) };
  });
  // o mês que parou no meio não é um mês fechado: a comparação não o usa
  const open = h.fechado ? sumDays(h.fechado, 1).slice(0, 7) : "";
  const fullItems = months.filter((m) => m.mes < today.slice(0, 7) && (!open || m.mes < open) && m.pct !== null);
  let mf;
  if (fullItems.length < MIN_MONTHS) mf = { frase: `O gráfico aparece com ${MIN_MONTHS} meses fechados de rotinas ou manutenções.`, sinal: "neutro", ainda: true };
  else {
    const [a, b] = fullItems.slice(-2).reverse();
    const name = LONG_MONTHS[Number(a.mes.slice(5, 7)) - 1];
    const before = LONG_MONTHS[Number(b.mes.slice(5, 7)) - 1];
    const cap = name[0].toUpperCase() + name.slice(1);
    mf = a.pct > b.pct + 2
      ? { frase: `${cap}: ${a.pct}% do esperado, melhor que ${before} (${b.pct}%).`, sinal: "bom" }
      : a.pct < b.pct - 2
        ? { frase: `${cap}: ${a.pct}% do esperado, pior que ${before} (${b.pct}%).`, sinal: "ruim" }
        : { frase: `${cap}: ${a.pct}% do esperado, como ${before} (${b.pct}%).`, sinal: a.pct >= 80 ? "bom" : "neutro" };
    mf.ainda = false;
  }
  const monthly = { meses: months, ...mf, ...(silent ? { frase: [mf.frase, stoppedAt(h, silent, yesterday, today)].filter(Boolean).join(" ") } : {}) };

  return { quemFaz: whoMakes, doses, mensal: monthly, feitas: { ...expectedList, pct: pct(expectedList.f, expectedList.e) }, ate: until, temDias: hasDays };
}

const max24 = (xs) => xs.slice(-24);
const nm = (s) => String(s || "").slice(0, NAME);
// Quando vem (hoje, amanhã ou o dia, e a hora; o que começou antes de hoje e não acabou: hoje) e os 3 primeiros pelo nome, como no detalhe do
// InventarIA («e mais N»)
const whenComes = (today, day, time = "") => `${day <= today ? "hoje" : day === sumDays(today, 1) ? "amanhã" : `em ${short(day)}`}${time && day >= today ? ` às ${time}` : ""}`;
const upcoming = (xs) => xs.slice(0, 3).map((x) => `${String(x.titulo || "").slice(0, 30).trim() || "(sem título)"} ${x.quando}`).join("; ") + (xs.length > 3 ? ` e mais ${xs.length - 3}` : "");

/**
 * A ferramenta indicadores do CorrerIA (o contrato do config/graficos: {app, em, itens, mensal, pessoas?, graficos?}). Os 30 dias até ontem vêm do
 * histórico; o de agora (atrasadas, vencidas, contas), do índice (ix); pontos: {pontos, pontosFrase} do relatório dos 30 dias, só com o placar
 * ligado (sem ele, null: nada de pontos). Compromissos: [{titulo, dia, hora}] de hoje até daqui a 7 dias, lidos na hora pela ferramenta (null: sem o
 * item); semResposta: os calendários que não responderam agora; parado: a frase dos que seguram o histórico (silentCalendars).
 */
export function indicators({ hoje: today, h, ix = {}, pontos: pointList = null, comGraficos: withCharts = false, compromissos: appointments = null, semResposta: noResponse = [], parado: silent = "" }) {
  const g = historyCharts(h, { inicio: sumDays(today, -30), fim: sumDays(today, -1), hoje: today, parado: silent });
  const stop = stoppedAt(h, silent, sumDays(today, -1), today);
  const merging = g.temDias < MIN_DAYS ? ` (juntando dados: ${oneMany(g.temDias, "dia", "dias")} de histórico)` : stop ? `. ${stop}` : "";
  const items = [];
  const fe = g.feitas;
  if (fe.e) items.push({ id: "feito_esperado", titulo: "Rotinas e manutenções feitas (30 dias)", valor: fe.pct, unidade: "%", sinal: fe.pct >= 80 ? "bom" : fe.pct < 60 ? "ruim" : "neutro", detalhe: `${fe.f} de ${fe.e}${merging}` });
  const late = (ix.routines || []).filter((r) => r.late > 0 && !r.done).length;
  items.push({ id: "rotinas_atrasadas", titulo: "Rotinas atrasadas agora", valor: late, unidade: "itens", sinal: late ? "ruim" : "bom" });
  const expired = (ix.maint || []).filter((m) => m.state === "vencida").length;
  items.push({ id: "manutencoes_vencidas", titulo: "Manutenções vencidas", valor: expired, unidade: "itens", sinal: expired ? "ruim" : "bom" });
  // As que vencem de hoje até daqui a 14 dias, as
  // próximas pelo nome; é aviso, não notícia ruim (a vencida já está em manutencoes_vencidas)
  const in14 = (ix.maint || []).filter((m) => m.state !== "vencida" && m.days >= 0 && m.days <= 14).sort((a, b) => a.days - b.days);
  items.push({ id: "manutencoes_14_dias", titulo: "Manutenções nos próximos 14 dias", valor: in14.length, unidade: "manutenções", sinal: "neutro", ...(in14.length ? { detalhe: upcoming(in14.map((m) => ({ titulo: m.summary, quando: whenComes(today, m.due) }))) } : {}) });
  const d = g.doses;
  if (d.total) {
    items.push({ id: "doses_esquecidas", titulo: "Doses esquecidas (30 dias)", valor: d.p, unidade: "doses", sinal: d.p ? "ruim" : "bom", detalhe: `de ${d.total}${merging}` });
    items.push({ id: "doses_atrasadas", titulo: "Doses tomadas com atraso (30 dias)", valor: d.a, unidade: "doses", sinal: d.a * 10 > d.total ? "ruim" : d.a ? "neutro" : "bom", ...(d.a ? { detalhe: `em média ${d.media} min` } : {}) });
  }
  const accounts = (ix.bills || []).filter((b) => !b.paid);
  const lateC = accounts.filter((b) => b.overdue).length;
  const until14 = sumDays(today, 14);
  const nxt = accounts.filter((b) => !b.overdue && b.due >= today && b.due <= until14);
  const total = nxt.reduce((s, b) => s + (Number(b.value) || 0), 0);
  items.push({ id: "contas_atrasadas", titulo: "Contas atrasadas", valor: lateC, unidade: "contas", sinal: lateC ? "ruim" : "bom" });
  items.push({ id: "contas_14_dias", titulo: "Contas nos próximos 14 dias", valor: nxt.length, unidade: "contas", sinal: "neutro", ...(total ? { detalhe: `R$ ${total.toFixed(2).replace(".", ",")}` } : {}) });
  // Os compromissos de hoje até daqui a 7 dias, os próximos pelo nome; a agenda cheia não é boa nem ruim
  if (appointments) {
    const cs = appointments.map((c) => ({ titulo: c.titulo, quando: whenComes(today, c.dia, c.hora) }));
    const det = [upcoming(cs), noResponse.length ? `sem resposta: ${noResponse.join(", ")}` : ""].filter(Boolean).join(" · ");
    items.push({ id: "compromissos_7_dias", titulo: "Compromissos nos próximos 7 dias", valor: cs.length, unidade: "compromissos", sinal: "neutro", ...(det ? { detalhe: det } : {}) });
  }
  const monthly = Object.keys(h.meses).sort().slice(-12).map((m) => {
    const r = ofCalendar(h.meses[m], "");
    return { mes: m, feito_esperado: pct(r.f, r.e), doses_esquecidas: r.d.p, doses_atrasadas: r.d.a, doses_no_horario: r.d.t };
  });
  const out = { app: "cronologia", em: today, itens: items, mensal: monthly };
  const peopleList = {};
  for (const p of g.quemFaz.pessoas) peopleList[nm(p.nome)] = { feitas_30_dias: p.total };
  if (pointList) for (const p of pointList.pontos) peopleList[nm(p.nome)] = { ...(peopleList[nm(p.nome)] || { feitas_30_dias: 0 }), pontos_30_dias: p.pontos };
  if (Object.keys(peopleList).length) out.pessoas = peopleList;
  if (withCharts) {
    const still = (x) => (x.ainda ? { ainda: x.frase } : {});
    out.graficos = [
      { id: "quem_faz", titulo: "Quem faz o quê", pergunta: "Quem está fazendo as rotinas e manutenções da casa?", sinal: g.quemFaz.sinal, frase: g.quemFaz.frase, serie: max24(g.quemFaz.pessoas.map((p) => ({ nome: nm(p.nome), rotinas: p.rotinas, manutencoes: p.manutencoes }))), ...still(g.quemFaz) },
      { id: "doses", titulo: "Doses de remédio", pergunta: "Os remédios estão sendo tomados no horário?", sinal: d.sinal, frase: d.frase, serie: max24(d.dias.filter((x) => !x.sem).map((x) => ({ dia: x.dia, no_horario: x.t, atrasadas: x.a, esquecidas: x.p }))), ...still(d) },
      { id: "feito_esperado", titulo: "Feito × esperado por mês", pergunta: "A casa está dando conta do que precisa ser feito?", sinal: g.mensal.sinal, frase: g.mensal.frase, serie: g.mensal.meses.map((m) => ({ mes: m.mes, pct: m.pct, doses_pct: m.dosesPct })), ...still(g.mensal) },
    ];
    if (pointList) out.graficos.push({ id: "pontos", titulo: "Pontos por pessoa", pergunta: "Quem está na frente no placar?", sinal: pointList.pontosFrase.sinal, frase: pointList.pontosFrase.frase, serie: max24(pointList.pontos.map((p) => ({ nome: nm(p.nome), n: p.pontos }))) });
  }
  return out;
}
