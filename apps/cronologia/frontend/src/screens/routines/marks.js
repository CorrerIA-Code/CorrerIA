// Feito, pular, deixar para amanhã, desfazer e pagar; e de quem é cada item do índice da casa. Mixed into <cronologia-app>.
import { addEvery, foldText, afterStuck, oneMoreTime, whereOf, parseKind } from "../../../../rootfs/app/services/kinds.js";
import { saysWho, currentId, timeOfDay } from "../../../../rootfs/app/services/take-turns.js";
import { toEvent } from "../../core/events.js";
import { plural, clip, ymd, fromYmd, startOfDay, addDays, dayLabel, failedMsg } from "../../helpers/util.js";
import { calLabel } from "../family/calendar-owners.js";
import { KIND_UI, payTxt, ring, nowAttention, isShowOnly } from "./labels.js";

export const MarksMixin = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ data

    _ix() {
      return this._home || { meds: [], routines: [], bills: [], maint: [], checks: {}, people: [], caregivers: [], gerencia: { ligado: false, contas: [] } };
    }

    /**
     * Quantos itens no Agora precisam de atenção (badge vermelho na barra lateral e na barra de baixo). O cartão que a pessoa escondeu na Ordem dos
     * cartões não conta.
     */
    _nowAttention() {
      const ix = this._ix();
      const outside = this._nowHidden ? this._nowHidden() : new Set();
      const src = (card, list) => (outside.has(card) ? [] : list || []);
      return nowAttention({
        meds: src("meds", ix.meds),
        acabando: src("meds", this._runningOut ? this._runningOut() : []),
        bills: src("bills", this._billsList()),
        routines: src("home", ix.routines),
        maint: src("home", ix.maint),
        vacinas: src("vacinas", this._vacPending ? this._vacPending() : []),
        documentos: src("documentos", this._docPending ? this._docPending() : []),
        preparos: src("preparos", this._prepOrphans ? this._prepOrphans() : []),
        away: !!(this._awayNow && this._awayNow()),
        now: new Date(this._now),
      });
    }

    /**
     * A routine that comes back N days after done whose event stayed on a day it was already done (its "Feito em" says so; the calendar did not move
     * it): the day done, or "". Shown as done there, as on Agora.
     */
    _afterDoneOn(e) {
      return e && e.kind && e.raw && e.raw.start ? afterStuck(e.raw, e.kind) : "";
    }

    /**
     * A routine that comes back N days after done, done (or skipped) here, whose event the calendar still shows where it was, unchanged (the same
     * start, its "Feito em" without the day: the calendar of Home Assistant takes a while to show the move). The copy of _movedDoneEvents shows it
     * done on the day it was done; this one leaves, so the list has it once, done.
     */
    _movedStale(e) {
      const k = e && e.kind;
      if (!k || k.kind !== "rotina" || !k.after || e.rrule || !e.raw || !e.raw.start || this._afterDoneOn(e)) return false;
      // With that day in its "Feito em", the calendar did show the move (done early, it is on the same date again); and the one of the same name of
      // another person is not it
      return Object.values(this._ix().checks || {}).some((c) => {
        const m = c && c.kind !== "manutencao" && c.moved;
        if (!m || m.cal !== e.cal || m.start !== e.raw.start || (k.history || []).includes(m.day)) return false;
        return m.uid === e.uid || (!!m.recreated && m.summary === e.summary && (m.who === undefined || m.who === (k.who || "")) && (m.onde === undefined || m.onde === whereOf(k)));
      });
    }

    /** The line of Agora of a routine that comes back N days after done: by its event, or by its name and person (e os cômodos e equipamentos). */
    _itsRow(e, ok = () => true) {
      const rs = (this._ix().routines || []).filter((x) => x.after && x.cal === e.cal && ok(x));
      const k = e.kind || {};
      return (e.uid && rs.find((x) => x.uid === e.uid)) || rs.find((x) => x.summary === e.summary && (x.reveza ? "" : x.who || "") === (k.who || "") && whereOf(parseKind(x.description) || {}) === whereOf(k)) || null;
    }

    /** That routine's Feito: today's (and its key, for Desfazer), or the day of its history; null for any other. */
    _afterDone(e) {
      const day = this._afterDoneOn(e);
      if (!day) return null;
      const r = this._itsRow(e, (x) => x.done);
      return r ? { chk: r.done, key: r.key } : { chk: { at: null, by: "", day }, key: null };
    }

    /** Quem faz, numa linha da agenda: a pessoa ou, na rotina que reveza, «vez de Davi» no dia dela (a feita, de quem era). */
    _whoOf(e) {
      const k = e.kind || {};
      if (!k.reveza || k.who) return saysWho(k);
      const c = this._checkOf(e);
      const done = !!c && !c.skipped && !c.part;
      return saysWho({ who: done ? (c.vez || {}).nome : timeOfDay((this._ix().vezes || {})[currentId(e.cal, e)], ymd(e.start)), reveza: k.reveza });
    }

    /**
     * Feito em parte, in the calendar: what was done of a routine so far ({done, points, by}), from Agora's list. One that comes back N days after
     * done is one event that moves: by its name in its calendar, so the day it went to (the rest) shows it too.
     */
    _partOfEvent(e) {
      const k = e && e.kind;
      if (!k || k.kind !== "rotina") return null;
      if (e.movedDone) return (e.movedDone.item && e.movedDone.item.part) || null;
      const r = (this._ix().routines || []).find((x) => x.key === e.key) || (k.after && !e.rrule ? this._itsRow(e) : null);
      return (r && r.part) || null;
    }

    _checkOf(e) {
      // The day a routine stuck on the day it was done is due again: as Agora has it (to do, or done today)
      if (e.afterDue) {
        const r = this._itsRow(e);
        return (r && r.done) || null;
      }
      if (e.gerencia) return e.gerencia.pago ? { at: null, by: "" } : null;
      if (isShowOnly(e)) return null;
      if (e.todo) return e.todo.done ? { at: null, by: "" } : null;
      const c = this._ix().checks[e.key];
      const k = typeof e.kind === "string" ? e : e.kind; // (a line of the catalog says it on itself)
      // A routine that comes back N days after done, on the same date again (done early): the mark is of the other time
      const another = c && c.moved && k && k.after && !e.rrule && !this._afterDoneOn(e) && (oneMoreTime(c, this._now) || (k.history || []).includes(c.moved.day));
      if (c && !another) return c;
      const a = this._afterDone(e);
      return a ? a.chk : null;
    }

    /**
     * Quem cuida (Mais › Avisos) has someone with a phone. The apps look at the person, never at a device: the
     * phones are the ones tied to each person in Home Assistant.
     */
    _careOn() {
      const people = this._ix().people || [];
      const care = (this._app("alerts", null) || {}).caregivers || [];
      return care.some((n) => people.some((p) => p.phone && foldText(p.name) === foldText(n)));
    }

    /** Whose phone gets the alerts of this person: theirs, or the person chosen for one without a phone. */
    _phoneOwner(name) {
      const p = (this._ix().people || []).find((x) => foldText(x.name) === foldText(name));
      return p && p.reach ? (p.phone ? p.name : p.care) : "";
    }

    /** The GerencIA bills as all-day events, for the calendar screens. */
    _gerenciaEvents(start, end) {
      const g = this._home && this._home.gerencia;
      if (!g || !g.ligado || this._app("gerencia_hidden", false)) return [];
      // A conta ainda não paga, com o dia em que vou pagar (o _payOn: hoje ou depois), fica nesse dia, não no vencimento
      const today = ymd(startOfDay(new Date(this._now)));
      const planData = JSON.stringify(this._app("pagar_em", {}) || {});
      if (!this._gEvCache || this._gEvCache.g !== g || this._gEvCache.plano !== planData || this._gEvCache.hoje !== today) {
        this._gEvCache = {
          g,
          plano: planData,
          hoje: today,
          list: (g.contas || []).map((c) => {
            const s = fromYmd((!c.pago && this._payOn(c.id, today)) || c.vencimento);
            return { key: `gerencia|${c.id}`, cal: "gerencia", uid: null, rid: null, rrule: null, summary: c.descricao, description: "", location: "", allDay: true, start: s, end: addDays(s, 1), raw: {}, kind: { kind: "conta", value: c.valor }, gerencia: c };
          }),
        };
      }
      return this._gEvCache.list.filter((e) => e.start < end && e.end > start);
    }

    /** What comes out on the OdisseIA (an episode, a film, a game), as all-day events, only to read. */
    _odisseiaEvents(start, end) {
      const o = this._home && this._home.odisseia;
      if (!o || !o.ligado) return [];
      if (!this._oEvCache || this._oEvCache.o !== o) {
        this._oEvCache = {
          o,
          list: (o.saem || []).map((x) => {
            const s = fromYmd(x.dia);
            return { key: `odisseia|${x.id}|${x.dia}`, cal: "odisseia", uid: null, rid: null, rrule: null, summary: x.titulo, description: "", location: "", allDay: true, start: s, end: addDays(s, 1), raw: {}, odisseia: x };
          }),
        };
      }
      return this._oEvCache.list.filter((e) => e.start < end && e.end > start);
    }

    /** Os jogos do time (integrations/football.js), só para ver: com hora, duas horas; sem horário certo ou adiado, no dia todo. */
    _footballEvents(start, end) {
      const f = this._home && this._home.football;
      if (!f || !f.on) return [];
      if (!this._footballCache || this._footballCache.f !== f) {
        this._footballCache = {
          f,
          list: f.jogos.map((m) => {
            const s = m.hora ? new Date(m.quando) : startOfDay(new Date(m.quando));
            const summary = m.placar ? `${m.casa} ${m.placar[0]} x ${m.placar[1]} ${m.fora}` : `${m.casa} x ${m.fora}`;
            return { key: `football|${m.id}`, cal: "football", uid: null, rid: null, rrule: null, summary, description: "", location: "", allDay: !m.hora, start: s, end: m.hora ? new Date(m.quando + 7200000) : addDays(s, 1), raw: {}, football: m };
          }),
        };
      }
      return this._footballCache.list.filter((e) => e.start < end && e.end > start);
    }

    /**
     * Routines that come back N days after being done: Feito moves the event to its next date, so the day it was done would lose it. The calendar
     * keeps each one there, done (from the check, which has the day, the name and the time it had); a skipped one, on the day it was due. One done
     * late shows done on the day it was due too, whose list had it to do; before, it only left that day.
     */
    _movedDoneEvents(start, end) {
      const ix = this._ix();
      const today = ymd(new Date(this._now));
      const out = [];
      for (const [key, c] of Object.entries(ix.checks || {})) {
        const m = c && c.kind !== "manutencao" && c.moved;
        if (!m || !m.day) continue;
        // Done in part, and more of it on that same day: one line, the last one
        if (c.part && Object.values(ix.checks).some((x) => (x.part || x.parts) && x.moved && x.moved.cal === m.cal && x.moved.summary === m.summary && (x.moved.uid === m.uid || (m.recreated && x.moved.who === m.who && x.moved.onde === m.onde)) && x.moved.day === m.day && Date.parse(x.at) > Date.parse(c.at))) continue;
        const due = m.due || (m.start ? (/T/.test(m.start) ? ymd(new Date(m.start)) : String(m.start).slice(0, 10)) : m.day);
        // Pular: on the day it was due (skipped from yesterday to today, today has it to do, once); so does a copy left behind
        const days = c.skipped || m.copy ? [due] : !c.part && due < m.day ? [due, m.day] : [m.day];
        const r = m.day === today ? (ix.routines || []).find((x) => x.key === key) : null;
        const summary = (r && r.summary) || m.summary;
        if (!summary) continue;
        for (const day of days) {
          const d = fromYmd(day);
          if (!(d < end && addDays(d, 1) > start)) continue;
          let s = d;
          let e = addDays(d, 1);
          let allDay = true;
          if (/T/.test(m.start || "")) {
            const os = new Date(m.start);
            const oe = new Date(m.end || m.start);
            s = new Date(d.getFullYear(), d.getMonth(), d.getDate(), os.getHours(), os.getMinutes());
            e = new Date(s.getTime() + Math.max(15 * 60000, oe - os || 0));
            allDay = false;
          }
          out.push({ key, cal: m.cal, uid: null, rid: null, rrule: null, summary, description: "", location: "", allDay, start: s, end: e, raw: {}, kind: { kind: "rotina", points: (r && r.points) || 0, who: (r && r.who) || m.who || "", ...(r && r.reveza ? { reveza: r.reveza } : {}) }, movedDone: { item: r, by: c.by || "", day: c.skipped ? day : m.day, ...(m.onde === undefined ? {} : { onde: m.onde }) } });
        }
      }
      return out;
    }

    /**
     * A routine that comes back N days after done whose event stayed on the day it was done (the calendar did not move it, 1.86.0) is due N days
     * after that day: Agora counts it from there ("venceu ontem"), so the calendar shows it on that day too, to do (the event keeps showing it done
     * on the day it was done). byQuery(from, to): the events.
     */
    _afterDueEvents(start, end, byQuery) {
      return byQuery(addDays(start, -62), end).map((e) => this._onDueDay(e)).filter((e) => e && startOfDay(e.start) < end && addDays(startOfDay(e.start), 1) > start);
    }

    /** That event on the day it is due again; null for any other. */
    _onDueDay(e) {
      const doneOn = this._afterDoneOn(e);
      if (!doneOn) return null;
      const due = startOfDay(addEvery(fromYmd(doneOn), e.kind.after));
      const s = e.allDay ? due : new Date(due.getFullYear(), due.getMonth(), due.getDate(), e.start.getHours(), e.start.getMinutes());
      return { ...e, start: s, end: e.allDay ? addDays(due, 1) : new Date(s.getTime() + Math.max(0, e.end - e.start)), afterDue: true };
    }

    /** Bills of the Agora panel: GerencIA ones and the #conta events, late first. The late ones with the same name are one row, the oldest: more, how many others; total, all of them. */
    _billsList() {
      const ix = this._ix();
      const today = startOfDay(new Date(this._now));
      const t = ymd(today);
      const lim = ymd(addDays(today, 8));
      const back = ymd(addDays(today, -1));
      const out = [];
      const lateByName = new Map();
      for (const c of (ix.gerencia && ix.gerencia.contas) || []) {
        const open = !c.pago;
        const paidHere = this._paidNow && this._paidNow.has(c.id);
        if (open ? !(c.atrasada || c.vencimento <= lim) : !paidHere && !(c.vencimento >= back && c.vencimento <= lim)) continue;
        // O dia em que vou pagar (o Hoje e o Amanhã da ficha), só o de hoje em diante
        const plan = open ? this._payOn(c.id, t) : null;
        const overdue = open && (c.atrasada || c.vencimento < t);
        const older = overdue && lateByName.get(c.descricao);
        if (older) {
          older.more = (older.more || 0) + 1;
          older.total = (older.total ?? older.value ?? 0) + (c.valor || 0);
          continue;
        }
        out.push({ id: c.id, source: "gerencia", title: c.descricao, value: c.valor, due: c.vencimento, paid: !!c.pago, busy: !!(this._paying && this._paying.has(c.id)), overdue, sub: c.tipo === "fatura" ? plural(c.itens || 0, "compra", "compras") : c.categoria || "", ...(plan ? { plan } : {}), c });
        if (overdue) lateByName.set(c.descricao, out.at(-1));
      }
      for (const b of ix.bills || []) {
        const cal = this._cal(b.cal);
        out.push({ id: b.key, source: "cal", title: b.summary, value: b.value, due: b.due, paid: !!b.paid, overdue: b.overdue, sub: cal ? calLabel(this, cal) : "", item: b });
      }
      return out.sort((a, b) => Number(a.paid) - Number(b.paid) || a.due.localeCompare(b.due) || a.title.localeCompare(b.title, "pt-BR"));
    }

    /** O dia em que vou pagar a conta do GerencIA (hoje ou depois; o de antes já passou). */
    _payOn(id, today = ymd(startOfDay(new Date(this._now)))) {
      const day = (this._app("pagar_em", {}) || {})[id];
      return day && day >= today ? day : null;
    }

    /**
     * Guarda o dia aqui (o vencimento no GerencIA fica); o mesmo de novo tira. Os dias que já passaram saem junto. Dia («2026-12-30»), também o
     * escolhido no Outro dia.
     */
    async _payWhen(b, day) {
      const now = new Date(this._now);
      const today = ymd(startOfDay(now));
      const before = this._app("pagar_em", {}) || {};
      const mapData = Object.fromEntries(Object.entries(before).filter(([, d]) => d >= today));
      const was = mapData[b.id] || null;
      if (was !== day) mapData[b.id] = day;
      else delete mapData[b.id];
      if ((await this._saveAppPrefs({ pagar_em: Object.keys(mapData).length ? mapData : null })) === false) return;
      this._showToast(`${clip(b.title || "", 26)}: ${payTxt(mapData[b.id], now) || "sem dia para pagar"}`, {
        label: "Desfazer",
        run: () => {
          const src = { ...(this._app("pagar_em", {}) || {}) };
          if (was) src[b.id] = was;
          else delete src[b.id];
          return this._saveAppPrefs({ pagar_em: Object.keys(src).length ? src : null });
        },
      });
    }

    _eventOfItem(it) {
      return toEvent(it.cal, { start: it.start, end: it.end, summary: it.summary, description: it.description, location: it.location, uid: it.uid, recurrence_id: it.rid, rrule: it.rrule });
    }

    _openIndexItem(it) {
      const e = this._eventOfItem(it);
      // To do on Agora, though the calendar left it on the day it was done: on the day it is due, with the Feito
      this._openEvent((it.done === null && this._onDueDay(e)) || e);
    }

    // ------------------------------------------------------------ actions

    async _check(it, kind) {
      if (kind === "remedio") this._medsHold = true;
      try {
        const r = await this.api.setCheck(it.key, true, kind);
        const key = (r && r.key) || it.key; // A tela podia estar com o dia de antes
        this._haptic("success");
        const ui = KIND_UI[kind];
        this._showToast(`${clip(it.summary, 26)}: ${ui.done}`, { label: "Desfazer", run: () => this.api.setCheck(key, false, kind).catch((err) => this._showToast(err.message)) });
        // Depois do Paguei, anexar o comprovante? (dá para pular)
        if (kind === "conta" && this._requestReceipt) this._requestReceipt(it);
      } catch (err) {
        this._showToast(failedMsg("Não consegui marcar", err));
      }
    }

    /** Pular: not done this time; it leaves the list (or goes to its next date), with no points. */
    async _skip(it, kind = "rotina") {
      try {
        const r = await this.api.skipCheck(it.key);
        this._haptic("light");
        const next = r && r.next ? dayLabel(fromYmd(r.next), new Date(this._now), { long: false, cap: false }) : "";
        this._showToast(`${clip(it.summary, 24)}: ${kind === "remedio" ? "pulado" : "pulada"}${next ? `, volta ${next}` : ""}`, { label: "Desfazer", run: () => this.api.setCheck(it.key, false, kind).catch(() => {}) });
      } catch (err) {
        this._showToast(failedMsg("Não consegui", err));
      }
    }

    /** Amanhã: this time goes to tomorrow, not done, no points; Desfazer puts it back. */
    async _toTomorrow(e, today = false) {
      if (this._sheet) await this._closeSheet();
      try {
        // Fazer hoje numa que a agenda repete leva só esta vez (o rid); O Amanhã também
        const { rid } = e; // Também na que já foi mudada de dia (o rid sem a regra)
        const r = await (rid ? this.api.toTomorrow(e.cal, e.uid, today, rid) : today ? this.api.toTomorrow(e.cal, e.uid, true) : this.api.toTomorrow(e.cal, e.uid));
        this._haptic("light");
        this._showToast(`${clip(e.summary, 24)}: fica para ${today ? "hoje" : "amanhã"}`, r && r.undo ? { label: "Desfazer", run: () => this.api.maintUndo(e.cal, e.uid).catch((err) => this._showToast(err.message)) } : null);
      } catch (err) {
        this._showToast(failedMsg("Não consegui", err));
      }
    }

    /** Outra vez da mesma série (o cal, o uid, outro rid) cai no dia d: levar esta vez para lá daria duas. */
    _seriesOnDay(e, d) {
      const day = ymd(d);
      return this._store.query(startOfDay(d), addDays(startOfDay(d), 1)).some((x) => x.cal === e.cal && x.uid === e.uid && x.rid !== e.rid && ymd(x.start) === day);
    }

    async _undoCheck(it, kind) {
      const c = (this._ix().checks || {})[it.key] || {};
      try {
        await this.api.setCheck(it.key, false, kind);
        this._haptic("light");
        // Refazer puts back what it was: Pular, the part, or done by the same person
        const redoes = () => (c.skipped ? this.api.skipCheck(it.key) : c.part ? this.api.checkPart(it.key, c.part.frac, c.by) : c.by ? this.api.setCheck(it.key, true, kind, c.by, c.frac) : this.api.setCheck(it.key, true, kind));
        this._showToast(`${clip(it.summary, 26)}: desmarcado`, { label: "Refazer", run: () => redoes().catch(() => {}) });
      } catch (err) {
        this._showToast(failedMsg("Não consegui", err));
      }
    }

    /** dia: a conta do GerencIA foi paga num dia que já passou; sem ele, hoje. O segundo toque, antes da resposta, espera pelo primeiro. */
    async _pay(b, day = "") {
      if (b.source === "cal") return this._check(b.item, "conta");
      const paying = this._paying || (this._paying = new Map());
      if (!paying.has(b.id)) {
        paying.set(b.id, this._payInGerencia(b, day).finally(() => {
          paying.delete(b.id);
          this.requestUpdate();
        }));
        this.requestUpdate();
      }
      return paying.get(b.id);
    }

    async _payInGerencia(b, day) {
      try {
        await (day ? this.api.payBill(b.id, 0, day) : this.api.payBill(b.id));
        (this._paidNow || (this._paidNow = new Set())).add(b.id);
        this._haptic("success");
        const when = day ? dayLabel(fromYmd(day), new Date(this._now), { long: false, cap: false }) : "no GerencIA";
        this._showToast(`${clip(b.title, 26)}: paga ${when}`, { label: "Desfazer", run: () => this.api.unpayBill(b.id).catch((err) => this._showToast(err.message)) });
      } catch (err) {
        this._showToast(failedMsg("O GerencIA não deu baixa", err));
      }
    }

    async _unpay(b) {
      if (b.source === "cal") return this._undoCheck(b.item, "conta");
      try {
        await this.api.unpayBill(b.id);
        this._showToast(`${clip(b.title, 26)}: volta para a pagar`);
      } catch (err) {
        this._showToast(failedMsg("Não consegui", err));
      }
    }

    async _testAlert(person, mine = false) {
      try {
        await this.api.testAlert(person);
        this._showToast(`Aviso de teste enviado para ${mine ? "o seu celular" : `o celular de ${this._phoneOwner(person) || person}`}. Toque em Tomei no aviso para conferir o botão.`);
      } catch (err) {
        this._showToast(failedMsg("Não consegui enviar o aviso", err));
      }
    }

    _goAlerts() {
      this._go("/mais/avisos").then(() =>
        this.updateComplete.then(() => {
          const el = this.renderRoot.querySelector("#avisos");
          if (el) el.scrollIntoView({ block: "start" });
        }),
      );
    }

    // ------------------------------------------------------------ small pieces

    /** Progress ring (0..1). */
    _ring(p, tone, label = null, inner = null) {
      return ring(p, tone, label, inner);
    }
  };
