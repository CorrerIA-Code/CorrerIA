// A ficha de um evento. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { eventsOfDay } from "../../core/events.js";
import { KIND_UI, byPeriod, partLeft } from "../routines/labels.js";
import { periodOfHour } from "../../../../rootfs/app/services/kinds.js";
import {
  colorVars, plural, cap, splitLinks, ymd, hm, fromYmd, startOfDay, addDays, sameDay, dayDiff, dayLabel, dateShort, untilLabel,
  durationLabel, rruleLabel,
} from "../../helpers/util.js";
import { icon } from "../../core/keys.js";

const mapsUrl = (q) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`;

export const EventSheet = (Base) => class extends Base {
  _openInHA(path) {
    this._closeSheet();
    if (this.env && this.env.openInHA) this.env.openInHA(path);
  }

  /** Semana / Dia › Qualquer hora: the day's routines, tasks, maintenance and bills, to mark. */
  _openAnyDay(d) {
    this._buscaLimpar("qhora");
    this._openSheet("anyday", { day: ymd(d) });
  }

  _renderAnyDaySheet() {
    const now = new Date(this._now);
    const d = fromYmd(this._form.day);
    const list = eventsOfDay(this._events(d, addDays(d, 1)), d).filter((e) => e.allDay && !this._realEvent(e));
    const todas = [...this._byPeriod(list.filter((e) => !this._rowDone(e)), d), ...list.filter((e) => this._rowDone(e))];
    const done = list.length - list.filter((e) => !this._rowDone(e)).length;
    // O Procurar em cima da lista (o título, quem faz, a lista do ResolvIA e o calendário)
    const rows = todas.filter((e) => this._casa("qhora", e.summary, this._quemDe(e), (e.todo && e.todo.listName) || "", this._calLabel(this._cal(e.cal) || {}) || ""));
    return html`${this._sheetHead("Qualquer hora")}
      <p class="sheet-note top">${cap(dayLabel(d, now))} · ${done} de ${plural(list.length, "feita", "feitas")}</p>
      ${todas.length ? this._buscaCampo("qhora", "Procurar no Qualquer hora", !rows.length) : nothing}
      <div class="any-list" data-resultados>
        ${this._partPickFor(rows, d)}
        ${rows.length ? rows.map((e) => this._renderAnyRow(e, d)) : todas.length ? nothing : html`<p class="empty-line">Nada sem horário neste dia.</p>`}
      </div>`;
  }

  /**
   * How a line can be marked here: `mark(by)` and `unmark()` (null when it can't), and `quick` when
   * Marcar por outras pessoas shows the initials. Routines and doses only on today or before;
   * maintenance moves to its next date; tasks of the ResolvIA any day.
   */
  _markerOf(e, day) {
    const k = e.kind;
    const kind = k ? k.kind : e.todo ? "tarefa" : "conta";
    const done = this._rowDone(e);
    const pts = this._scorePoints(e);
    const past = startOfDay(day) <= startOfDay(new Date(this._now));
    // Feito em parte: what was done so far (from Agora's list), for the rest and its points
    const it = { key: e.key, summary: e.summary, points: (k && k.points) || 0, part: this._partOfEvent(e) };
    let mark = null;
    let unmark = null;
    if (e.movedDone && !e.movedDone.item) {
      // done on an earlier day (the routine is already on its next date): just shown
    } else if (kind === "rotina" && past) {
      mark = (by) => this._markDone(it, "rotina", by);
      unmark = () => this._undoCheck(it, "rotina");
    } else if (kind === "remedio" && past) {
      mark = () => this._check(it, "remedio");
      unmark = () => this._undoCheck(it, "remedio");
    } else if (e.todo) {
      mark = (by) => this._todoDone(e.todo, true, by);
      unmark = () => this._todoDone(e.todo, false);
    } else if (kind === "manutencao") {
      const m = (this._ix().maint || []).find((x) => x.cal === e.cal && x.uid === e.uid && x.canMove);
      if (m) mark = (by) => this._maintDone(m, by, true);
    }
    const quick = !done && !!mark && this._pickWho() && (kind === "rotina" || kind === "manutencao" || (!!e.todo && pts > 0));
    return { kind, done, pts: it.part && pts ? (done ? it.part.points : partLeft(it)) : pts, mark, unmark, quick };
  }

  /** One line of Qualquer hora: the check (and the initials) where it can be marked here; tap the text to open it. */
  _renderAnyRow(e, day) {
    const k = e.kind;
    const { kind, done, pts, mark, unmark, quick } = this._markerOf(e, day);
    // Pular: the yellow skip mark in place of the check
    const ck = done && !e.todo && !e.gerencia && k ? this._checkOf(e) : null;
    const skipped = !!(ck && ck.skipped);
    // Feito em parte: the circle filled as much as was done (done in part, or the rest to do), as on Agora
    const part = kind === "rotina" ? this._partOfEvent(e) : null;
    const pf = ck && ck.part ? (part && part.done) || ck.part.frac : !done && part ? part.done : null;
    const full = done && pf == null;
    const pie = pf != null ? `--f:${Math.round(pf * 100)}%` : "";
    const cal = this._cal(e.cal);
    const sub = [this._quemDe(e), !done && part ? `falta ${Math.round((1 - part.done) * 100)}%` : "", e.todo ? e.todo.listName : cal ? this._calLabel(cal) : e.gerencia ? "GerencIA" : ""].filter(Boolean).join(" · ");
    return html`<div class="chore ${done ? "done" : ""} ${skipped ? "skipped" : ""}" data-resultado style=${colorVars(this._colorOfEvent(e), this._dark)}>
      ${mark || (done && unmark)
        ? html`<button class="chk ${full ? "on" : ""} ${pie ? "part" : ""}" style=${pie} aria-label="${done ? "Desmarcar" : "Marcar"} ${e.summary}" @click=${() => (done ? unmark && unmark() : mark(null))}>${full ? icon(skipped ? "skip-forward" : "check") : nothing}</button>`
        : done || pie
          ? html`<span class="chk ${full ? "on" : ""} ${pie ? "part" : ""}" style=${pie} aria-label=${skipped ? "Pulada" : pie ? "Feita em parte" : "Feito"}>${full ? icon(skipped ? "skip-forward" : "check") : nothing}</span>`
          : html`<span class="chk ro" aria-hidden="true">${icon({ manutencao: "wrench", conta: "receipt", remedio: "pill", rotina: "spray-can", tarefa: "list-checks" }[kind] || "calendar")}</span>`}
      <button class="chore-tx" data-abre @click=${() => this._openEvent(e)}><b>${e.summary}</b><small>${quick && pts ? html`<span class="pts-inline">+${pts}</span> · ` : nothing}${sub || { rotina: "Rotina", manutencao: "Manutenção", remedio: "Remédio", conta: "Conta", tarefa: "Tarefa" }[kind]}</small></button>
      ${quick ? this._renderQuickWho(e.summary, pts, (p) => mark(p)) : pts ? html`<span class="pts ${done ? "got" : ""}">+${pts}</span>` : nothing}
    </div>`;
  }

  /**
   * The lines of a day in the order of the day: today, the part of the day we are in first (as in
   * Agora); another day, from its morning.
   */
  _byPeriod(list, day) {
    const now = new Date(this._now);
    const at = sameDay(day, now) ? now : new Date(day.getFullYear(), day.getMonth(), day.getDate(), 6);
    return byPeriod(list, at, (e) => (e.kind && e.kind.period) || (e.allDay ? "" : periodOfHour(e.start.getHours())));
  }

  /** A routine, maintenance, dose or task without a time: done at any time of the day, not an all-day event. */
  _anyTime(e) {
    return !!e.allDay && (!!e.todo || (!!e.kind && e.kind.kind !== "conta"));
  }

  /** O alto da ficha de uma coisa (o compromisso, a conta, a tarefa), igual ao das outras janelas: o ícone dela, o nome e,
      embaixo, de onde ela é. */
  _fichaHead(ic, nome, sub, cor = "") {
    return html`<div class="sheet-head ev-head" style=${cor || nothing}>
      ${icon(ic, "sh-ic")}
      <div class="ev-head-text">
        <h3 class="display">${nome}</h3>
        <p class="ev-cal">${sub}</p>
      </div>
      <button class="icon-btn" tabindex="-1" @click=${() => this._closeSheet()} aria-label="Fechar">${icon("x")}</button>
    </div>`;
  }

  _manutAtrasada(e) {
    if (!e.kind || e.kind.kind !== "manutencao") return false;
    const m = (this._ix().maint || []).find((x) => x.cal === e.cal && x.uid === e.uid);
    return !!m && m.days < 0;
  }

  _renderEventSheet() {
    const e = this._form.ev;
    const now = new Date(this._now);
    const cal = this._cal(e.cal);
    let when;
    if (e.allDay) {
      const last = addDays(e.end, -1);
      when = sameDay(last, e.start) ? `${dayLabel(e.start, now)} · ${this._anyTime(e) ? "qualquer hora" : "dia todo"}` : `${cap(dateShort(e.start, now))} – ${dateShort(last, now)} · ${plural(dayDiff(e.end, e.start), "dia", "dias")}`;
    } else if (sameDay(e.start, e.end) || (e.end.getHours() === 0 && e.end.getMinutes() === 0 && dayDiff(e.end, e.start) === 1)) {
      when = `${dayLabel(e.start, now)} · ${hm(e.start)} – ${hm(e.end)} (${durationLabel(e.end - e.start)})`;
    } else {
      when = `${cap(dateShort(e.start, now))}, ${hm(e.start)} – ${dateShort(e.end, now)}, ${hm(e.end)}`;
    }
    const soon = e.start > now ? untilLabel(e.start - now) : e.end > now ? "acontecendo agora" : "";
    // A cor do calendário só no cabeçalho (o pontinho antes do nome dele e o «em 2 h»), não na janela toda
    return html`
      ${this._fichaHead((KIND_UI[e.kind ? e.kind.kind : ""] || KIND_UI[""]).icon, e.summary, html`<span class="ev-swatch"></span>${cal ? this._calLabel(cal) : e.cal}${soon ? html` · <b>${soon}</b>` : nothing}${this._manutAtrasada(e) ? html` · <b class="atrasada">atrasada</b>` : nothing}`, colorVars(this._colorOfEvent(e), this._dark))}
      ${/* A hora, o Repete, o local e o resto numa seção Detalhes, que fecha como as outras; os botões (Feito, Quem fez?, Pular) embaixo dela. E os Anexos
   só no Editar */ ""}
      <div class="field ev-info">
        ${/* 1.202.1 (o print: «Detalhes · Nenhum»): a .fl-val vazia deixa o título fechado sem o «Nenhum» do paintFieldVals */ ""}
        <span class="flabel">Detalhes<span class="fl-val" hidden></span></span>
        <div class="ev-facts">
          <div class="fact">${icon("clock")}<span>${when}</span></div>
          ${e.rrule ? html`<div class="fact">${icon("repeat")}<span>${rruleLabel(e.rrule)}</span></div>` : nothing}
          ${this._renderTempoFato(e)}
          ${this._renderAvisarFato(e)}
          ${this._renderSairFato(e)}
          ${e.location ? html`<a class="fact link" href=${mapsUrl(e.location)} target="_blank" rel="noopener noreferrer">${icon("map-pin")}<span>${e.location}</span>${icon("external-link", "sm")}</a>` : nothing}
          ${e.kind ? this._renderKindFacts(e, "info") : nothing}
          ${e.description && !e.kind
            ? html`<div class="fact notes">${icon("file-text")}<span>${splitLinks(e.description).map((p) => (p.url ? html`<a href=${p.url} target="_blank" rel="noopener noreferrer">${p.url}</a>` : p.text))}</span></div>`
            : nothing}
        </div>
      </div>
      ${e.kind && e.kind.kind === "remedio" ? this._renderMedInfoSection(e) : nothing}
      ${this._renderPreparos(e)}
      ${this._renderComo(this._folhaDe(e), "btn outline como-btn")}
      <div class="ev-acts">${e.kind ? this._renderKindFacts(e, "acoes") : !e.todo && !e.gerencia ? html`${this._renderEventDone(e)}${this._renderPrepBotao(e)}${this._renderMalaBotao(e)}${this._renderContaBotao(e)}${this._renderMandarBotao(e)}` : nothing}</div>
      ${cal && !cal.canUpdate && !cal.canDelete ? html`<p class="sheet-note">${icon("lock")} Só leitura: este calendário não deixa editar pelo Home Assistant.</p>` : nothing}
      <div class="sheet-actions">
        ${cal && cal.canDelete && e.uid ? html`<button class="btn danger lixeira" @click=${() => this._askDelete(e)} aria-label="Apagar">${icon("trash")}</button>` : nothing}
        ${this._writable().length ? html`<button class="btn outline" @click=${() => this._openForm({ ev: e, copy: true })}>${icon("copy")}Duplicar</button>` : nothing}
        ${/* O verde é só da ação principal (o Tomou, o Feito); o Editar fica com o contorno, como o Duplicar */ ""}
        ${cal && this._canEdit(e.cal) && e.uid ? html`<button class="btn outline" @click=${() => this._openForm({ ev: e })}>${icon("pencil")}Editar</button>` : nothing}
      </div>
    `;
  }

  /** Feito on any event: it turns green in the calendar, like a dose taken. Desfazer undoes it. */
  _renderEventDone(e) {
    const now = new Date(this._now);
    const chk = this._checkOf(e);
    const it = { key: e.key, summary: e.summary };
    if (chk)
      return html`<div class="kind-state">${icon("circle-check")}<span>Feito${chk.at ? ` ${dayDiff(new Date(chk.at), now) === 0 ? "hoje" : dateShort(new Date(chk.at), now)} às ${hm(new Date(chk.at))}` : ""}${chk.by ? ` · ${chk.by}` : ""}</span><button class="text-btn" @click=${() => this._undoCheck(it, "evento")}>${icon("undo-2")}Desfazer</button></div>`;
    // the ones of today, tomorrow and before: far ahead it is too early to say it was done (a day of several: that day)
    if ((e.day ? fromYmd(e.day) : e.start) >= addDays(startOfDay(now), 2)) return nothing;
    return html`<button class="btn outline kind-act ev-done-btn" @click=${() => this._check(it, "evento").then(() => this._closeSheet())}>${icon("check")}Feito</button>`;
  }
};
