// Criar, mudar e apagar um evento: o formulário, a repetição e o que muda numa série. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { dayNoSentence, durationOf } from "./title-date.js";
import { PERIODS, EVERY_LIMIT, eachValid, ruleEach, rruleOf } from "../../../../rootfs/app/services/kinds.js";
import { onRightDay } from "../../../../rootfs/app/helpers/recurrence.js";
import { timeField, dateText } from "../../components/when-picker.js";
import { rejectedField } from "../../shared/rejected-field.js";
import { otherButton, otherRow, howMuch, band } from "../now/other-number.js";
import { calColor } from "../family/calendar-owners.js";
import {
  plural, clip, cap, WEEKDAYS, WEEKDAYS_SHORT, weekDaysOf, withWeekDays, withEach, firstWeekDay, ymd, hm, fromYmd, startOfDay, addDays,
  sameDay, dayDiff, isoLocal, dayLabel, REPEATS, repeatsName, rruleLabel, freqOf, openedInTurn, seriesDay, failedMsg,
} from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";

const timeRange = (e) => (e.allDay ? "Dia todo" : `${hm(e.start)} – ${hm(e.end)}`);

export const EditEvent = (Base) => class extends Base {
  _setForm(changes) {
    if (this._missing && this._missing in changes) this._missing = ""; // escreveu: sai o vermelho
    this._form = { ...this._form, ...changes };
  }

  /**
   * O Salvar recusou o campo vazio (o data-obrigatorio dele: title ou value); a borda vermelha (aria-invalid, até a pessoa escrever) e, no
   * computador, o foco nele; no celular, nunca o foco: só a rolagem até ele, quando está fora da tela.
   */
  async _refuse(field) {
    if (!field) return;
    this._missing = field;
    await this.updateComplete;
    rejectedField(this.renderRoot && this.renderRoot.querySelector(`.sheet [data-obrigatorio="${field}"]`));
  }

  // ------------------------------------------------------------ events: open, create, edit, delete

  _openEvent(e) {
    // a routine done that day (its event already on the next date): today's opens the routine; older ones say when
    if (e.movedDone) {
      if (e.movedDone.item) return this._openIndexItem(e.movedDone.item);
      return this._showToast(`${clip(e.summary, 30)}: feita ${dayLabel(fromYmd(e.movedDone.day), new Date(this._now), { long: false, cap: false })}${e.movedDone.by ? ` por ${e.movedDone.by}` : ""}`);
    }
    if (e.gerencia) {
      this._openSheet("bill", { b: { id: e.gerencia.id, c: e.gerencia } });
      return;
    }
    if (e.todo) {
      this._openTask(e.todo.key);
      return;
    }
    if (e.odisseia) {
      this._openSheet("estreia", { x: e.odisseia });
      return;
    }
    if (e.football) {
      this._openSheet("match", { e });
      return;
    }
    this._medErr = "";
    this._openSheet("event", { ev: e });
  }

  _money(v) {
    return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  }

  /** Form for a new event (optionally on a day/hour or copied from another event). */
  _openForm({ ev = null, date = null, hour = null, cal = null, copy = false, ini = {} } = {}) {
    if (ev && ev.kind) return this._openKindForm({ ev, copy });
    const writable = this._writable();
    if (!writable.length && !(ev && !copy)) {
      this._openSheet("nocal", {});
      return;
    }
    let f;
    if (ev) {
      const sameEnd = ev.allDay ? addDays(ev.end, -1) : ev.end;
      f = {
        mode: copy ? "add" : "edit",
        dup: copy, // O Duplicar cria, mas sem o Adicionar e abrir outro
        cal: copy ? (this._cal(ev.cal) && this._cal(ev.cal).canCreate ? ev.cal : this._defaultCal()) : ev.cal,
        origCal: ev.cal,
        uid: ev.uid,
        rid: copy ? null : ev.rid,
        raw: ev.raw, // Como estava ao abrir, para o Salvar saber se outra pessoa mudou (edit-conflict.js)
        title: ev.summary,
        allDay: ev.allDay,
        date: ymd(ev.start),
        endDate: ev.allDay ? (dayDiff(sameEnd, ev.start) > 0 ? ymd(sameEnd) : "") : !sameDay(ev.start, ev.end) ? ymd(ev.end) : "",
        start: ev.allDay ? "09:00" : hm(ev.start),
        end: ev.allDay ? "10:00" : hm(ev.end),
        repeat: freqOf(ev.rrule),
        rrule: ev.rrule || "",
        cada: ((c) => (c && c.n > 1 ? c : null))(ruleEach(ev.rrule)), // De N em N, o Outro do Repete
        location: ev.location,
        notes: ev.description,
        ...openedInTurn(ev.rrule, ymd(ev.start)),
      };
    } else {
      const d = date ? startOfDay(date) : startOfDay(new Date());
      const now = new Date();
      let h = hour != null ? hour : sameDay(d, now) ? Math.min(23, now.getHours() + 1) : 9;
      const pad = (n) => String(n).padStart(2, "0");
      f = {
        mode: "add",
        cal: cal && this._cal(cal) && this._cal(cal).canCreate ? cal : this._defaultCal(),
        title: "",
        allDay: false,
        date: ymd(d),
        endDate: "",
        start: `${pad(h)}:00`,
        end: `${pad(Math.min(23, h + 1))}:${h + 1 > 23 ? "59" : "00"}`,
        repeat: "",
        rrule: "",
        cada: null,
        location: "",
        notes: "",
      };
      f = this._withStart({ ...f, ...ini });
    }
    // an event that already has a place or notes shows those fields even with Local e observações off
    f.details = !!(String(f.location || "").trim() || String(f.notes || "").trim());
    // O aviso dele (o do Duplicar vai junto)
    f.avisar = f.avisarEra = ev ? this._notifyOf(ev) : null;
    f.avisarOutro = null;
    // A hora de sair
    f.sair = f.sairEra = ev ? this._leaveFrom(ev) : null;
    f.sairOutro = null;
    if (f.sair != null && this._leaveOn()) this._leaveSearch(f.location);
    if (f.mode === "edit") this._whatExisted(ev);
    this._openSheet("form", f);
    if (f.mode === "add" && !f.title) {
      this.updateComplete.then(() => {
        const ta = this.renderRoot.querySelector(".sheet .ev-title-input");
        if (ta) ta.focus();
      });
    }
  }

  /** Repete › Toda semana: os dias da semana (toda terça e quinta); começa com o dia da data, e fica pelo menos um. */
  _renderWeekDays(f) {
    const rule = f.rrule && freqOf(f.rrule) === "WEEKLY" ? f.rrule : "FREQ=WEEKLY";
    const on = weekDaysOf(rule, f.date);
    const toggle = (i) => {
      const next = on.includes(i) ? on.filter((x) => x !== i) : [...on, i];
      if (next.length) this._setForm({ rrule: withWeekDays(rule, next) });
    };
    // os mesmos botões dos dias das rotinas (D S T Q Q S S)
    return html`<div class="wdp-row" role="group" aria-label="Dias da semana">${[0, 1, 2, 3, 4, 5, 6].map(
      (i) => html`<button type="button" class="wdp ${on.includes(i) ? "on" : ""}" aria-pressed=${on.includes(i) ? "true" : "false"} aria-label=${WEEKDAYS_SHORT[i]} @click=${() => toggle(i)}><span class="wdp-l">${"DSTQQSS"[i]}</span><span class="wdp-n">${cap(WEEKDAYS[i])}</span></button>`,
    )}</div>
      ${/* o número do Outro fora da faixa: a regra é a de antes, e a frase dela diria outra coisa */ ""}
      ${f.cada && !eachValid(f.cada) ? nothing : html`<div class="field-hint">${icon("repeat")}<span>${rruleLabel(rule.includes("BYDAY") ? rule : withWeekDays(rule, on), f.allDay)}</span></div>`}`;
  }

  /** Uma das prontas do Repete: o «a cada N» sai da regra; os dias da semana e o fim dela ficam. */
  _readyRepeat(f, repeat) {
    const before = f.rrule && freqOf(f.rrule) === repeat ? ruleEach(f.rrule) : null;
    return { repeat, cada: null, ...(before && before.n > 1 ? { rrule: withEach(f.rrule, { n: 1, unit: before.unit }) } : {}) };
  }

  /** O Outro do Repete, {n, unit}: a regra acompanha o número; com um que não vale, fica a de antes (o Salvar recusa). */
  _repeatEvery(f, each) {
    const c = eachValid(each);
    return { cada: each, repeat: freqOf(rruleOf({ n: 1, unit: each.unit })), rrule: c ? withEach(f.rrule, c) : f.rrule };
  }

  /** The form as a Home Assistant event, or throws a message for the person. */
  _eventFromForm(f, { keepRrule = true } = {}) {
    if (f.kind) return this._kindEvents(f, { keepRrule })[0];
    const title = (f.title || "").trim();
    if (!title) throw Object.assign(new Error("Dê um nome ao compromisso"), { campo: "title" });
    if (!/^\d{4}-\d{2}-\d{2}$/.test(f.date || "")) throw new Error("Escolha a data");
    if (keepRrule && f.cada && !eachValid(f.cada)) throw new Error(`Repete a cada: ${band(f.cada, EVERY_LIMIT).toLowerCase()}`);
    const ev = { summary: title };
    // Semanal com os dias da semana: o evento começa no primeiro dia escolhido (a partir da data), para a primeira vez ser um dos dias (o calendário
    // conta o começo como uma das vezes)
    const weekly = keepRrule && f.repeat === "WEEKLY" && /BYDAY=/.test(f.rrule || "") ? weekDaysOf(f.rrule, f.date) : null;
    if (weekly && !f.rid) {
      const first = firstWeekDay(f.date, weekly);
      if (first !== f.date) {
        const shift = Math.round((fromYmd(first) - fromYmd(f.date)) / 86400000);
        f = { ...f, date: first, endDate: f.endDate && f.endDate > f.date ? ymd(addDays(fromYmd(f.endDate), shift)) : f.endDate };
      }
    }
    if (f.allDay) {
      const last = f.endDate && f.endDate > f.date ? f.endDate : f.date;
      ev.start = f.date;
      ev.end = ymd(addDays(fromYmd(last), 1));
    } else {
      const [sh, sm] = (f.start || "09:00").split(":").map(Number);
      const [eh, at] = (f.end || f.start || "10:00").split(":").map(Number);
      const day = fromYmd(f.date);
      const s = new Date(day.getFullYear(), day.getMonth(), day.getDate(), sh, sm);
      const endDay = f.endDate && f.endDate > f.date ? fromYmd(f.endDate) : day;
      let e = new Date(endDay.getFullYear(), endDay.getMonth(), endDay.getDate(), eh, at);
      if (e <= s) e = addDays(e, 1); // ends after midnight
      if (e - s < 60000) e = new Date(s.getTime() + 30 * 60000);
      ev.start = isoLocal(s);
      ev.end = isoLocal(e);
    }
    if ((f.location || "").trim()) ev.location = f.location.trim();
    if ((f.notes || "").trim()) ev.description = f.notes.trim();
    if (keepRrule) {
      const keep = f.rrule && freqOf(f.rrule) === f.repeat ? f.rrule : f.repeat ? `FREQ=${f.repeat}` : "";
      if (keep) ev.rrule = onRightDay(keep, f.date, seriesDay(f));
    }
    return ev;
  }

  /** outro: o Adicionar e abrir outro, que adiciona e deixa a janela aberta, limpa (o _openOther). */
  async _saveForm(other = false) {
    // a revisão: o Enter de novo (ou a tecla repetida) enquanto grava não salva duas vezes
    if (this._form.saving) return;
    if (this._form.kind) return this._saveKindForm(other);
    let f = this._stripSentence(); // O nome sem a data que ele disse
    let ev, notify;
    try {
      ev = this._eventFromForm(f);
      notify = { ...this._notifyFromForm(f), ...this._leaveForm(f) };
    } catch (err) {
      this._showToast(err.message);
      this._refuse(err.campo);
      return;
    }
    const cal = this._cal(f.cal);
    if (!cal) return this._showToast("Escolha o calendário");
    if (await this._otherChanged(f)) return;
    f = this._form;
    if (f.mode === "edit" && f.rid && cal.canUpdate) {
      // A repeating event: ask what to change. Por cima da janela: o X da pergunta volta para o que foi escrito
      this._openSubSheet("scope", { action: "edit", ...f, event: ev, avisarNovo: notify });
      return;
    }
    const here = this._ofThisWindow({ saving: true });
    try {
      if (f.mode === "add") {
        await this.api.createEvent(f.cal, ev, { ...this._saveNumber(f), ...notify });
        if (other && here()) this._openOther(() => this._openForm({ date: fromYmd(dayNoSentence(f)), cal: f.cal }), f.cal);
        else this._done(`Compromisso criado ${this._onCal(cal)}`, f.cal, ev.start, null, here);
      } else {
        await this._changeEvent(f, ev, notify);
        this._done(f.cal !== f.origCal ? `Compromisso movido ${this._onCal(cal, 24, "para")}` : f.rid && !cal.canUpdate ? "Compromisso salvo · a série recomeça neste dia" : "Compromisso salvo", f.cal, ev.start, null, here);
      }
    } catch (err) {
      if (here()) this._setForm({ saving: false });
      this._showToast(failedMsg("Não consegui salvar", err));
    }
  }

  /**
   * Salva um que já existe, numa ordem só. Quem muda no lugar, troca (o Google, onde a série recomeça neste dia) ou leva para outro calendário é o
   * servidor: nada fica pela metade se a tela fecha ou a conexão cai.
   */
  async _changeEvent(f, ev, more = {}) {
    this._setForm({ pedi: ev });
    await this.api.updateEvent(f.origCal, f.uid, ev, { ...(f.cal !== f.origCal ? { para: f.cal } : {}), antes: f.raw, ...more, ...this._formSheet(f) });
    if (f.cal !== f.origCal) this._store.refresh(f.origCal);
  }

  /** O número desta janela: se a resposta se perde, o Salvar de novo é o mesmo pedido, e o servidor não cria outro. */
  _saveNumber(f) {
    const request = f.pedido || `${Date.now()}-${Math.random()}`;
    this._setForm({ pedido: request });
    return { pedido: request, deNovo: !!f.pedido };
  }

  /** Editar: calendars that change events, and those that create and delete them (Google). */
  _canEdit(calId) {
    const c = this._cal(calId);
    return !!c && (c.canUpdate || (c.canCreate && c.canDelete));
  }

  /**
   * Depois de adicionar, a mesma janela aberta de novo, limpa (abrir: o _openForm, o _openKindForm ou o _openTodoForm, com o que se repete de um
   * para o outro). A janela não fecha: o _openSheet com ela aberta não põe outra entrada no histórico, e o Voltar continua certo. Na janela aberta
   * por outro app (o Adicionar do CorrerIA), desde a 1.188.0 também: ela fica aberta e avisa o adicionado. No Duplicar, não (o dup do formulário).
   */
  _openOther(open, calId) {
    // Também na janela do CorrerIA, que fica aberta e recebe o adicionado com o nome do que foi criado
    const f = this._form || {};
    this._dialogAdded(f.title || f.summary || f.name || "");
    this._haptic("success");
    if (calId) this._store.refresh(calId);
    open();
    this.updateComplete.then(() => {
      const sh = this.renderRoot && this.renderRoot.querySelector(".sheet");
      if (sh) sh.scrollTop = 0;
    });
    this._showToast("Adicionado. Pode adicionar o próximo.");
  }

  /** here: a janela que gravou (o _ofThisWindow); a que a pessoa abriu enquanto o calendário não respondia fica. */
  _done(text, calId, start, action = null, here = null) {
    this._haptic("success");
    if (this._dialog) this._janelaSalvo = true; // The window of the CorrerIA tells {novo: "salvo"}
    this._closeSheet(here);
    this._store.refresh(calId);
    const day = start ? startOfDay(new Date(/^\d{4}-\d{2}-\d{2}$/.test(start) ? fromYmd(start) : start)) : null;
    this._showToast(text, action || (day && this._view().name !== "calendar" ? { label: "Ver", run: () => this._openDay(day) } : null));
  }

  async _applyScope(choice) {
    const f = this._form;
    if (f.saving) return; // O segundo toque, enquanto grava, não muda de novo
    const opts = { recurrenceId: f.rid, range: choice === "future" ? "THISANDFUTURE" : undefined };
    const here = this._ofThisWindow({ saving: true });
    try {
      if (f.action === "edit") {
        let ev = f.event;
        if (choice === "one") ev = this._eventFromForm(f, { keepRrule: false });
        await this.api.updateEvent(f.cal, f.uid, ev, { ...opts, ...f.avisarNovo, ...this._formSheet(f) });
        if (choice !== "one" && f.kind === "remedio" && this._saveMedInfoFromForm) await this._saveMedInfoFromForm(f); // Só a dose mudou no nome: a informação segue
        const failure = await this._saveStockFromForm(f, choice === "one" ? this._seriesStock(f) : {});
        this._done(failure || (choice === "one" ? "Só este compromisso foi alterado" : "Este e os próximos foram alterados"), f.cal, ev.start, null, here);
      } else {
        const r = await this.api.deleteEvent(f.cal, f.uid, { ...(choice === "all" ? {} : opts), antes: f.raw });
        this._done(choice === "all" ? "A série toda foi apagada" : choice === "one" ? "Compromisso apagado" : "Este e os próximos foram apagados", f.cal, null, this._undoDelete([r && r.apagado]), here);
      }
    } catch (err) {
      if (here()) this._setForm({ saving: false });
      this._showToast(failedMsg("Não consegui", err));
    }
  }

  _askDelete(e) {
    if (e.rid) {
      this._openSheet("scope", { action: "delete", cal: e.cal, uid: e.uid, rid: e.rid, raw: e.raw, title: e.summary });
      return;
    }
    const preparation = this._prepOf(e); // As tarefas dos preparativos saem junto, ou ficam
    this._openSheet("confirm", {
      prepN: this._openPreps(preparation),
      prepSai: true,
      title: `Apagar “${clip(e.summary, 28)}”?`,
      text: `${cap(dayLabel(e.start, new Date(this._now)))} · ${timeRange(e)}. O compromisso sai do calendário ${clip((this._cal(e.cal) || {}).name || "", 30)}.${this._anxSt && this._anxSt.chave === `${e.cal}|${e.uid}` && (this._anxSt.lista || []).length ? ` ${this._anxSt.lista.length === 1 ? "O anexo sai junto" : `Os ${this._anxSt.lista.length} anexos saem junto`}.` : ""}`,
      label: "Apagar",
      danger: true,
      run: async () => {
        const { prepSai: prepExits } = this._form || {};
        const here = this._ofThisWindow({ andando: "Apagando…" }); // o segundo toque, com o calendário lento, dizia «Não consegui apagar»
        try {
          const r = await this.api.deleteEvent(e.cal, e.uid, { antes: e.raw });
          if (preparation) await this._prepAfter(`${e.cal}|${e.uid}`, prepExits);
          this._haptic("medium");
          this._closeSheet(here);
          this._store.refresh(e.cal);
          this._showToast("Compromisso apagado", this._undoDelete([r && r.apagado]));
        } catch (err) {
          if (here()) this._setForm({ andando: "" });
          this._showToast(failedMsg("Não consegui apagar", err));
        }
      },
    });
  }

  /**
   * De quem: the people (their calendar: Mais › Avisos › Pessoas e pets), then the calendars of no one (Casa, Família…) by their names; nobody with
   * a calendar: Calendário, as before. The calendar chosen shows at the side.
   */
  _renderWhoseField(f, targets) {
    const people = this._peopleCals(targets);
    const owned = new Set(people.map((x) => x.cal));
    const chip = (id, label) => {
      const c = this._cal(id);
      // O calendário de uma pessoa leva a cor dela (Mais › Família); o de ninguém, a cor dele
      return html`<button class="pick list ${f.cal === id ? "on" : ""}" style=${calColor(this, c)} @click=${() => this._setForm({ cal: id })}><span class="dot"></span><span>${label}</span></button>`;
    };
    const label = people.length ? "De quem" : "Calendário";
    return html`<div class="field whose-field">
      <span class="flabel">${label}${this._cal(f.cal) ? html`<span class="fl-val">· ${this._calLabel(f.cal)}</span>` : nothing}</span>
      <div class="chip-row">${people.map((x) => chip(x.cal, x.name))}${targets.filter((c) => !owned.has(c.id)).map((c) => chip(c.id, c.name))}</div>
    </div>`;
  }

  _renderFormSheet() {
    const f = this._form;
    if (f.kind) return this._renderKindForm();
    const writable = this._writable();
    const targets = f.mode === "edit" ? (f.rid ? writable.filter((c) => c.id === f.cal) : writable.filter((c) => c.id === f.origCal || (this._cal(f.origCal) && this._cal(f.origCal).canDelete))) : writable;
    new Date();
    const weekStart = this._app("week_start", 1);
    // com hora, o fim anda junto (o plantão das 19:00 às 07:00 do dia seguinte continua com 12 horas); no dia inteiro, o Até é um campo à parte
    const setDate = (v) => {
      const end = !f.endDate || f.allDay ? f.endDate : ymd(addDays(fromYmd(f.endDate), dayDiff(fromYmd(v), fromYmd(f.date))));
      this._setForm({ date: v, endDate: end && end < v ? "" : end });
    };
    const setStart = (v) => {
      if (!v) return;
      const toMin = (t) => {
        const [h, m] = t.split(":").map(Number);
        return h * 60 + m;
      };
      const dur = Math.max(15, durationOf(f.start, f.end));
      const e = (toMin(v) + dur) % 1440;
      this._setForm({ start: v, end: `${String(Math.floor(e / 60)).padStart(2, "0")}:${String(e % 60).padStart(2, "0")}` });
    };
    const setDuration = (min) => {
      const [h, m] = f.start.split(":").map(Number);
      const e = Math.min(24 * 60 - 1, h * 60 + m + min);
      this._setForm({ end: `${String(Math.floor(e / 60)).padStart(2, "0")}:${String(e % 60).padStart(2, "0")}`, endDate: "" });
    };
    const toMin = (t) => {
      const [h, m] = (t || "0:0").split(":").map(Number);
      return h * 60 + m;
    };
    const dur = (toMin(f.end) - toMin(f.start) + 1440) % 1440;
    // Manhã, Tarde, Noite: the whole part of the day, with the lengths: one choice of the same kind
    const part = f.endDate ? null : PERIODS.find((p) => f.start === p.span[0] && f.end === p.span[1]) || null;
    const overnight = !f.allDay && !f.endDate && toMin(f.end) <= toMin(f.start);
    return html`
      ${this._sheetHead(f.mode === "add" ? "Adicionar" : "Editar compromisso")}
      ${f.mode === "add" ? this._renderModelChips("") : nothing}
      ${/* O nome antes do Trazer de mensagem ou foto */ ""}
      ${this._titleField("Título", "Ex.: Dentista, Reunião, Aniversário", () => this._saveForm())}
      ${f.mode === "add" && this._aiOn() ? this._renderImportTiles() : nothing}
      ${targets.length > 1 ? this._renderWhoseField(f, targets) : nothing}
      <div class="field">
        <span class="flabel">Começa</span>
        <date-pick .value=${f.date} kind="futuro" .weekStart=${weekStart} .bid=${"cr-date"} .label=${"Começa"} @pick=${(e) => e.detail.value && setDate(e.detail.value)}></date-pick>
      </div>
      <div class="field ev-hours">
        <!-- 1.86.2: Começa is the day; Horário, the hours: the parts of the day and the lengths first, then from and until -->
        <div class="flabel-row"><span class="flabel">Horário<span class="fl-val">· ${f.allDay ? "Dia todo" : f.endDate ? `${f.start} até ${f.end}, ${dateText(f.endDate)}` : part ? part.label : `${f.start} até ${f.end}`}</span></span>
          <label class="mini-switch"><span>Dia todo</span><span class="switch"><input type="checkbox" switch role="switch" .checked=${f.allDay} @change=${(e) => this._setForm({ allDay: e.target.checked, ...this._notifyAllDay(f, e.target.checked) })} aria-label="Dia todo" /><span class="track"></span></span></label>
        </div>
        ${f.allDay
          ? nothing
          : html`<div class="chip-row dur c3" role="group" aria-label="Duração">
                ${PERIODS.map((p) => html`<button class="pick part ${part === p ? "on" : ""}" aria-pressed=${part === p ? "true" : "false"} @click=${() => this._setForm({ start: p.span[0], end: p.span[1], endDate: "" })}>${icon(p.icon)}<span>${p.label}</span></button>`)}
                ${[
                  [15, "15 min"],
                  [30, "30 min"],
                  [60, "1 h"],
                ].map(([m, label]) => html`<button class="pick ${!part && dur === m && !f.endDate ? "on" : ""}" @click=${() => setDuration(m)}>${icon("hourglass")}<span>${label}</span></button>`)}
              </div>
              <div class="time-row">
                ${timeField(f.start, setStart, { label: "Começa" })}
                <span class="tl">até</span>
                ${timeField(f.end, (v) => this._setForm({ end: v }), { label: "Termina" })}
              </div>
              ${overnight ? html`<div class="field-hint">${icon("info")}<span>Termina no dia seguinte.</span></div>` : nothing}
              ${this._renderMatchesWith(f)}`}
        ${this._renderFreeButton()}
      </div>
      ${/* Começa › Horário › Até › Repete */ ""}
      ${f.allDay
        ? html`<div class="field dp-field dp-end">
              <span class="flabel">Até${f.endDate ? html` <span class="tl">· ${plural(dayDiff(fromYmd(f.endDate), fromYmd(f.date)) + 1, "dia", "dias")}</span>` : nothing}</span>
              <date-pick .value=${f.endDate || ""} kind="nenhum" .none=${"Um dia"} .min=${f.date} .weekStart=${weekStart} .bid=${"cr-ate"} .label=${"Até"} @pick=${(e) => this._setForm({ endDate: e.detail.value > f.date ? e.detail.value : "" })}></date-pick>
            </div>`
          : nothing}
      <div class="field">
        ${/* Repete, Todo dia, Toda semana… */ ""}
        <span class="flabel">Repete<span class="fl-val">· ${f.cada ? `A cada ${howMuch(f.cada)}` : repeatsName(f.repeat)}</span></span>
        <div class="seg seg-grid rep-seg" role="radiogroup" aria-label="Repete">${REPEATS.map((r) => {
          const on = !f.cada && f.repeat === r.id;
          return html`<button type="button" class=${on ? "on" : ""} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => this._setForm(this._readyRepeat(f, r.id))}>${icon(r.id ? "repeat" : "x")}<span>${repeatsName(r.id)}</span></button>`;
        })}${/* O Outro abre com a unidade da que estava marcada (o Toda semana, a cada 2 semanas) */ ""}${otherButton({ seg: true, on: !!f.cada, abre: () => !f.cada && this._setForm(this._repeatEvery(f, { n: 2, unit: ruleEach(`FREQ=${f.repeat || "WEEKLY"}`).unit })) })}</div>
        ${f.cada ? otherRow({ e: f.cada, max: EVERY_LIMIT, antes: "A cada", rotulo: "De quanto em quanto tempo se repete", muda: (e) => this._setForm(this._repeatEvery(f, e)) }) : nothing}
        ${f.repeat === "WEEKLY" ? this._renderWeekDays(f) : nothing}
        ${f.rrule && freqOf(f.rrule) === f.repeat && f.repeat !== "WEEKLY" && (!f.cada || eachValid(f.cada)) && rruleLabel(f.rrule, f.allDay) !== (f.cada ? `A cada ${howMuch(f.cada)}` : (REPEATS.find((r) => r.id === f.repeat) || {}).label) ? html`<div class="field-hint">${icon("repeat")}<span>${rruleLabel(f.rrule, f.allDay)}</span></div>` : nothing}
        ${this._shorts(f.repeat)}
      </div>
      ${this._renderNotifyBefore(f)}
      ${/* Com a Hora de sair ligada, o Local aparece também sem o Local e observações */ ""}
      ${this._app("event_details", false) === true || f.details || this._leaveOn()
        ? html`<div class="field fold-txt">
              <span class="flabel">Local${(f.location || "").trim() ? html`<span class="fl-val">· ${f.location.trim()}</span>` : nothing}</span>
              <textarea class="grow" rows="1" aria-label="Local" .value=${f.location} placeholder="Endereço, sala ou link" @keydown=${(e) => e.key === "Enter" && !e.shiftKey && e.preventDefault()} @input=${(e) => this._setForm({ location: e.target.value })} @change=${() => this._leaveChangedPlace()}></textarea>
            </div>
            ${this._renderLeaveTime(f)}`
        : nothing}
      ${this._app("event_details", false) === true || f.details
        ? html`<div class="field fold-txt">
              <span class="flabel">Observações${(f.notes || "").trim() ? html`<span class="fl-val">· ${f.notes.trim().split("\n")[0]}</span>` : nothing}</span>
              <textarea rows="3" aria-label="Observações" .value=${f.notes} placeholder="Detalhes, o que levar…" @input=${(e) => this._setForm({ notes: e.target.value })}></textarea>
            </div>`
        : nothing}
      <div class="sheet-actions">
        ${f.mode === "add" && !f.dup ? html`<button class="btn outline other" ?disabled=${f.saving} @click=${() => this._saveForm(true)}>${icon("plus")}Adicionar e abrir outro</button>` : nothing}
        <button class="btn primary" ?disabled=${f.saving} @click=${() => this._saveForm()}>${icon(f.mode === "add" ? "plus" : "check")}${f.saving ? "Salvando…" : f.mode === "add" ? "Adicionar" : "Salvar"}</button>
      </div>
    `;
  }

  _renderScope() {
    const f = this._form;
    const edit = f.action === "edit";
    const opt = (k, title, sub, danger = false) => html`<button class="imp-opt ${danger ? "danger" : ""}" ?disabled=${!!f.saving} @click=${() => this._applyScope(k)}>
      <span class="imp-ic">${icon(k === "one" ? "calendar-check" : k === "future" ? "calendar-range" : "calendar-x")}</span>
      <span class="imp-tx"><b>${title}</b><small>${sub}</small></span>${icon("chevron-right")}
    </button>`;
    return html`
      ${this._sheetHead(edit ? "Mudar compromisso que se repete" : "Apagar compromisso que se repete")}
      <p class="sheet-note top">“${clip(f.title, 40)}” se repete. O que você quer ${edit ? "mudar" : "apagar"}?</p>
      <div class="imp-options">
        ${opt("one", "Só este compromisso", edit ? "Os outros continuam como estão" : "Os outros continuam na agenda")}
        ${opt("future", "Este e os próximos", edit ? "Os anteriores ficam como estavam" : "Os anteriores continuam na agenda")}
        ${edit ? nothing : opt("all", "Toda a série", "Apaga todas as repetições", true)}
      </div>
    `;
  }
};
