// Traz para o site as listas e as agendas que estão no Home Assistant, com ele ligado só para os aparelhos. É uma cópia: lá, nada muda.
// Cada uma continua com o nome de lá (todo.compras) e cada item com o código de lá, porque é por eles que os apps guardam os pontos e as marcações.
import { chaveDe, deChave, ehDia, escrever, parede, recusa } from "./calendar.js";
import { lerRegra, vezes } from "./recurrence.js";

const ANO = 365.25 * 86400000, ANTES = 10 * ANO, DEPOIS = 3 * ANO;
const TIPO = { todo: "lista", calendar: "agenda" };
const texto = (v, max) => String(v ?? "").slice(0, max);
const hora = (t) => (t && typeof t === "object" ? t.dateTime ?? t.date : t);

/** Os itens de uma lista de lá, como ficam guardados aqui. */
export function itensDe(l) {
  return l.filter((x) => x && String(x.summary || "").trim()).map((x) => {
    const p = x.due ? parede(x.due) : null;
    return { uid: texto(x.uid || crypto.randomUUID(), 300), summary: texto(x.summary, 500).trim(), status: x.status === "completed" ? "completed" : "needs_action", ...(p ? { due: escrever(p, ehDia(String(x.due))) } : {}),
      ...(x.description ? { description: texto(x.description, 20000) } : {}) };
  });
}

/** Uma vez de um compromisso, como veio → {inicio, fim, summary, …}; null se não dá para ler. */
function umaVez(x) {
  const ini = String(hora(x.start) || ""), fim = String(hora(x.end) || ""), a = parede(ini), b = parede(fim), dia = ehDia(ini);
  if (!a || !b) return null;
  return { inicio: escrever(a, dia), fim: escrever(b < a ? a : b, dia), summary: texto(x.summary, 500).trim() || "Sem nome", ...(x.description ? { description: texto(x.description, 20000) } : {}), ...(x.location ? { location: texto(x.location, 1000) } : {}) };
}

/** A chave da vez, na hora da casa: a do Home Assistant vem na hora de lá ou, com Z, na de Londres. */
const chaveDaVez = (c) => (/^\d{8}T\d{6}Z$/.test(c) ? chaveDe(escrever(parede(`${deChave(c.slice(0, -1))}Z`))) : /^\d{8}(T\d{6})?$/.test(c) ? c : "");

/** As vezes de um que se repete → um compromisso só, com o que foi tirado e o que foi mudado; null se a regra não cabe aqui. */
function serie(l, ate) {
  const regra = String((l.find((x) => x.rrule) || {}).rrule || "").replace(/^RRULE:/i, "").toUpperCase(), todas = l.map((x) => ({ ...umaVez(x), chave: chaveDaVez(String(x.recurrence_id || "")) })).filter((x) => x.inicio);
  if (!regra || !lerRegra(regra) || !todas.length || todas.some((x) => !x.chave)) return null;
  todas.sort((a, b) => (a.chave < b.chave ? -1 : 1));
  const dia = !todas[0].chave.includes("T"), dura = (x) => +parede(x.fim) - +parede(x.inicio), igual = (x) => JSON.stringify([dura(x), x.summary, x.description, x.location]);
  // a de sempre: a que mais se repete entre as que estão na hora marcada
  const contas = new Map();
  for (const x of todas) if (chaveDe(x.inicio) === x.chave) contas.set(igual(x), (contas.get(igual(x)) || 0) + 1);
  const deSempre = [...contas].sort((a, b) => b[1] - a[1])[0], base = deSempre && todas.find((x) => chaveDe(x.inicio) === x.chave && igual(x) === deSempre[0]);
  if (!base) return null;
  const { chave: _, ...e } = base, primeira = parede(deChave(todas[0].chave));
  Object.assign(e, { inicio: escrever(primeira, dia), fim: escrever(new Date(+primeira + dura(base)), dia), rrule: regra });
  const tem = new Map(todas.map((x) => [x.chave, x])), espera = new Set();
  for (const v of vezes(primeira, regra, ate)) espera.add(chaveDe(escrever(v, dia)));
  if (todas.some((x) => !espera.has(x.chave))) return null; // uma vez que a regra não dá
  const fora = [...espera].filter((c) => !tem.has(c)), mudadas = {};
  for (const [c, { chave: _chave, ...x }] of tem) if (chaveDe(x.inicio) !== c || igual(x) !== igual(base)) mudadas[c] = x;
  return { ...e, ...(fora.length ? { fora } : {}), ...(Object.keys(mudadas).length ? { mudadas } : {}) };
}

/** Os compromissos de uma agenda de lá → {uid: o compromisso}, como a Agenda guarda. */
export function compromissosDe(l, ate) {
  const por = new Map(), out = {};
  for (const x of l) if (x && umaVez(x)) por.set(x.uid || crypto.randomUUID(), [...(por.get(x.uid) || []), x]);
  for (const [uid, vs] of por) {
    const s = vs.some((x) => x.rrule || x.recurrence_id) ? serie(vs, ate) : null;
    if (s) out[uid] = s;
    else vs.forEach((x, i) => (out[i ? `${uid}-${chaveDe(umaVez(x).inicio)}` : uid] = umaVez(x))); // uma por uma
  }
  return out;
}

export class DoHomeAssistant {
  /** ponte: pergunta ao Home Assistant. casa: onde ficam. */
  constructor({ ponte, casa, agora = () => Date.now(), log = () => {} }) {
    Object.assign(this, { ponte, casa, agora, log });
  }

  /** Só com ele ligado para os aparelhos: com a base nele, tudo já vem de lá. */
  get pode() {
    return this.casa.modo() === "aparelhos";
  }

  async _pergunta(f) {
    if (!this.pode) throw recusa("sem_ha", "Ligue o Home Assistant em Aparelhos da casa.");
    try {
      return await f();
    } catch (e) {
      this.log("Trazer do Home Assistant:", e.message);
      throw recusa("sem_ha", "O Home Assistant não respondeu. Tente de novo daqui a pouco.");
    }
  }

  /** O que há lá: [{id, tipo, nome, ja}]; ja: está aqui. */
  async lista() {
    const estados = await this._pergunta(() => this.ponte.comando({ type: "get_states" }));
    return estados.filter((e) => TIPO[String(e.entity_id).split(".")[0]]).map((e) => ({ id: e.entity_id, tipo: TIPO[e.entity_id.split(".")[0]], nome: texto((e.attributes || {}).friendly_name || e.entity_id.split(".")[1], 60).trim(), ja: this.casa.lista.some((x) => x.id === e.entity_id) }))
      .sort((a, b) => a.tipo.localeCompare(b.tipo) || a.nome.localeCompare(b.nome, "pt-BR"));
  }

  /** Traz as escolhidas, uma de cada vez: {trazidas: [nome], faltou: [nome]}. A que não veio inteira não entra. */
  async trazer(ids) {
    const querem = (await this.lista()).filter((x) => !x.ja && ids.includes(x.id)), r = { trazidas: [], faltou: [] };
    for (const x of querem) {
      try {
        this.casa.receber(x, await this._pergunta(() => (x.tipo === "lista" ? this._itens(x.id) : this._compromissos(x.id))));
        r.trazidas.push(x.nome);
      } catch (e) {
        if (e.codigo !== "sem_ha") this.log("Trazer do Home Assistant:", e.message);
        r.faltou.push(x.nome);
      }
    }
    return r;
  }

  async _itens(id) {
    return itensDe((await this.ponte.comando({ type: "todo/item/list", entity_id: id }, 30000)).items);
  }

  async _compromissos(id) {
    const de = new Date(this.agora() - ANTES), ate = new Date(this.agora() + DEPOIS);
    return compromissosDe(await this.ponte.pedirJson("GET", `/api/calendars/${encodeURIComponent(id)}?start=${encodeURIComponent(de.toISOString())}&end=${encodeURIComponent(ate.toISOString())}`), +parede(ate.toISOString()));
  }
}
