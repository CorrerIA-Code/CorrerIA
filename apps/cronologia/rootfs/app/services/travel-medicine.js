// «Quantos remédios levar na viagem»: de cada pessoa e de cada pet, as doses que caem entre a saída e a volta, as de reserva (as dos dias depois da
// volta, se ela atrasar) e se o que há em casa chega até lá. As doses são as da agenda, uma por uma: os dias da semana, a cada N dias, o tratamento
// que acaba no meio e a viagem que começa à tarde já vêm certos dela. Quem não tem dose na viagem e só se toma uma vez ou outra entra sem número. O
// que já foi para a mala fica em store.data.malas, pela chave da viagem («cal|uid», «cal|uid|vez» numa série, ou «fora», os Dias fora). A tela, a
// prévia e a ferramenta usam este arquivo: nada do Node aqui.
import { cleanAway, foldText, parseKind, ymdOf } from "./kinds.js";
import { howMuchGoes, howMuchText } from "./medicine-stock.js";
import { dayOf } from "../data/series.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

export const BOOKINGS = [0, 1, 2, 3]; // dias, em botões; o Outro vai até o BOOKING_MAX
export const RESERVE = 2;
export const BOOKING_MAX = 30;
export const OUT_MARK = "fora"; // a chave dos Dias fora de Mais › Família
export const STAYS = 7; // dias depois da volta em que o marcado continua guardado
const LOOSE = 90; // dias: o remédio que se tomou uma vez, há até tanto tempo
const DROPS = 20; // em 1 ml, mais ou menos (a dica do Tenho em casa)
const NIGHT = 12 * 3600000; // a festa que passa da meia-noite não é viagem
const FAR = 800; // dias à frente que o app lê da agenda (o AHEAD_DAYS do calendar-index.js)
const MAX_PACKINGS = PLENTY;
const DAY = 86400000;
const EPS = 0.01;
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const coded = (code, message) => Object.assign(new Error(message), { code });
const thousand = (n) => Math.round(n * 1000) / 1000;

const ofDay = (s, n = 0) => {
  const [a, m, d] = s.split("-").map(Number);
  return new Date(a, m - 1, d + n);
};
const midnight = (ms) => ofDay(ymdOf(new Date(ms))).getTime();

/** De quando até quando: {de, ate} em ms (o ate é a hora da volta), quantos dias a viagem pega e o último deles. */
export function dateRangeOf(start, end) {
  const allDay = DAY_RE.test(start);
  const ms = (s) => (DAY_RE.test(s) ? ofDay(s).getTime() : Date.parse(s));
  const src = ms(start);
  const until = Math.max(ms(end) || 0, src);
  const last = until > src ? until - 1 : src;
  return { de: src, ate: until, diaTodo: allDay, dias: Math.round((midnight(last) - midnight(src)) / DAY) + 1, ultimo: ymdOf(new Date(last)) };
}

/** Dois dias ou mais, com uma noite fora. */
export const isTrip = ({ de: src, ate: until, dias: days }) => days >= 2 && until - src >= NIGHT;

/**
 * As doses da viagem, por remédio e por quem toma. occurrences: as do home.occurrences(); chaveDe(nome, quem): a do ai/medicine-info.js.
 * itens: {chave, nome, quem, un, uns, doses, qtd (null: a dose não diz quantos saem), reserva: com 1, 2… 30 dias, [doses, qtd];
 * casa: {tem, antes: o que se toma até a saída, resto: o que falta tomar na viagem}}. avulsos: os de vez em quando.
 */
export function suitcaseCount({ occurrences, checks = {}, estoque: stock = {}, chaveDe: keyOf, de: src, ate: until, now = Date.now() }) {
  const today = midnight(now);
  const groups = new Map();
  for (const o of occurrences) {
    const name = o.k.kind === "remedio" ? String(o.raw.summary || "").trim() : "";
    if (!name) continue;
    const key = keyOf(name, o.k.who);
    const e = stock[key];
    let g = groups.get(key);
    if (!g) groups.set(key, (g = { chave: key, nome: name, quem: o.k.who || "", e, serie: false, perto: false, unidades: new Map(), certo: true, doses: 0, qtd: 0, reserva: [], antes: 0, resto: 0 }));
    if (o.raw.rrule || o.raw.recurrence_id) g.serie = true;
    else if (o.start >= now - LOOSE * DAY && o.start < src) g.perto = true;
    // a dose do dia todo do dia da saída vai na mala, também quando a viagem começa à tarde
    const exit = o.allDay ? midnight(src) : src;
    const na = o.start >= exit && o.start < until;
    const day = o.start >= until ? Math.floor((o.start - until) / DAY) : -1; // qual dia da reserva
    const before = o.start >= today && o.start < exit;
    if (!na && !before && !(day >= 0 && day < BOOKING_MAX)) continue;
    const leaves = howMuchGoes(o.k.dose);
    const n = leaves ? leaves.n : e ? e.sai || 1 : 0;
    if (!n) g.certo = false;
    if (leaves && leaves.un) g.unidades.set(leaves.un, leaves.uns);
    if (na) {
      g.doses++;
      g.qtd += n;
    }
    if (day >= 0) {
      const r = (g.reserva[day] = g.reserva[day] || [0, 0]);
      r[0]++;
      r[1] += n;
    }
    if (o.start < today || checks[o.key]) continue;
    if (before) g.antes += n;
    else if (na) g.resto += n;
  }
  const items = [];
  const looseItems = [];
  for (const { chave: key, nome: name, quem: who, e, serie: series, perto: near, unidades: units, certo: correct, ...g } of groups.values()) {
    if (!g.doses && !series && !g.reserva.length) {
      if (near) looseItems.push({ chave: key, nome: name, quem: who });
      continue;
    }
    // «1 comprimido» de manhã e «5 ml» à noite não se somam: só as doses
    const addUp = correct && units.size < 2;
    const [unit = "", ones = ""] = [...units][0] || [];
    const total = [0, 0];
    const reserve = Array.from({ length: BOOKING_MAX }, (_, i) => {
      const [d, q] = g.reserva[i] || [0, 0];
      total[0] += d;
      total[1] = thousand(total[1] + q);
      return [total[0], addUp ? total[1] : null];
    });
    if (!g.doses && !total[0]) continue; // nada na viagem nem perto dela
    items.push({ chave: key, nome: name, quem: who, un: addUp ? unit : "", uns: addUp ? ones : "", doses: g.doses, qtd: addUp ? thousand(g.qtd) : null, reserva: reserve, casa: addUp && e ? { tem: e.tem, antes: thousand(g.antes), resto: thousand(g.resto) } : null });
  }
  const byName = (a, b) => a.nome.localeCompare(b.nome, "pt-BR");
  return { itens: items.sort(byName), avulsos: looseItems.sort(byName) };
}

/**
 * O que levar de um remédio, com os dias de reserva: {doses, dosesReserva, leva, reserva, total, un, uns} e, com o que há em casa
 * contado, {naSaida (menos que zero: acaba antes), falta}. O leva vem na unidade da dose; sem ela, em doses.
 */
export function accountFrom(x, days) {
  const [rd, rq] = days > 0 ? x.reserva[Math.min(days, BOOKING_MAX) - 1] : [0, 0];
  const inDoses = x.qtd == null || (!x.un && x.qtd === x.doses && rq === rd);
  const [carry, reserve] = inDoses ? [x.doses, rd] : [x.qtd, rq];
  const names = inDoses ? { un: "dose", uns: "doses" } : x.un ? { un: x.un, uns: x.uns } : { un: "unidade", uns: "unidades" };
  const c = { doses: x.doses, dosesReserva: rd, leva: carry, reserva: reserve, total: thousand(carry + reserve), ...names };
  if (!x.casa) return c;
  const inOutput = thousand(x.casa.tem - x.casa.antes);
  return { ...c, antes: x.casa.antes, naSaida: inOutput, falta: Math.max(0, Math.ceil(x.casa.resto + rq - inOutput - EPS)) };
}

/** «20 comprimidos, e 4 de reserva», «30 comprimidos em 20 doses», «10 doses», «1 comprimido de reserva», «200 gotas em 20 doses (cerca de 10 ml)». */
export function takeText(c) {
  const ml = c.un === "gota" ? ` (cerca de ${howMuchText(Math.ceil(c.total / DROPS))} ml)` : "";
  if (!c.leva) return `${howMuchText(c.reserva, c)} de reserva${ml}`;
  const at = c.un !== "dose" && c.leva !== c.doses ? ` em ${howMuchText(c.doses, { un: "dose", uns: "doses" })}` : "";
  return `${howMuchText(c.leva, c)}${at}${c.reserva ? `, e ${howMuchText(c.reserva)} de reserva` : ""}${ml}`;
}

/** O líquido diz a unidade («60 ml»); do comprimido, da cápsula e das doses, só o número. */
const account = (n, c) => howMuchText(n, ["ml", "gota"].includes(c.un) ? c : undefined);

/** «Em casa na saída: 12» ou «Acaba antes da saída»; "" quando ninguém conta o que há em casa. */
export const homeText = (c) => (c.naSaida == null ? "" : c.naSaida < -EPS ? "Acaba antes da saída" : `Em casa${c.antes ? " na saída" : ""}: ${account(Math.max(0, c.naSaida), c)}`);

/** «Faltam 12», «Falta 1», «Faltam 140 ml até a volta»; "" quando o que há em casa chega. */
export const missingTextList = (c) => (!c.falta ? "" : `${c.falta === 1 ? "Falta" : "Faltam"} ${account(c.falta, c)}${c.naSaida < -EPS ? " até a volta" : ""}`);

/** Quem vai, ao abrir: a pessoa do calendário (e o que está sem pessoa); se ela não toma nada, ou o calendário é da casa, todos. */
export function whoStarts(peopleList, owner = "") {
  const dele = peopleList.filter((p) => owner && foldText(p.nome) === foldText(owner));
  return (dele.length ? peopleList.filter((p) => !p.nome || dele.includes(p)) : peopleList).map((p) => p.nome);
}

/** Já foi para a mala? Só enquanto o que está nela chega: com mais dias de viagem ou de reserva, falta de novo. */
export const inPacking = (packing, key, total = 0) => packing.na[key] != null && total <= packing.na[key] + EPS;

/** A lista como a tela mostra. v: o ver do Malas; dono: a pessoa do calendário. {quem, pessoas: [{nome, pet, itens: [{…, conta, na}]}], avulsos}. */
export function buildPacking(v, owner = "") {
  const { reserva: reserve, quem: spokenList } = v.mala;
  const goes = spokenList && v.pessoas.length > 1 ? v.pessoas.filter((p) => spokenList.some((n) => foldText(n) === foldText(p.nome))).map((p) => p.nome) : whoStarts(v.pessoas, owner);
  const src = (l, name) => l.filter((x) => foldText(x.quem) === foldText(name));
  return {
    quem: goes,
    pessoas: v.pessoas.filter((p) => goes.includes(p.nome) && src(v.itens, p.nome).length).map((p) => ({
      ...p,
      itens: src(v.itens, p.nome).map((x) => ({ ...x, conta: accountFrom(x, reserve) })).filter((x) => x.conta.total > 0).map((x) => ({ ...x, na: inPacking(v.mala, x.chave, x.conta.total) })),
    })),
    avulsos: v.avulsos.filter((x) => goes.some((n) => foldText(n) === foldText(x.quem))).map((x) => ({ ...x, na: inPacking(v.mala, x.chave) })),
  };
}

/** O texto do Copiar a lista. quando: «Praia, 22 jan a 30 jan». */
export function packingText(m, when) {
  const l = [`Remédios da viagem: ${when}`];
  for (const p of m.pessoas.filter((x) => x.itens.length)) l.push("", p.nome || "Sem pessoa", ...p.itens.map((x) => `- ${x.nome}: ${takeText(x.conta)}`));
  if (m.avulsos.length) l.push("", "De vez em quando: leve também", ...m.avulsos.map((x) => `- ${x.nome}${x.quem ? ` (${x.quem})` : ""}`));
  return l.join("\n");
}

const names = (l) => [...new Set(l.map((n) => String(n == null ? "" : n).replace(/\s+/g, " ").trim().slice(0, NAME)))].slice(0, PLENTY);
const bookingOk = (n) => Number.isInteger(n) && n >= 0 && n <= BOOKING_MAX;
const ofKey = (k) => k === OUT_MARK || (k.length <= 700 && /^calendar\.[a-z0-9_]+\|./.test(k));

/** O que está nos dados, conferido: {chave da viagem: {de?, ate (os dias), vez?, quem?, reserva, na: {remédio: quantos foram para a mala}}}. */
export function cleanSuitcases(raw) {
  const out = {};
  for (const [k, m] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX_PACKINGS)) {
    if (!ofKey(k) || !m || typeof m !== "object" || !DAY_RE.test(m.ate || "") || !DAY_RE.test(m.de || "")) continue;
    const na = Object.entries(m.na && typeof m.na === "object" ? m.na : {}).filter(([c, n]) => /^[^|]{1,120}\|[^|]{0,40}$/.test(c) && Number.isFinite(n) && n >= 0);
    out[k] = { de: m.de, ate: m.ate, ...(m.vez === true ? { vez: true } : {}), ...(Array.isArray(m.quem) ? { quem: names(m.quem) } : {}), reserva: bookingOk(m.reserva) ? m.reserva : RESERVE, na: Object.fromEntries(na.slice(0, 300)) };
  }
  return out;
}

export class PackingLists {
  /** home: a agenda lida, as pessoas, e o achar de um compromisso pela chave (services/preparations.js). */
  constructor({ store, log, home, chaveDe: keyOf }) {
    Object.assign(this, { store, log, home, chaveDe: keyOf });
  }

  get todas() {
    return this.store.data.malas;
  }

  agora() {
    return Date.now();
  }

  ligado() {
    return this.store.data.app.mala_on === true;
  }

  /** Para a tela: o que já foi para cada mala; desligado, nada. */
  indice() {
    return this.ligado() ? { ...this.todas } : {};
  }

  /** Os Dias fora de Mais › Família, como uma viagem; null sem eles. */
  fora() {
    const a = cleanAway(this.store.data.app.away);
    return a ? { chave: OUT_MARK, nome: a.ferias ? "Férias" : "Dias fora", start: a.from, end: ymdOf(ofDay(a.to, 1)) } : null;
  }

  /** Um compromisso, como o calendário o tem. */
  ofEvent(cal, raw) {
    if (!raw || !raw.uid || Number.isNaN(Date.parse(raw.start))) throw coded("not_found", "Não achei na agenda. Feche e abra de novo.");
    if (parseKind(raw.description)) throw coded("invalid_format", "Os Remédios da viagem são só dos compromissos.");
    return { chave: `${cal}|${raw.uid}${raw.recurrence_id ? `|${raw.recurrence_id}` : ""}`, vez: !!raw.recurrence_id, nome: String(raw.summary || "").trim() || "Viagem", start: raw.start, end: raw.end };
  }

  /** O que está guardado desta viagem. Outras férias, que não se encontram com as guardadas, começam do zero. */
  ofIt(v, p) {
    const m = v.chave && this.todas[v.chave];
    const isValid = m && !(v.chave === OUT_MARK && (m.ate < dayOf(v.start) || m.de > p.ultimo));
    return { quem: null, reserva: RESERVE, na: {}, ...(isValid ? m : {}) };
  }

  confere(v) {
    if (!this.ligado()) throw coded("mala_off", "Ligue os Remédios da viagem em Mais › Configurações › Opções › Família.");
    if (!v) throw coded("not_found", "Os Dias fora saíram. Marque de novo em Mais › Família.");
    const p = dateRangeOf(v.start, v.end);
    if (p.ate <= this.agora()) throw coded("passou", "Esta viagem já passou.");
    if (p.ate > this.agora() + (FAR - BOOKING_MAX) * DAY) throw coded("longe", "Essa viagem está longe demais: a conta vai até 2 anos à frente.");
    return p;
  }

  /** v: o fora(), o ofEvent(…) ou {nome, start, end}. Tudo o que a janela e a ferramenta mostram (buildPacking). */
  ver(v) {
    const p = this.confere(v);
    const { itens: items, avulsos: looseItems } = suitcaseCount({ occurrences: this.home.occurrences(), checks: this.store.data.checks, estoque: this.store.data.estoque, chaveDe: this.chaveDe, de: p.de, ate: p.ate, now: this.agora() });
    // as pessoas na ordem de Mais › Família; quem não está lá, no fim; e o que está sem pessoa
    const home = (this.home.index && this.home.index.people) || [];
    const place = (n) => (n ? home.findIndex((x) => foldText(x.name) === foldText(n)) : -1);
    const who = new Map([...items, ...looseItems].map((x) => [foldText(x.quem), x.quem]));
    const peopleList = [...who.values()].map((name) => ({ nome: name, i: name ? (place(name) + 1 || 900) : 999 })).sort((a, b) => a.i - b.i || a.nome.localeCompare(b.nome, "pt-BR"));
    const { quem: spokenList, reserva: reserve, na } = this.ofIt(v, p);
    return {
      chave: v.chave || "", nome: v.nome, ...p,
      pessoas: peopleList.map(({ nome: name }) => ({ nome: name, pet: !!(home[place(name)] || {}).pet })), itens: items, avulsos: looseItems,
      mala: { quem: spokenList, reserva: reserve, na: { ...na } },
      sem_resposta: [...this.home.tracked.keys()].filter((cal) => !this.home.leu(cal)),
    };
  }

  /** O que a pessoa mudou na janela: quem vai, a reserva, ou um remédio que foi para a mala (total: quantos) ou saiu dela (null). */
  guarda(v, { quem: who, reserva: reserve, item, total } = {}) {
    const p = this.confere(v);
    const { quem: was, reserva: r, na } = this.ofIt(v, p);
    const m = { de: dayOf(v.start), ate: p.ultimo, ...(v.vez ? { vez: true } : {}), quem: who === undefined ? was : who, reserva: reserve === undefined ? r : reserve, na: { ...na } };
    if (!bookingOk(m.reserva)) throw coded("invalid_format", `Reserva: de 0 a ${BOOKING_MAX} dias.`);
    if (item) {
      delete m.na[item];
      if (total != null) m.na[item] = total;
    }
    const { [v.chave]: right } = cleanSuitcases({ [v.chave]: m });
    delete this.todas[v.chave];
    this.todas[v.chave] = right;
    for (const stale of Object.keys(this.todas).slice(0, -MAX_PACKINGS)) delete this.todas[stale];
    if (v.chave !== OUT_MARK) this.home.agenda.segue(v.chave.slice(0, v.chave.indexOf("|")));
    this.store.save();
    this.home.changed();
    return { quem: null, ...right };
  }

  /** A mala da viagem que acabou há mais de uma semana sai; a da que mudou para mais tarde fica (a cada vez que o índice é refeito). */
  tidies() {
    if (this.home.quieto) return;
    const limit = ymdOf(ofDay(ymdOf(new Date(this.agora())), -STAYS));
    let wasDone = false;
    for (const [k, m] of Object.entries(this.todas)) {
      if (m.ate >= limit) continue;
      const raw = k === OUT_MARK ? null : this.home.preparos.evento(k, { vez: m.vez, data: m.ate });
      if (raw === undefined) continue; // o calendário não respondeu
      const p = raw && dateRangeOf(raw.start, raw.end);
      if (p && p.ultimo > m.ate) Object.assign(m, { de: dayOf(raw.start), ate: p.ultimo });
      else delete this.todas[k];
      wasDone = true;
    }
    if (wasDone) this.store.save();
  }
}
