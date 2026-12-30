// A Hora de sair: a escolha embaixo do Local na janela de um compromisso (fica nos dados do app, como o Avisar antes: services/leave-notice.js), o
// lugar achado, a linha da ficha e o cartão das Integrações.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { beforeOf, beforeMin, timeBefore } from "../../../../rootfs/app/services/notify-before.js";
import { ARRIVE_MAX, ARRIVE_PRESETS, arriveText, cleanArrive, canLeave } from "../../../../rootfs/app/services/leave-time.js";
import { otherButton, otherRow, band } from "../now/other-number.js";
import { hm } from "../../helpers/util.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const ofOther = (o) => cleanArrive(beforeMin(o));

export const LeaveMixin = (Base) =>
  class extends Base {
    /** Ligada nas Integrações, e com o EconomIA dando o trânsito. */
    _leaveOn() {
      return this._app("sair_on", false) === true && !!(this._ix().sair || {}).tem;
    }

    /** Quanto antes chegar, em minutos; null: sem aviso. O só deste dia vale mais que o da série. */
    _leaveFrom(e) {
      const src = (this._ix().sair || {}).de || {};
      if (!e || !e.uid || e.kind) return null;
      const min = src[e.key] === undefined ? src[`${e.cal}|${e.uid}`] : src[e.key];
      return min == null || min < 0 ? null : min;
    }

    /** O da janela para o Salvar: {sair: os minutos, ou null}; {}: nada mudou. Sem lugar para ir, o aviso sai. */
    _leaveForm(f) {
      if (!this._leaveOn()) return {};
      const min = f.sairOutro ? ofOther(f.sairOutro) : f.sair;
      const goes = canLeave(f);
      if (goes && f.sairOutro && min == null) throw new Error(`Avisar a hora de sair: ${band(f.sairOutro, ARRIVE_MAX).toLowerCase()}`);
      const [v, was] = [goes ? min : null, f.mode === "edit" ? f.sairEra : null].map((x) => (x == null ? null : x));
      return v === was ? {} : { sair: v };
    }

    /** O lugar que o EconomIA acha para o que está escrito no Local: uma pergunta para cada texto. */
    async _leaveSearch(local) {
      const k = String(local || "").trim();
      this._sairLugares = this._sairLugares || new Map();
      if (!k || this._sairLugares.has(k)) return;
      this._sairLugares.set(k, { busca: true });
      this.requestUpdate();
      try {
        this._sairLugares.set(k, await this.api.placeOfLocation(k));
      } catch (err) {
        this._sairLugares.set(k, { erro: err.message || "Não consegui procurar o lugar." });
        setTimeout(() => this._sairLugares.delete(k), 30000); // o mesmo Local pode perguntar de novo
      }
      this.requestUpdate();
    }

    /** Saiu do Local com o aviso escolhido: procura o lugar novo. */
    _leaveChangedPlace() {
      const f = this._form || {};
      if (this._leaveOn() && canLeave(f) && (f.sair != null || f.sairOutro)) this._leaveSearch(f.location);
    }

    _renderLeaveTime(f) {
      if (!this._leaveOn() || !canLeave(f)) return nothing;
      const other = f.sairOutro || (f.sair == null || ARRIVE_PRESETS.some(([m]) => m === f.sair) ? null : beforeOf(f.sair));
      const spoken = other ? ofOther(other) : f.sair;
      const change = (o) => {
        this._setForm(o);
        if (o.sair != null || o.sairOutro) this._leaveSearch(f.location);
      };
      const bt = (min, name, ic) => {
        const on = !other && (f.sair == null ? null : f.sair) === min;
        return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => change({ sair: min, sairOutro: null })}>${icon(ic)}<span>${name}</span></button>`;
      };
      const place = (this._sairLugares || new Map()).get(String(f.location).trim());
      return html`<div class="field" data-f="sair">
        <span class="flabel">Avisar a hora de sair, para chegar<span class="fl-val">· ${spoken == null ? (other ? "Outro" : "Não") : spoken ? arriveText(spoken) : "Na hora"}</span></span>
        <div class="chip-row five-cols">
          ${bt(null, "Não", "x")}${ARRIVE_PRESETS.map(([m, name]) => bt(m, name, "car"))}
          ${otherButton({ on: !!other, dito: other && spoken != null ? `${timeBefore(spoken)} antes` : "", abre: () => !other && change({ sairOutro: beforeOf(f.sair || 30) }) })}
        </div>
        ${other ? otherRow({ e: other, max: ARRIVE_MAX, depois: "antes", rotulo: "Quanto antes chegar", muda: (e) => this._setForm({ sairOutro: e }) }) : nothing}
        ${spoken == null && !other ? nothing : html`<div class="field-hint" data-lugar>${icon(place && place.erro ? "info" : "map-pin")}<span>${!place ? "O CronologIA acha o lugar pelo Local." : place.busca ? "Procurando o lugar…" : place.erro || [place.lugar, place.endereco, place.credito].filter(Boolean).join(" · ")}</span></div>
              <div class="field-hint">${icon("bell")}<span>${this._notifyWho({ cal: f.cal })}</span></div>`}
      </div>`;
    }

    /** Na ficha: «Saia às 14:10 · 35 minutos de carro» ou, antes de saber, «Avisa a hora de sair, para chegar na hora». */
    _renderLeaveFact(e) {
      const min = this._leaveOn() && !e.allDay ? this._leaveFrom(e) : null;
      if (min == null || !canLeave(e)) return nothing;
      const a = ((this._ix().sair || {}).agora || {})[e.key];
      return html`<div class="fact">${icon("car")}<span>${a && a.sai > this._now ? `Saia às ${hm(new Date(a.sai))} · ${timeBefore(a.min)} de carro${a.credito ? ` · ${a.credito}` : ""}` : `Avisa a hora de sair, para chegar ${arriveText(min)}`}</span></div>`;
    }

    /** Configurações › Integrações › Hora de sair. */
    _renderLeavePanel() {
      const on = this._app("sair_on", false) === true;
      return html`<div class="panel" id="sair">
        ${this._secHead("car", "Hora de sair", "O celular avisa quando sair de casa, com o trânsito.")}
        ${(this._ix().sair || {}).tem
          ? html`<div class="row switch-row">
              <div class="grow"><div class="label">Avisar a hora de sair</div><div class="hint">Você escolhe em cada compromisso com Local.</div></div>
              <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(ev) => this._saveAppPrefs({ sair_on: ev.target.checked ? true : null })} aria-label="Avisar a hora de sair" /><span class="track"></span></label>
            </div>`
          : html`<div class="field-hint">${icon("info")}<span>O trânsito vem do EconomIA. Lá, ligue Mais › Configurações › Integrações › Mais fontes de preço › TomTom › Hora de sair do CronologIA.</span></div>`}
      </div>`;
    }
  };
