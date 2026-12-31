// O histórico que os Gráficos
// precisam e os dados não guardam (ele só sabe quando cada folha foi criada e mudada por último).
// - historico_edicoes: a cada dia, as folhas escritas ou mudadas em cada bloco por pessoa ({"bloco|pessoa": n}; cada
//   folha conta uma vez por dia e pessoa) e os blocos marcados no Agora. Fica o prazo que a casa escolheu.
//   so: {bloco: login}, os blocos Só eu vejo que já foram apagados, para os números deles continuarem só de quem os via.
// - historico_checks: cada item aberto das caixas de marcar, pela chave (o id da folha e um resumo do texto: o texto
//   não vai), com o dia desde quando está aberto e, quando vira ☑, o dia em que foi feito. Os feitos ficam o mesmo prazo; um
//   item que já estava aberto antes do registro conta da primeira vez em que se vê (a última mudança da folha).
// Os dois no banco (data/tables.js), gravados meio segundo depois da última mudança. Um erro ao ler ou gravar só vai para o log:
// o histórico nunca segura nem derruba um pedido. O que não deu para ler nunca é gravado por cima.
import { daysBetween, itemsOf, itemKey } from "../services/chart-data.js";
import { toIsoDay } from "../shared/dates.js";
import { daysOf } from "../shared/kept-copies.js";

export const EDITIONS = "historico_edicoes";
export const CHECKS = "historico_checks";
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const day = (v) => (typeof v === "string" && DAY_RE.test(v) ? v : "");
const shortName = (person) => String(person || "").replace(/[|\s]+/g, " ").trim().slice(0, 80);

export class History {
  /** banco: o shared/database.js; agora: o relógio (os testes trocam). */
  constructor(bank, log, { agora: now = () => Date.now(), options = () => ({}) } = {}) {
    this.options = options; // o que a casa escolheu (shared/kept-copies.js)
    this.banco = bank;
    this.log = log;
    this.agora = now;
    this.timer = null;
    this.sujos = new Set();
    this._empty();
    this.faltaLer = new Set([EDITIONS, CHECKS]);
    bank.aoRefazer.push(() => {
      this.sujos = new Set([EDITIONS, CHECKS]);
      this.gravar();
    });
    for (const doc of [EDITIONS, CHECKS]) {
      try {
        this._read(doc);
      } catch (err) {
        log.warn(`Não consegui ler ${doc}: ${err.message}. Tento de novo antes de gravar.`);
      }
    }
  }

  _empty() {
    const today = this._today();
    this.ed = { versao: 1, desde: today, dias: {}, marcas: {}, vistos: { dia: "", lista: [] }, so: {} };
    this.ck = { versao: 1, desde: today, itens: {} };
  }

  /** O que está no banco entra na memória, uma vez, junto com o que já estiver nela. */
  _read(doc) {
    if (!this.faltaLer.has(doc)) return;
    const l = this.banco.lerSe(doc);
    const { ed, ck } = this;
    const since = day(l.desde) || this._today();
    if (doc === EDITIONS) {
      const v = obj(l.vistos);
      const itemList = Array.isArray(v.lista) ? v.lista.filter((x) => typeof x === "string") : [];
      this.ed = { versao: 1, desde: since, dias: { ...obj(l.dias), ...ed.dias }, marcas: { ...obj(l.marcas), ...ed.marcas }, vistos: ed.vistos.dia ? ed.vistos : { dia: day(v.dia), lista: itemList }, so: { ...obj(l.so), ...ed.so } };
    } else this.ck = { versao: 1, desde: since, itens: { ...ck.itens, ...obj(l.itens) } };
    if (!day(l.desde)) this.sujos.add(doc);
    this.faltaLer.delete(doc);
  }

  _today() {
    return toIsoDay(this.agora());
  }

  /**
   * Uma folha escrita ou mudada (a tela, a Conversa ou o CorrerIA): page é a folha como ficou; antes, {text, updated} de
   * antes (null: folha nova); pessoa, quem escreveu ("" sem saber).
   */
  wroteOut(page, before, person = "") {
    if (!page || !page.id || !page.block) return;
    const today = this._today();
    const who = shortName(person);
    if (String(page.text || "").trim() || (before && String(before.text || "").trim())) {
      const v = this.ed.vistos;
      if (v.dia !== today) Object.assign(v, { dia: today, lista: [] });
      const k = `${page.id}|${who}`;
      const i = v.lista.indexOf(k);
      if (i >= 0 && i < v.lista.length - 1) {
        // A última escrita fica no fim da lista (o Continuar da Nova folha)
        v.lista.push(...v.lista.splice(i, 1));
        this._dirty(EDITIONS);
      }
      if (i < 0) {
        v.lista.push(k);
        const d = (this.ed.dias[today] = obj(this.ed.dias[today]));
        const key = `${page.block}|${who}`;
        d[key] = (Number(d[key]) || 0) + 1;
        this._dirty(EDITIONS);
      }
    }
    this._checks(page, before, today);
  }

  /** As folhas que a pessoa escreveu hoje (os ids), da última para a primeira. */
  todays(person = "") {
    const who = shortName(person);
    const v = this.ed.vistos;
    if (v.dia !== this._today()) return [];
    return v.lista.map((k) => [k.slice(0, k.indexOf("|")), k.slice(k.indexOf("|") + 1)]).filter(([, q]) => q === who).map(([id]) => id).reverse();
  }

  /** As caixas de marcar da folha: o item novo aberto entra; o que virou ☑ ganha o dia; o que saiu da folha sai. */
  _checks(page, before, today) {
    const items = this.ck.itens;
    const src = itemsOf(before ? before.text : "");
    const to = itemsOf(page.text);
    const openBefore = new Set(src.filter((x) => !x.feito).map((x) => x.texto));
    const openItems = new Set(to.filter((x) => !x.feito).map((x) => x.texto));
    const done = new Set(to.filter((x) => x.feito).map((x) => x.texto));
    // o item que já estava aberto antes de haver registro: desde a última mudança da folha
    const seen = before && Number(before.updated) > 0 ? toIsoDay(Number(before.updated)) : today;
    let changed = false;
    for (const t of openItems) {
      const k = itemKey(page.id, t);
      const e = items[k];
      if (!e) items[k] = { b: page.block, d: openBefore.has(t) ? seen : today };
      else if (e.f || e.b !== page.block) {
        // reaberto num outro dia (a lista da semana usada de novo), ele está aberto desde hoje; no mesmo dia, foi um engano
        if (e.f && e.f !== today) e.d = today;
        delete e.f;
        e.b = page.block;
      } else continue;
      changed = true;
    }
    for (const t of done) {
      if (!openBefore.has(t)) continue;
      const k = itemKey(page.id, t);
      const e = items[k];
      if (e && e.f) continue;
      items[k] = { b: page.block, d: (e && day(e.d)) || seen, f: today };
      changed = true;
    }
    for (const t of openBefore) {
      if (openItems.has(t) || done.has(t)) continue;
      const k = itemKey(page.id, t);
      if (items[k] && !items[k].f) {
        delete items[k];
        changed = true;
      }
    }
    if (changed) this._dirty(CHECKS);
  }

  /** Um bloco usado no Agora (uma caixa marcada só para aquela vez): ele abriu e alguém usou. */
  didMark(blockId) {
    if (!blockId) return;
    const today = this._today();
    const l = Array.isArray(this.ed.marcas[today]) ? this.ed.marcas[today] : [];
    if (l.includes(blockId)) return;
    this.ed.marcas[today] = [...l, blockId];
    this._dirty(EDITIONS);
  }

  /** Um bloco saiu da casa: se era Só eu vejo, de quem. */
  didLeave(block) {
    const who = (block && typeof block.so === "string" && block.so) || "";
    if (!block || (this.ed.so[block.id] || "") === who) return;
    if (who) this.ed.so[block.id] = who;
    else delete this.ed.so[block.id];
    this._dirty(EDITIONS);
  }

  /**
   * Ao abrir (e depois de restaurar ou importar): os itens abertos que o registro ainda não tem entram, desde a última
   * mudança da folha; os abertos de folhas ou itens que não existem mais saem.
   */
  seed(data) {
    const items = this.ck.itens;
    const aliveItems = new Set();
    let changed = false;
    for (const p of (data && data.pages) || []) {
      for (const it of itemsOf(p.text)) {
        if (it.feito) continue;
        const k = itemKey(p.id, it.texto);
        aliveItems.add(k);
        if (!items[k]) {
          items[k] = { b: p.block, d: toIsoDay(Number(p.updated) || Number(p.created) || this.agora()) };
          changed = true;
        }
      }
    }
    for (const [k, e] of Object.entries(items)) {
      if (!e || typeof e !== "object" || !day(e.d) || (!e.f && !aliveItems.has(k))) {
        delete items[k];
        changed = true;
      }
    }
    if (changed) this._dirty(CHECKS);
  }

  /** Começar do zero: o histórico também recomeça. */
  zerar() {
    this._empty();
    this.faltaLer.clear();
    this._dirty(EDITIONS);
    this._dirty(CHECKS);
  }

  /**
   * O histórico como as contas usam (services/chart-data.js histOk): pequeno, sem texto nenhum das folhas. O so e o donos ({item: bloco}) são do historyFor, que
   * os tira: nada daqui vai para uma tela sem passar por ele.
   */
  estado() {
    const editions = [];
    for (const [d, m] of Object.entries(this.ed.dias)) {
      for (const [k, n] of Object.entries(obj(m))) {
        const i = k.indexOf("|");
        editions.push([d, i < 0 ? k : k.slice(0, i), i < 0 ? "" : k.slice(i + 1), Number(n) || 1]);
      }
    }
    editions.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
    const brands = [];
    for (const [d, l] of Object.entries(this.ed.marcas)) for (const b of Array.isArray(l) ? l : []) brands.push([d, b]);
    const checks = {};
    const owners = {};
    for (const [k, e] of Object.entries(this.ck.itens)) if (e && day(e.d)) (checks[k] = e.f ? [e.d, e.f] : [e.d]), (owners[k] = e.b);
    return { desde: this.ed.desde < this.ck.desde ? this.ed.desde : this.ck.desde, edicoes: editions, marcas: brands, checks, so: this.ed.so, donos: owners };
  }

  /** Tira o que passou do prazo da casa. */
  _prune() {
    const today = this._today(), days = daysOf(this.options(), "historico_dias");
    const stale = (d) => !day(d) || daysBetween(d, today) > days;
    for (const d of Object.keys(this.ed.dias)) if (stale(d)) delete this.ed.dias[d];
    for (const d of Object.keys(this.ed.marcas)) if (stale(d)) delete this.ed.marcas[d];
    for (const [k, e] of Object.entries(this.ck.itens)) if (e && e.f && stale(e.f)) delete this.ck.itens[k];
  }

  _dirty(doc) {
    this.sujos.add(doc);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.gravar(), 500);
    if (this.timer.unref) this.timer.unref();
  }

  /** Grava o que mudou agora (também ao sair). */
  gravar() {
    clearTimeout(this.timer);
    this.timer = null;
    if (!this.sujos.size) return;
    for (const doc of [...this.sujos]) {
      try {
        this._read(doc);
        this._prune();
        this.banco.gravar(doc, doc === EDITIONS ? this.ed : this.ck);
        this.sujos.delete(doc);
      } catch (err) {
        this.log.warn(`Não consegui gravar ${doc}: ${err.message}`);
      }
    }
  }
}
