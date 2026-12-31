// As linhas de um dia: o cabeçalho, os feriados e cada compromisso, em todas as telas que as mostram. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { partLeft, leaveName, footballInfo } from "../routines/labels.js";
import { everyLabel, eachLabel, periodInfo } from "../../../../rootfs/app/services/kinds.js";
import { colorVars, plural, WEEKDAYS_SHORT, hm, startOfDay, sameDay, dayDiff, dayLabel, rruleLabel } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { holiday } from "../../core/keys.js";

export const DayRows = (Base) => class extends Base {
  /** The header of a day in a list: a little calendar leaf (weekday and day), the date and how many. */
  /** O feriado nacional do dia, com o nome; sem feriado, nada. */
  _holidayRow(d) {
    const hol = holiday(d);
    return hol ? html`<div class="holiday-line">${icon("party-popper")}<span>Feriado · ${hol}</span></div>` : nothing;
  }

  /** Os feriados de uma semana (ou dos 3 dias), numa linha: «Feriado · ter 21 Tiradentes». */
  _holidaysRow(days) {
    const l = days.map((d) => [d, holiday(d)]).filter(([, f]) => f);
    return l.length ? html`<div class="holiday-line">${icon("party-popper")}<span>Feriado · ${l.map(([d, f]) => `${WEEKDAYS_SHORT[d.getDay()].slice(0, 3)} ${d.getDate()} ${f}`).join(" · ")}</span></div>` : nothing;
  }

  /** O título de um dia da Lista: o toque abre o dia. Fora do Tab, como todo título que leva a outra tela. */
  _dayHead(d, count, open) {
    const now = new Date(this._now);
    return html`<button tabindex="-1" class="day-head ${sameDay(d, now) ? "today" : ""}" @click=${open}>
      <span class="dh-cal" aria-hidden="true"><small>${WEEKDAYS_SHORT[d.getDay()].slice(0, 3)}</small><b>${d.getDate()}</b></span>
      <span class="dh-label">${dayLabel(d, now)}${holiday(d) ? html`<small class="dh-holiday">${icon("party-popper")}${holiday(d)}</small>` : nothing}</span>
      <span class="dh-count">${count}</span>
    </button>`;
  }

  /**
   * The lines of one day: the real events and the medicine doses first (those with a time,
   * then the all-day ones), then, under their own label, what can be done at any time:
   * routines, tasks, maintenance and bills, the pending ones first (done or skipped at the end).
   */
  /** grupos (o Mês): os compromissos e o resto, cada parte num .day-group, que vai em duas colunas no computador. */
  _renderDayRows(list, day, { grupos: groups = false } = {}) {
    const isEvent = (e) => (!e.kind || e.kind.kind === "remedio") && !e.todo && !e.gerencia;
    const order = (a, b) => Number(a.allDay) - Number(b.allDay) || a.start - b.start;
    const events = list.filter(isEvent).sort(order);
    const rest = list.filter((e) => !isEvent(e)).sort(order);
    const todo = rest.filter((e) => !this._rowDone(e));
    rest.splice(0, rest.length, ...this._byPeriod(todo, day), ...rest.filter((e) => this._rowDone(e)));
    const away = this._awayDay(day) ? html`<div class="away-day">${icon("plane")}<span>${(this._away() || {}).ferias ? "Férias" : "Ninguém em casa"}: rotinas, tarefas e manutenção pausadas</span></div>` : nothing;
    const part = (l) => {
      const rows = l.map((e) => this._renderRow(e, day));
      return groups ? html`<div class="day-group">${rows}</div>` : rows;
    };
    return html`${away}${events.length ? part(events) : nothing}${rest.length
      ? html`<div class="day-sep ${events.length ? "" : "first"}">Rotinas, tarefas e lembretes</div>${this._partPickFor(rest, day)}${part(rest)}`
      : nothing}`;
  }

  /** Feito em parte: the strip 25% · 50% · 75% · Tudo when a routine of this list can be marked here. */
  _partPickFor(list, day) {
    const can = list.some((e) => e.kind && e.kind.kind === "rotina" && !this._rowDone(e) && this._markerOf(e, day).mark);
    return can ? this._renderPartPick() : nothing;
  }

  /** One line of an agenda (time, color bar, title, place · calendar). */
  _renderRow(e, day, { showCal = true } = {}) {
    const now = this._now;
    const past = e.end.getTime() <= now;
    const cal = this._cal(e.cal);
    let time;
    if (e.allDay) {
      const days = dayDiff(e.end, e.start);
      const per = days <= 1 && this._anyTime(e) && e.kind && periodInfo(e.kind.period);
      time = per ? html`<b class="any">${per.label}</b><small class="per">${icon(per.icon)}</small>` : days <= 1 && this._anyTime(e) ? html`<b class="any">Qualquer</b><small>hora</small>` : html`<b>Dia</b><small>${days > 1 ? `${dayDiff(day, e.start) + 1}/${days}` : "todo"}</small>`;
    } else {
      const startsToday = sameDay(e.start, day);
      const endsToday = sameDay(e.end, day) || (e.end.getHours() === 0 && e.end.getMinutes() === 0 && dayDiff(e.end, day) === 1);
      time = html`<b>${startsToday ? hm(e.start) : "…"}</b><small>${endsToday ? hm(e.end) : "segue"}</small>`;
    }
    const k = e.kind;
    const done = e.todo ? e.todo.done : k ? k.kind !== "manutencao" && this._checkOf(e) : this._checkOf(e);
    // happening now (the background of the color): not when already marked Feito
    const live = !done && e.start.getTime() <= now && e.end.getTime() > now && !e.allDay;
    // a dose of a day that is over, not taken: an X where the check would be
    const missed = !done && k && k.kind === "remedio" && startOfDay(e.start) < startOfDay(new Date(now));
    const extra = e.odisseia ? [leaveName(e.odisseia), e.odisseia.quem.join(", ")] : e.football ? [footballInfo(e.football)] : k ? (k.kind === "remedio" ? [k.dose, k.who] : k.kind === "conta" && k.value != null ? [this._money(k.value)] : [this._whoOf(e)]) : [];
    const sub = [...extra, e.location].filter(Boolean).join(" · ");
    const duration = this._renderTime(e);
    // the calendar: smaller and in italics, apart from the rest of the line
    const calName = showCal ? (cal ? this._calLabel(cal) : e.gerencia ? "GerencIA" : e.odisseia ? "OdisseIA" : e.football ? "Futebol" : e.todo ? `${e.todo.listName} · ResolvIA` : "") : "";
    // Marcar por outras pessoas: the initials on the right, one tap marks it done by that person
    const mk = (k || e.todo) && this._pickWho() ? this._markerOf(e, day) : null;
    // Feito em parte: the rest of a routine (on the day it went to): what was done and the points left
    const part = k && k.kind === "rotina" ? this._partOfEvent(e) : null;
    // what it gives on the scoreboard (routines, maintenance, tasks with points)
    const full = this._scoreOn() && !done ? (k && (k.kind === "rotina" || k.kind === "manutencao") && k.points > 0 ? k.points : e.todo && e.todo.points > 0 ? e.todo.points : 0) : 0;
    const pts = full && part ? partLeft({ points: full, part }) : full;
    const left = !done && part ? `falta ${Math.round((1 - part.done) * 100)}%` : "";
    // it repeats: by the calendar (rrule), or a routine that comes back N days after done / maintenance every N
    // (one event that moves forward when done: no rrule, but it repeats all the same)
    const rep = e.rrule ? rruleLabel(e.rrule, e.allDay) : k && k.kind === "rotina" && k.after ? `Volta ${everyLabel(k.after)} depois de feita` : k && k.kind === "manutencao" && k.every ? `A cada ${eachLabel(k)}` : "";
    const initials = !!(mk && mk.quick);
    const row = html`<button ?data-resultado=${!initials} class="ev-row ${past ? "past" : ""} ${live ? "live" : ""} ${done ? "done" : ""}" style=${colorVars(this._colorOfEvent(e), this._dark)} @click=${() => this._openEvent(e)}>
      <span class="ev-time">${time}${this._evMark(e, done, part, missed)}</span>
      <span class="ev-bar"></span>
      <span class="ev-main"><span class="ev-title">${e.todo ? html`<span class="kind-ic">${icon("list-checks")}</span>` : this._kindIcon(e)}${e.summary}</span>${sub || pts || calName || left || duration ? html`<span class="ev-sub">${[duration, pts ? html`<span class="pts-inline">+${pts}</span>` : "", left, sub, calName ? html`<span class="ev-cal">${calName}</span>` : ""].filter((x) => x !== "").map((x, i) => (i ? html` · ${x}` : x))}</span>` : nothing}</span>
      ${rep && !initials ? html`<span class="ev-rep" title=${rep}>${icon("repeat")}</span>` : nothing}
    </button>`;
    return initials ? html`<div class="ev-line" data-resultado>${row}${this._renderQuickWho(e.summary, mk.pts, (p) => mk.mark(p))}</div>` : row;
  }

  /**
   * The mark of a line of the calendar, under its time (Manhã, Qualquer hora, 18:00; 1.92.1), the same circle as Agora's: done, green with the ✓ (a
   * task of the ResolvIA, the square); skipped, the yellow skip; a routine done in part, or the rest of it still to do, the circle filled as much as
   * was done; a dose of a day that is over, not taken, the X.
   */
  _evMark(e, done, part, missed) {
    const sq = e.todo ? "sq" : "";
    const pf = done && done.part ? (part && part.done) || done.part.frac : !done && part ? part.done : null;
    if (pf != null) {
      const pct = Math.round(pf * 100);
      const label = done ? `Feita em parte (${pct}%)` : `Feita em parte: falta ${100 - pct}%`;
      return html`<span class="ev-done part" style="--f:${pct}%" title=${label} aria-label=${label}></span>`;
    }
    if (done) {
      const skip = done.skipped ? (e.kind && e.kind.kind === "remedio" ? "Pulado" : "Pulada") : "";
      return html`<span class="ev-done ${sq} ${done.skipped ? "skipped" : ""}" title=${skip || "Feito"} aria-label=${skip || "Feito"}>${icon(done.skipped ? "skip-forward" : "check")}</span>`;
    }
    return missed ? html`<span class="ev-done missed" title="Não tomado" aria-label="Não tomado">${icon("x")}</span>` : nothing;
  }

  /** Appointment card: a clock with the event on the dial, and a ticket stub. */
  _ticket(e, { label, pill, when, stub, now, live = false }) {
    return html`<button class="hero-ev ticket ${live ? "live" : ""}" style=${colorVars(this._colorOfEvent(e), this._dark)} @click=${() => this._openEvent(e)}>
      <span class="tk-main">
        <span class="tk-clock">${this._clock(e, now, live)}</span>
        <span class="tk-info">
          <span class="tk-top"><span class="overline">${label}</span><span class="tk-pill">${icon("clock", "sm")}${pill}</span></span>
          <span class="hero-title">${e.summary}</span>
          <span class="tk-when">${when}</span>
        </span>
      </span>
      <span class="tk-cut" aria-hidden="true"></span>
      <span class="tk-stub">${stub}</span>
    </button>`;
  }

  /**
   * A seguir with more than one appointment at the same time (all the calendars): the time once, then each one on its line (its color, until when,
   * its calendar), each opening its own. The clock: the first one.
   */
  _ticketMany(list, { label, pill, now }) {
    const first = list[0];
    return html`<div class="hero-ev ticket many" role="group" aria-label="${label}: ${plural(list.length, "compromisso", "compromissos")} às ${hm(first.start)}" style=${colorVars(this._colorOfEvent(first), this._dark)}>
      <span class="tk-main">
        <span class="tk-clock">${this._clock(first, now)}</span>
        <span class="tk-info">
          <span class="tk-top"><span class="overline">${label}</span><span class="tk-pill">${icon("clock", "sm")}${pill}</span></span>
          <span class="hero-title">${plural(list.length, "compromisso", "compromissos")}</span>
          <span class="tk-when"><b>${hm(first.start)}</b> · hoje</span>
        </span>
      </span>
      <span class="tk-cut" aria-hidden="true"></span>
      <span class="tk-list">
        ${list.map((e) => {
          const cal = this._cal(e.cal);
          return html`<button class="tk-row" style=${colorVars(this._colorOfEvent(e), this._dark)} @click=${() => this._openEvent(e)}>
            ${this._kindIcon(e)}<span class="tk-row-tx"><b>${e.summary}</b><small>${[`até ${hm(e.end)}`, this._timeText(e), cal && this._calLabel(cal), e.location].filter(Boolean).join(" · ")}</small></span>${icon("chevron-right")}
          </button>`;
        })}
      </span>
    </div>`;
  }
};
