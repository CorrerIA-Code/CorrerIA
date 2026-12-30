// A agenda avisa no celular: o Avisar antes na janela de um compromisso (o aviso fica nos dados do app, não no evento: services/calendar-notices.js), a
// linha dele na ficha, o «Bate com» de quem já tem outro na mesma hora e a chave das Opções.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { BEFORE_MAX, BEFORE_PRESETS, HOUR_OF_DAY, beforeOf, beforeMin, beforeOnDay, beforeText, jaAvisa, timeBefore } from "../../../../rootfs/app/services/notify-before.js";
import { otherButton, otherRow, band } from "../now/other-number.js";
import { addDays, fromYmd, hm } from "../../helpers/util.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const NotifyMixin = (Base) =>
  class extends Base {
    /** O calendário já avisa no celular por outro aplicativo: a pessoa disse. */
    _calNotifies(cal) {
      return jaAvisa((this._prefs || {}).calendars, cal) === true;
    }

    /** A pergunta, uma vez por calendário, embaixo do primeiro aviso escolhido nele. */
    _renderJaAvisa(cal) {
      const c = this._cal(cal);
      if (!c || typeof c.avisa === "boolean") return nothing;
      const answers = (notifies) => this._saveCalPrefs(cal, { avisa: notifies });
      return html`<div class="field-hint" data-ja-avisa>${icon("info")}<span>O calendário ${c.name} já avisa no celular por outro aplicativo, como o do Google ou o do Outlook? Com os dois, o aviso chega em dobro.</span></div>
        <div class="chip-row grid" role="group" aria-label="${c.name} já avisa no celular?">
          <button type="button" class="pick" @click=${() => answers(true)}>${icon("check")}<span>Já avisa</span></button>
          <button type="button" class="pick" @click=${() => answers(false)}>${icon("x")}<span>Não avisa</span></button>
        </div>`;
    }

    /** O aviso de um compromisso, em minutos; null: nenhum. O só deste dia vale mais que o da série. */
    _notifyOf(e) {
      if (!e || !e.uid || e.kind || this._calNotifies(e.cal)) return null;
      const a = this._ix().avisar || {};
      const min = a[e.key] === undefined ? a[`${e.cal}|${e.uid}`] : a[e.key];
      return min == null || min < 0 ? null : min;
    }

    /** O da janela para o Salvar: {avisar: os minutos, ou null}; {}: nada mudou. Um número fora da faixa recusa, com a frase. */
    _notifyFromForm(f) {
      if (this._calNotifies(f.cal)) return {};
      const min = f.avisarOutro ? beforeMin(f.avisarOutro) : f.avisar;
      if (f.avisarOutro && min == null) throw new Error(`Avisar antes: ${band(f.avisarOutro, BEFORE_MAX).toLowerCase()}`);
      const [v, was] = [min, f.mode === "edit" ? f.avisarEra : null].map((x) => (x == null ? null : x));
      return v === was ? {} : { avisar: v };
    }

    /** O Dia todo ligado ou desligado: o aviso em minutos vira o do próprio dia, e o do dia, 1 hora antes. */
    _notifyAllDay(f, allDay) {
      return { avisar: beforeOnDay(f.avisarOutro ? beforeMin(f.avisarOutro) : f.avisar, allDay), avisarOutro: null };
    }

    _renderNotifyBefore(f) {
      if (this._calNotifies(f.cal)) return nothing;
      const ready = BEFORE_PRESETS[f.allDay ? 1 : 0];
      const isReady = !f.avisarOutro && (f.avisar == null || ready.some(([m]) => m === f.avisar));
      const other = f.avisarOutro || (isReady ? null : beforeOf(f.avisar));
      const spoken = other ? beforeMin(other) : f.avisar;
      const brand = (min) => this._setForm({ avisar: min, avisarOutro: null });
      const bt = (min, name, ic) => {
        const on = !other && (f.avisar == null ? null : f.avisar) === min;
        return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => brand(min)}>${icon(ic)}<span>${name}</span></button>`;
      };
      const max = f.allDay ? { dias: BEFORE_MAX.dias } : BEFORE_MAX;
      return html`<div class="field" data-f="avisar">
        <span class="flabel">Avisar antes<span class="fl-val">· ${spoken == null ? (other ? "Outro" : "Não") : spoken === 0 ? "No dia" : timeBefore(spoken)}</span></span>
        <div class="chip-row ${f.allDay ? "c4" : "five-cols"}">
          ${bt(null, "Não", "x")}${ready.map(([m, name]) => bt(m, name, "bell"))}
          ${otherButton({ on: !!other, dito: other && spoken != null ? timeBefore(spoken) : "", abre: () => !other && this._setForm({ avisarOutro: beforeOf(f.allDay ? 2 * 1440 : f.avisar && f.avisar < 1440 ? f.avisar : 30) }) })}
        </div>
        ${other ? otherRow({ e: other, max, depois: "antes", rotulo: "Quanto antes avisar", muda: (e) => this._setForm({ avisarOutro: e }) }) : nothing}
        ${spoken == null ? nothing : html`<div class="field-hint">${icon("bell")}<span>${this._notifyWho(f)}</span></div>${this._renderJaAvisa(f.cal)}`}
      </div>`;
    }

    /** Embaixo do aviso escolhido: em que celular ele chega e, no de dia todo, a hora. */
    _notifyWho(f) {
      const owner = (this._peopleCals().find((x) => x.cal === f.cal) || {}).name || "";
      const who = owner ? this._phoneOwner(owner) : ((this._ix().people || []).some((p) => p.phone) ? "todos" : "");
      const { ha, ninguemTem: nobodyHas } = window.appsDoSite.casa();
      if (!who) return !owner ? nobodyHas : ha ? `Nenhum celular ligado a ${owner} no Home Assistant.` : `Nenhum aparelho de ${owner} recebe avisos. Para ligar, abra A sua conta nesse aparelho.`;
      return `Chega ${f.allDay ? `às ${HOUR_OF_DAY}h ` : ""}${who === "todos" ? "nos celulares de todos da casa" : `no celular de ${who}`}.`;
    }

    /** Na ficha: «Avisa 1 hora antes». */
    _renderNotifyFact(e) {
      const min = this._notifyOf(e);
      return min == null ? nothing : html`<div class="fact">${icon("bell-ring")}<span>${min === 0 ? "Avisa no dia, às 9h" : `Avisa ${beforeText(min)}`}</span></div>`;
    }

    /** Os compromissos do mesmo calendário na hora do da janela (os com hora; os remédios, as rotinas e ele mesmo, não). */
    _matchesWith(f) {
      if (f.allDay || !/^\d{4}-\d{2}-\d{2}$/.test(f.date || "") || !this._store) return [];
      const no = (day, h) => {
        const [hh, mm] = String(h || "").split(":").map(Number);
        const d = fromYmd(day);
        return new Date(d.getFullYear(), d.getMonth(), d.getDate(), hh || 0, mm || 0);
      };
      const s = no(f.date, f.start);
      let e = no(f.endDate && f.endDate > f.date ? f.endDate : f.date, f.end);
      if (e <= s) e = addDays(e, 1);
      this._store.ensure(s, addDays(e, 1));
      return this._store.query(s, e, [f.cal]).filter((x) => !x.allDay && !x.kind && !(f.mode === "edit" && x.uid === f.uid));
    }

    _renderMatchesWith(f) {
      const [x, ...more] = this._matchesWith(f);
      return x ? html`<div class="field-hint" data-bate>${icon("info")}<span>Bate com ${x.summary}, ${hm(x.start)}${more.length ? ` e mais ${more.length}` : ""}</span></div>` : nothing;
    }

    /** Configurações › Opções: quem é do calendário fica sabendo do que os outros mudam nele. */
    _renderCalendarNotices() {
      const on = this._app("agenda_mudou", false) === true;
      return html`<div class="panel" id="avisos-agenda">
        ${this._secHead("bell", "Avisos da agenda no celular", html`O <b>Avisar antes</b> fica em cada compromisso.`)}
        <div class="row switch-row">
          <div class="grow"><div class="label">Avisar quando outra pessoa mudar</div><div class="hint">Se alguém adiciona, muda ou apaga um compromisso seu, chega no seu celular.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(ev) => this._saveAppPrefs({ agenda_mudou: ev.target.checked ? true : null })} aria-label="Avisar quando outra pessoa mudar" /><span class="track"></span></label>
        </div>
      </div>`;
    }
  };
