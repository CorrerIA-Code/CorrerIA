// Traz para o site as listas e as agendas que estão no Home Assistant, com ele ligado só para os aparelhos. É uma cópia: lá, nada muda.
// Cada uma continua com o nome de lá (todo.compras) e cada item com o código de lá, porque é por eles que os apps guardam os pontos e as marcações.
import { keyOf, fromKey, isDay, writeOut, wall, refusal } from "./calendar.js";
import { readRule, times } from "./recurrence.js";

const YEAR = 365.25 * 86400000, BEFORE = 10 * YEAR, AFTER = 3 * YEAR;
const KIND = { todo: "lista", calendar: "agenda" };
const text = (v, max) => String(v ?? "").slice(0, max);
const time = (t) => (t && typeof t === "object" ? t.dateTime ?? t.date : t);

/** Os itens de uma lista de lá, como ficam guardados aqui. */
export function itemsOf(l) {
  return l.filter((x) => x && String(x.summary || "").trim()).map((x) => {
    const p = x.due ? wall(x.due) : null;
    return { uid: text(x.uid || crypto.randomUUID(), 300), summary: text(x.summary, 500).trim(), status: x.status === "completed" ? "completed" : "needs_action", ...(p ? { due: writeOut(p, isDay(String(x.due))) } : {}),
      ...(x.description ? { description: text(x.description, 20000) } : {}) };
  });
}

/** Uma vez de um compromisso, como veio → {inicio, fim, summary, …}; null se não dá para ler. */
function once(x) {
  const ini = String(time(x.start) || ""), end = String(time(x.end) || ""), a = wall(ini), b = wall(end), day = isDay(ini);
  if (!a || !b) return null;
  return { inicio: writeOut(a, day), fim: writeOut(b < a ? a : b, day), summary: text(x.summary, 500).trim() || "Sem nome", ...(x.description ? { description: text(x.description, 20000) } : {}), ...(x.location ? { location: text(x.location, 1000) } : {}) };
}

/** A chave da vez, na hora da casa: a do Home Assistant vem na hora de lá ou, com Z, na de Londres. */
const turnKey = (c) => (/^\d{8}T\d{6}Z$/.test(c) ? keyOf(writeOut(wall(`${fromKey(c.slice(0, -1))}Z`))) : /^\d{8}(T\d{6})?$/.test(c) ? c : "");

/** As vezes de um que se repete → um compromisso só, com o que foi tirado e o que foi mudado; null se a regra não cabe aqui. */
function series(l, until) {
  const ruleDef = String((l.find((x) => x.rrule) || {}).rrule || "").replace(/^RRULE:/i, "").toUpperCase(), everyOne = l.map((x) => ({ ...once(x), chave: turnKey(String(x.recurrence_id || "")) })).filter((x) => x.inicio);
  if (!ruleDef || !readRule(ruleDef) || !everyOne.length || everyOne.some((x) => !x.chave)) return null;
  everyOne.sort((a, b) => (a.chave < b.chave ? -1 : 1));
  const day = !everyOne[0].chave.includes("T"), lasts = (x) => +wall(x.fim) - +wall(x.inicio), isEqual = (x) => JSON.stringify([lasts(x), x.summary, x.description, x.location]);
  // a de sempre: a que mais se repete entre as que estão na hora marcada
  const accounts = new Map();
  for (const x of everyOne) if (keyOf(x.inicio) === x.chave) accounts.set(isEqual(x), (accounts.get(isEqual(x)) || 0) + 1);
  const usual = [...accounts].sort((a, b) => b[1] - a[1])[0], base = usual && everyOne.find((x) => keyOf(x.inicio) === x.chave && isEqual(x) === usual[0]);
  if (!base) return null;
  const { chave: _, ...e } = base, first = wall(fromKey(everyOne[0].chave));
  Object.assign(e, { inicio: writeOut(first, day), fim: writeOut(new Date(+first + lasts(base)), day), rrule: ruleDef });
  const has = new Map(everyOne.map((x) => [x.chave, x])), waits = new Set();
  for (const v of times(first, ruleDef, until)) waits.add(keyOf(writeOut(v, day)));
  if (everyOne.some((x) => !waits.has(x.chave))) return null; // uma vez que a regra não dá
  const outside = [...waits].filter((c) => !has.has(c)), changedList = {};
  for (const [c, { chave: _key, ...x }] of has) if (keyOf(x.inicio) !== c || isEqual(x) !== isEqual(base)) changedList[c] = x;
  return { ...e, ...(outside.length ? { fora: outside } : {}), ...(Object.keys(changedList).length ? { mudadas: changedList } : {}) };
}

/** Os compromissos de uma agenda de lá → {uid: o compromisso}, como a Agenda guarda. */
export function appointmentsOf(l, until) {
  const by = new Map(), out = {};
  for (const x of l) if (x && once(x)) by.set(x.uid || crypto.randomUUID(), [...(by.get(x.uid) || []), x]);
  for (const [uid, vs] of by) {
    const s = vs.some((x) => x.rrule || x.recurrence_id) ? series(vs, until) : null;
    if (s) out[uid] = s;
    else vs.forEach((x, i) => (out[i ? `${uid}-${keyOf(once(x).inicio)}` : uid] = once(x))); // uma por uma
  }
  return out;
}

export class FromHomeAssistant {
  /** ponte: pergunta ao Home Assistant. casa: onde ficam. */
  constructor({ ponte: bridge, casa: home, agora: now = () => Date.now(), log = () => {} }) {
    Object.assign(this, { ponte: bridge, casa: home, agora: now, log });
  }

  /** Só com ele ligado para os aparelhos: com a base nele, tudo já vem de lá. */
  get pode() {
    return this.casa.modo() === "aparelhos";
  }

  async _question(f) {
    if (!this.pode) throw refusal("sem_ha", "Ligue o Home Assistant em Aparelhos da casa.");
    try {
      return await f();
    } catch (e) {
      this.log("Trazer do Home Assistant:", e.message);
      throw refusal("sem_ha", "O Home Assistant não respondeu. Tente de novo daqui a pouco.");
    }
  }

  /** O que há lá: [{id, tipo, nome, ja}]; ja: está aqui. */
  async lista() {
    const states = await this._question(() => this.ponte.command({ type: "get_states" }));
    return states.filter((e) => KIND[String(e.entity_id).split(".")[0]]).map((e) => ({ id: e.entity_id, tipo: KIND[e.entity_id.split(".")[0]], nome: text((e.attributes || {}).friendly_name || e.entity_id.split(".")[1], 60).trim(), ja: this.casa.lista.some((x) => x.id === e.entity_id) }))
      .sort((a, b) => a.tipo.localeCompare(b.tipo) || a.nome.localeCompare(b.nome, "pt-BR"));
  }

  /** Traz as escolhidas, uma de cada vez: {trazidas: [nome], faltou: [nome]}. A que não veio inteira não entra. */
  async trazer(ids) {
    const theyWant = (await this.lista()).filter((x) => !x.ja && ids.includes(x.id)), r = { trazidas: [], faltou: [] };
    for (const x of theyWant) {
      try {
        this.casa.receber(x, await this._question(() => (x.tipo === "lista" ? this._itens(x.id) : this._appointments(x.id))));
        r.trazidas.push(x.nome);
      } catch (e) {
        if (e.codigo !== "sem_ha") this.log("Trazer do Home Assistant:", e.message);
        r.faltou.push(x.nome);
      }
    }
    return r;
  }

  async _itens(id) {
    return itemsOf((await this.ponte.command({ type: "todo/item/list", entity_id: id }, 30000)).items);
  }

  async _appointments(id) {
    const src = new Date(this.agora() - BEFORE), until = new Date(this.agora() + AFTER);
    return appointmentsOf(await this.ponte.requestJson("GET", `/api/calendars/${encodeURIComponent(id)}?start=${encodeURIComponent(src.toISOString())}&end=${encodeURIComponent(until.toISOString())}`), +wall(until.toISOString()));
  }
}
