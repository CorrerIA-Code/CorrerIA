// As séries dos calendários: o que se repete, uma vez só, com a regra, os dias tirados e os mudados. É assim que os eventos vão no backup, no .zip,
// no .json e no .ics, e é por elas que o Restaurar e o Importar sabem o que já está no calendário (antes, a rotina de todo dia virava um evento por
// dia no .ics, e importar de novo dobrava tudo). Puro (nada do Node): a tela também importa.
import { parseKind, foldText, places, ymdOf, isoWithOffset } from "../services/kinds.js";
import { seriesDays, dayOnly } from "../helpers/recurrence.js";

const DAYS_AHEAD = 800; // até onde duas séries são comparadas
/** O instante de um começo ou fim (o do dia todo: a meia-noite daqui). */
export const msFrom = (s) => (dayOnly(s) ? new Date(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)).getTime() : Date.parse(s));
/** O dia (AAAA-MM-DD) de um começo do Home Assistant, na hora daqui. */
export const dayOf = (s) => (dayOnly(s) ? s : ymdOf(new Date(s)));
const timeOf = (s) => (dayOnly(s) ? "" : new Date(s).toTimeString().slice(0, 5));
const ruleOf = (e) => String(e.rrule || "").trim().replace(/^RRULE:/i, "");

/** O instante da vez que um recurrence_id diz: 20261224, 20261224T190000, 20261224T220000Z, o do Google (id_20261224T220000Z) ou a data. */
export function msOfTurn(rid) {
  const m = /(?:^|_)(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z)?)?$/.exec(String(rid || ""));
  if (m) return m[7] ? Date.UTC(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]) : new Date(+m[1], m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0)).getTime();
  return /^\d{4}-\d{2}-\d{2}(T|$)/.test(String(rid || "")) ? msFrom(rid) : NaN;
}
/** O dia dela (AAAA-MM-DD). */
export const turnDay = (rid) => (Number.isFinite(msOfTurn(rid)) ? ymdOf(new Date(msOfTurn(rid))) : "");

/** O começo da série noutro dia, na mesma hora daqui. */
export function onDay(start, day) {
  if (dayOnly(start)) return day;
  const t = new Date(start);
  return isoWithOffset(new Date(+day.slice(0, 4), +day.slice(5, 7) - 1, +day.slice(8, 10), t.getHours(), t.getMinutes(), t.getSeconds()));
}

const fields = (e) => ({ summary: e.summary || "", start: e.start, end: e.end, ...(e.description ? { description: e.description } : {}), ...(e.location ? { location: e.location } : {}) });

/** «20261224T220000Z», como o .ics e o fim das regras querem a hora. */
export const inUTC = (s) => new Date(s).toISOString().replace(/[-:]/g, "").replace(/\.\d+/, "");

/** A regra de uma série que acaba na vez `last` (a data, ou a data com a hora), e não depois de um número de vezes ou noutro dia. */
export function untilTheLast(rrule, last) {
  const end = dayOnly(last) ? last.replace(/-/g, "") : inUTC(last);
  return [...rrule.split(";").filter((x) => !/^(COUNT|UNTIL)=/.test(x)), `UNTIL=${end}`].join(";");
}

/** Os dias que faltam na série e os que foram mudados (as soltas: as vezes sem a regra, com o dia de antes no recurrence_id). */
function exceptions(times, looseItems, rrule, until) {
  const seenItems = new Set(times.map((e) => dayOf(e.start)));
  const expected = new Set(seriesDays(times[0].start, rrule, { ate: until || dayOf(times[times.length - 1].start) }));
  // a regra que o app não sabe contar, ou que não bate com o que o calendário trouxe: vai como está
  if ([...seenItems].some((d) => !expected.has(d))) return { rrule };
  const stillMissing = new Set([...expected].filter((d) => !seenItems.has(d)));
  const changedList = [];
  for (const e of looseItems) {
    const src = turnDay(e.recurrence_id);
    if (!stillMissing.delete(src)) continue;
    changedList.push({ de: src, ...fields(e) });
    e.usada = true;
  }
  if (/(^|;)COUNT=/.test(rrule)) {
    const last = [...seenItems, ...changedList.map((m) => m.de)].sort().pop();
    const after = [...stillMissing].filter((d) => d > last);
    if (after.length) {
      rrule = untilTheLast(rrule, onDay(times[0].start, last));
      for (const d of after) stillMissing.delete(d);
    }
  }
  return { rrule, ...(stillMissing.size ? { fora: [...stillMissing] } : {}), ...(changedList.length ? { mudadas: changedList } : {}) };
}

/**
 * Os eventos lidos de um calendário (uma linha por vez) → uma entrada por evento: {uid, summary, start, end, description,
 * location} e, no que se repete, rrule, fora ([dias tirados]) e mudadas ([{de: o dia de antes, summary, start, end…}]). A série
 * começa na primeira vez lida; ate: o último dia lido (sem ele, o dia da última vez): o que falta até lá foi tirado.
 */
export function seriesOf(events, { ate: until = "" } = {}) {
  const readSet = (events || []).filter((e) => e && e.start && e.end).map((e) => ({ ...e, start: String(e.start), end: String(e.end) }));
  const out = [];
  let n = 0;
  for (const itemList of groups(readSet, (e) => (e.uid ? `u${e.uid}` : `n${n++}`)).values()) {
    itemList.sort((a, b) => msFrom(a.start) - msFrom(b.start));
    const uid = itemList[0].uid ? { uid: itemList[0].uid } : {};
    const looseItems = itemList.filter((e) => !e.rrule);
    for (const rrule of new Set(itemList.filter((e) => e.rrule).map(ruleOf))) {
      const times = itemList.filter((e) => e.rrule && ruleOf(e) === rrule);
      out.push({ ...uid, ...fields(times[0]), ...exceptions(times, looseItems, rrule, until) });
    }
    for (const e of looseItems) if (!e.usada) out.push({ ...uid, ...fields(e) });
  }
  return out;
}

/** Só as do app: os remédios, as rotinas, as contas e as manutenções (as que têm a marca na descrição). */
export const doApp = (seriesList) => seriesList.filter((s) => parseKind(s.description));

/** De quem é cada vez: o uid; sem ele (o CalDAV), o nome, como nas chaves das marcações (occurrenceKey). */
export const ownerOf = (e) => e.uid || e.summary || "";
/** O id de cada vez de um evento por dia: Map(AAAA-MM-DD → recurrence_id, ou o começo do que não se repete). */
export const timesOf = (events, owner) => new Map((events || []).filter((e) => ownerOf(e) === owner).map((e) => [dayOf(e.start), e.recurrence_id || e.start]));

// ------------------------------------------------------------------ o que já está no calendário

/** A manutenção e a rotina que volta depois de feita: um evento só, que muda de dia a cada Feito. */
export const waitDone = (s, k = parseKind(s.description)) => !!k && !s.rrule && (k.kind === "manutencao" || (k.kind === "rotina" && !!k.after));

/** O que faz de dois eventos o mesmo, fora o dia: o nome, a hora, o tipo e a pessoa; no que muda de dia, o nome e onde é. */
function brand(s) {
  const k = parseKind(s.description);
  if (waitDone(s, k)) return JSON.stringify([k.kind, foldText(s.summary), places(k)]);
  return JSON.stringify([k ? k.kind : "", foldText(s.summary), foldText((k && k.who) || ""), timeOf(s.start)]);
}

/** Dois eventos com o mesmo nome, tipo, pessoa e lugar (o remédio da Ana não é o do Beto, com o mesmo nome e a mesma hora). */
export function sameThing(a, b) {
  const [x, y] = [a, b].map((s) => [s.summary, parseKind(s.description)]).map(([name, k]) => JSON.stringify([foldText(name), k ? k.kind : "", foldText((k && k.who) || ""), k ? places(k) : ""]));
  return x === y;
}

/** Duas séries que caem nos mesmos dias, a partir da que começa depois (a regra pode vir escrita de outro jeito, ou com outro fim). */
function sameDays(a, b) {
  const src = dayOf(a.start) > dayOf(b.start) ? dayOf(a.start) : dayOf(b.start);
  const d = new Date(msFrom(src));
  const until = ymdOf(new Date(d.getFullYear(), d.getMonth(), d.getDate() + DAYS_AHEAD));
  const [x, y] = [a, b].map((s) => seriesDays(s.start, s.rrule, { de: src, ate: until, max: 8 }) || []);
  const n = Math.min(x.length, y.length);
  return n ? x.slice(0, n).join() === y.slice(0, n).join() : ruleOf(a) === ruleOf(b) && dayOf(a.start) === dayOf(b.start);
}

/** Duas com a mesma marca que são a mesma também no dia. */
const identical = (a, b) => (a.rrule || b.rrule ? !!a.rrule && !!b.rrule && sameDays(a, b) : waitDone(a) || msFrom(a.start) === msFrom(b.start));

const groups = (itemList, key) => {
  const m = new Map();
  for (const s of itemList) {
    const k = key(s);
    if (k && !m.has(k)) m.set(k, []);
    if (k) m.get(k).push(s);
  }
  return m;
};

/**
 * As séries de um arquivo diante das de um calendário: [{serie, la}], la: a do calendário que é a mesma, ou null. Primeiro
 * pelo uid (vários com o mesmo, num calendário que não diz a repetição: o do mesmo dia); depois cada uma do calendário vale
 * por uma só do arquivo. O dia solto de um arquivo de antes (um evento por dia) vale pela série que cai nele.
 */
export function compare(newList, current) {
  const [fromHere, its] = [groups(current, (s) => s.uid), groups(newList, (s) => s.uid)];
  const byUid = (series) => {
    const itemList = fromHere.get(series.uid) || [];
    if (itemList.length === 1 && its.get(series.uid).length === 1) return itemList[0];
    return itemList.find((s) => (series.rrule ? ruleOf(s) === ruleOf(series) : !s.rrule && dayOf(s.start) === dayOf(series.start)));
  };
  const used = new Set(newList.map(byUid).filter(Boolean));
  const byBrand = groups(current, brand);
  return newList.map((series) => {
    const sameUid = byUid(series);
    if (sameUid) return { serie: series, la: sameUid };
    const equal = byBrand.get(brand(series)) || [];
    const la = equal.find((s) => !used.has(s) && identical(series, s));
    if (la) return used.add(la), { serie: series, la };
    const day = dayOf(series.start);
    return { serie: series, la: (!series.rrule && equal.find((s) => s.rrule && (seriesDays(s.start, s.rrule, { de: day, ate: day }) || []).length)) || null };
  });
}

/**
 * As do arquivo sem igual (os pares do comparar) que têm no calendário uma do mesmo tipo, nome e pessoa em outro dia ou
 * horário: Map(a do arquivo → a do calendário). Pode ser a mesma, mudada depois do backup (no Google, mudar dá outro uid):
 * quem decide é a pessoa. Cada uma do calendário vale por uma só, primeiro a que se repete como ela, no horário (ou no dia)
 * mais perto; a de outro cômodo, ou de outro equipamento, é outra.
 */
export function similar(pairs, current) {
  const who = (s) => {
    const k = parseKind(s.description) || {};
    return JSON.stringify([k.kind || "", foldText(s.summary), foldText(k.who || "")]);
  };
  const otherPlace = (a, b) => {
    const [x, y] = [a, b].map((s) => places(parseKind(s.description) || {}));
    return x.length > 0 && y.length > 0 && !x.some((l) => y.includes(l));
  };
  const minute = (s) => new Date(msFrom(s.start)).getHours() * 60 + new Date(msFrom(s.start)).getMinutes();
  const far = (a, b) => (!a.rrule !== !b.rrule ? Number.MAX_VALUE : Math.abs(a.rrule ? minute(a) - minute(b) : msFrom(a.start) - msFrom(b.start)));
  const used = new Set(pairs.map((p) => p.la));
  const freeList = groups(current.filter((s) => !used.has(s)), who);
  const out = new Map();
  const possible = pairs.filter((p) => !p.la).flatMap(({ serie: series }) => (freeList.get(who(series)) || []).filter((la) => !otherPlace(series, la)).map((la) => ({ serie: series, la, d: far(series, la) })));
  for (const { serie: series, la } of possible.sort((a, b) => a.d - b.d)) {
    if (out.has(series) || used.has(la)) continue;
    out.set(series, la);
    used.add(la);
  }
  return out;
}

// ------------------------------------------------------------------ o que o app guarda delas

/**
 * As chaves guardadas (as marcações, as partes, os pontos, o extrato) têm o uid do evento e o id da vez: quando ele volta com outro uid, elas seguem
 * com ele. trocas: Map("cal|uid" → {para: "cal|uid", vezes: Map(dia → "cal|uid|vez")}); parte: só as vezes ditas trocaram de evento, e a série
 * continua com o uid dela.
 */
export function followKey(key, swaps) {
  const p = String(key || "").split("|");
  const i = p.findIndex((x) => /^calendar\.[a-z0-9_]+$/.test(x));
  const t = i >= 0 && swaps.get(`${p[i]}|${p[i + 1]}`);
  if (!t) return key;
  const occasion = p[0] !== "maint" && p[i + 2] && t.vezes.get(turnDay(p[i + 2]));
  if (t.parte && !occasion) return key;
  return [...p.slice(0, i), occasion || t.para, ...p.slice(i + (occasion ? 3 : 2))].join("|");
}

/** O aviso de uma dose que mudou de chave: o botão que já está no celular tem a de antes (era); noutra hora, ela avisa de novo. */
function notified(v, src, to) {
  const [before, now] = [src, to].map((k) => msOfTurn(k.split("|").pop()));
  const was = [...(v.era || []), src].slice(-9);
  return before === now ? { ...v, era: was } : { targets: v.targets || [], era: was, mudou: v.on || v.late || new Date().toISOString() };
}

/** Os dados do app (data/store.js) com as chaves dos eventos que trocaram de uid: muda e devolve os mesmos dados. */
export function dataFollows(data, swaps, follows = (k) => followKey(k, swaps)) {
  if (!swaps || !swaps.size) return data;
  const keys = (o) => Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [follows(k), v]));
  const parts = (p) => ({ ...p, ...(p.de ? { de: follows(p.de) } : {}), list: (p.list || []).map((x) => (x.entry ? { ...x, entry: follows(x.entry) } : x)) });
  data.checks = keys(data.checks);
  for (const c of Object.values(data.checks)) {
    const m = c.moved;
    const wasDone = m ? follows(`${m.cal}|${m.uid}`) : "";
    // certo: o uid é o do evento novo (sem ele, o recriado se acha pelo nome: mark-done.js, movedRaw)
    if (m && wasDone !== `${m.cal}|${m.uid}`) Object.assign(m, { cal: wasDone.slice(0, wasDone.indexOf("|")), uid: wasDone.slice(wasDone.indexOf("|") + 1), ...(m.recreated ? { certo: true } : {}) });
    if (c.part) c.part = { ...c.part, entry: follows(c.part.entry), id: follows(c.part.id) };
    if (c.parts) c.parts = { ...parts(c.parts), id: follows(c.parts.id) };
  }
  data.parts = Object.fromEntries(Object.entries(data.parts || {}).map(([k, v]) => [follows(k), parts(v)]));
  if (data.abertas) data.abertas = keys(data.abertas); // As contas e as «Só uma vez» por fazer há muito tempo (services/kinds.js)
  data.vez = keys(data.vez); // De quem é a vez (services/take-turns.js)
  data.avisar = keys(data.avisar); // O Avisar antes (services/calendar-notices.js)
  data.sair = keys(data.sair); // A Hora de sair (services/leave-notice.js)
  if (data.preparos) data.preparos.feitos = keys(data.preparos.feitos); // Os preparativos (services/preparations.js)
  if (data.contagens) data.contagens = keys(data.contagens); // Os dias que faltam (services/countdown.js)
  if (data.folhas) data.folhas = keys(data.folhas); // O Como se faz (integrations/how-to.js)
  if (data.malas) data.malas = keys(data.malas); // Os remédios da viagem (services/travel-medicine.js)
  if (data.carros_dia) data.carros_dia = keys(data.carros_dia); // O dia de cada manutenção do carro (services/cars.js)
  const ofCal = (cal, uid) => follows(`${cal}|${uid}`).replace(/^[^|]*\|/, "");
  for (const x of Object.values(data.away_cal || {}).flat()) {
    // Férias: só sai do calendário o que tem o uid anotado (integrations/away-calendar.js)
    for (const p of x.pecas || []) {
      if (p.uid) p.uid = ofCal(x.cal, p.uid);
      if (p.quem) p.quem = p.quem.map((u) => ofCal(x.cal, u));
    }
    for (const p of x.pedidos || []) p.havia = (p.havia || []).map((u) => ofCal(x.cal, u));
    if (x.uid) x.uid = ofCal(x.cal, x.uid);
  }
  data.sent = Object.fromEntries(Object.entries(data.sent || {}).map(([k, v]) => (follows(k) === k ? [k, v] : [follows(k), notified(v, k, follows(k))])));
  for (const x of [...data.score.entries, ...data.score.log]) if (x.key) x.key = follows(x.key);
  return data;
}
