// Os dois recursos de Mais › Configurações › Opções › No Agora, desligados de início: Tenho um tempinho: o cartão com 10 min, 20 min, 1 hora e
// Outro, e até três tarefas que cabem. Cada tarefa tem quanto tempo leva: a pessoa diz no Editar tarefa ou, com o Usar IA, a IA dá um palpite, uma
// vez. Rever as paradas: uma vez por mês, o Agora oferece rever o que está na lista há mais tempo que o Parada depois de, uma por vez: Fazer nesta semana, Deixar para
// depois ou Não preciso mais. O servidor guarda pelo nome da tarefa (services/per-task.js). Mixed into <resolvia-panel>.
import { html, live, nothing, repeat, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { addDays, clip, dayDiff, dueInfo, F, fromYmd, has, isDone, keyOf, parseDue, plural, why, numberOnly, ymd } from "../helpers/util.js";
import { stripMark } from "./points.js";
import { ageText } from "../../../rootfs/app/services/start-here.js";
import { alreadyAsks, staleAfter, STALE_DAYS, STALE_RANGE, TIME_BATCH, TIME_MAX, isTimeOk } from "../../../rootfs/app/services/per-task.js";
import { taskKey } from "../../../rootfs/app/helpers/task-key.js";
import { loadInto, saveTask } from "../core/load.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;

/** «20 min», «1 h», «1 h 30 min» */
export const timeTxt = (m) => [m >= 60 ? `${Math.floor(m / 60)}\u00a0h` : "", m % 60 || m < 60 ? `${m % 60}\u00a0min` : ""].filter(Boolean).join(" ");
const PRESETS = [10, 20, 60]; // os do cartão
const BATCH_SIZE = [5, 10, 15, 20, 30, 45, 60, 120]; // os do Editar tarefa
const THEY_FIT = 3; // quantas o cartão mostra por vez
const MONTH = 30; // dias até o Agora oferecer de novo
const STALE_CHOICES = [15, 30, 60, 90];
const label = (m) => (m === 60 ? "1 hora" : m === 120 ? "2 horas" : timeTxt(m));

/** O sábado desta semana (no próprio sábado, a sexta que vem): sempre dentro dos próximos 7 dias. */
export const thisWeek = (now = new Date()) => ymd(addDays(now, 6 - now.getDay() || 6));

export const OnNowMixin = (Base) =>
  class extends Base {
    _loadFromTask() {
      return loadInto(this, "resolvia/tarefa/get", (r) => (this._daTarefa = r), () => (this._daTarefa = this._daTarefa || {}));
    }

    _stored(field, listId, summary) {
      const map = ((this._daTarefa || {})[field] || {})[listId];
      return (map && map[taskKey(summary)]) || null;
    }

    /** Guarda em várias ([{entity_id, summary, valor, previous_summary?}]); true quando foi. */
    _storesInTasks(field, items, what) {
      return saveTask(this, { type: "resolvia/tarefa/set", campo: field, itens: items }, (r) => (this._daTarefa = r), what);
    }

    // ------------------------------------------------------------ Opções › No Agora

    _renderNoAgoraOption(sw) {
      return html`<div class="panel" id="no-agora">
        ${this._secHead("house", "No Agora")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("hourglass", "lbl-ic")}Tenho um tempinho</div><div class="hint" style="white-space:normal">Diga quanto tempo você tem, e o Agora mostra o que cabe nele.${this._aiOn() ? " A IA dá um palpite de quanto cada tarefa leva." : ""}</div></div>
          ${sw(this._timeOn(), "Tenho um tempinho", (e) => this._saveAppPrefs({ tempo_on: e.target.checked ? true : null }))}
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("list-restart", "lbl-ic")}Rever as paradas</div><div class="hint" style="white-space:normal">Uma vez por mês, o Agora pergunta se ainda vale o que está parado há muito tempo.</div></div>
          ${sw(this._reviewOn(), "Rever as paradas", (e) => this._saveAppPrefs({ rever_on: e.target.checked ? true : null }))}
        </div>
        ${this._renderStaleDays()}
      </div>`;
    }

    /** Parada depois de: vale para o Rever as paradas, os Gráficos, o Relatório, o sensor e o CorrerIA. */
    _renderStaleDays() {
      const days = this._staleDays();
      const other = this._paradaOutro || !STALE_CHOICES.includes(days);
      return html`<div class="field" id="stale-days">
        <span class="flabel" id="stale-days-l">${icon("calendar-clock", "lbl-ic")}Parada depois de</span>
        <div class="due-who" role="radiogroup" aria-labelledby="stale-days-l">
          ${STALE_CHOICES.map((n) => html`<button type="button" class="pick ${!other && days === n ? "on" : ""}" role="radio" aria-checked=${!other && days === n ? "true" : "false"} @click=${() => this._changeStaleDays(n)}>${icon("calendar-days")}<span>${n} dias</span></button>`)}
          <button type="button" class="pick ${other ? "on" : ""}" role="radio" aria-checked=${other ? "true" : "false"} @click=${() => this._changeStaleDays(days, true)}>${icon("pencil")}<span>Outro</span></button>
        </div>
        ${other
          ? html`<div class="time-row">
              <input type="text" inputmode="numeric" maxlength="4" class="num" aria-label="Quantos dias na lista" .value=${live(String(days))} @input=${numberOnly} @change=${(e) => this._changeStaleDays(Math.max(STALE_RANGE[0], Math.min(STALE_RANGE[1], parseInt(e.target.value, 10) || STALE_DAYS)), true)} />
              <span class="tl">dias na lista</span>
            </div>`
          : nothing}
        <p class="field-hint">${icon("info")}<span>Muda também o que os Gráficos e o Relatório mostram como parado.</span></p>
      </div>`;
    }

    _staleDays() {
      return staleAfter({ paradas_dias: this._app("paradas_dias", null) });
    }

    /** outro: o campo livre fica à vista, também com um número dos botões. */
    _changeStaleDays(n, other = false) {
      this._haptic("light");
      this._paradaOutro = other;
      this.requestUpdate();
      if (n !== this._staleDays()) this._saveAppPrefs({ paradas_dias: n === STALE_DAYS ? null : n });
    }

    // ------------------------------------------------------------ Tenho um tempinho

    _timeOn() {
      return this._app("tempo_on", false) === true;
    }

    /** {m, ia} de uma tarefa, ou null; também com a chave desligada: um nome novo leva junto. */
    _timeRaw(listId, summary) {
      const t = isTimeOk(this._stored("tempos", listId, summary));
      return t && t.ia && !this._aiOn() ? null : t; // sem a IA, o palpite dela espera guardado
    }

    async _saveTaskTime(listId, summary, g, previous = null) {
      const now = isTimeOk(g.tempo);
      const before = isTimeOk(g.tempoOrig);
      if (JSON.stringify(now) === JSON.stringify(before) && !(previous && before)) return;
      await this._storesInTasks("tempos", [{ entity_id: listId, summary, valor: now, ...(previous != null ? { previous_summary: previous } : {}) }], "o tempo");
    }

    /** O campo do Editar tarefa e da Nova tarefa. */
    _renderTimeField(f) {
      if (!this._timeOn() || f.mirrored) return nothing;
      const t = isTimeOk(f.tempo);
      const m = t ? t.m : 0;
      const other = f.tempoOpen || (m > 0 && !BATCH_SIZE.includes(m));
      const put = (v) => this._setForm({ tempo: v ? { m: v } : null, tempoOpen: false });
      return html`<div class="field" data-vazio="Não sei">
        <span class="flabel">${icon("hourglass", "lbl-ic")}Quanto tempo leva</span>
        <div class="chip-row grid pts-row">
          ${BATCH_SIZE.map((v) => html`<button class="pick ${m === v && !other ? "on" : ""}" aria-pressed=${m === v && !other ? "true" : "false"} @click=${() => put(m === v && !other ? 0 : v)}>${icon("clock")}<span>${label(v)}</span></button>`)}
          <button class="pick ${other ? "on" : ""}" aria-pressed=${other ? "true" : "false"} @click=${() => (other ? put(0) : this._setForm({ tempoOpen: true, tempo: m ? { m } : null }))}>${icon("pencil")}<span>Outro</span></button>
        </div>
        ${other
          ? html`<div class="time-row">
              <input type="text" inputmode="numeric" maxlength="3" class="num" aria-label="Quantos minutos" .value=${String(m || "")} @input=${(e) => this._setForm({ tempoOpen: true, tempo: isTimeOk(Math.min(TIME_MAX, parseInt(numberOnly(e), 10) || 0)) })} />
              <span class="tl">minutos</span>
            </div>`
          : nothing}
        ${t && t.ia ? html`<div class="field-hint">${icon("sparkles")}<span>Palpite da IA. Toque no certo para mudar.</span></div>` : nothing}
      </div>`;
    }

    /** As pendentes que são da casa (sem as de um serviço de fora), das mais urgentes para as outras. */
    _forTheTime() {
      return this._ranking().rows.filter((r) => !this._externalOf(r.l.id, r.i.summary));
    }

    /** O toque num tempo (o mesmo de novo: fecha). */
    _chooseShortTime(min, other = false) {
      const t = this._tempinho || {};
      const same = other ? t.outro : !t.outro && t.min === min;
      this._tempinho = same ? null : { min, outro: other, pula: 0 };
      this._haptic("light");
      this.requestUpdate();
      if (!same && !other) this._guessTimes();
    }

    _otherShortTime(e) {
      const min = Math.min(TIME_MAX, parseInt(numberOnly(e), 10) || 0);
      this._tempinho = { min, outro: true, pula: 0 };
      this.requestUpdate();
      clearTimeout(this._tempinhoTimer);
      if (min) this._tempinhoTimer = setTimeout(() => this._guessTimes(), 900); // o resto do número ainda vem
    }

    /** O palpite da IA, para as que não têm tempo: até 80 por vez, as mais urgentes primeiro. */
    async _guessTimes(rows = this._forTheTime()) {
      if (!this._aiOn() || !this.hass || !this.hass.resolvia || this._tempoPensa || !this._aiInfo().ready) return;
      const items = rows.filter((r) => !this._timeRaw(r.l.id, r.i.summary)).slice(0, TIME_BATCH);
      if (!items.length) return;
      this._tempoPensa = true;
      this._tempoErro = "";
      this.requestUpdate();
      try {
        this._daTarefa = await this.hass.callWS({ type: "resolvia/tarefa/tempos_ia", itens: items.map((r) => ({ key: `${r.l.id}|${r.i.summary}`, lista: r.l.name, texto: r.i.summary })) });
      } catch (err) {
        this._tempoErro = why(err, "Não consegui falar com a IA. Tente de novo.");
      }
      this._tempoPensa = false;
      this.requestUpdate();
    }

    _renderLittleWhile() {
      if (!this._timeOn()) return nothing;
      const rows = this._forTheTime();
      if (!rows.length) return nothing;
      const t = this._tempinho || {};
      const with_ = rows.map((r) => ({ ...r, tempo: this._timeRaw(r.l.id, r.i.summary) })).filter((r) => r.tempo);
      const theyFit = t.min ? with_.filter((r) => r.tempo.m <= t.min) : [];
      const skips = theyFit.length > t.pula ? t.pula : 0;
      const view = theyFit.slice(skips, skips + THEY_FIT);
      const empty = this._tempoPensa ? "" : with_.length ? `Nada cabe em ${timeTxt(t.min)}.` : this._tempoErro ? "" : "Nenhuma tarefa diz quanto tempo leva. Abra uma e escolha em Quanto tempo leva.";
      const bt = (on, ic, name, run) => html`<button class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${run}>${icon(ic)}<span>${name}</span></button>`;
      return html`<div class="panel items short-while">
        <div class="more-head"><span class="more-ic" aria-hidden="true">${icon("hourglass")}</span><h2>Quanto tempo você tem?</h2></div>
        <div class="chip-row grid short-while-op" role="group" aria-label="Quanto tempo você tem?">
          ${PRESETS.map((m) => bt(!t.outro && t.min === m, "clock", label(m), () => this._chooseShortTime(m)))}
          ${bt(!!t.outro, "pencil", "Outro", () => this._chooseShortTime(0, true))}
        </div>
        ${t.outro
          ? html`<div class="field"><div class="time-row"><input type="text" inputmode="numeric" maxlength="3" class="num" aria-label="Quantos minutos você tem" .value=${String(t.min || "")} @input=${(e) => this._otherShortTime(e)} /><span class="tl">minutos</span></div></div>`
          : nothing}
        ${t.min
          ? html`${repeat(view, (r) => r.l.id + (r.i.uid || r.i.summary), (r) => this._renderItem(r.l, r.i, { showList: true, why: `${r.tempo.ia ? "Cerca de " : ""}${timeTxt(r.tempo.m)}`, whyIcon: "clock" }))}
              ${!view.length && empty ? html`<p class="ai-note">${empty}</p>` : nothing}
              ${this._tempoErro ? html`<p class="ai-note err">${this._tempoErro}</p>` : nothing}
              ${this._tempoPensa ? html`<p class="ai-note" role="status">${icon("loader-circle", "ai-spin")} Vendo quanto tempo leva cada uma…</p>` : nothing}
              ${theyFit.length > THEY_FIT ? html`<div class="ai-actions start-acts"><button class="btn outline sm" @click=${() => ((this._tempinho = { ...t, pula: skips + THEY_FIT }), this.requestUpdate())}>${icon("rotate-ccw")}Mostrar outras</button></div>` : nothing}`
          : nothing}
      </div>`;
    }

    // ------------------------------------------------------------ Rever as paradas («Ainda vale?»)

    _reviewOn() {
      return this._app("rever_on", false) === true;
    }

    /** As paradas que dá para decidir aqui, da mais velha para a mais nova: sem prazo de hoje em diante, sem repetição, e que não vêm do CronologIA nem de uma integração do Home Assistant (a data de lá é desde quando). */
    _stops(now = new Date()) {
      const today = ymd(now);
      const out = [];
      for (const l of this._suggestLists()) {
        for (const i of l.items) {
          if (isDone(i) || !i.uid || this._sinceDate(l, i)) continue;
          const days = this._ageOf(l, i, now);
          const due = !l.noDue && l.canDue && i.due ? parseDue(i.due) : null;
          if (days == null || days <= this._staleDays() || (due && dayDiff(due.date, now) >= 0) || this._ruleFor(l.id, i) || this._mirrored(l.id, i.uid)) continue;
          if (alreadyAsks(this._stored("depois", l.id, i.summary), today)) out.push({ l, i, dias: days });
        }
      }
      return out.sort((a, b) => b.dias - a.dias || a.i.summary.localeCompare(b.i.summary, "pt-BR"));
    }

    /** O cartão aparece uma vez por mês para cada pessoa: depois do Agora não ou do fim, só dali a 30 dias. */
    _reviewToday(now = new Date()) {
      const at = (this._app("rever_em", null) || {})[this._nowKey()];
      return !at || !fromYmd(at) || -dayDiff(at, now) >= MONTH;
    }

    _reviewMark() {
      return this._saveAppPrefs({ rever_em: { ...(this._app("rever_em", null) || {}), [this._nowKey()]: ymd(new Date()) } });
    }

    _renderReview() {
      if (!this._reviewOn() || !this._reviewToday()) return nothing;
      const n = this._stops().length;
      if (!n) return nothing;
      return html`<div class="panel recheck">
        <div class="more-head"><span class="more-ic" aria-hidden="true">${icon("list-restart")}</span><h2>Ainda vale?</h2></div>
        <p class="recheck-txt">${n === 1 ? "1 tarefa está parada" : `${n} tarefas estão paradas`} há mais de ${this._staleDays()} dias.</p>
        <div class="ai-actions start-acts">
          <button class="btn outline sm" @click=${() => this._reviewNotNow()}>${icon("clock")}Agora não</button>
          <button class="btn primary sm" @click=${() => this._openReview()}>${icon("list-restart")}Rever</button>
        </div>
      </div>`;
    }

    async _reviewNotNow() {
      const was = this._app("rever_em", null);
      this._haptic("light");
      await this._reviewMark();
      this._showToast("Pergunto de novo no mês que vem.", { label: "Desfazer", run: () => this._saveAppPrefs({ rever_em: was }) });
    }

    _openReview() {
      this._openSheet("rever", { total: this._stops().length, fiz: 0, depois: 0, saiu: 0 });
    }

    /** A decisão de uma: na tela já aparece a próxima; o Desfazer volta a tarefa e a conta. */
    async _reviewDecide(which, r) {
      if (this._form.busy) return;
      const { l, i } = r;
      this._setForm({ busy: true });
      this._haptic(which === "saiu" ? "warning" : "light");
      let back = null;
      if (which === "fiz") {
        const was = parseDue(i.due) || {};
        const newItem = { date: thisWeek(), time: was.time || null };
        if (await this._putDueDate(l, keyOf(i), newItem, i.due)) back = () => this._putDueDate(l, keyOf(i), was, i.due);
      } else if (which === "depois") {
        const put = (value) => this._storesInTasks("depois", [{ entity_id: l.id, summary: i.summary, valor: value }], "o que ficou para depois");
        const was = this._stored("depois", l.id, i.summary);
        if (await put(ymd(new Date()))) back = () => put(was);
      } else {
        const [had] = await this._deletes(l, [i]);
        if (had) back = has(l.features, F.CREATE) ? () => this._givesBack({ l, item: i, tinha: had }) : () => {};
      }
      const here = this._sheet === "rever";
      if (here) this._setForm({ busy: false, ...(back ? { [which]: this._form[which] + 1 } : {}) });
      if (!back) return;
      const says = { fiz: `“${clip(i.summary, 28)}” ficou para esta semana`, depois: `“${clip(i.summary, 28)}” ficou para depois`, saiu: `“${clip(i.summary, 28)}” saiu da lista` }[which];
      const undoes = async () => {
        await back();
        if (this._sheet === "rever") this._setForm({ [which]: Math.max(0, this._form[which] - 1) });
        else if (!this._reviewToday()) this._saveAppPrefs({ rever_em: null });
      };
      this._showToast(says, which === "saiu" && !has(l.features, F.CREATE) ? null : { label: "Desfazer", run: undoes });
      if (here && !this._stops().length) this._reviewMark(); // acabou: só no mês que vem
    }

    _renderReview1(r) {
      const { l, i, dias: days } = r;
      const f = this._form;
      const d = !l.noDue && l.canDue && i.due ? dueInfo(i.due) : null;
      const notesList = stripMark(i.description).trim();
      const can = this._canSnooze(l, i);
      const bt = (which, ic, name, says, cls = "") => html`<button class="recheck-op ${cls}" ?disabled=${!!f.busy} @click=${() => this._reviewDecide(which, r)}>${icon(ic)}<span><b>${name}</b><small>${says}</small></span></button>`;
      const already = f.fiz + f.depois + f.saiu;
      return html`
        <p class="instructions-n">${Math.min(already + 1, Math.max(f.total, already + 1))} de ${Math.max(f.total, already + 1)}</p>
        <p class="recheck-name">${i.summary}</p>
        <p class="recheck-where">${l.name} · na lista há ${ageText(days)}${d ? ` · prazo: ${d.text.charAt(0).toLowerCase()}${d.text.slice(1)}` : ""}</p>
        ${notesList ? html`<p class="recheck-notes">${clip(notesList, 200)}</p>` : nothing}
        <div class="recheck-ops">
          ${can ? bt("fiz", "calendar-check", "Fazer nesta semana", `Com prazo até ${this._weekdayOf(thisWeek())}.`) : nothing}
          ${bt("depois", "clock", "Deixar para depois", "Pergunto de novo daqui a 3 meses.")}
          ${has(l.features, F.DELETE) ? bt("saiu", "trash", "Não preciso mais", "Sai da lista.", "risk") : nothing}
        </div>`;
    }

    /** «sábado, 02/01» */
    _weekdayOf(iso) {
      const d = fromYmd(iso);
      return `${["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"][d.getDay()]}, ${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
    }

    _renderReviewSheet() {
      const f = this._form;
      const [r] = this._stops();
      const account = [f.fiz && `${f.fiz} para esta semana`, f.depois && `${f.depois} para depois`, f.saiu && plural(f.saiu, "fora da lista", "fora da lista")].filter(Boolean);
      return html`
        <div class="sheet-head">
          <h3 class="display">${icon("list-restart", "sh-ic")}Ainda vale?</h3>
          <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
        </div>
        ${r
          ? this._renderReview1(r)
          : html`<div class="empty"><div class="emoji-icon">${icon("circle-check")}</div><h3>Tudo revisto</h3>${account.length ? html`<p>${account.join(", ")}.</p>` : nothing}</div>
              <div class="sheet-actions"><button class="btn primary" @click=${() => this._requestClose()}>${icon("check")}Pronto</button></div>`}
      `;
    }
  };
