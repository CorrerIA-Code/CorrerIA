// A manutenção e a rotina que volta depois de feita são um evento só, sempre no dia da próxima vez. O app acompanha cada calendário de 200 dias
// atrás a 800 à frente (services/calendar-index.js), e as de fora disso sumiam da lista: a de 3 em 3 anos, logo depois do Feito, e a que venceu há mais tempo
// (e os anexos delas saíam 30 dias depois). Aqui ficam anotados os dias delas (store.data.longe: {calendário: {dias, varrido}}), lidos um a um, e a
// procura das que já estavam longe, uma vez só. Também a conta e a «Só uma vez» que ninguém marcou (aberta): em aberto, não some nunca.
import { ymdOf } from "../services/kinds.js";
import { dayOf, waitDone, msFrom } from "./series.js";

const CHUNK = 200; // dias de cada leitura da procura: um calendário cheio não vem inteiro de uma vez
const [BEHIND, AHEAD_OF] = [3, 10]; // até onde ela vai, em anos (o «A cada» chega a 10: EVERY_LIMIT)
const AGAIN = 5 * 60000; // entre duas leituras dos mesmos dias (o calendário avisa a cada mudança)
const HOUR = 3600000;

const sumDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const beginningOf = (day) => new Date(msFrom(day));
const outside = (c, day) => day < c.de || day >= c.ate;
/** O que muda de dia é um evento só; de uma conta que se repete, cada vez é uma. */
const idOf = (e) => (waitDone(e) ? e.uid : `${e.uid}|${e.start}`);
/** Um relógio que não segura o app aberto. */
const inTime = (ms, fn) => {
  const t = setTimeout(fn, ms);
  if (t.unref) t.unref();
  return t;
};

export class FarEvents {
  /**
   * ler(cal, de, ate): os eventos do calendário entre duas datas; mudou(): a lista mudou; pausa: ms entre as leituras da
   * procura (o Raspberry Pi tem mais o que fazer).
   */
  constructor({ store, ler: read, mudou: changed, log, pausa: pause = 1000, aberta: isOpen = () => false }) {
    Object.assign(this, { store, ler: read, mudou: changed, log, pausa: pause, aberta: isOpen });
    this.cals = new Map(); // calendário -> {de, ate: a janela, eventos: os de fora dela, lido, em: a última leitura, vez}
    this.fila = Promise.resolve();
    this.procuras = Promise.resolve();
    this.pressa = false;
  }

  /** Espera alguém marcar? E as que esperam fora da janela. */
  waits(cal, e) {
    return waitDone(e) || this.aberta(cal, e);
  }
  farFrom(cal, c, events) {
    return events.filter((e) => outside(c, dayOf(e.start)) && this.waits(cal, e));
  }

  /** Os de fora da janela deste calendário já foram lidos? */
  leu(cal) {
    return !!(this.cals.get(cal) || {}).lido;
  }

  /** O que está anotado de um calendário: {dias: os de cada uma, varrido: o dia da procura}. */
  guardado(cal) {
    const { data } = this.store;
    if (!data.longe) data.longe = {};
    return data.longe[cal] || { dias: [], varrido: "" };
  }

  _notesDown(cal, days, scanned = this.guardado(cal).varrido) {
    const newItem = { dias: [...new Set(days)].sort(), varrido: scanned };
    if (JSON.stringify(newItem) === JSON.stringify(this.guardado(cal))) return;
    this.store.data.longe[cal] = newItem;
    this.store.save();
  }

  /** As de fora da janela de um calendário (como o Home Assistant as dá). */
  eventos(cal) {
    return (this.cals.get(cal) || { eventos: [] }).eventos;
  }

  /** Nenhuma ficou por achar nem por ler: só assim a que não aparece saiu mesmo do calendário (a faxina dos anexos). */
  sabe(cal) {
    return !!(this.cals.get(cal) || {}).lido && !!this.guardado(cal).varrido;
  }

  /**
   * Os eventos da janela (a cada mudança do calendário, e com a janela nova de cada dia): os dias das que esperam o Feito ficam
   * anotados. antes: os que estavam nela. A promessa termina com as de fora lidas.
   */
  chegou(cal, { de: src, ate: until, antes: before = [], eventos: events }) {
    const c = this.cals.get(cal) || { eventos: [], lido: false, em: 0, vez: 0 };
    this.cals.set(cal, c);
    const anotherDay = c.de !== src;
    Object.assign(c, { de: src, ate: until, vez: c.vez + 1 });
    const inDialog = new Set(events.map(idOf));
    const alreadyHas = new Set(c.eventos.map(idOf));
    // a vencida que completou 200 dias acabou de sair da janela: segue na lista enquanto o dia dela é lido
    c.eventos = this.farFrom(cal, c, [...c.eventos, ...before.filter((e) => !alreadyHas.has(idOf(e)))]).filter((e) => !inDialog.has(idOf(e)));
    const { dias: days, varrido: scanned } = this.guardado(cal);
    const far = days.filter((d) => outside(c, d));
    this._notesDown(cal, [...far, ...events.filter((e) => this.waits(cal, e)).map((e) => dayOf(e.start))]);
    if (!scanned) this._searchSoon(cal, c);
    if (!far.length) c.lido = true;
    const missing = c.em + AGAIN - Date.now();
    if (far.length && (anotherDay || !c.lido || missing <= 0)) return this.reread(cal);
    clearTimeout(c.relogio);
    if (far.length) c.relogio = inTime(missing, () => this.reread(cal));
    return Promise.resolve();
  }

  /** Lê de novo os dias de fora da janela, um calendário por vez. */
  reread(cal) {
    clearTimeout(this.cals.get(cal).relogio);
    return this._inQueue(() => this._reread(cal));
  }

  _inQueue(fn) {
    this.fila = this.fila.then(fn).catch((err) => this.log.warn(`Manutenções de longe: ${err.message}`));
    return this.fila;
  }

  /** Uma linha no registro por queda do calendário (era uma por dia anotado, a cada 5 minutos). */
  _notifies(c, text) {
    if (!c.avisou) this.log.warn(text);
    c.avisou = true;
  }

  async _reread(cal, fromSearch = false) {
    const c = this.cals.get(cal);
    const { vez: occasion } = c;
    const found = [];
    const empties = new Set();
    let failed = false;
    for (const day of this.guardado(cal).dias.filter((d) => outside(c, d))) {
      try {
        const fromHere = this.farFrom(cal, c, await this.ler(cal, beginningOf(day), sumDays(beginningOf(day), 1))).filter((e) => dayOf(e.start) === day);
        if (!fromHere.length) empties.add(day);
        found.push(...fromHere);
      } catch (err) {
        // sem resposta, nada sai da lista: ficam as deste dia, e ele é lido de novo
        failed = true;
        found.push(...c.eventos.filter((e) => dayOf(e.start) === day));
        this._notifies(c, `Manutenções de longe: ${cal} não respondeu (${err.message})`);
      }
    }
    if (c.vez !== occasion) return this._reread(cal, fromSearch); // mudou enquanto lia
    const changed = JSON.stringify(found) !== JSON.stringify(c.eventos);
    Object.assign(c, { eventos: found, lido: !failed, em: Date.now() });
    if (!failed) c.avisou = false;
    if (failed) c.relogio = inTime(AGAIN, () => this.reread(cal));
    if (empties.size) {
      // saiu do dia dela sem ser por aqui (outro app a mudou ou apagou): procura uma vez para onde foi
      this._notesDown(cal, this.guardado(cal).dias.filter((d) => !empties.has(d)), fromSearch ? undefined : "");
      if (!fromSearch) this._searchSoon(cal, c);
    }
    if (changed) this.mudou();
  }

  /** O app gravou num calendário (criou, mudou ou apagou): a que foi para longe já entra na lista, a que saiu de lá deixa a dela. */
  mandou({ type, entity_id: cal, uid, recurrence_id: recurrenceId, event }) {
    if (recurrenceId || !/^calendar\/event\/(create|update|delete)$/.test(type)) return;
    const c = this.cals.get(cal);
    const stale = c && uid && c.eventos.find((e) => e.uid === uid);
    if (stale) c.eventos = c.eventos.filter((e) => e.uid !== uid); // de uma conta que se repete, todas as vezes
    const { dtstart, dtend, ...rest } = event || {};
    const newOne = event ? { uid, ...rest, start: dtstart, end: dtend } : null;
    const day = newOne && this.waits(cal, newOne) ? dayOf(dtstart) : "";
    const vacant = stale && !c.eventos.some((e) => dayOf(e.start) === dayOf(stale.start)) ? dayOf(stale.start) : "";
    this._notesDown(cal, [...this.guardado(cal).dias.filter((d) => d !== vacant), ...(day ? [day] : [])]);
    if (!c) return;
    c.vez++;
    const wasDone = day && outside(c, day);
    if (wasDone && uid) c.eventos = [...c.eventos, newOne];
    if (wasDone && !uid) this.reread(cal); // o uid de um evento novo só o calendário sabe
    if (stale || wasDone) this.mudou();
  }

  _searchSoon(cal, c) {
    if (c.procura || c.espera) return;
    c.espera = inTime(c.falhou ? HOUR : 60 * this.pausa, () => {
      c.espera = null;
      this.procuras = this.procuras.then(() => this.procura(cal));
    });
  }

  /** As que já estavam longe quando o app não as anotava: de 3 anos atrás a 10 à frente, em pedaços. */
  procura(cal) {
    const c = this.cals.get(cal);
    if (!c) return Promise.resolve();
    if (!c.procura) c.procura = this._search(cal, c).finally(() => (c.procura = null));
    return c.procura;
  }

  async _search(cal, c) {
    const today = new Date();
    const fromHere = (years, days = 0) => new Date(today.getFullYear() + years, today.getMonth(), today.getDate() + days);
    const days = [];
    try {
      for (const [src, until] of [[fromHere(-BEHIND), beginningOf(c.de)], [beginningOf(c.ate), fromHere(AHEAD_OF, 60)]]) {
        for (let d = src; d < until; d = sumDays(d, CHUNK)) {
          if (!this.pressa) await new Promise((r) => setTimeout(r, this.pausa));
          const end = sumDays(d, CHUNK);
          days.push(...this.farFrom(cal, c, await this.ler(cal, d, end < until ? end : until)).map((e) => dayOf(e.start)));
        }
      }
    } catch (err) {
      c.falhou = true;
      this._notifies(c, `Manutenções de longe: não consegui procurar em ${cal} (${err.message})`);
      return;
    }
    c.falhou = false;
    this._notesDown(cal, [...this.guardado(cal).dias, ...days], ymdOf(today));
    await this._inQueue(() => this._reread(cal, true));
  }

  /** Para o backup, o Restaurar e o Começar do zero: a procura agora, sem as pausas, se não foi feita. false: alguma ficou sem ler. */
  async ensures(cal) {
    const c = this.cals.get(cal);
    if (!c) return true;
    if (!this.guardado(cal).varrido) {
      this.pressa = true;
      await this.procura(cal);
      this.pressa = false;
    }
    if (!c.lido) await this.reread(cal);
    return this.sabe(cal);
  }
}
