// Os calendários e os eventos: quais aparecem, a cor, o nome, de quem é e as preferências. Mixed into <cronologia-app>.
import { colorOfDay } from "../shared/look.js";
import { parentHass } from "../api/api.js";
import { personCalendar, whereOf, waitDevice } from "../../../rootfs/app/services/kinds.js";
import { calendarOrder } from "../../../rootfs/app/helpers/colors.js";
import { TODO_COLOR } from "../screens/routines/tasks.js";
import { isShowOnly } from "../screens/routines/labels.js";
import { calLabel, onCal } from "../screens/family/calendar-owners.js";
import { PALETTE, colorById, nearestColor, autoColor, ymd, startOfDay, failedMsg } from "../helpers/util.js";
import { holiday } from "./keys.js";
import { platform, platformIcon } from "../../../rootfs/app/helpers/calendar-services.js";

const F = { CREATE: 1, DELETE: 2, UPDATE: 4 };
const has = (features, bit) => (Number(features) & bit) === bit;

// the name and the icon of the group: tables/calendar-services.json
const platformOf = (pl) => ({ label: platform(pl), icon: platformIcon(pl) });

export const CalendarsCore = (Base) => class extends Base {
  _onCalendar(ev) {
    const states = { ...this._states };
    const known = ev.entity_id in states;
    if (ev.new_state) states[ev.entity_id] = ev.new_state;
    else delete states[ev.entity_id];
    this._states = states;
    if (!known || !ev.new_state) {
      this.api
        .registry()
        .then((r) => {
          this._entities = r.entities || {};
          this._devices = r.devices || {};
          this.requestUpdate();
        })
        .catch(() => {});
    }
    this._syncStore();
    this.requestUpdate();
  }

  _setPrefs(prefs) {
    if (!prefs) return;
    this._prefs = { calendars: prefs.calendars || {}, app: prefs.app || {} };
    this._syncStore();
    this.requestUpdate();
  }

  _syncStore() {
    if (this._store) this._store.setCalendars(this._cals().filter((c) => !c.hidden).map((c) => c.id));
  }

  _app(key, fallback) {
    const v = this._prefs.app ? this._prefs.app[key] : undefined;
    return v === undefined ? fallback : v;
  }

  _accent() {
    if (this._accentDaily()) return colorOfDay(PALETTE, new Date(this._now || Date.now()));
    return nearestColor(this._app("accent", "turquesa")) || colorById("turquesa");
  }

  /** Every calendar entity with its look and what it allows. */
  _cals() {
    if (this._calsCache && this._calsCache.states === this._states && this._calsCache.prefs === this._prefs && this._calsCache.entities === this._entities) return this._calsCache.list;
    const rows = Object.keys(this._states).map((id) => {
      const st = this._states[id];
      const reg = this._entities[id] || {};
      const dev = reg.device_id ? this._devices[reg.device_id] : null;
      const plat = platformOf(reg.platform);
      const orig = (st.attributes && st.attributes.friendly_name) || id;
      return { id, st, reg, dev, plat, orig };
    });
    const list = calendarOrder(rows.map((r) => ({ ...r, grupo: r.plat.label }))).map(({ id, st, reg, dev, plat, orig }, i) => {
      const p = (this._prefs.calendars || {})[id] || {};
      const features = Number(st.attributes && st.attributes.supported_features) || 0;
      return {
        id,
        name: p.name || orig,
        origName: orig,
        group: plat.label,
        icon: plat.icon,
        device: dev ? dev.name_by_user || dev.name : null,
        color: nearestColor(p.color) || autoColor(i),
        colorId: p.color || null,
        hidden: !!p.hidden,
        avisa: p.avisa, // já avisa no celular por outro aplicativo; undefined: ninguém respondeu
        features,
        canCreate: has(features, F.CREATE),
        canUpdate: has(features, F.UPDATE),
        canDelete: has(features, F.DELETE),
        unavailable: st.state === "unavailable",
      };
    });
    this._calsCache = { states: this._states, prefs: this._prefs, entities: this._entities, list };
    return list;
  }

  _cal(id) {
    return this._cals().find((c) => c.id === id);
  }

  _visible() {
    return this._cals().filter((c) => !c.hidden);
  }

  _writable() {
    return this._cals().filter((c) => c.canCreate && !c.unavailable);
  }

  /**
   * The people with a calendar (chosen in Mais › Avisos › Pessoas e pets, or the one with the name), among cals (the writable ones): [{name, cal,
   * auto}], one per calendar. A new appointment is of someone: De quem.
   */
  _peopleCals(cals = this._writable()) {
    const prefs = this._app("people", null) || {};
    const list = cals.map((c) => ({ id: c.id, name: c.name }));
    const out = [];
    for (const p of (this._ix && this._ix().people) || []) {
      if (p.pet) continue;
      const pc = personCalendar(p.name, prefs, list);
      if (pc && !out.some((x) => x.cal === pc.id)) out.push({ name: p.name, cal: pc.id, auto: pc.auto });
    }
    return out;
  }

  /** O dono de cada calendário (o mesmo do De quem), Map id → nome, guardado por render (`_donosMemo`, zerado no começo do render). */
  _calOwners() {
    if (!this._donosMemo) this._donosMemo = new Map(this._peopleCals().map((x) => [x.cal, x.name]));
    return this._donosMemo;
  }

  /** O nome da pessoa do calendário ou, sem dono, o nome dele (calendar-owners.js). */
  _calLabel(c) {
    return calLabel(this, c);
  }

  _onCal(cal, n = 24, prep = "em") {
    return onCal(this, cal, n, prep);
  }

  _defaultCal() {
    const w = this._writable();
    const pref = this._app("default_calendar", null);
    // sem Calendário padrão escolhido: primeiro um que deixa editar e apagar depois (local, Outlook com edição), depois
    // um que deixa apagar (Google), e só então um que só cria (CalDAV), mesmo que venha antes em ordem alfabética
    const vis = w.filter((c) => !c.hidden);
    const best = vis.find((c) => c.canUpdate && c.canDelete) || vis.find((c) => c.canDelete) || vis[0];
    return (w.find((c) => c.id === pref) || best || w[0] || {}).id || null;
  }

  /** Events of the visible calendars overlapping [start, end) (loads them if needed). */
  _events(start, end) {
    this._store.ensure(start, end);
    let list = this._store.query(start, end);
    // Modo férias: the routines and the maintenance of the days away are not there (the medicines are)
    const away = this._away();
    if (away) list = [...list.filter((e) => !(e.kind && (e.kind.kind === "rotina" || e.kind.kind === "manutencao") && this._awayDay(e.start))), ...this._awayBack(away, start, end)];
    // A routine done here whose event the calendar still shows where it was, unchanged: the copy below shows it done 1.220.1: nor a copy the
    // calendar left behind (the routine is already ahead, in another event), as on Agora
    const backups = new Set(this._ix().copias || []);
    list = list.filter((e) => !this._movedStale(e) && !(backups.has(e.key) && !this._afterDoneOn(e)));
    // a routine done that day whose event stayed there (the calendar did not move it): the event shows it, no copy
    const stuck = list.filter((e) => this._afterDoneOn(e) === ymd(e.start));
    const moved = this._movedDoneEvents(start, end).filter((e) => !stuck.some((s) => s.cal === e.cal && s.summary === e.summary && ymd(s.start) === ymd(e.start) && (!e.kind.who || !!e.kind.reveza || e.kind.who === (s.kind.who || "")) && (e.movedDone.onde === undefined || e.movedDone.onde === whereOf(s.kind))));
    // And on the day it is due again (Agora's "venceu ontem"), to do 1.101.0: from the window this range already has (it holds BACK_DAYS before it),
    // never a window of its own
    const due = this._afterDueEvents(start, end, (a, b) => this._store.query(a, b).filter((e) => !backups.has(e.key))).filter((e) => !moved.some((m) => m.key === e.key && ymd(m.start) === ymd(e.start)));
    const bills = [...this._gerenciaEvents(start, end), ...this._odisseiaEvents(start, end), ...this._footballEvents(start, end), ...this._todoEvents(start, end), ...moved, ...due];
    return bills.length ? [...list, ...bills].sort((a, b) => a.start - b.start || Number(b.allDay) - Number(a.allDay) || a.summary.localeCompare(b.summary, "pt-BR")) : list;
  }

  /**
   * A chave ou a escolha que a pessoa acabou de tocar. O navegador muda a posição dela na hora, e o que o app tem só muda quando salva: a que não
   * salvou ficava ligada na tela e desligada de verdade. Quem salva pega o _puts() antes de esperar e, se não deu, a põe de volta.
   */
  _touches(e) {
    const el = e.target;
    this._touched = el;
    setTimeout(() => this._touched === el && (this._touched = null), 0);
  }

  _puts() {
    const el = this._touched;
    this._touched = null;
    if (el && el.type === "checkbox") {
      const on = el.checked;
      return () => el.checked === on && (el.checked = !on);
    }
    if (el && el.localName === "select") {
      const chosen = el.value;
      return () => el.value === chosen && (el.value = ([...el.options].find((o) => o.defaultSelected) || el.options[0]).value);
    }
    return () => {};
  }

  async _saveCalPrefs(id, changes) {
    const putsBack = this._puts();
    try {
      this._setPrefs(await this.api.setCalendarPrefs(id, changes));
      return true;
    } catch (err) {
      putsBack();
      this._showToast(failedMsg("Não consegui salvar", err));
      return false;
    }
  }

  /** Grava as preferências do app; não deu: o aviso e false (quem grava não diz «salvo» por cima, e a janela dele fica). */
  async _saveAppPrefs(changes) {
    const putsBack = this._puts();
    try {
      this._setPrefs(await this.api.setAppPrefs(changes));
      // The Claude and the Gemini of the CorrerIA come and go in the AI selects with the CorrerIA option
      if ("correria_on" in changes && this._aiOn()) {
        this._refreshAi();
        this._loadVoice(); // And the Gemini in the Falar
      }
      return true;
    } catch (err) {
      putsBack();
      this._showToast(failedMsg("Não consegui salvar", err));
      return false; // A janela que grava aqui fica aberta, com o que foi escrito
    }
  }

  /** Quem administra importa, restaura e apaga tudo (data-notice.js e a aba Dados); o servidor confere. */
  _manages() {
    return this._isAdmin();
  }

  _isAdmin() {
    const p = parentHass();
    return p && p.user ? !!p.user.is_admin : true;
  }

  _colorOfEvent(e) {
    if (e.gerencia) return colorById("ouro");
    if (e.odisseia) return colorById("coral");
    if (e.football) return colorById("verde");
    if (e.todo) return colorById(TODO_COLOR);
    const c = this._cal(e.cal);
    return (c && c.color) || this._accent();
  }

  /** An event of a calendar (not a routine, task, maintenance, dose or bill). */
  _realEvent(e) {
    return !e.kind && !e.todo && !e.gerencia;
  }

  /**
   * Mês: the number of a day in green when everything on it was marked Feito (doses, routines, tasks, bills,
   * maintenance and the appointments too, 1.56.1: each day of a stay of several days on its own), in red when
   * something was left behind (a day before today). Today only goes green; the days ahead, and an empty day, stay.
   */
  _dayState(list, d, now) {
    const today = startOfDay(now);
    list = list.filter((e) => !isShowOnly(e)); // O que é só para ver não é algo a fazer
    // Num feriado, a rotina que pula os feriados não conta
    if (holiday(d)) list = list.filter((e) => !(e.kind && e.kind.kind === "rotina" && e.kind.skipHolidays && !this._checkOf(e)));
    // Nem a que espera um aparelho, no dia em que ele não terminou
    list = list.filter((e) => !(e.kind && e.kind.kind === "rotina" && startOfDay(d) <= today && !this._checkOf(e) && waitDevice({ espera: (this._deviceOfThe(e) || {}).dias }, ymd(d))));
    if (startOfDay(d) > today || !list.length) return "";
    if (list.every((e) => this._rowDone(e))) return "all-done";
    return startOfDay(d) < today ? "left" : "";
  }
};
