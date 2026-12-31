// O que os gráficos de tendência
// leem. O Home Assistant não guarda quando um item foi concluído nem por quem, e as listas só dizem o agora; o app anota,
// pelo mesmo todo/item/subscribe que já acompanha (nada de perguntar ao Home Assistant de tempos em tempos):
// - historico_dias: o retrato de cada dia, por lista {p pendentes, a atrasadas, h para hoje, c criadas, f concluídas}
//   e por pessoa {p, a (pelo De quem é), f (quem concluiu)}; o prazo que a casa escolheu.
// - historico_itens: o que o app já viu em cada lista (vistos: uid -> 1 concluída, 0 pendente ou o prazo da
//   pendente) e cada conclusão (feitas: {em, l, u, q? quem, r? a repetição, n? o nome dela, ok? no prazo}); o prazo que a casa escolheu.
// A criada em de cada pendente fica nas idades (data/ages.js). Os dois no banco (data/tables.js), gravados 3 s depois da última
// mudança. O que não deu para ler nunca é gravado por cima: lê e junta antes.
// Os dias e as conclusões vão no Exportar e no backup (copia), saem no Começar do zero (zerar) e voltam no Importar
// e no Restaurar (restaurar).
import { toIsoDay } from "../shared/dates.js";
import { daysOf } from "../shared/kept-copies.js";
const DOC = { dias: "historico_dias", itens: "historico_itens" };

export const DAY = 86400000;
const UNDONE_MS = 30 * 60000; // concluída e reaberta antes disso: foi engano (o Desfazer), a conclusão sai
const WHO_MS = 2 * 60000; // quem fez, dito antes de a conclusão chegar, vale por 2 minutos
const PERSON_MS = 20000; // quem mexeu na lista (o contexto do Home Assistant) vale para a conclusão desses 20 s
const SWAP_MS = 2 * DAY; // o Foi Beto e os pontos de depois acham a conclusão desses 2 dias
const cuts = (s, n) => String(s || "").trim().slice(0, n);
const obj = (x) => x && typeof x === "object" && !Array.isArray(x);
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const TODO_RE = /^todo\.[a-z0-9_]+$/;
const num = (x) => (Number.isFinite(x) && x >= 0 ? Math.round(x) : 0);
/** {id: n} só com os ids que valem (os do InventarIA) e os números maiores que zero, até 300. */
const ids = (m) => Object.fromEntries(Object.entries(m).filter(([k, n]) => /^[A-Za-z0-9_-]{1,64}$/.test(k) && num(n) > 0).slice(0, 300).map(([k, n]) => [k, num(n)]));

/** O mapa de um dia com as listas trocadas (novo: id → id): duas que viram a mesma se juntam, e a do próprio id manda. */
function byList(m, newItem, merge) {
  const out = {};
  for (const [id, v] of Object.entries(m)) {
    const k = newItem(id);
    out[k] = !out[k] ? v : k === id ? merge(out[k], v) : merge(v, out[k]);
  }
  return out;
}
/** Duas listas numa, no mesmo dia: os contadores (c, f) somam, e o retrato é o da segunda. */
const sumLists = (a, b) => ({ ...a, ...b, ...(a.c || b.c ? { c: (a.c || 0) + (b.c || 0) } : {}), ...(a.f || b.f ? { f: (a.f || 0) + (b.f || 0) } : {}) });

/** Um dia de uma cópia (um arquivo que veio de fora), conferido: só as listas, as pessoas e os números. */
function backupDay(v, to) {
  const so = (x, fields) => Object.fromEntries(fields.filter((k) => Number.isFinite(x[k])).map((k) => [k, num(x[k])]));
  const l = Object.entries(obj(v.l) ? v.l : {})
    .filter(([id, x]) => TODO_RE.test(id) && obj(x))
    .map(([id, x]) => [id, { ...so(x, ["p", "a", "h", "c", "f"]), ...(obj(x.rc) ? { rc: ids(x.rc) } : {}), ...(obj(x.ec) ? { ec: ids(x.ec) } : {}) }]);
  const q = Object.entries(obj(v.q) ? v.q : {}).filter(([name, x]) => cuts(name, 40) && obj(x)).map(([name, x]) => [cuts(name, 40), so(x, ["p", "a", "f"])]);
  return { l: byList(Object.fromEntries(l), to, sumLists), q: Object.fromEntries(q) };
}
/** Uma conclusão de uma cópia, conferida. */
const doneFromBackup = (e, to) => ({
  em: e.em,
  l: to(e.l),
  u: cuts(e.u, 255),
  ...(cuts(e.q, 40) ? { q: cuts(e.q, 40) } : {}),
  ...(cuts(e.r, 64) ? { r: cuts(e.r, 64), n: cuts(e.n, 80) } : {}),
  ...(typeof e.ok === "boolean" ? { ok: e.ok } : {}),
});
const isDone = (e) => obj(e) && Number.isFinite(e.em) && typeof e.l === "string" && typeof e.u === "string";

/** Atrasada ao concluir? Pelo dia: no dia do prazo ou antes, em dia. null sem prazo. */
export function wasDelayed(due, inMs) {
  const day = /^\d{4}-\d{2}-\d{2}/.exec(String(due || ""));
  return day ? toIsoDay(inMs) > day[0] : null;
}
/** O prazo a vem depois do b? Pelo dia, quando só um dos dois tem a hora. */
const after = (a, b) => (a.length === b.length ? a > b : a.slice(0, 10) > b.slice(0, 10));

export class History {
  constructor({ banco: bank, log, now = () => Date.now(), options = () => ({}) }) {
    this.options = options; // o que a casa escolheu (shared/kept-copies.js)
    this.banco = bank; // shared/database.js
    this.log = log;
    this.now = now;
    this.dias = {}; // "2026-12-13" -> {l: {todo.x: {p, a, h, c, f}}, q: {Ana: {p, a, f}}}
    this.inicio = "";
    this.vistos = {}; // todo.x -> {uid: 1 | 0 | "2026-12-10"}
    this.feitas = [];
    this.dicas = new Map(); // "todo.x|uid" -> {q, at}: quem fez, dito antes da conclusão
    this.mexeu = new Map(); // todo.x -> {q, at}: quem mexeu na lista agora
    this.recentes = new Map(); // "todo.x|uid" -> {em, due, voltou?}: a concluída há menos de meia hora, o prazo dela e quando voltou para a vez seguinte
    this.mudaram = new Map(); // "todo.x|uid" -> {l, u, chegou?}: a concluída que veio de outra lista, e onde está a conclusão dela
    this.sujo = { dias: false, itens: false };
    this.timer = null;
    this.faltaLer = new Set(["dias", "itens"]);
    bank.aoRefazer.push(() => {
      this.sujo = { dias: true, itens: true };
      this.flush();
    });
    this._readAll();
    if (!this.inicio) {
      this.inicio = toIsoDay(this.now());
      this.sujo.dias = true;
    }
  }

  _readAll() {
    for (const k of [...this.faltaLer]) {
      try {
        this._read(k);
      } catch (err) {
        this.log.warn(`Não consegui ler o histórico (${k}): ${err.message}. Tento de novo antes de gravar.`);
      }
    }
  }

  /** O que está no banco entra na memória, uma vez, junto com o que já estiver nela. */
  _read(k) {
    if (!this.faltaLer.has(k)) return;
    const raw = this.banco.lerSe(DOC[k]);
    if (k === "dias") {
      const fromHere = this.dias;
      this.dias = {};
      for (const [day, v] of Object.entries(obj(raw.dias) ? raw.dias : {})) if (DAY_RE.test(day) && obj(v)) this.dias[day] = { l: obj(v.l) ? v.l : {}, q: obj(v.q) ? v.q : {} };
      for (const [day, v] of Object.entries(fromHere)) {
        const was = this.dias[day] || { l: {}, q: {} };
        const merge = (a, b) => Object.fromEntries([...new Set([...Object.keys(a), ...Object.keys(b)])].map((id) => [id, sumLists(a[id] || {}, b[id] || {})]));
        this.dias[day] = { l: merge(was.l, v.l), q: merge(was.q, v.q) };
      }
      if (DAY_RE.test(raw.inicio || "")) this.inicio = raw.inicio;
    } else {
      for (const [id, m] of Object.entries(obj(raw.vistos) ? raw.vistos : {})) if (TODO_RE.test(id) && obj(m) && !this.vistos[id]) this.vistos[id] = m;
      this.feitas = [...(Array.isArray(raw.feitas) ? raw.feitas : []).filter(isDone), ...this.feitas];
    }
    this.faltaLer.delete(k);
  }

  _day(ms) {
    const k = toIsoDay(ms);
    if (!this.dias[k]) this.dias[k] = { l: {}, q: {} };
    return this.dias[k];
  }

  /** Soma n ao contador k (c, f) do dia de ms: na lista e, com quem, na pessoa. */
  _conta(ms, itemList, k, n, who = "") {
    const d = this._day(ms);
    const l = (d.l[itemList] = d.l[itemList] || {});
    l[k] = Math.max(0, (l[k] || 0) + n);
    if (who && k === "f") this._pessoa(ms, who, n);
    this.sujo.dias = true;
  }

  /** As concluídas de uma pessoa no dia de ms. */
  _pessoa(ms, who, n) {
    const d = this._day(ms);
    const p = (d.q[who] = d.q[who] || {});
    p.f = Math.max(0, (p.f || 0) + n);
    this.sujo.dias = true;
  }

  /**
   * Os itens de agora de uma lista (o todo/item/subscribe, já com os prazos do app). prazos: as datas dela são prazo; regra(item): a repetição dele
   * ({id, summary}) ou null. A primeira vez que o app vê uma lista, o que está nela já existia: nada conta. Uma lista que volta vazia é um soluço
   * (como o followDues): nada muda. voltaram: os uids dos itens de uma cópia que o Restaurar pôs de volta: não são itens criados agora.
   * onItsOwn(item): sem os prazos para comparar, quem o reabriu foi a repetição ou o CronologIA (a vez seguinte), e não uma pessoa (o Desfazer).
   */
  observar(itemList, items, { prazos: dueDates = true, regra: ruleDef = () => null, voltaram: cameBackList = null, sozinha: onItsOwn = () => false } = {}) {
    const now = this.now();
    const before = this.vistos[itemList];
    const current = {};
    for (const i of items || []) if (i && i.uid) current[i.uid] = i.status === "completed" ? 1 : dueDates && i.due ? String(i.due) : 0;
    if (!before) {
      this.vistos[itemList] = current;
      this.sujo.itens = true;
      return this._persist();
    }
    if (!Object.keys(current).length && Object.keys(before).length) return;
    let changed = Object.keys(before).length !== Object.keys(current).length;
    for (const i of items) {
      if (!i || !i.uid) continue;
      const was = before[i.uid];
      const e = current[i.uid];
      if (was === e) continue;
      changed = true;
      if (e === 1) {
        if (was === undefined || this._justMoved(`${itemList}|${i.uid}`)) continue;
        const due = i.due || (typeof was === "string" ? was : null);
        this._done(itemList, i, now, dueDates ? due : null, ruleDef(i));
        this._isRecent(itemList, i.uid, now, due);
      } else if (was === undefined || was === 1) {
        if (was === 1 && !this._cameBack(itemList, i, now, onItsOwn) && this._undone(itemList, i.uid, now)) continue;
        if (cameBackList && cameBackList.has(i.uid)) continue;
        this._conta(now, itemList, "c", 1);
      } else {
        const r = this.recentes.get(`${itemList}|${i.uid}`);
        if (r && r.voltou && r.due && i.due && !after(String(i.due), r.due)) this.didUndo(itemList, i.uid);
      }
    }
    if (!changed) return;
    this.vistos[itemList] = current;
    this.sujo.itens = true;
    this._persist();
  }

  /** Uma concluída vai chegar aqui de outra lista (from: {entity_id, uid}): a conclusão fica a de lá, e quem a reabrir aqui desfaz aquela. */
  moved(itemList, uid, from) {
    const [k, old] = [`${itemList}|${uid}`, `${from.entity_id}|${from.uid}`];
    const { l, u } = this.mudaram.get(old) || { l: from.entity_id, u: String(from.uid) };
    this.mudaram.set(k, { l, u });
    if (this.mudaram.size > 200) this.mudaram.delete(this.mudaram.keys().next().value);
    if (this.recentes.has(old)) this.recentes.set(k, this.recentes.get(old));
  }

  /** Ela ficou pendente na lista nova: a próxima conclusão de lá é outra, e conta. */
  notMoved(itemList, uid) {
    this.mudaram.delete(`${itemList}|${uid}`);
    this.recentes.delete(`${itemList}|${uid}`);
  }

  /** A conclusão que chega agora é a que veio de outra lista: não conta de novo. */
  _justMoved(k) {
    const m = this.mudaram.get(k);
    if (m && !m.chegou) return (m.chegou = true);
    this.mudaram.delete(k);
    return false;
  }

  _done(itemList, i, now, due, r) {
    const ev = { em: now, l: itemList, u: String(i.uid) };
    const hint = this.dicas.get(`${itemList}|${ev.u}`);
    const hasTouched = this.mexeu.get(itemList);
    if (hint && now - hint.at < WHO_MS) ev.q = hint.q;
    else if (hasTouched && now - hasTouched.at < PERSON_MS) ev.q = hasTouched.q;
    this.dicas.delete(`${itemList}|${ev.u}`);
    const ok = wasDelayed(due, now);
    if (ok !== null) ev.ok = !ok;
    if (r && r.id) {
      ev.r = String(r.id);
      ev.n = cuts(r.summary || i.summary, 80);
    }
    this.feitas.push(ev);
    this._conta(now, itemList, "f", 1, ev.q || "");
  }

  _isRecent(itemList, uid, now, due) {
    for (const [k, r] of this.recentes) if (now - r.em >= UNDONE_MS) this.recentes.delete(k);
    this.recentes.set(`${itemList}|${uid}`, { em: now, due: String(due || "") });
  }

  /**
   * A concluída que reabriu foi para a vez seguinte? O CronologIA reabre em segundos a rotina que ele leva, e a repetição feita às 23h50 volta à
   * meia-noite: nenhuma das duas foi desfeita, e a conclusão saía dos gráficos.
   */
  _cameBack(itemList, i, now, onItsOwn) {
    const r = this.recentes.get(`${itemList}|${i.uid}`);
    const yes = r && r.due && i.due ? after(String(i.due), r.due) : !!onItsOwn(i);
    if (yes && r) r.voltou = now;
    return yes;
  }

  /** Desfeita depois de já ter ido para a vez seguinte (o Desfazer daqui ou o do CronologIA): a conclusão e a volta saem. */
  didUndo(itemList, uid) {
    const k = `${itemList}|${uid}`;
    const r = this.recentes.get(k);
    if (!r || !r.voltou) return;
    this.recentes.delete(k);
    if (!this._undone(itemList, String(uid), this.now())) return;
    this._conta(r.voltou, itemList, "c", -1);
    this._persist();
  }

  /** Reaberta logo depois de concluída: a conclusão sai (com o que ela somou no dia). */
  _undone(itemList, uid, now) {
    const { l, u } = this.mudaram.get(`${itemList}|${uid}`) || { l: itemList, u: uid };
    for (let k = this.feitas.length - 1; k >= 0; k--) {
      const e = this.feitas[k];
      if (e.l !== l || e.u !== u) continue;
      if (now - e.em >= UNDONE_MS) return false;
      this.feitas.splice(k, 1);
      this._conta(e.em, l, "f", -1, e.q || "");
      this.sujo.itens = true;
      return true;
    }
    return false;
  }

  /** Quem fez (o placar, a ferramenta do CorrerIA, o Foi Beto): a conclusão de agora ou a que vem a seguir. */
  quem(itemList, uid, name) {
    const q = cuts(name, 40);
    if (!q || !uid) return;
    const now = this.now();
    // só troca uma conclusão se o item ainda está concluído, ou se acabou de voltar para a vez seguinte; pendente há mais tempo (a repetição
    // voltou), vale para a próxima
    const r = this.recentes.get(`${itemList}|${uid}`);
    const until = (this.vistos[itemList] || {})[String(uid)] === 1 ? SWAP_MS : r && r.voltou ? UNDONE_MS : -1;
    for (let k = this.feitas.length - 1; k >= 0; k--) {
      const e = this.feitas[k];
      if (now - e.em > until) break;
      if (e.l !== itemList || e.u !== String(uid)) continue;
      if (e.q === q) return;
      if (e.q) this._pessoa(e.em, e.q, -1);
      e.q = q;
      this._pessoa(e.em, q, 1);
      this.sujo.itens = true;
      return this._persist();
    }
    this.dicas.set(`${itemList}|${uid}`, { q, at: now });
  }

  /** Quem mexeu na lista agora (o usuário do Home Assistant da mudança): as conclusões sem quem desses 20 s são dele. */
  touchedIn(itemList, name) {
    const q = cuts(name, 40);
    if (!q) return;
    const now = this.now();
    this.mexeu.set(itemList, { q, at: now });
    let didFind = false;
    for (let k = this.feitas.length - 1; k >= 0; k--) {
      const e = this.feitas[k];
      if (now - e.em > PERSON_MS) break;
      if (e.l !== itemList || e.q) continue;
      e.q = q;
      this._pessoa(e.em, q, 1);
      didFind = true;
    }
    if (!didFind) return;
    this.sujo.itens = true;
    this._persist();
  }

  /** O retrato de agora: listas {todo.x: {p, a, h}} (todas) e pessoas {Ana: {p, a}} (pelo De quem é); grava só o que muda. */
  retrato(allLists, peopleList = {}) {
    const d = this._day(this.now());
    const was = JSON.stringify(d);
    for (const [id, l] of Object.entries(d.l)) {
      if (allLists[id]) continue;
      delete l.p;
      delete l.a;
      delete l.h;
      delete l.rc;
      delete l.ec;
      if (!Object.keys(l).length) delete d.l[id];
    }
    // Rc e ec, as pendentes de cada cômodo e de cada equipamento ou bem (só os ids); sem eles (o InventarIA ainda não respondeu), fica o retrato de
    // antes do dia
    for (const [id, v] of Object.entries(allLists)) d.l[id] = { ...(d.l[id] || {}), p: num(v.p), a: num(v.a), h: num(v.h), ...(obj(v.rc) ? { rc: ids(v.rc) } : {}), ...(obj(v.ec) ? { ec: ids(v.ec) } : {}) };
    for (const [q, p] of Object.entries(d.q)) {
      if (peopleList[q]) continue;
      delete p.p;
      delete p.a;
      if (!Object.keys(p).length) delete d.q[q];
    }
    for (const [q, v] of Object.entries(peopleList)) d.q[q] = { ...(d.q[q] || {}), p: num(v.p), a: num(v.a) };
    if (JSON.stringify(d) === was) return;
    this.sujo.dias = true;
    this._persist();
  }

  /**
   * Listas com outro id no Home Assistant ({de: para}): os dias, as conclusões e o que o app já viu vão junto. O que o id novo já tem no mesmo dia
   * (o app reabriu antes de saber da troca) soma nos contadores (c, f) e vale no retrato.
   */
  renameLists(swap) {
    const newItem = (id) => (Object.hasOwn(swap, id) ? swap[id] : id);
    const mapData = (m, merge) => (Object.keys(m).some((id) => newItem(id) !== id) ? byList(m, newItem, merge) : null);
    for (const d of Object.values(this.dias)) {
      const l = mapData(d.l, sumLists);
      if (!l) continue;
      d.l = l;
      this.sujo.dias = true;
    }
    const seenItems = mapData(this.vistos, (a, b) => ({ ...a, ...b }));
    if (seenItems) this.vistos = seenItems;
    for (const e of this.feitas) {
      if (newItem(e.l) === e.l) continue;
      e.l = newItem(e.l);
      this.sujo.itens = true;
    }
    if (seenItems) this.sujo.itens = true;
    if (this.sujo.dias || this.sujo.itens) this._persist();
  }

  /** Para os gráficos: {inicio, dias, feitas}. */
  ler() {
    return { inicio: this.inicio, dias: this.dias, feitas: this.feitas };
  }

  /** O que uma cópia leva (o Exportar, o backup, a versão de antes), com o momento dela (em). */
  copia() {
    this._readAll(); // a cópia sem o que não se leu pareceria inteira
    return { em: this.now(), ...this.ler() };
  }

  /** Começar do zero: os dias e as conclusões saem. O que o app já viu em cada lista fica: o que sobrar nela não é criado agora. */
  zerar() {
    this._readAll();
    this.faltaLer.clear(); // o que nem agora se leu também sai
    this.dias = {};
    this.feitas = [];
    this.inicio = toIsoDay(this.now());
    this.dicas.clear();
    this.mexeu.clear();
    this.recentes.clear();
    this.sujo = { dias: true, itens: true };
    this.flush();
  }

  /**
   * O histórico de uma cópia volta (Importar, Restaurar): até o momento dela vale o da cópia; dali em diante, o daqui. Assim o backup da semana
   * passada não tira a semana dos gráficos, e a versão de antes de um arquivo errado desfaz a troca inteira. para(id): a lista daqui que recebe a de
   * lá. Uma cópia sem histórico (de antes da 2.176.0) não muda nada.
   */
  restaurar(backup, to = (id) => id) {
    if (!obj(backup) || !Number.isFinite(backup.em) || !obj(backup.dias) || !Array.isArray(backup.feitas)) return false;
    this._readAll();
    const day = toIsoDay(backup.em);
    const days = {};
    for (const [k, v] of Object.entries(backup.dias)) if (DAY_RE.test(k) && k <= day && obj(v)) days[k] = backupDay(v, to);
    const was = this.dias;
    for (const [k, v] of Object.entries(was)) if (k > day) days[k] = v;
    this.feitas = [...backup.feitas.filter((e) => isDone(e) && e.em <= backup.em).map((e) => doneFromBackup(e, to)), ...this.feitas.filter((e) => e.em > backup.em)].sort((a, b) => a.em - b.em);
    // o dia da cópia tem os dois pedaços: o retrato é o mais novo, as criadas são as do maior, e as concluídas se contam
    if (days[day] || was[day]) {
      const a = days[day] || { l: {}, q: {} };
      const b = was[day] || { l: {}, q: {} };
      const d = (days[day] = { l: { ...a.l }, q: { ...a.q } });
      for (const [id, v] of Object.entries(b.l)) d.l[id] = { ...a.l[id], ...v, c: Math.max((a.l[id] || {}).c || 0, v.c || 0) };
      for (const [q, v] of Object.entries(b.q)) d.q[q] = { ...a.q[q], ...v };
      for (const v of [...Object.values(d.l), ...Object.values(d.q)]) if (v.f) v.f = 0;
      for (const e of this.feitas) {
        if (toIsoDay(e.em) !== day) continue;
        const l = (d.l[e.l] = d.l[e.l] || {});
        l.f = (l.f || 0) + 1;
        if (!e.q) continue;
        const q = (d.q[e.q] = d.q[e.q] || {});
        q.f = (q.f || 0) + 1;
      }
    }
    this.dias = days;
    this.inicio = DAY_RE.test(backup.inicio || "") && backup.inicio <= day ? backup.inicio : day;
    this.sujo = { dias: true, itens: true };
    this.flush();
    return true;
  }

  _persist() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.flush(), 3000);
    if (this.timer.unref) this.timer.unref();
  }

  /** Tira o que passou do prazo da casa e grava o que mudou. */
  flush() {
    clearTimeout(this.timer);
    this.timer = null;
    for (const k of ["dias", "itens"]) {
      try {
        if (this.sujo[k]) this._read(k);
        this._cuts();
        if (!this.sujo[k]) continue;
        this.banco.gravar(DOC[k], k === "dias" ? { versao: 1, inicio: this.inicio, dias: this.dias } : { versao: 1, vistos: this.vistos, feitas: this.feitas });
        this.sujo[k] = false;
      } catch (err) {
        this.log.warn(`Não consegui gravar o histórico (${k}): ${err.message}`);
      }
    }
  }

  _cuts() {
    const days = daysOf(this.options(), "historico_dias");
    if (days === Infinity) return;
    const cms = this.now() - days * DAY;
    const cutoff = toIsoDay(cms);
    for (const k of Object.keys(this.dias)) if (k < cutoff) {
      delete this.dias[k];
      this.sujo.dias = true;
    }
    if (this.feitas.length && this.feitas[0].em < cms) {
      this.feitas = this.feitas.filter((e) => e.em >= cms);
      this.sujo.itens = true;
    }
  }
}
