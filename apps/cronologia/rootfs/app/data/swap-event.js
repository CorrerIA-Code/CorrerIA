// Trocar um evento num calendário que só cria e apaga (o do Google, no Home Assistant), e mudar um evento de calendário. É a única ordem de todos: o
// Salvar da janela, o Feito que muda de dia, o Pular, o Amanhã, o Desfazer e a IA. O novo entra antes de o de antes sair: em nenhum instante o
// evento está só na memória. O pedido inteiro fica no arquivo (store.data.trocas) até acabar; se o Home Assistant cai no meio, o app lê o calendário
// quando ele volta e faz só o que falta. As marcações, os pontos e os anexos vão para o uid novo, e store.data.caminho diz de qual uid veio qual: a
// janela aberta em outro aparelho, o botão de um aviso que já está no celular, o Desfazer e o Refazer chegam com o de antes.
import { createSeries, subtractDays, swap, NO_ANSWER } from "./bring-back.js";
import { seriesOf, timesOf, ownerOf, compare, followKey, turnDay, dayOf, msFrom } from "./series.js";
import { seriesDays, dayOnly } from "../helpers/recurrence.js";
import { toHAEvent, cleanEvent, cleanExceptions } from "../helpers/events.js";
import { foldText, parseKind, buildDescription } from "../services/kinds.js";
import { actor, asActor } from "../helpers/actor.js";
import { HA_DOWN } from "../shared/ha.js";

const [CREATE, DELETE, CHANGE] = [1, 2, 4]; // o que o calendário deixa fazer (supported_features)
const DAY = 86400000;
const GIVES_UP = 7 * DAY; // a troca parada há mais tempo não se refaz: o calendário já é outro
const LOOK = 2 * 60000; // de quanto em quanto tempo a que ficou no meio olha o calendário
const [PATH_MAX, PATH_DAYS] = [500, 30];
const REQUEST_VALID = 15 * 60000;
const DOES_NOT_CHANGE = "Esse calendário não deixa mudar compromissos";
const LEFT = "Esse compromisso não está mais no calendário.";
const ENDS = "O Home Assistant não respondeu. Quando ele voltar, o CronologIA termina a mudança.";

const error = (code, message) => Object.assign(new Error(message), { code });
/** Ninguém respondeu: pode ter ido. */
const noResponse = (err) => err.code === "termina" || NO_ANSWER.has(err.code);
const text = (v) => String(v || "").replace(/\r\n?/g, "\n").trim();
const ruleDef = (e) => String(e.rrule || "").trim().replace(/^RRULE:/i, "");
/** O mesmo evento, sem nada a mudar. */
const isEqual = (a, b) =>
  dayOnly(a.start) === dayOnly(b.start) && msFrom(a.start) === msFrom(b.start) && msFrom(a.end) === msFrom(b.end) && ruleDef(a) === ruleDef(b) && ["summary", "description", "location"].every((c) => text(a[c]) === text(b[c]));
/** A mesma rotina, com um «Feito em» que não diz nada a mais (ele guarda 8 dias): a cópia atrasada que ficou de uma tentativa. */
const late = (e, newItem) => {
  const [k, n] = [e, newItem].map((x) => parseKind(x.description));
  if (!k || !n) return false;
  const [yours, h] = [k, n].map((x) => x.history || []);
  const noDone = (x, kind) => ({ ...x, description: buildDescription({ ...kind, history: [] }) });
  return yours.every((d) => h.includes(d) || (h.length >= 8 && d < h[h.length - 1])) && isEqual(noDone(e, k), noDone(newItem, n));
};
/** Os dias que a pessoa tirou da série, ou mudou, continuam assim na que entra no lugar dela. */
function itsDays(before, event) {
  if (!event.rrule || !(before.fora || before.mudadas)) return {};
  const days = new Set(seriesDays(event.start, event.rrule) || []);
  const [outside, changedList] = [(before.fora || []).filter((d) => days.has(d)), (before.mudadas || []).filter((m) => days.has(m.de))];
  return { ...(outside.length ? { fora: outside } : {}), ...(changedList.length ? { mudadas: changedList } : {}) };
}
/** Os eventos de antes de uma troca: o do uid; numa vez só da série (rid), ela; com proximos, ela e as seguintes. */
const fromEarlier = (t) => (e) => ownerOf(e) === t.uid && (!t.rid || (t.proximos ? msFrom(e.start) >= msFrom(t.antes.start) : e.recurrence_id === t.rid));

export class Swaps {
  /**
   * casa: a do data/bring-back.js, e perto(id, dias, serie): os eventos em volta dos dias ditos e, com serie, também os do ano; anexos: {mover(de, para,
   * fica), deleteItem(chave)} (data/attached-files.js); home: quem marca (fecha) e relê os calendários; apagados: quem guarda o que a pessoa apagou
   * (data/deleted.js), posto pelo server.js; espera (ms): quanto a pessoa espera pela resposta.
   */
  constructor({ store, log, home, casa: house, anexos: attachments = null, espera: waits = 30000 }) {
    Object.assign(this, { store, log, home, casa: house, anexos: attachments, espera: waits });
    this.jaSairam = new Set(); // "cal|uid" das séries apagadas por aqui: a lista do calendário ainda pode mostrá-las
    this.filas = new Map(); // "cal|uid" -> as ordens dele, uma de cada vez
    this.pedidos = []; // o que as janelas do Adicionar pediram há pouco
  }

  get lista() {
    return this.store.data.trocas;
  }

  /** Há troca pela metade nos calendários: não é hora de tirar cópias. */
  get pendente() {
    return this.filas.size > 0 || this.lista.some((t) => t.passo !== "seguir");
  }

  /** O evento novo de uma troca, com o de antes ainda lá: até ele sair, vale o de antes (os dois juntos avisariam a dose duas vezes). */
  isSwapping(cal, raw) {
    return this.lista.some((t) => t.para === cal && ["criar", "apagar"].includes(t.passo) && !t.copia && !t.havia.includes(ownerOf(raw)) && foldText(raw.summary) === foldText(t.depois.summary));
  }

  grava() {
    this.store.flush({ version: false });
  }

  tira(t) {
    this.store.data.trocas = this.lista.filter((x) => x !== t);
    this.grava();
  }

  // ------------------------------------------------------------------ de qual uid veio qual

  /** O caminho como o data/series.js usa: Map("cal|uid" → {para, vezes, parte}). */
  get mapa() {
    const { caminho: path } = this.store.data;
    if (this._src !== path) {
      this._src = path;
      this._mapa = new Map(path.map((c) => [c.de, { para: c.para, vezes: new Map(Object.entries(c.vezes || {})), parte: !!c.parte }]));
    }
    return this._mapa;
  }

  /** A chave de agora de uma que pode ser de antes («cal|uid|vez», «maint|cal|uid|dia»…). */
  chave(key) {
    for (let n = 0; n < PATH_MAX; n++) {
      const newOne = followKey(key, this.mapa);
      if (newOne === key) break;
      key = newOne;
    }
    return key;
  }

  /** {cal, uid, rid} de agora do evento que alguém ainda chama pelo uid de antes; vez: o rid, ou o começo do que virou um só. */
  atual(cal, uid, rid = "") {
    const key = this.chave(`${cal}|${uid}|${rid || ""}`);
    const [i, f] = [key.indexOf("|"), key.lastIndexOf("|")];
    const occasion = key.slice(f + 1);
    return { cal: key.slice(0, i), uid: key.slice(i + 1, f), vez: occasion, rid: /^\d{4}-\d{2}-\d{2}/.test(occasion) ? "" : occasion };
  }

  /** Onde está agora o evento de uma janela aberta: depois da ordem que estiver andando; no meio de uma, ninguém sabe ainda. */
  onde(o) {
    return this.inCurrent(o, (now) => {
      if (this.lista.some((t) => t.cal === now.cal && t.uid === now.uid)) throw error("ha_error", HA_DOWN);
      return now;
    });
  }

  guarda(src, { para: to, vezes: times, parte: part }) {
    const now = Date.now();
    const stale = this.store.data.caminho.find((c) => c.de === src);
    // da série, só as vezes de perto: é delas que ainda há aviso no celular e janela aberta
    const near = [...times].filter(([day]) => times.size < 20 || Math.abs(msFrom(day) - now) < 10 * DAY);
    // A mesma série muda de hora duas vezes: o que ia para a hora do meio vai para a de agora
    const fromHere = new Map([[src, { para: to, vezes: new Map(times), parte: part }]]);
    const before = stale ? Object.fromEntries(Object.entries(stale.vezes).map(([day, v]) => [day, followKey(v, fromHere)])) : {};
    const newItem = { de: src, para: to, vezes: { ...Object.fromEntries(near), ...before }, ...(part ? { parte: part } : {}), em: new Date(now).toISOString() };
    this.store.data.caminho = [...this.store.data.caminho.filter((c) => c !== stale && now - Date.parse(c.em) < PATH_DAYS * DAY), newItem].slice(-PATH_MAX);
  }

  // ------------------------------------------------------------------ a troca

  /** Uma ordem de cada vez para o mesmo evento, com o uid que ele tiver. */
  async inTurn(key, fn) {
    const queue = this.filas.get(key) || { fim: Promise.resolve(), n: 0 };
    this.filas.set(key, queue);
    queue.n++;
    const occasion = queue.fim.then(fn);
    queue.fim = occasion.catch(() => {});
    try {
      return await occasion;
    } finally {
      if (!--queue.n) for (const [k, f] of this.filas) if (f === queue) this.filas.delete(k);
    }
  }

  /** fn({cal, uid, rid, vez}) no evento como ele está: na vez dele, e depois de acabar a troca que tiver ficado no meio. */
  inCurrent(o, fn) {
    const { cal, uid } = this.atual(o.cal, o.uid);
    return this.inTurn(`${cal}|${uid}`, async () => {
      const was = this.atual(o.cal, o.uid);
      for (const t of this.lista.filter((x) => x.passo !== "seguir" && x.cal === was.cal && x.uid === was.uid)) {
        await this.advances(t, true).catch((err) => this.lista.includes(t) && Promise.reject(err));
        if (this.lista.includes(t) && t.passo !== "seguir") throw error("ha_error", HA_DOWN);
      }
      return fn(this.atual(o.cal, o.uid, o.rid));
    });
  }

  /** A pessoa espera a resposta por um tempo; o pedido segue, e acaba quando o Home Assistant responder. */
  async onTime(request, code, message) {
    let clock;
    const tookLong = new Promise((_, no) => (clock = setTimeout(() => no(error(code, message)), this.espera)));
    request.catch(() => {});
    try {
      return await Promise.race([request, tookLong]);
    } finally {
      clearTimeout(clock);
    }
  }

  /** Outro horário do mesmo remédio, que continua no calendário ("" sem nenhum). */
  otherTime(src) {
    try {
      return this.home.otherTimes(src).find((k) => !this.jaSairam.has(k)) || "";
    } catch (err) {
      this.log.warn(`Anexos: não vi os outros horários do item apagado: ${err.message}`);
      return "";
    }
  }

  /**
   * Mudar um evento (event) ou apagar (sem ele): ele todo, só aquela vez da série (rid) ou (proximos) ela e as seguintes. Muda no
   * lugar, se o calendário deixa; se não deixa, se vai para outro calendário (para) ou se vira outro evento (outro: a série que
   * passa a voltar depois de feita), troca. raw, move e fim: como no trocar. Devolve {entity_id, uid} do que ficou.
   */
  async mudar({ para: to = "", outro: other = false, ...o }) {
    const { event = null, proximos: upcoming = false, fim: end = null } = o;
    const home = this.casa();
    const { cal: where } = this.atual(o.cal, o.uid, o.rid);
    if (event && (other || (to && to !== where) || !(home.pode(where) & CHANGE))) return this.trocar({ ...o, para: to });
    const request = this.inCurrent(o, async ({ cal, uid, rid }) => {
      if (end) return this.inPlace(o, { cal, uid });
      const which = { ...(rid ? { recurrence_id: rid } : {}), ...(upcoming ? { recurrence_range: "THISANDFUTURE" } : {}) };
      const brands = event && (!rid || upcoming) ? await this.marksOf({ cal, uid, rid, raw: o.raw, event: cleanEvent(event) }) : null;
      const src = `${cal}|${uid}`;
      const stays = !event && !rid && this.anexos ? this.otherTime(src) : "";
      const was = !event && this.apagados ? await this.apagados.olha({ cal, uid, rid, proximos: upcoming, raw: o.raw }) : null;
      await home.mandar({ type: `calendar/event/${event ? "update" : "delete"}`, entity_id: cal, uid, ...which, ...(event ? { event: toHAEvent(cleanEvent(event)) } : {}) });
      if (brands) await brands();
      if (!event && !rid) this.jaSairam.add(src);
      // Um horário do remédio saiu: a receita, que é de todos, fica com um dos que continuam
      if (stays) this.anexos.mover(src, stays);
      // A série apagada (toda) leva os anexos dela (para os Apagados); um dia só, ou este e os próximos, não
      const deleted = was ? this.apagados.saiu(was) : "";
      const n = !event && !rid && !deleted && this.anexos ? this.anexos.deleteItem(src) : 0;
      if (n) this.log.info(`Anexos: ${n} ${n === 1 ? "arquivo saiu" : "arquivos saíram"} com o item apagado`);
      if (!event && !rid && this.store.data.vez[`${cal}|${uid}`]) this.store.setVez(`${cal}|${uid}`, null); // E a vez dela
      if (!event && !rid && this.home.como) this.home.como.put(`${cal}|${uid}`, null); // E a folha do Como se faz
      this.home.refreshCalendar(cal);
      return { entity_id: cal, uid, ...(deleted ? { apagado: deleted } : {}) };
    });
    return this.onTime(request, "timeout", HA_DOWN);
  }

  /**
   * Onde o calendário deixa mudar, o evento fica com o uid, mas a hora nova da série (ou o dia novo do que não se repete) dá outro id às vezes dele,
   * e o Tomei, o Paguei e o aviso do celular ficavam na hora de antes. Lê como ele está e devolve quem, depois da mudança, leva o que é de cada dia
   * para a vez de agora; null: nada guardado dele.
   */
  async marksOf({ cal, uid, rid = "", raw, event }) {
    const { data } = this.store;
    const src = `${cal}|${uid}`;
    const sheet = !!rid && !!(data.folhas || {})[src]; // A parte nova da série leva o Como se faz
    if (!sheet && ![data.checks, data.parts, data.sent].some((o) => Object.keys(o || {}).some((k) => k.startsWith(`${src}|`)))) return null;
    const t = { cal, uid, antes: raw || event, depois: event };
    const look = () => this.ler(cal, t, true).catch(() => null);
    const before = await look();
    return async () => {
      const now = before && (await look());
      if (!now) return;
      const [was, wouldBe] = [timesOf(before, uid), timesOf(now, uid)];
      // este e os próximos: a parte nova da série é outro evento
      const existed = new Set(before.map(ownerOf));
      const other = rid ? now.find((e) => !existed.has(ownerOf(e)) && foldText(e.summary) === foldText(event.summary)) : null;
      if (other && sheet) this.home.como.copia(src, `${cal}|${ownerOf(other)}`);
      const newList = other ? timesOf(now, ownerOf(other)) : wouldBe;
      const owner = other ? ownerOf(other) : uid;
      const days = new Map();
      for (const [day, occasion] of was) {
        const la = wouldBe.get(day) === occasion ? "" : newList.get(day);
        if (la && (other || la !== occasion)) days.set(day, la);
      }
      // o que não se repete, noutro dia
      if (was.size === 1 && newList.size === 1 && !days.size && [...was.values()][0] !== [...newList.values()][0]) days.set([...was.keys()][0], [...newList.values()][0]);
      if (!days.size) return;
      const newOne = { ...swap(cal, owner, days), parte: true };
      this.store.seguir(new Map([[src, newOne]]));
      this.guarda(src, newOne);
      this.grava();
      if (other && this.anexos) this.anexos.mover(src, newOne.para, true);
    };
  }

  /** O Feito, o Pular ou o Desfazer onde o calendário deixa mudar: a mesma garantia, com o evento no lugar dele. */
  async inPlace({ event, raw, fim: end }, { cal, uid }) {
    const after = cleanEvent(event);
    const t = { em: new Date().toISOString(), cal, uid, para: cal, antes: raw || after, depois: after, havia: [uid], passo: "mudar", fim: end, quem: actor() };
    this.lista.push(t);
    this.grava();
    try {
      await this.casa().mandar({ type: "calendar/event/update", entity_id: cal, uid, event: toHAEvent(after) });
    } catch (err) {
      if (!NO_ANSWER.has(err.code)) {
        this.tira(t);
        throw err;
      }
      const la = (await this.ler(cal, t).catch(() => [])).find((e) => ownerOf(e) === uid);
      if (!la || !isEqual(la, after)) throw error("termina", ENDS);
    }
    this.isValid(t);
    this.tira(t);
    return { entity_id: cal, uid };
  }

  /** O que ficou no meio num calendário que deixa mudar: se o evento ainda é o de antes, muda; se alguém já o mudou, fica assim. */
  async walksInPlace(t) {
    const dele = async (everything) => (await this.ler(t.cal, t, everything)).find((e) => ownerOf(e) === t.uid);
    const la = (await dele()) || (await dele(true)); // (alguém o levou para outro dia)
    if (la && !isEqual(la, t.depois) && !isEqual(la, t.antes)) return this.tira(t);
    if (!la) return;
    if (!isEqual(la, t.depois)) {
      await this.casa().mandar({ type: "calendar/event/update", entity_id: t.cal, uid: t.uid, event: toHAEvent(t.depois) }).catch((err) => {
        if (!NO_ANSWER.has(err.code)) this.tira(t); // recusou: o evento fica como estava
        throw err;
      });
    }
    this.isValid(t);
    this.tira(t);
    this.home.changed();
  }

  /**
   * A ordem: o evento uid do calendário cal vira event (em para: noutro calendário). rid: só aquela vez da série, ou (proximos) ela e
   * as seguintes. raw: o evento como quem pediu o conhece. move: ele só muda de dia (o Feito, o Pular, o Amanhã, o Desfazer): as
   * marcações ficam nos dias delas, e a cópia de uma tentativa de antes serve. fim: os passos do mark-done.js, fecha. Devolve
   * {entity_id, uid} do que ficou no lugar.
   */
  async trocar(o) {
    if (!o.uid) throw error("not_supported", DOES_NOT_CHANGE);
    return this.onTime(this.inCurrent(o, (now) => this._replace(o, now)), "termina", ENDS);
  }

  async _replace({ para: to = "", proximos: upcoming = false, event, raw = null, move = false, fim: end = null }, { cal, uid, vez: occasion }) {
    const home = this.casa();
    const newItem = cleanEvent(event);
    const t = { cal, uid, ...(occasion ? { rid: occasion } : {}), para: to || cal, antes: raw || newItem, depois: newItem };
    if (!(home.pode(t.para) & CREATE && home.pode(cal) & DELETE)) throw error("not_supported", DOES_NOT_CHANGE);
    const its = (e) => ownerOf(e) === uid && (!occasion || (e.recurrence_id || e.start) === occasion || dayOf(e.start) === turnDay(occasion));
    let fromHere = await this.ler(cal, t);
    if (!fromHere.some(its)) fromHere = await this.ler(cal, t, true); // foi para outro dia
    const dele = fromHere.filter(its);
    if (!dele.length) throw error("not_found", LEFT);
    const so = occasion && dele[0].recurrence_id ? dele[0] : null;
    delete t.rid;
    if (so) Object.assign(t, { rid: so.recurrence_id, ...(upcoming ? { proximos: true } : {}) });
    const seriesList = seriesOf(so ? [{ ...so, rrule: "" }] : dele, { ate: home.ate });
    t.antes = seriesList.find((s) => s.rrule) || seriesList[0];
    if (!so && t.para === cal && dele.some((e) => isEqual(e, newItem))) {
      // já está assim (o segundo toque, ou a resposta que se perdeu)
      if (end) this.fecha(end);
      this.grava();
      return { entity_id: cal, uid };
    }
    t.depois = { ...newItem, ...(so ? {} : itsDays(t.antes, newItem)) };
    const la = t.para === cal ? fromHere : await this.ler(t.para, t);
    // a cópia que uma tentativa de antes deixou no dia novo serve: igual em tudo, com o mesmo «Feito em», e nunca por uma série
    const another = (serve) => (move && t.para === cal && !newItem.rrule && la.find((e) => ownerOf(e) !== uid && !e.rrule && serve(e, newItem))) || null;
    const backup = another(isEqual);
    const leftover = backup ? null : another(late); // (com o «Feito em» atrasado, ela sai depois de o novo entrar)
    Object.assign(t, {
      em: new Date().toISOString(),
      havia: [...new Set([uid, ...la.filter((e) => foldText(e.summary) === foldText(newItem.summary)).map(ownerOf)])],
      passo: backup ? "apagar" : "criar",
      novo: backup ? ownerOf(backup) : "",
      ...(backup ? { copia: true } : {}),
      ...(leftover ? { sobra: ownerOf(leftover) } : {}),
      ...(move ? { move: true } : {}),
      ...(end ? { fim: end, quem: actor() } : {}),
    });
    this.lista.push(t);
    this.grava();
    await this.advances(t, false, { daqui: fromHere, la });
    return { entity_id: t.para, uid: t.novo };
  }

  /** Os passos do mark-done.js (fecha) com as chaves de agora: a ordem pode ter esperado a vez. */
  fecha(steps) {
    this.home.fecha(JSON.parse(JSON.stringify(steps), (_, v) => (typeof v === "string" && v.includes("|") ? this.chave(v) : v)));
    this.store.seguir(this.mapa, (k) => this.chave(k));
  }

  /** Os eventos em volta da troca: os dias dos dois e, numa série, também os do ano. */
  ler(id, t, everything = t.depois.rrule || (t.antes.rrule && !t.rid)) {
    const home = this.casa();
    return home.perto ? home.perto(id, [...new Set([t.antes, t.depois].map((e) => dayOf(e.start)))], !!everything) : home.ler(id);
  }

  /** O novo de uma troca, se já entrou: pelo uid, ou pelo que ele é, entre os que não havia antes. */
  newItemOf(t, la) {
    if (t.novo) return la.find((e) => ownerOf(e) === t.novo) || null;
    const { depois: after } = t;
    const newOnes = la.filter((e) => !t.havia.includes(ownerOf(e)) && (after.rrule || (!e.rrule && dayOf(e.start) === dayOf(after.start))));
    const [{ la: found }] = compare([{ ...after, uid: "" }], seriesOf(newOnes, { ate: this.casa().ate }));
    return found && !found.rrule === !after.rrule ? found : null;
  }

  /**
   * Faz o que falta de uma troca, passo a passo (criar, apagar, seguir). deNovo: ela parou no meio, e só vale o que o calendário
   * mostra: o novo que já entrou não se cria, e o de antes só sai com o novo à vista.
   */
  async advances(t, again, readSet = null) {
    if (t.passo === "mudar") return this.walksInPlace(t);
    const home = { ...this.casa(), ler: (id) => this.ler(id, t) };
    const fromHere = readSet ? readSet.daqui : await home.ler(t.cal);
    const la = readSet ? readSet.la : t.para === t.cal ? fromHere : await home.ler(t.para);
    const stale = fromHere.some(fromEarlier(t));
    let newItem = again || t.novo ? this.newItemOf(t, la) : null;
    let times = newItem ? timesOf(la, ownerOf(newItem)) : new Map();
    // nem um nem outro (alguém apagou, ou o calendário ainda não carregou): nada se cria nem se apaga no escuro
    if (again && !newItem && (t.passo !== "criar" || !stale)) return;
    if (t.passo === "criar") {
      if (!newItem) {
        // (a conexão que caiu e voltou logo: o que foi pedido ainda pode entrar)
        if (again && Date.now() - (t.pediu || Date.parse(t.em)) < this.espera) throw error("termina", ENDS);
        t.pediu = Date.now();
        const { fora: outside, mudadas: changedList, ...event } = t.depois;
        const { criadas: created, recusadas: refused, erro: why } = await createSeries(t.para, [event], home, { lidos: la });
        if (refused.length) {
          this.tira(t);
          throw why;
        }
        if (!created.length) throw error("termina", ENDS);
        [{ la: newItem, vezes: times }] = created;
      }
      Object.assign(t, { passo: "apagar", novo: newItem ? ownerOf(newItem) : "" });
      this.grava();
    }
    if (t.passo === "apagar") {
      if (t.depois.fora || t.depois.mudadas) {
        if (!newItem) return; // os dias tirados saem quando o calendário mostrar a série nova; a de antes fica até lá
        const already = (m) => again && this.newItemOf({ havia: [...t.havia, t.novo], depois: m }, la);
        if ((await subtractDays(t.para, { serie: t.depois, la: newItem, vezes: times }, home, already)).caiu) return;
      }
      if (stale && !(await this.apaga(t, home))) return this.isValid(t); // o de antes sai depois; o que a pessoa fez já vale
      t.passo = "seguir";
    }
    this.isValid(t);
    if (!newItem) return; // criado, e o calendário ainda não mostrou: o uid vem numa das próximas leituras
    for (const m of t.depois.mudadas || []) {
      const day = this.newItemOf({ havia: [...t.havia, t.novo], depois: m }, await home.ler(t.para).catch(() => []));
      if (day) times.set(m.de, { uid: ownerOf(day), vez: day.start });
    }
    this.segue(t, newItem, times);
    // a cópia atrasada sai, e o que era dela segue também; se o calendário não deixar, ela fica como estava
    if (t.sobra)
      await home.mandar({ type: "calendar/event/delete", entity_id: t.para, uid: t.sobra }).then(
        () => this.segue({ ...t, uid: t.sobra }, newItem, times),
        (err) => this.log.warn(`A cópia de «${t.depois.summary}» ficou em ${t.para}: ${err.message}`),
      );
    this.tira(t);
    for (const id of new Set([t.cal, t.para])) this.home.refreshCalendar(id);
    this.home.changed();
  }

  /** O que o Feito, o Pular ou o Desfazer muda nos dados, uma vez só, por quem pediu (o pedido e as marcações: o mesmo arquivo). */
  isValid(t) {
    if (!t.fim) return;
    asActor(t.quem, () => this.fecha(t.fim));
    delete t.fim;
    this.store.save();
  }

  /** Tira o de antes, com o novo já no lugar. false: ninguém respondeu, e ele sai quando o Home Assistant voltar. */
  async apaga(t, home) {
    const remove = (cal, uid, more = {}) => home.mandar({ type: "calendar/event/delete", entity_id: cal, uid, ...more });
    try {
      await remove(t.cal, t.uid, { ...(t.rid ? { recurrence_id: t.rid } : {}), ...(t.proximos ? { recurrence_range: "THISANDFUTURE" } : {}) });
    } catch (err) {
      const now = await home.ler(t.cal).catch(() => null);
      if (now && !now.some(fromEarlier(t))) return true; // saiu, e só a resposta se perdeu
      if (NO_ANSWER.has(err.code)) return false;
      // o calendário não deixa apagar o de antes: o novo sai, e tudo fica como estava
      if (t.novo && !t.copia) await remove(t.para, t.novo).catch((e) => this.log.warn(`«${t.depois.summary}» ficou em dobro em ${t.para}: ${e.message}`));
      this.tira(t);
      throw err;
    }
    return true;
  }

  /** As marcações, os pontos, os avisos e os anexos vão para o uid novo, e o caminho fica anotado. */
  segue(t, newItem, times) {
    const days = new Map(t.move || (t.rid && !t.proximos) ? [] : times);
    if (!t.depois.rrule && (t.rid || !t.move)) days.set(dayOf(t.antes.start), newItem.start);
    const src = `${t.cal}|${t.uid}`;
    const newOne = { ...swap(t.para, ownerOf(newItem), days), ...(t.rid ? { parte: true } : {}) };
    // a rotina que volta depois de feita, levada a um dia em que já foi feita: das duas marcações, a mais antiga fica com o dia dela
    const { checks } = this.store.data;
    const twoOf = [t.antes, newItem].map((e) => ({ vez: e.start, c: checks[`${src}|${e.start}`] }));
    if (!t.move && !t.depois.rrule && twoOf[0].vez !== twoOf[1].vez && twoOf.every((m) => m.c && m.c.moved)) {
      const [stale] = twoOf.sort((a, b) => Date.parse(a.c.at) - Date.parse(b.c.at));
      this.store.mudaChave(`${src}|${stale.vez}`, `${src}|${stale.c.moved.day}|${stale.vez}`);
    }
    this.store.seguir(new Map([[src, newOne]]));
    if (t.rid && this.home.como) this.home.como.copia(src, newOne.para); // O dia (ou a parte) que saiu da série
    this.guarda(src, newOne);
    if (!t.rid && this.filas.has(src)) this.filas.set(newOne.para, this.filas.get(src));
    try {
      if (this.anexos) this.anexos.mover(src, newOne.para, !!t.rid);
    } catch (err) {
      this.log.warn(`Anexos de «${t.depois.summary}»: ${err.message}`);
    }
  }

  /** O que ficou no meio acaba: quando o Home Assistant volta (ja), quando o app abre, e de tempos em tempos enquanto houver. */
  async finish(already = false) {
    for (const t of [...this.lista]) {
      const key = `${t.cal}|${t.uid}`;
      if (this.filas.has(key) || (!already && t.olha > Date.now())) continue;
      if (Date.now() - Date.parse(t.em) > (t.passo === "seguir" ? DAY : GIVES_UP)) {
        this.log.warn(`A mudança de «${t.antes.summary}» em ${t.cal} ficou no meio, e o CronologIA desistiu dela`);
        this.tira(t);
        continue;
      }
      t.olha = Date.now() + LOOK;
      await this.inTurn(key, () => this.lista.includes(t) && this.advances(t, true)).then(
        () => this.lista.includes(t) || this.log.info(`A mudança de «${t.depois.summary}» que tinha ficado no meio terminou`),
        (err) => {
          if (err.code === "termina") t.olha = 0;
          this.log.warn(`A mudança de «${t.depois.summary}» ficou no meio: ${err.message}`);
        },
      );
    }
  }

  // ------------------------------------------------------------------ o Adicionar

  /**
   * Um evento novo. pedido: o número da janela: o mesmo de novo (a resposta se perdeu no caminho) acha o que já entrou, em vez de
   * criar outro, e com o texto mudado no meio muda o que entrou. Sem ele (a IA, a janela fechada e aberta de novo), vale o próprio
   * evento, enquanto ninguém respondeu. deNovo: a janela já tinha tentado, mesmo que o app tenha reiniciado desde então.
   */
  async criar(cal, ev, request = "", again = false) {
    const now = Date.now();
    this.pedidos = this.pedidos.filter((p) => now - p.em < REQUEST_VALID);
    const sameAs = (p) => p.tentou[0].cal === cal && JSON.stringify(p.tentou[0].ev) === JSON.stringify(ev);
    const before = this.pedidos.find((p) => (request && p.pedido === request) || (!p.foi && sameAs(p))) || (again ? { tentou: [{ cal, ev }], vez: null } : null);
    const p = { pedido: request, em: now, foi: false, tentou: [{ cal, ev }, ...(before ? before.tentou : [])].slice(0, 9) };
    p.vez = before ? this._again(before, cal, ev) : this._creates(cal, ev);
    this.pedidos = [...this.pedidos.filter((x) => x !== before), p];
    const forgets = () => (this.pedidos = this.pedidos.filter((x) => x !== p));
    p.vez.then(() => (request ? (p.foi = true) : forgets()), (err) => noResponse(err) || forgets());
    return this.onTime(p.vez, "timeout", HA_DOWN);
  }

  async _creates(cal, ev) {
    const home = this.casa();
    const event = cleanEvent(ev);
    // A série de um .ics, com os dias tirados e os mudados
    const exceptions = event.rrule ? cleanExceptions(ev) : null;
    if (exceptions) {
      const { criadas: created, caiu: fell, erro: why } = await createSeries(cal, [{ ...event, ...exceptions }], { ...home, ler: (id) => this.readSeries(id, event, exceptions) });
      if (!created.length) throw why;
      if (fell) throw error("disconnected", HA_DOWN); // o segundo toque acaba os dias dela
      return null;
    }
    try {
      return await home.mandar({ type: "calendar/event/create", entity_id: cal, event: toHAEvent(event) });
    } catch (err) {
      // entrou, e só a resposta se perdeu?
      if (!NO_ANSWER.has(err.code) || !(await this.alreadyIn(cal, event).catch(() => null))) throw err;
      return null;
    }
  }

  /** Em volta do começo de uma série e dos dias dela que saíram ou mudaram. */
  readSeries(id, event, { fora: outside = [], mudadas: changedList = [] } = {}) {
    const home = this.casa();
    const days = [dayOf(event.start), ...outside, ...changedList.flatMap((m) => [m.de, dayOf(m.start)])];
    return home.perto ? home.perto(id, [...new Set(days)], false) : home.ler(id);
  }

  /** O evento pedido, se já está no calendário, igual em tudo (a regra pode voltar escrita de outro jeito). */
  async alreadyIn(cal, event) {
    return (await this.readSeries(cal, event)).find((e) => isEqual(e, { ...event, rrule: (event.rrule && e.rrule) || event.rrule }));
  }

  /** O pedido de novo: a resposta ainda não veio, se perdeu, ou o app reiniciou. O que já entrou não se cria outra vez. */
  async _again(before, cal, ev) {
    const same = (x) => x.cal === cal && JSON.stringify(x.ev) === JSON.stringify(ev);
    const exceptions = ev && ev.rrule ? cleanExceptions(ev) : null;
    const entered = async () => {
      for (const x of before.tentou) {
        const event = cleanEvent(x.ev);
        const la = await this.alreadyIn(x.cal, event);
        if (!la) continue;
        if (!same(x)) await this.trocar({ cal: x.cal, uid: ownerOf(la), raw: la, para: cal, event: ev });
        else if (exceptions) {
          const readSet = await this.readSeries(cal, event, exceptions);
          await subtractDays(cal, { serie: { ...event, ...exceptions }, la, vezes: timesOf(readSet, ownerOf(la)) }, this.casa(), (m) => readSet.some((e) => isEqual(e, m)));
        }
        return true;
      }
      return false;
    };
    if (before.foi ? same(before.tentou[0]) : !exceptions && (await entered())) return null;
    // (sem vez: o app reiniciou desde então, e a resposta não vem mais)
    const wasDone = before.vez ? await before.vez.then(() => "sim", (err) => (noResponse(err) ? "talvez" : "nao")) : "talvez";
    if (wasDone === "sim" && same(before.tentou[0])) return null;
    return wasDone !== "nao" && (await entered()) ? null : this._creates(cal, ev);
  }
}
