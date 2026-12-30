// Calendário: o mês, a semana, o dia e a lista. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { hasAll } from "../../shared/search.js";
import { eventsOfDay, layoutDay, blockRows, onDay } from "../../core/events.js";
import { SEARCH_LIST, searchDialog } from "./event-search.js";
import {
  colorVars, fold, plural, cap, WEEKDAYS_SHORT, MONTHS, ymd, hm, startOfDay, addDays, addMonths, sameDay, startOfWeek, dayLabel, dayName,
} from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { holiday, MODE_KEY, HOUR_H, local } from "../../core/keys.js";

export const CalendarScreen = (Base) => class extends Base {
  _openDay(d, mode) {
    this._cursor = startOfDay(d);
    if (mode) this._setMode(mode);
    if (this._view().name !== "calendar") this._go("/calendario");
  }

  _setMode(mode) {
    this._mode = mode;
    local.set(MODE_KEY, mode);
    this._scrollWeek = true;
  }

  /** Leaving a screen while selecting (Mais › Rotinas): the entry of the selection goes first. */
  _leaveSel() {
    this._csel = null;
    return this._popEntry("rvSel");
  }

  // ---------- Calendário

  _renderCalendar() {
    const now = new Date(this._now);
    const cur = this._cursor;
    const mode = this._mode;
    const ws = this._app("week_start", 1);
    let title;
    let prev;
    let nextFn;
    if (mode === "mes" || mode === "lista") {
      title = `${cap(MONTHS[cur.getMonth()])}${cur.getFullYear() !== now.getFullYear() ? ` ${cur.getFullYear()}` : ""}`;
      prev = () => (this._cursor = mode === "lista" ? addDays(cur, -30) : addMonths(cur, -1));
      nextFn = () => (this._cursor = mode === "lista" ? addDays(cur, 30) : addMonths(cur, 1));
    } else if (mode === "semana" || mode === "3dias") {
      // 3 dias: the day on the cursor and the next two; the arrows walk 3 days
      const span = mode === "3dias" ? 3 : 7;
      const a = mode === "3dias" ? cur : startOfWeek(cur, ws);
      const b = addDays(a, span - 1);
      title = a.getMonth() === b.getMonth() ? `${a.getDate()}–${b.getDate()} ${MONTHS[b.getMonth()].slice(0, 3)}` : `${a.getDate()} ${MONTHS[a.getMonth()].slice(0, 3)} – ${b.getDate()} ${MONTHS[b.getMonth()].slice(0, 3)}`;
      prev = () => (this._cursor = addDays(cur, -span));
      nextFn = () => (this._cursor = addDays(cur, span));
    } else {
      title = dayLabel(cur, now);
      prev = () => (this._cursor = addDays(cur, -1));
      nextFn = () => (this._cursor = addDays(cur, 1));
    }
    const modes = [
      ["mes", "Mês", "layout-grid"],
      ["semana", "Semana", "calendar-range"],
      ["3dias", "3 dias", "columns-3"],
      ["dia", "Dia", "calendar"],
      ["lista", "Lista", "list"],
    ];
    let body;
    if (mode === "semana") body = this._renderTimeGrid(startOfWeek(cur, ws), 7);
    else if (mode === "3dias") body = this._renderTimeGrid(cur, 3);
    else if (mode === "dia") body = this._renderTimeGrid(cur, 1);
    else if (mode === "lista") body = this._renderList();
    else body = this._renderMonth();
    const isToday = mode === "mes" ? cur.getMonth() === now.getMonth() && cur.getFullYear() === now.getFullYear() && sameDay(cur, now) : sameDay(cur, now);
    // O alto de toda tela (_renderHead) com o título Calendário e o ícone; o mês (ou a semana, o dia) fica embaixo, menor, com as setas
    return html`<section class="page cal-page">
      ${this._renderHead("Calendário", null)}
      <div class="cal-top">
        <div class="cal-month-box">
          <h2 class="cal-month-name">${title}</h2>
        </div>
        <div class="cal-nav">
          ${ ""}
          <button class="pick today-btn ${isToday ? "on" : ""}" @click=${() => {
            this._cursor = startOfDay(new Date());
            this._scrollWeek = true;
          }}>${icon("sun")}<span>Hoje</span></button>
          <button class="icon-btn" aria-label="Anterior" @click=${() => {
            prev();
            this._scrollWeek = true;
          }}>${icon("chevron-left")}</button>
          <button class="icon-btn" aria-label="Próximo" @click=${() => {
            nextFn();
            this._scrollWeek = true;
          }}>${icon("chevron-right")}</button>
        </div>
      </div>
      <div class="cal-tools">
        <div class="seg compact cal-mode" role="tablist" aria-label="Modo">
          ${modes.map(([k, label, ic]) => html`<button class=${mode === k ? "on" : ""} role="tab" aria-selected=${mode === k ? "true" : "false"} @click=${() => this._setMode(k)}>${icon(ic)}<span>${label}</span></button>`)}
        </div>
      </div>
      ${body}
    </section>`;
  }

  _renderMonth() {
    const now = new Date(this._now);
    const cur = this._cursor;
    const ws = this._app("week_start", 1);
    const first = new Date(cur.getFullYear(), cur.getMonth(), 1);
    const gridStart = startOfWeek(first, ws);
    const gridEnd = addDays(gridStart, 42);
    const events = this._events(gridStart, gridEnd);
    const cells = [];
    for (let i = 0; i < 42; i++) {
      const d = addDays(gridStart, i);
      const list = eventsOfDay(events, d);
      cells.push({ d, list });
    }
    const weeks = cells[35].d.getMonth() !== cur.getMonth() ? 5 : 6;
    // O Procurar em cima da lista do dia escolhido (o título, o local, quem faz e a lista do ResolvIA)
    const dayAll = eventsOfDay(events, cur);
    const dayEvents = dayAll.filter((e) => this._matches("mesdia", e.summary, e.location || "", this._whoOf(e), (e.todo && e.todo.listName) || ""));
    const touch = { x: 0, y: 0 };
    return html`
      <div class="month" @touchstart=${(e) => ((touch.x = e.touches[0].clientX), (touch.y = e.touches[0].clientY))} @touchend=${(e) => {
        const dx = e.changedTouches[0].clientX - touch.x;
        const dy = e.changedTouches[0].clientY - touch.y;
        if (Math.abs(dx) > 60 && Math.abs(dy) < 50) this._cursor = addMonths(cur, dx < 0 ? 1 : -1);
      }}>
        <div class="wd">${[0, 1, 2, 3, 4, 5, 6].map((i) => html`<span>${WEEKDAYS_SHORT[(i + ws) % 7].slice(0, 1).toUpperCase()}</span>`)}</div>
        <div class="cells">
          ${cells.slice(0, weeks * 7).map(({ d, list }) => {
            const out = d.getMonth() !== cur.getMonth();
            const colors = [...new Set(list.map((e) => this._colorOfEvent(e).fill))].slice(0, 4);
            const st = this._dayState(list, d, now);
            const hol = holiday(d);
            return html`<button class="cell ${out ? "out" : ""} ${sameDay(d, now) ? "today" : ""} ${sameDay(d, cur) ? "sel" : ""} ${this._awayDay(d) ? "away" : ""} ${hol ? "holiday" : ""} ${st}" title=${hol || nothing} aria-pressed=${sameDay(d, cur) ? "true" : "false"} aria-current=${sameDay(d, now) ? "date" : "false"} @click=${() => (this._cursor = d)} aria-label="${dayName(d, now)}${hol ? `, feriado: ${hol}` : ""}${this._awayDay(d) ? " (férias)" : ""}: ${plural(list.length, "compromisso", "compromissos")}${st === "all-done" ? ", tudo feito" : st === "left" ? ", algo ficou para trás" : ""}">
              <span class="num">${d.getDate()}</span>
              <span class="dots">${colors.map((c) => html`<i style="background:${c}"></i>`)}${list.length > 4 ? html`<b>+</b>` : nothing}</span>
            </button>`;
          })}
        </div>
      </div>
      ${'' /* Fora do cartão do dia, em cima dele */}
      ${dayAll.length ? html`<div class="day-search">${this._searchField("mesdia", "Procurar neste dia", !dayEvents.length)}</div>` : nothing}
      <div class="panel agenda day-panel">
        <div class="day-title ${sameDay(cur, now) ? "today" : ""}">
          <span class="dh-cal" aria-hidden="true"><small>${WEEKDAYS_SHORT[cur.getDay()].slice(0, 3)}</small><b>${cur.getDate()}</b></span>
          <span class="dt-label">${dayLabel(cur, now)}</span>
          <button class="text-btn" @click=${() => this._openForm({ date: cur })}>${icon("plus")}Compromisso</button>
        </div>
        ${this._holidayRow(cur)}
        ${dayEvents.length ? html`<div class="month-lines" data-results>${this._renderDayRows(dayEvents, cur, { grupos: true })}</div>` : dayAll.length ? nothing : html`<p class="empty-line">${this._store.loading(gridStart, gridEnd) ? "Carregando…" : "Nada marcado."}</p>`}
      </div>
    `;
  }

  /** Week (7 columns) or day (1 column) with the hours of the day. */
  _renderTimeGrid(start, n) {
    const now = new Date(this._now);
    const days = Array.from({ length: n }, (_, i) => addDays(start, i));
    const events = this._events(days[0], addDays(days[n - 1], 1));
    const hours = Array.from({ length: 24 }, (_, h) => h);
    const ws = this._app("week_start", 1);
    // Very long timed events (a 15-hour giveaway…) would cover the whole column: they go up with the all-day ones.
    // "Dia todo" is only for real events: routines, tasks, maintenance and bills without a time
    // become a counter per day ("Qualquer hora", 3/46), and the list opens from it.
    const anyTime = (e) => e.allDay && !this._realEvent(e);
    const banner = (e) => !anyTime(e) && (e.allDay || e.end - e.start >= 12 * 3600000);
    const allDayRows = days.map((d) => eventsOfDay(events, d).filter(banner));
    const maxAllDay = Math.max(0, ...allDayRows.map((r) => r.length));
    const anyRows = days.map((d) => eventsOfDay(events, d).filter(anyTime));
    // done (a dose taken, a routine or task marked): green, like the ✓ of the lists
    const okColor = { fill: this._dark ? "#4cd3a5" : "#0a6a48", ink: "#0a6a48" }; // o --rv-ok, em número: o colorVars faz a cor clarinha dele
    const counter = (d, list) => {
      const done = list.filter((e) => this._rowDone(e)).length;
      return { done, total: list.length, all: done === list.length };
    };
    // the days on top in green or red, as in the Mês (Dia: the whole week of the strip)
    const stripDays = n > 1 ? days : Array.from({ length: 7 }, (_, i) => addDays(startOfWeek(this._cursor, ws), i));
    const stripEvents = n > 1 ? events : this._events(stripDays[0], addDays(stripDays[6], 1));
    const wsDay = (d) => {
      const st = this._dayState(eventsOfDay(stripEvents, d), d, now);
      const hol = holiday(d);
      return html`<button class="ws-day ${sameDay(d, now) ? "today" : ""} ${sameDay(d, this._cursor) ? "sel" : ""} ${hol ? "holiday" : ""} ${st}" title=${hol || nothing} aria-pressed=${sameDay(d, this._cursor) ? "true" : "false"} aria-current=${sameDay(d, now) ? "date" : "false"} @click=${() => (this._cursor = d)} aria-label="${dayName(d, now)}${hol ? `, feriado: ${hol}` : ""}${st === "all-done" ? ", tudo feito" : st === "left" ? ", algo ficou para trás" : ""}">
        <span>${WEEKDAYS_SHORT[d.getDay()]}</span><b>${d.getDate()}</b>
      </button>`;
    };
    return html`
      ${n > 1 ? html`<div class="week-strip" style="--n:${n}">${stripDays.map(wsDay)}</div>` : html`<div class="week-strip day-strip">${stripDays.map(wsDay)}</div>`}
      ${n > 1 ? this._holidaysRow(days) : this._holidayRow(days[0])}
      ${anyRows.some((l) => l.length)
        ? n === 1
          ? (() => {
              const c = counter(days[0], anyRows[0]);
              return html`<button class="any-bar ${c.all ? "all" : ""}" @click=${() => this._openAnyDay(days[0])}>
                ${icon(c.all ? "circle-check" : "list-checks")}<span>Qualquer hora</span><b>${c.done}/${c.total}</b>${icon("chevron-right")}
              </button>`;
            })()
          : html`<div class="tgrid-any" style="--n:${n}">
              <span class="tg-label any-ic" title="Qualquer hora">${icon("list-checks")}</span>
              ${anyRows.map((list, i) => {
                if (!list.length) return html`<span></span>`;
                const c = counter(days[i], list);
                return html`<button class="tg-any ${c.all ? "all" : ""}" aria-label="Qualquer hora, ${dayName(days[i], now)}: ${c.done} de ${c.total} feitas" @click=${() => this._openAnyDay(days[i])}>${c.done}/${c.total}</button>`;
              })}
            </div>`
        : nothing}
      ${maxAllDay
        ? html`<div class="tgrid-allday" style="--n:${n}">
            <span class="tg-label">dia todo</span>
            ${allDayRows.map(
              (list) => html`<div class="tg-adcol">${list.slice(0, 3).map((e) => html`<button class="tg-ad ${this._checkOf(e) ? "done" : ""}" style=${colorVars(this._checkOf(e) ? okColor : this._colorOfEvent(e), this._dark)} @click=${() => this._openEvent(e)}>${e.summary}</button>`)}${list.length > 3 ? html`<span class="tg-admore">+${list.length - 3}</span>` : nothing}</div>`,
            )}
          </div>`
        : nothing}
      <div class="tgrid-scroll">
        <div class="tgrid ${n === 1 ? "one" : n === 3 ? "three" : "week"}" style="--n:${n};--hh:${HOUR_H}px">
          <div class="tg-hours">${hours.map((h) => html`<span style="top:${h * HOUR_H}px">${h ? `${String(h).padStart(2, "0")}h` : ""}</span>`)}</div>
          ${days.map((d) => {
            const items = layoutDay(eventsOfDay(events, d).filter((e) => !banner(e)), d);
            const isToday = sameDay(d, now);
            const nowTop = (now.getHours() + now.getMinutes() / 60) * HOUR_H;
            return html`<div class="tg-col ${isToday ? "today" : ""}" @click=${(ev) => {
              if (ev.target !== ev.currentTarget) return;
              const y = ev.offsetY;
              this._openForm({ date: d, hour: Math.max(0, Math.min(23, Math.floor(y / HOUR_H))) });
            }}>
              ${items.map(({ event: e, top, height, lane, lanes }) => {
                // at least half an hour tall (layoutDay already counts a short event as 30 minutes)
                const h = Math.max(height * HOUR_H - 2, HOUR_H / 2 - 2);
                // a medicine dose looks different from an event: pill icon, dashed border, stripes
                const med = !!(e.kind && e.kind.kind === "remedio");
                const done = !!this._checkOf(e);
                const fits = blockRows(h);
                return html`<button class="tg-ev ${fits.nome === 1 ? "single" : ""} ${med ? "med" : ""} ${done ? "done" : ""}" title=${e.summary} style="${colorVars(done ? okColor : this._colorOfEvent(e), this._dark)}--ln:${fits.nome};--ls:${fits.so};top:${top * HOUR_H}px;height:${h}px;--lane:${lane / lanes};--lanes:${lanes}" @click=${() => this._openEvent(e)}>
                  <b>${med ? icon(done ? "check" : "pill") : done ? "✓ " : ""}${e.summary}</b>${fits.hora ? html`<small>${hm(e.start)}${n === 1 && e.location ? ` · ${e.location}` : ""}${n === 1 && med && e.kind.dose ? ` · ${e.kind.dose}` : ""}</small>` : nothing}
                </button>`;
              })}
              ${isToday ? html`<i class="tg-now" style="top:${nowTop}px"></i>` : nothing}
            </div>`;
          })}
        </div>
      </div>
    `;
  }

  _renderList() {
    const now = new Date(this._now);
    const q = this._query.trim();
    const needle = fold(q);
    let start;
    let end;
    if (needle) {
      ({ start, end } = searchDialog(now));
    } else {
      start = this._cursor;
      end = addDays(this._cursor, 30);
    }
    let events = this._events(start, end);
    if (needle) events = events.filter((e) => hasAll(`${e.summary} ${e.location} ${e.description}`, needle));
    const groups = new Map();
    const add = (d, e) => {
      const k = ymd(d);
      if (!groups.has(k)) groups.set(k, { d, list: [] });
      groups.get(k).list.push(e);
    };
    for (const e of events) {
      const first = startOfDay(e.start < start ? start : e.start);
      add(first, onDay(e, first));
      // several days (a hotel stay): on each day it covers, "Dia 2/6"…, each with its own Feito; in a search, once
      if (needle) continue;
      const lastDay = e.allDay ? addDays(startOfDay(new Date(e.end)), -1) : startOfDay(new Date(e.end - 1));
      for (let d = addDays(first, 1); d <= lastDay && d < end; d = addDays(d, 1)) add(d, onDay(e, d));
    }
    const byDay = [...groups.values()].sort((a, b) => a.d - b.d);
    const loading = this._store.loading(start, end);
    return html`
      <label class="search-box">
        ${icon("search")}
        <input type="search" data-q="buscar" placeholder="Procurar" .value=${this._query} @input=${(e) => (this._query = e.target.value)} enterkeyhint="search" aria-label="Procurar em todos os compromissos" /><kbd aria-hidden="true">/</kbd>
        ${this._query ? html`<button class="icon-btn" @click=${() => (this._query = "")} aria-label="Limpar a busca">${icon("x")}</button>` : nothing}
      </label>
      ${needle ? html`<p class="page-sub" style="margin-top:0">${loading ? "Buscando…" : plural(events.length, "compromisso encontrado", "compromissos encontrados")} · ${SEARCH_LIST}</p>` : nothing}
      ${byDay.length
        ? html`<div class="panel agenda item-list" data-results>
            ${byDay.map(({ d, list }) => html`<div class="agenda-day">${this._dayHead(d, list.length, () => this._openDay(d, "dia"))}${this._renderDayRows(list, d)}</div>`)}
          </div>`
        : needle
          ? loading
            ? nothing
            : this._searchNothing("", "", () => (this._query = ""))
          : html`<div class="panel"><div class="empty"><div class="emoji-icon">${icon("calendar-check")}</div><h3>${loading ? "Carregando…" : "Nada marcado"}</h3><p>Nenhum compromisso nos próximos 30 dias.</p></div></div>`}
    `;
  }
};
