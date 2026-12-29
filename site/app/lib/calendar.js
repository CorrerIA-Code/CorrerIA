// Uma agenda guardada no site, com as regras das agendas do Home Assistant (Local Calendar): criar, mudar e apagar um compromisso inteiro, uma vez
// só dele ou daquela vez em diante. O que se repete fica guardado uma vez, com as vezes tiradas (fora) e as mudadas (mudadas).
// As horas ficam na parede da casa («2026-12-28T19:00:00»); o dia todo é só a data, e o fim é o dia seguinte.
// Uma série de fora (external.js) pode trazer as vezes já contadas por quem a guarda (so: [chave]): valem elas, e a regra só diz como repete.
import crypto from "node:crypto";
import { lerRegra, vezes } from "./recurrence.js";

const DIA = 86400000;
const TEXTOS = { summary: 500, description: 20000, location: 500 };
export const NAO_ACHEI = "not_found", INVALIDO = "invalid_format";

export const recusa = (codigo, frase, mais = {}) => Object.assign(new Error(frase), { codigo, ...mais });
const dd = (n) => String(n).padStart(2, "0");
/** Date (os números em UTC são os da parede da casa) → «2026-12-28T19:00:00», ou só a data. */
export const escrever = (d, dia) => (dia ? d.toISOString().slice(0, 10) : d.toISOString().slice(0, 19));
/** A chave de uma vez do que se repete, como a do Home Assistant: 20261228T190000 ou 20261228. */
export const chaveDe = (texto) => texto.replace(/[-:]/g, "");
export const deChave = (c) => (/^\d{8}$/.test(c) ? `${c.slice(0, 4)}-${c.slice(4, 6)}-${c.slice(6)}` : `${c.slice(0, 4)}-${c.slice(4, 6)}-${c.slice(6, 8)}T${c.slice(9, 11)}:${c.slice(11, 13)}:${c.slice(13, 15)}`);
export const ehDia = (t) => /^\d{4}-\d\d-\d\d$/.test(t);

/** Um texto de data (com hora ou sem, com fuso ou sem) → a hora da parede da casa; null quando não é uma data. */
export function parede(texto) {
  const t = String(texto || "").trim().replace(" ", "T");
  if (/^\d{4}-\d\d-\d\d(T\d\d:\d\d(:\d\d(\.\d+)?)?)?$/.test(t)) {
    const d = new Date(`${ehDia(t) ? `${t}T00:00:00` : t}Z`);
    return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== t.slice(0, 10) ? null : new Date(Math.floor(d / 1000) * 1000);
  }
  const d = new Date(t);
  if (!/T/i.test(t) || !/(?:Z|[+-]\d\d:?\d\d)$/i.test(t) || Number.isNaN(d.getTime())) return null;
  return new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes(), d.getSeconds()));
}

/** «2026-12-28T19:00:00» → com o fuso da casa naquele dia: «2026-12-28T19:00:00-03:00». Uma data fica como está. */
export function comFuso(texto) {
  if (ehDia(texto)) return texto;
  const m = -new Date(texto).getTimezoneOffset(), a = Math.abs(m);
  return `${texto}${m < 0 ? "-" : "+"}${dd(Math.floor(a / 60))}:${dd(a % 60)}`;
}

/** O compromisso como os apps mandam → como fica guardado: só o que veio. */
export function limpo(ev, inteiro) {
  const o = {};
  for (const [k, max] of Object.entries(TEXTOS)) if (ev[k] !== undefined) o[k] = ev[k] === null ? "" : String(ev[k]).slice(0, max);
  const ini = ev.dtstart ?? ev.start, fim = ev.dtend ?? ev.end;
  if (ini !== undefined || fim !== undefined || inteiro) {
    const a = parede(ini), b = parede(fim), dia = ehDia(String(ini));
    if (!a || !b || dia !== ehDia(String(fim))) throw recusa(INVALIDO, "A data do compromisso não vale.");
    if (b < a || (dia && +b === +a)) throw recusa(INVALIDO, "O compromisso acaba antes de começar.");
    o.inicio = escrever(a, dia);
    o.fim = escrever(b, dia);
  }
  if (ev.rrule !== undefined) {
    o.rrule = String(ev.rrule || "").replace(/^RRULE:/i, "").toUpperCase();
    if (o.rrule && !lerRegra(o.rrule)) throw recusa(INVALIDO, "Esta repetição não vale.");
  }
  if (inteiro && !(o.summary || "").trim()) throw recusa(INVALIDO, "Falta o nome do compromisso.");
  return o;
}

export const partes = (regra) => regra.split(";").filter(Boolean);
/** A regra que acaba antes de `quando` (a hora da parede). */
const ateAntes = (regra, quando, dia) => [...partes(regra).filter((x) => !/^(UNTIL|COUNT)=/.test(x)), `UNTIL=${chaveDe(escrever(new Date(+quando - (dia ? DIA : 1000)), dia))}`].join(";");

/** As vezes de um que se repete, em ordem, até `fim` (ms): as da regra ou as que vieram contadas. */
const dasVezes = (e, fim) => (e.so ? e.so.map((c) => parede(deChave(c))) : vezes(parede(e.inicio), e.rrule, fim));

/** Um compromisso guardado → como o Home Assistant o entrega aos apps. */
const saida = (uid, e, chave, rrule) => ({
  start: comFuso(e.inicio),
  end: comFuso(e.fim),
  summary: e.summary || "",
  description: e.description || null,
  location: e.location || null,
  uid,
  recurrence_id: chave || null,
  rrule: rrule || null,
  all_day: ehDia(e.inicio),
});

export class Agenda {
  /** eventos: {uid: {inicio, fim, summary, description, location, rrule, fora: [chave], mudadas: {chave: {…}}}} */
  constructor(eventos = {}) {
    this.eventos = eventos;
  }

  _um(uid) {
    if (!Object.hasOwn(this.eventos, uid)) throw recusa(NAO_ACHEI, "Este compromisso não existe mais.");
    return this.eventos[uid];
  }

  /** A vez pedida de um compromisso que se repete: {e, dia, quando}. */
  _vez(uid, chave) {
    const e = this._um(uid), dia = ehDia(e.inicio);
    if (!e.rrule || !(dia ? /^\d{8}$/ : /^\d{8}T\d{6}Z?$/).test(chave)) throw recusa(NAO_ACHEI, "Esta vez do compromisso não existe mais.");
    return { e, dia, chave: chave.replace("Z", ""), quando: parede(deChave(chave)) };
  }

  criar(ev, uid = crypto.randomUUID()) {
    this.eventos[uid] = limpo(ev, true);
    return uid;
  }

  /** Tira as vezes de `chave` em diante. Devolve as que estavam tiradas ou mudadas dali em diante; apagado: não sobrou nenhuma. */
  _cortar(uid, chave, quando, dia) {
    const e = this.eventos[uid], depois = { fora: (e.fora || []).filter((c) => c >= chave), mudadas: Object.fromEntries(Object.entries(e.mudadas || {}).filter(([c]) => c >= chave)) };
    e.rrule = ateAntes(e.rrule, quando, dia);
    e.fora = (e.fora || []).filter((c) => c < chave);
    if (e.so) e.so = e.so.filter((c) => c < chave);
    e.mudadas = Object.fromEntries(Object.entries(e.mudadas || {}).filter(([c]) => c < chave));
    if (+quando <= +parede(e.inicio)) delete this.eventos[uid];
    return depois;
  }

  apagar(uid, chave, dali) {
    if (!chave) return this._um(uid), void delete this.eventos[uid];
    const { e, dia, quando, chave: c } = this._vez(uid, chave);
    if (dali) return void this._cortar(uid, c, quando, dia);
    e.fora = [...new Set([...(e.fora || []), c])].sort();
    if (e.mudadas) delete e.mudadas[c];
    if (this._primeira(e) === null) delete this.eventos[uid]; // tirou a última que havia
  }

  _primeira(e) {
    if (e.so) return parede(e.inicio); // as contadas são só as de perto de hoje: pode haver outras
    for (const v of vezes(parede(e.inicio), e.rrule)) if (!(e.fora || []).includes(chaveDe(escrever(v, ehDia(e.inicio))))) return v;
    return null;
  }

  mudar(uid, ev, chave, dali) {
    const novo = limpo(ev, false);
    if (!chave) {
      const e = this._um(uid);
      const antes = e.inicio;
      Object.assign(e, novo);
      if (!e.rrule) delete e.fora, delete e.mudadas;
      else this._levar(e, e, antes);
      return uid;
    }
    const { e, dia, quando, chave: c } = this._vez(uid, chave), desta = this.desta(e, c);
    if (!dali) {
      delete novo.rrule;
      e.mudadas = { ...e.mudadas, [c]: { ...this._base(e), ...desta, ...(e.mudadas || {})[c], ...novo } };
      return uid;
    }
    if (+quando <= +parede(e.inicio)) return this.mudar(uid, ev); // da primeira em diante é o compromisso inteiro
    const outro = { ...this._base(e), ...desta, rrule: e.rrule, ...novo };
    const vezesDele = /COUNT=(\d+)/.exec(e.rrule);
    if (vezesDele && outro.rrule === e.rrule) { // «10 vezes», mudado na 4ª: a parte nova tem as 7 que faltam
      let foram = 0;
      for (const v of vezes(parede(e.inicio), e.rrule, +quando - 1)) foram += v ? 1 : 0;
      outro.rrule = e.rrule.replace(/COUNT=\d+/, `COUNT=${Math.max(1, vezesDele[1] - foram)}`);
    }
    const depois = this._cortar(uid, c, quando, dia);
    if (outro.rrule) this._levar(outro, depois, desta.inicio);
    const id = crypto.randomUUID();
    this.eventos[id] = outro;
    return id;
  }

  /** O começo e o fim que a vez `c` tem pela regra. */
  desta(e, c) {
    const dia = ehDia(e.inicio), quando = parede(deChave(c));
    return { inicio: escrever(quando, dia), fim: escrever(new Date(+quando + (parede(e.fim) - parede(e.inicio))), dia) };
  }

  _base(e) {
    return Object.fromEntries(Object.keys(TEXTOS).filter((k) => e[k] !== undefined).map((k) => [k, e[k]]));
  }

  /** As vezes tiradas e as mudadas acompanham o compromisso que mudou de hora ou de dia. */
  _levar(e, de, antes) {
    const dia = ehDia(e.inicio), passo = parede(e.inicio) - parede(antes);
    const nova = (c) => chaveDe(escrever(new Date(+parede(deChave(c)) + passo), dia));
    if (!passo && dia === ehDia(antes)) return void Object.assign(e, { fora: de.fora || [], mudadas: de.mudadas || {} });
    e.fora = (de.fora || []).map(nova);
    e.mudadas = Object.fromEntries(Object.entries(de.mudadas || {}).map(([c, x]) => [nova(c), x]));
  }

  /** O compromisso de agora ou, sem nenhum, o próximo; null quando não há mais nada. */
  proximo(ja) {
    let m = null;
    const ve = (uid, e, inicio, dura, chave) => {
      if (+inicio + dura > +ja && (!m || +inicio < +m.inicio)) m = { uid, e, inicio, dura, chave };
      return +inicio + dura > +ja;
    };
    for (const [uid, e] of Object.entries(this.eventos)) {
      const a = parede(e.inicio), dura = parede(e.fim) - a, mudadas = e.mudadas || {};
      if (!e.rrule) ve(uid, e, a, dura);
      else {
        for (const v of dasVezes(e)) {
          const c = chaveDe(escrever(v, ehDia(e.inicio)));
          if ((e.fora || []).includes(c) || Object.hasOwn(mudadas, c)) continue;
          if (ve(uid, e, v, dura, c)) break;
        }
        for (const [c, x] of Object.entries(mudadas)) ve(uid, x, parede(x.inicio), parede(x.fim) - parede(x.inicio), c);
      }
    }
    if (!m) return null;
    const dia = ehDia(m.e.inicio);
    return saida(m.uid, { ...m.e, inicio: escrever(m.inicio, dia), fim: escrever(new Date(+m.inicio + m.dura), dia) }, m.chave, m.e.rrule);
  }

  /** O que há entre `de` e `ate` (Date na hora da parede), em ordem. */
  entre(de, ate) {
    const l = [];
    const cabe = (a, b) => a < +ate && (b > +de || (a === b && a >= +de));
    for (const [uid, e] of Object.entries(this.eventos)) {
      const dia = ehDia(e.inicio), a = +parede(e.inicio), dura = parede(e.fim) - a;
      if (!e.rrule) {
        if (cabe(a, a + dura)) l.push(saida(uid, e));
        continue;
      }
      const fora = new Set(e.fora || []), mudadas = e.mudadas || {};
      for (const v of a < +ate ? dasVezes(e, +ate) : []) {
        if (!cabe(+v, +v + dura)) continue;
        const inicio = escrever(v, dia), c = chaveDe(inicio);
        if (!fora.has(c) && !Object.hasOwn(mudadas, c)) l.push(saida(uid, { ...e, inicio, fim: escrever(new Date(+v + dura), dia) }, c, e.rrule));
      }
      for (const [c, x] of Object.entries(mudadas)) if (cabe(+parede(x.inicio), +parede(x.fim))) l.push(saida(uid, x, c));
    }
    const quando = (x) => +new Date(x.all_day ? `${x.start}T00:00:00` : x.start);
    return l.map((x) => [quando(x), x]).sort((x, y) => x[0] - y[0]).map((x) => x[1]);
  }
}
