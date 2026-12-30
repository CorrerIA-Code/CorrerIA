// Os eventos do app que voltam aos calendários. Um backup, um .zip, um .json e a cópia de antes do Começar do zero levam as séries dos remédios, das
// rotinas, das contas e das manutenções (data/series.js); o Restaurar e o Importar criam só as que faltam, e as marcações, os pontos e os anexos
// seguem com elas (o Home Assistant dá outro uid ao evento criado). A que já tem uma parecida no calendário, em outro dia ou horário, só volta se a
// pessoa pedir.
import { seriesOf, timesOf, ownerOf, compare, similar, msFrom, dayOf } from "./series.js";
import { foldText } from "../services/kinds.js";
import { toHAEvent, cleanEvent } from "../helpers/events.js";

export const MAX_EVENTS = 2000; // que voltam por calendário, de cada vez
const [CREATE, DELETE] = [1, 2]; // o que o calendário deixa fazer (supported_features)
/** Os erros de quem não respondeu (o shared/ha.js): insistir no próximo evento não adianta. */
export const NO_ANSWER = new Set(["ha_fora", "disconnected", "timeout", "ha_error"]);

/** As séries de um arquivo: [{entity_id, name, events}], só com o que parece um evento (a cópia de antes da 1.221.0 não tem name). */
export function fileEvents(raw) {
  const cals = (raw && raw.calendars && typeof raw.calendars === "object" && raw.calendars) || {};
  return (Array.isArray(raw && raw.events) ? raw.events : [])
    .filter((c) => c && /^calendar\.[a-z0-9_]+$/.test(c.entity_id || "") && Array.isArray(c.events))
    .map((c) => ({ entity_id: c.entity_id, name: String(c.name || (cals[c.entity_id] || {}).name || "").slice(0, 120), events: c.events.filter((e) => e && typeof e === "object" && e.start && e.end) }))
    .filter((c) => c.events.length);
}

/** O começo da primeira (ms): o calendário é lido desde ali, porque um backup velho traz eventos de mais de um ano atrás. */
const first = (seriesList) => seriesList.flatMap((s) => [s, ...(Array.isArray(s.mudadas) ? s.mudadas : [])]).map((s) => msFrom(String((s || {}).start))).filter(Number.isFinite).reduce((a, b) => Math.min(a, b), Infinity);
/** Um dia de uma série, para a pessoa ler: «Fisioterapia em 01/01/2027». */
const theDay = (series, day) => ({ summary: `${String(series.summary || "").slice(0, 44)} em ${day.split("-").reverse().join("/")}` });

const create = (home, id, e) => home.mandar({ type: "calendar/event/create", entity_id: id, event: toHAEvent(cleanEvent(e)) });

/**
 * De uma série criada (c: {serie, la, vezes}), os dias tirados saem, e os mudados entram à parte antes de o da série sair: se o calendário recusa, o
 * dia não some. ja(m): o dia mudado já entrou, numa troca que parou no meio. Devolve {iguais, aMais: os dias que não saíram, mudadas: os que
 * entraram, caiu: o Home Assistant parou de responder}.
 */
export async function subtractDays(id, c, home, already = () => false) {
  const out = { iguais: [], aMais: [], mudadas: [], caiu: false };
  const lets = c.la && c.la.uid && home.pode(id) & DELETE;
  for (const day of [...(c.serie.fora || []), ...(c.serie.mudadas || []).map((m) => m.de)]) {
    const occasion = c.vezes.get(day);
    if (lets && !occasion) continue;
    const m = (c.serie.mudadas || []).find((x) => x.de === day);
    let entered = !m;
    try {
      if (!lets) throw new Error("o calendário não deixa tirar um dia da série");
      if (m && !already(m)) await create(home, id, m);
      if (m) out.mudadas.push(m);
      entered = true;
      await home.mandar({ type: "calendar/event/delete", entity_id: id, uid: c.la.uid, recurrence_id: occasion });
      c.vezes.delete(day);
    } catch (err) {
      (entered ? out.aMais : out.iguais).push(theDay(c.serie, day));
      if (NO_ANSWER.has(err.code)) out.caiu = true;
      home.log.warn(`O dia ${day} de «${c.serie.summary}» ${entered ? "continua na série" : "ficou como os outros"}: ${err.message}`);
    }
  }
  return out;
}

/**
 * Cria as séries num calendário, com os dias tirados e os mudados (que viram um evento à parte: vale em qualquer calendário).
 * casa: {ler(id, desde) → as vezes, mandar(msg), pode(id) → supported_features, ate: o último dia lido, espera(ms), log}.
 * Devolve {criadas: [{serie, la, vezes}], recusadas: [série], semResposta: [série], iguais: [os dias mudados que ficaram como
 * os outros], aMais: [os dias que sobraram na série], erro: o último, caiu: parou de responder nos dias de uma}; la: a série
 * criada, como o calendário a mostra (null: ele ainda não mostrou). lidos: o que o calendário tinha, se já foi lido; chaves: achar também os dias mudados, para as
 * marcações deles seguirem.
 */
export async function createSeries(id, seriesList, home, { lidos: had = null, chaves: keys = false } = {}) {
  const waits = home.espera || ((ms) => new Promise((r) => setTimeout(r, ms)));
  const since = first(seriesList);
  const before = new Set((had || (await home.ler(id, since))).map((e) => e.uid));
  let error = null;
  const newList = [];
  const refused = [];
  let noResponse = [];
  for (const [i, series] of seriesList.entries()) {
    try {
      await create(home, id, series);
      newList.push(series);
    } catch (err) {
      error = err;
      home.log.warn(`Não consegui criar «${series.summary}» em ${id}: ${err.message}`);
      if (NO_ANSWER.has(err.code)) {
        noResponse = seriesList.slice(i); // sem conexão: as outras também não iriam (esta pode ter ido: a leitura diz)
        break;
      }
      refused.push(series);
    }
  }
  /** As vezes do calendário e a série criada de cada uma pedida (o uid novo só aparece relendo, e às vezes demora). */
  const find = async (requested) => {
    let readSet = [];
    let pairs = [];
    for (let n = 0; n < 5; n++) {
      if (n) await waits(300 * n);
      readSet = await home.ler(id, since).catch(() => readSet);
      pairs = compare(requested, seriesOf(readSet.filter((e) => !e.uid || !before.has(e.uid)), { ate: home.ate }));
      if (pairs.every((p) => p.la)) break;
    }
    return { lidos: readSet, pares: pairs };
  };
  const requested = [...newList, ...noResponse.slice(0, 1)];
  const { lidos: readSet, pares: pairs } = requested.length ? await find(requested.map((s) => ({ ...s, uid: "" }))) : { lidos: [], pares: [] };
  const created = requested.map((series, i) => ({ serie: series, la: pairs[i].la, vezes: pairs[i].la ? timesOf(readSet, ownerOf(pairs[i].la)) : new Map() }));
  if (noResponse.length) {
    if (created[newList.length].la) noResponse = noResponse.slice(1);
    else created.pop();
  }
  const changedList = [];
  const [equal, extra] = [[], []];
  let fell = false;
  for (const c of created) {
    const r = await subtractDays(id, c, home);
    fell = fell || r.caiu;
    equal.push(...r.iguais);
    extra.push(...r.aMais);
    changedList.push(...r.mudadas.map((m) => ({ c, m })));
  }
  if (keys && changedList.length) {
    const days = await find(changedList.map((x) => x.m));
    days.pares.forEach(({ la }, i) => la && changedList[i].c.vezes.set(changedList[i].m.de, { uid: ownerOf(la), vez: la.start }));
  }
  return { criadas: created, recusadas: refused, semResposta: noResponse, iguais: equal, aMais: extra, erro: error, caiu: fell };
}

/** Para onde vão as chaves de uma série que está no calendário com outro uid (data/series.js, followKey). */
export const swap = (id, uid, times) => ({
  para: `${id}|${uid}`,
  vezes: new Map([...times].map(([day, v]) => [day, typeof v === "string" ? `${id}|${uid}|${v}` : `${id}|${v.uid}|${v.vez}`])),
});

/**
 * Os eventos de um arquivo de volta aos calendários. casa: a do createSeries e {calendarios() → [{id, nomes, responde}], pode(id),
 * agora(cal, uid) → {cal, uid, vezes}: o que mudou pelo app depois do backup, com o uid (ou o calendário) de hoje; ou null}.
 * O calendário que não existe mais é procurado pelo nome; o que não respondeu fica de fora (criar tudo dobraria o que ele tem).
 * Devolve {voltaram, haviam, faltou: [{nome, eventos, motivo, quais}], parecidos: [{entity_id, name, serie, la}], calendarios:
 * [os que mudaram], trocas}. Os parecidos (la: o que já está no calendário, em outro dia ou horário) não são criados; com
 * todos, são: a pessoa pediu.
 */
export async function restoreEvents(cals, home, { todos: allItems = false } = {}) {
  const out = { voltaram: 0, haviam: 0, faltou: [], parecidos: [], calendarios: [], trocas: new Map() };
  const fromHere = home.calendarios();
  const usedItems = new Set(cals.map((c) => c.entity_id));
  for (const c of cals) {
    const name = c.name || c.entity_id;
    const missing = (reason, seriesList) => seriesList.length && out.faltou.push({ nome: name, eventos: seriesList.length, motivo: reason, quais: seriesList.slice(0, 3).map((s) => String(s.summary || "").slice(0, 60)) });
    const la = fromHere.find((x) => x.id === c.entity_id) || fromHere.find((x) => c.name && !usedItems.has(x.id) && home.pode(x.id) & CREATE && x.nomes.some((n) => foldText(n) === foldText(c.name)));
    if (!la) {
      missing("sem_calendario", c.events);
      continue;
    }
    let readSet;
    try {
      if (!la.responde) throw new Error("indisponível");
      readSet = await home.ler(la.id, first(c.events));
    } catch (err) {
      home.log.warn(`Restaurar: ${la.id} ficou de fora (${err.message})`);
      missing("sem_resposta", c.events);
      continue;
    }
    const follows = (series, uid, times) => (uid !== ownerOf(series) || la.id !== c.entity_id) && out.trocas.set(`${c.entity_id}|${ownerOf(series)}`, swap(la.id, uid, times));
    const stillMissing = [];
    const creates = home.pode(la.id) & CREATE;
    // O que mudou pelo app depois do backup (no Google, com outro uid) é o mesmo evento: não volta em dobro
    const changedItems = new Set();
    const newList = c.events.map((e) => ({ ...e, start: String(e.start), end: String(e.end) })).filter((series) => {
      const today = series.uid && home.agora ? home.agora(c.entity_id, series.uid) : null;
      if (!today) return true;
      const [occasion] = today.vezes.values();
      const times = series.rrule ? today.vezes : new Map([...today.vezes, [dayOf(series.start), occasion]]);
      out.trocas.set(`${c.entity_id}|${series.uid}`, swap(today.cal, today.uid, times));
      out.haviam++;
      changedItems.add(`${today.cal}|${today.uid}`);
      return false;
    });
    const current = seriesOf(readSet, { ate: home.ate }).filter((s) => !changedItems.has(`${la.id}|${s.uid}`));
    const pairs = compare(newList, current);
    const otherOnes = allItems || !creates ? new Map() : similar(pairs, current);
    for (const { serie: series, la: isEqual } of pairs) {
      const another = otherOnes.get(series);
      if (isEqual) {
        out.haviam++;
        follows(series, ownerOf(isEqual), timesOf(readSet, ownerOf(isEqual)));
      } else if (another) out.parecidos.push({ entity_id: c.entity_id, name: name, serie: series, la: { start: another.start, end: another.end, ...(another.rrule ? { rrule: another.rrule } : {}) } });
      else stillMissing.push(series);
    }
    if (!stillMissing.length) continue;
    if (!creates) {
      missing("so_leitura", stillMissing);
      continue;
    }
    missing("limite", stillMissing.splice(MAX_EVENTS)); // Os outros vêm no Restaurar de novo
    const { criadas: created, recusadas: refused, semResposta: noResponse, iguais: equal, aMais: extra } = await createSeries(la.id, stillMissing, home, { lidos: readSet, chaves: true });
    out.voltaram += created.length;
    if (created.length) out.calendarios.push(la.id);
    for (const x of created) if (x.la) follows(x.serie, ownerOf(x.la), x.vezes);
    missing("recusou", refused);
    missing("sem_resposta", noResponse);
    missing("dia_igual", equal);
    missing("dia_a_mais", extra);
  }
  return out;
}
