// Os calendários que o CronologIA acompanha e o índice do que há neles, que o Agora mostra.
import { forgottenRoutines } from "./forgotten.js";
import { parseKind, occurrenceKey, foldText, buildIndex, afterStuck, afterCopies, movedTo, addEvery, partOwner } from "./kinds.js";
import { medKey } from "../ai/medicine-info.js";
import { homeStock } from "./medicine-stock.js";
import { saysWhoDoes } from "./take-turns.js";
import { toIsoDay } from "../shared/dates.js";
import { DAY, F, startOfDay, msOf, hm, hashOf } from "./home-values.js";
import { houseDial } from "../shared/phone-codes.js";
import { waitDone } from "../data/series.js";

const BACK_DAYS = 200;
const calOf = (key) => key.slice(0, key.indexOf("|"));
const AHEAD_DAYS = 800;
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);

export const CalendarIndex = (Base) => class extends Base {
  /**
   * Looks for model events in every calendar (a few days back, two months ahead; With none known yet, the whole window the app reads, so a
   * manutenção far off is found).
   */
  async discover() {
    const first = !this.tracked.size;
    const from = addDays(new Date(), first ? -200 : -3).toISOString();
    const to = addDays(new Date(), first ? 800 : 60).toISOString();
    for (const [id, st] of this.calState()) {
      if (this.tracked.has(id) || !st || st.state === "unavailable") continue;
      try {
        const url = `${this.rest}/calendars/${id}?start=${encodeURIComponent(from)}&end=${encodeURIComponent(to)}`;
        const res = await fetch(url, { headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(30000) });
        if (!res.ok) continue;
        const list = await res.json();
        if (!(Array.isArray(list) ? list : []).some((e) => parseKind(e.description))) continue;
        if (this.store.data.app.de_antes === "ver") this.fromEarlier("tinha");
        this.noteCalendar(id);
      } catch {
        /* calendar offline: try again later */
      }
    }
  }

  /**
   * A instalação nova (o server.js guarda "ver") que acha num calendário eventos do app que não foram criados nela é a de uma casa que já usava o
   * app: "tinha", e o Agora oferece restaurar um backup. A primeira marcação, o Agora não, um Restaurar, um Importar ou o Começar do zero encerram
   * (null), e não volta mais.
   */
  fromEarlier(v) {
    this.store.setApp({ de_antes: v });
    if (this.onPrefs) this.onPrefs();
  }

  /** Antes de gravar um remédio, uma rotina, uma conta ou uma manutenção daqui: esta casa nova começou agora, não é uma de antes. */
  startedHere() {
    if (this.store.data.app.de_antes === "ver") this.fromEarlier(null);
  }

  /**
   * As contas e as «Só uma vez» por fazer há muito tempo (kinds.js, SURE_DAYS), anotadas enquanto ainda se sabe que ninguém as marcou. A que não apareceu só sai com a marca,
   * ou com o calendário dela lido inteiro: um calendário fora do ar não faz esquecer.
   */
  noteOpen(found) {
    const { abertas: before = {}, checks } = this.store.data;
    const stays = (key) => !checks[key] && !((this.tracked.get(calOf(key)) || {}).lido && this.longe.leu(calOf(key)));
    const now = { ...found };
    for (const key of Object.keys(before)) if (!found[key] && stays(key)) now[key] = 1;
    const list = (o) => Object.keys(o).sort().join("\n");
    if (list(now) === list(before)) return;
    this.store.data.abertas = now;
    this.store.save();
  }

  /** A model event was saved in this calendar: follow it from now on. */
  noteCalendar(id) {
    if (this.store.addKindCalendar(id)) this.log.info(`Modelos encontrados em ${id}`);
    if (!this.tracked.has(id)) this.track(id);
  }

  track(id) {
    const old = this.tracked.get(id);
    if (old && old.sub) old.sub.unsubscribe();
    if (old && old.poll) clearInterval(old.poll);
    const today = startOfDay(new Date());
    // lido: o calendário já veio do Home Assistant (a faxina dos anexos só olha os lidos)
    const t = { sub: null, poll: null, events: (old && old.events) || [], day: toIsoDay(today), lido: !!(old && old.lido) };
    this.tracked.set(id, t);
    const start = addDays(today, -BACK_DAYS).toISOString();
    const end = addDays(today, AHEAD_DAYS).toISOString();
    t.sub = this.ha.subscribe(
      { type: "calendar/event/subscribe", entity_id: id, start, end },
      (ev) => this.chegou(id, t, (ev && ev.events) || []),
      (err) => {
        // Older Home Assistant (no live subscription): read every 2 minutes.
        if (err && err.code === "unknown_command" && !t.poll) {
          const read = () => this.fetchRange(id, start, end).then((evs) => this.chegou(id, t, evs)).catch(() => {});
          read();
          t.poll = setInterval(read, 120000);
        } else if (!t.poll) t.refused = true; // o Home Assistant ainda abrindo as integrações, ou sem resposta: o tick tenta de novo
      },
    );
  }

  /**
   * Os eventos da janela de um calendário (t: como ele está no tracked). A lista muda já; na primeira leitura, espera até 8
   * segundos pelos de fora da janela, para a manutenção de longe não sumir e voltar.
   */
  chegou(id, t, events) {
    if (this.tracked.get(id) !== t) return null; // a leitura do dia de antes, que chegou depois da de hoje
    const before = t.events;
    t.events = events;
    if (this.store.data.trocas.length && this.ha.ready) this.trocas.finish(true); // o evento novo que faltava aparecer
    const today = new Date(msOf(t.day));
    const far = this.longe.chegou(id, { de: toIsoDay(addDays(today, -BACK_DAYS)), ate: toIsoDay(addDays(today, AHEAD_DAYS)), antes: before, eventos: events });
    if (t.lido) return this.changed();
    let clock;
    const tookLong = new Promise((r) => (clock = setTimeout(r, 8000)));
    return Promise.race([far, tookLong]).then(() => {
      clearTimeout(clock);
      t.lido = true;
      this.changed();
    });
  }

  /** Os eventos de um calendário que o app acompanha: os da janela e, de fora dela, as que esperam o Feito (data/far-events.js). */
  eventosDe(id) {
    const { events } = this.tracked.get(id) || { events: [] };
    const far = this.longe.eventos(id);
    if (!far.length) return events;
    const uids = new Set(far.filter((e) => waitDone(e)).map((e) => e.uid)); // o que muda de dia é um só; a conta velha de uma série não tira as outras
    return [...events.filter((e) => e.rrule || !uids.has(e.uid)), ...far];
  }

  /** O calendário já foi lido, ou não existe mais: o que não está na lista saiu mesmo. */
  leu(id) {
    const states = this.calState();
    return !!(this.tracked.get(id) || {}).lido || (states.size > 0 && !states.has(id));
  }

  /** leu, e o índice já foi refeito com ele: logo depois da primeira leitura, as manutenções dele ainda não estão no índice. */
  inIndex(id) {
    return this.leu(id) && (!(this.tracked.get(id) || {}).lido || this.indexed.has(id));
  }

  async fetchRange(id, start, end) {
    const url = `${this.rest}/calendars/${id}?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`;
    const res = await fetch(url, { headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(30000) });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const pick = (v) => (v && typeof v === "object" ? v.dateTime || v.date : v);
    return (await res.json()).map((e) => ({ ...e, start: pick(e.start), end: pick(e.end) }));
  }

  /**
   * Os do app que não se repetem, fora do que o backup lê (de `de` a `fim`): a manutenção de 2 em 2 anos, a vencida há mais de um. semResposta: o
   * calendário não respondeu por eles, e a lista pode não estar inteira.
   */
  async farthest(id, src, end, noResponse = () => {}) {
    if (!(await this.longe.ensures(id))) noResponse();
    return this.eventosDe(id).filter((e) => e.uid && !e.rrule && (msOf(e.start) < +src || msOf(e.start) >= +end) && parseKind(e.description));
  }

  /** After a change made through the app on a polled calendar. */
  refreshCalendar(id) {
    const t = this.tracked.get(id);
    if (t && t.poll) this.track(id);
  }

  /**
   * As séries dos outros horários de um remédio (cada horário é um evento: o mesmo nome e quem toma, no mesmo calendário). A receita de um serve a
   * todos (services/attachments.js), e fica com um deles quando o horário dela sai (data/swap-event.js).
   */
  otherTimes(key) {
    const cal = key.split("|")[0];
    const fromHere = new Map();
    for (const o of this.occurrences()) if (o.cal === cal && o.k.kind === "remedio") fromHere.set(`${o.cal}|${o.raw.uid || o.raw.summary}`, o);
    const target = fromHere.get(key);
    if (!target) return [];
    const isEqual = (o) => foldText(o.raw.summary) === foldText(target.raw.summary) && foldText(o.k.who || "") === foldText(target.k.who || "");
    return [...fromHere].filter(([c, o]) => c !== key && isEqual(o)).map(([c]) => c);
  }

  /** All model occurrences of the followed calendars. */
  *occurrences() {
    for (const cal of this.tracked.keys()) {
      for (const raw of this.eventosDe(cal)) {
        const k = parseKind(raw.description);
        if (!k || this.trocas.isSwapping(cal, raw)) continue;
        const waits = k.kind === "rotina" ? this.aparelhos.dias(raw) : null;
        if (waits) k.espera = waits;
        yield { cal, raw, k, key: occurrenceKey(cal, raw), start: msOf(raw.start), end: msOf(raw.end), allDay: /^\d{4}-\d{2}-\d{2}$/.test(raw.start) };
      }
    }
  }

  rebuild() {
    const now = Date.now();
    const { atraso: delay, meds: alertsOn, caregivers } = this.settings();
    const occs = [...this.occurrences()];
    const read = new Set([...this.tracked].filter(([, t]) => t.lido).map(([id]) => id));
    const out = buildIndex({ occurrences: occs, abertas: this.store.data.abertas, checks: this.store.data.checks, parts: this.store.data.parts || {}, turnos: this.turnos(occs, now), late: delay, alertsOn, features: (cal) => this.features(cal), reach: (n) => this.phonesOf(n).length > 0, now, away: this.store.data.app.away || null, feriados: this.store.data.app.feriados !== false, desde: this.store.data.uma_vez });
    // Alert buttons find their dose by a short hash (doses of yesterday, today and tomorrow).
    this.byHash.clear();
    const t0 = startOfDay(new Date(now)).getTime();
    for (const o of occs) {
      if (o.k.kind !== "remedio" || o.start < t0 - DAY || o.start >= t0 + 2 * DAY) continue;
      // E pela chave de antes, num aviso que já está no celular (era: data/series.js)
      for (const key of [o.key, ...((this.store.data.sent[o.key] || {}).era || [])]) this.byHash.set(hashOf(key), { key: o.key, summary: o.raw.summary, start: o.raw.start, k: o.k });
    }
    // As doses de ontem que ninguém tomou: o segundo aviso (e o Adiar) da dose das 23:30 chega depois da meia-noite, quando ela já saiu dos remédios
    // de hoje
    this.ontem = occs
      .filter((o) => o.k.kind === "remedio" && !o.allDay && o.start >= t0 - DAY && o.start < t0 && !this.store.data.checks[o.key])
      .map((o) => ({ key: o.key, summary: o.raw.summary || "", start: o.raw.start, who: o.k.who, dose: o.k.dose, alert: o.k.alert, alto: !!o.k.alto, time: hm(o.start) }));
    const people = this.peopleInfo(out.names);
    delete out.names;
    this.noteOpen(out.abertas);
    delete out.abertas;
    // As Mais puladas e as Esquecidas do fim de Mais › Rotinas (das marcas de 120 dias, que o índice não leva)
    out.esquecidas = forgottenRoutines({ occurrences: occs, checks: this.store.data.checks, away: this.store.data.app.away || null, now, feriados: this.store.data.app.feriados !== false, quemFaz: (cal, raw, k) => saysWhoDoes(out.vezes, cal, raw, k) });
    // Quanto resta de cada remédio; o Pôr na lista, só com o EconomIA que aceita pedidos daqui (integrations/shopping-list.js)
    const stock = homeStock({ estoque: this.store.data.estoque, occurrences: occs, checks: this.store.data.checks, chaveDe: medKey, now });
    const purchases = stock.length > 0 && !!this.compras && !!this.compras.info();
    if (purchases) {
      for (const e of stock) e.na_lista = this.compras.naLista(e.nome);
      this.compras.olha(stock.map((e) => e.nome));
    }
    this.contagem.sync(now); // O compromisso mudou de dia, ou passou
    this.malas.tidies(); // A viagem que passou
    // A manutenção pelos quilômetros: por qual das duas contas ela vence, até quantos e quantos faltam
    for (const m of out.maint) if (m.km) {
      this.carros.saw(m);
      const c = this.carros.conta(m, m);
      Object.assign(m, { limite: c.limite ?? null, falta: c.falta ?? null, por: c.por });
    }
    this.index = { ...out, nao_avisar: this.naoAvisar(), dial: houseDial(), ...(this.namesTables ? { names: this.namesTables() } : {}), carros: this.carros.indice(out.maint), estoque: stock, compras: purchases, avisar: this.agenda.indice(), sair: this.sair.indice(), etiquetas: this.etiquetas.indice(), aparelhos: this.aparelhos.indice(), preparos: this.preparos.indice(), contagens: this.contagem.indice(), folhas: this.como.indice(), malas: this.malas.indice(), tempo: this.tempo.indice(), pages: this.pages ? this.pages() : {}, ferias_sobras: this.sobras ? this.sobras(now) : [], diarista: this.diarista.indice(out, now), medidas: this.medidas.indice(now), people, caregivers, tracked: [...this.tracked.keys()], gerencia: this.gerencia.state, odisseia: this.odisseia.state, football: this.football ? this.football.index() : { on: false, jogos: [] }, ...(this.noites ? { sono: this.noites.index(this.trackerDevices ? people : [], new Date(now)) } : {}), score: this.scoreIndex(now), todos: this.todos && this.store.data.app.resolvia_on === true ? this.todos.index(now, this.store.data.app.todo_hidden || [], { undated: !!this.store.data.app.todo_undated, exclude: this.mirror ? this.mirror.uids() : null }) : { lists: [], items: [] }, mirror: this.mirror ? this.mirror.status() : null, correria: this.correria ? this.correria() : null, test: this.lastTest, vaccineCalendar: this.vaccineCalendar ? this.vaccineCalendar() : null, tables: this.tables ? this.tables() : [], feriados: this.feriados ? this.feriados() : {}, holidayRules: this.holidayRules ? this.holidayRules() : null, allergens: this.allergens ? this.allergens() : null };
    this.indexed = read;
    const json = JSON.stringify({ ...this.index, at: null, meds: this.index.meds.map((m) => ({ ...m, late_min: Math.floor(m.late_min / 5) })) });
    if (json !== this.indexJson) {
      this.indexJson = json;
      this.onChange(this.index);
    }
    this.preparos.agenda(); // Um compromisso mudou de dia, ou uma tarefa foi feita
    this.publishSensors().catch(() => {});
    this.healAfter(occs).catch((err) => this.log.warn(`Rotina: ${err.message}`));
    // (undo: a manutenção feita há pouco, que fica guardada no evento)
    if (this.store.data.app.de_antes && (this.undo.size || this.store.hasBrands())) this.fromEarlier(null);
  }

  /**
   * A routine that comes back N days after done, done here today or yesterday, whose event the calendar left on the day it was done (seen on a
   * Google calendar): a copy that is also on its next date stays and this one leaves; with no copy, this one goes to its next date. Once per event
   * and day, and not right after a move of this app (the calendar may still be showing the change).
   */
  async healAfter(occs) {
    if (this.quieto || this.trocas.pendente || this.healing || Date.now() - (this.lastMove || 0) < 30000) return;
    const today = new Date();
    const recent = [toIsoDay(today), toIsoDay(addDays(today, -1))];
    const done = Object.values(this.store.data.checks).filter((v) => v && v.moved && v.kind !== "manutencao" && !v.skipped && recent.includes(v.moved.day));
    if (!done.length) return;
    const copies = afterCopies(occs);
    this.healed = this.healed || new Set();
    this.healing = true;
    try {
      for (const o of occs) {
        const day = afterStuck(o.raw, o.k);
        if (!day || !recent.includes(day)) continue;
        if (!done.some((v) => v.moved.cal === o.cal && v.moved.day === day && (v.moved.uid === o.raw.uid || v.moved.summary === o.raw.summary))) continue;
        // (a copy leaves once per event; a move is tried once per routine and day, whatever comes of it)
        const copy = copies.has(o.raw);
        const tried = copy ? `${o.cal}|${o.raw.uid}|${day}` : `${o.cal}|name:${foldText(o.raw.summary || "")}|${partOwner(o.cal, o.raw, o.k).quem}|${day}`;
        if (this.healed.has(tried)) continue;
        this.healed.add(tried);
        const feat = this.features(o.cal);
        if (copy) {
          if (!(feat & F.DELETE)) continue;
          await this.ha.send({ type: "calendar/event/delete", entity_id: o.cal, uid: o.raw.uid });
          this.log.info(`Rotina: a cópia de ${o.raw.summary} que ficou em ${day} saiu do calendário`);
        } else {
          const event = movedTo(o.raw, addEvery(new Date(`${day}T00:00:00`), o.k.after), o.raw.description || "");
          if (!(feat & F.UPDATE) && !(feat & F.CREATE && feat & F.DELETE)) continue;
          await this.moveRaw(o.cal, o.raw, event);
          this.log.info(`Rotina: ${o.raw.summary} ficou em ${day}; foi para ${event.start.slice(0, 10)}`);
        }
        this.refreshCalendar(o.cal);
      }
    } finally {
      this.healing = false;
    }
  }

  findOccurrence(key) {
    key = this.trocas.chave(key);
    for (const o of this.occurrences()) if (o.key === key) return o;
    // A Desfazer that had to create the event again (Google): Refazer still comes with the key of before
    const m = this.voltaram.get(key);
    const raw = m && Date.now() - m.at < 10 * 60000 && this.movedRaw(m);
    return raw ? this.findOccurrence(occurrenceKey(m.cal, raw)) : null;
  }

  findRaw(cal, uid) {
    const now = this.trocas.atual(cal, uid);
    return this.eventosDe(now.cal).find((e) => e.uid === now.uid);
  }

  /** O dia rid de uma série (sem ele, o evento), como o calendário o tem agora. */
  insteadOf(cal, uid, rid = "") {
    const now = this.trocas.atual(cal, uid, rid);
    const dele = this.eventosDe(now.cal).filter((e) => e.uid === now.uid);
    return dele.find((e) => (e.recurrence_id || "") === (now.rid || "")) || (rid ? undefined : dele[0]);
  }
};
