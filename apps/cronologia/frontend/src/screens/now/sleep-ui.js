// «A noite»: quanto cada pessoa da casa dormiu (as contas estão no integrations/sleep.js). No Agora, um cartão com uma linha por pessoa; o toque
// abre a ficha, com o que o aparelho mediu. Em Configurações › Integrações, o cartão Sono: a chave, desligada de início, e os sensores de cada
// pessoa (sensors-ui.js). Só os números: nada de conselho. Mixed into <cronologia-app>.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { personColor } from "../family/calendar-owners.js";
import { durationLabel } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.moon)}</svg>`;

const lasts = (min) => durationLabel(min * 60000);
const num = (n) => n.toLocaleString("pt-BR");

/** «das 23:10 às 06:45»; só com a de acordar, «até as 06:45»; sem nenhuma, «hoje». */
export const nightHours = (n) => (n.inicio && n.fim ? `das ${n.inicio} às ${n.fim}` : n.fim ? `até as ${n.fim}` : "hoje");

// o que a ficha mostra, na ordem: o campo da noite, o ícone, o nome e o texto do valor; o que o aparelho não mediu não aparece
const MEASUREMENTS = [
  ["dormiu", "moon", "Dormiu", lasts],
  ["profundo", "layers", "Sono profundo", lasts],
  ["leve", "layers", "Sono leve", lasts],
  ["rem", "layers", "Sono REM", lasts],
  ["acordado", "eye", "Sem dormir", lasts],
  ["cama", "clock", "Na cama", lasts],
  ["batimentos", "heart", "Batimentos em repouso", (n) => `${num(n)} por minuto`],
  ["variacao", "activity", "Variação dos batimentos", (n) => `${num(n)} ms`],
  ["oxigenio", "droplet", "Oxigênio no sangue", (n) => `${num(n)}%`],
  ["respiracao", "wind", "Respiração", (n) => `${num(n)} por minuto`],
];
/** O que há para mostrar da noite de uma pessoa: [[ícone, nome, valor]]. */
export const nightMeasures = (n) => MEASUREMENTS.filter(([k]) => n[k] != null).map(([k, ic, name, txt]) => [ic, name, txt(n[k])]);

export const SleepMixin = (Base) =>
  class extends Base {
    _sleep() {
      return this._ix().sono || {};
    }
    _sleepOn() {
      return this._app("sono_on", false) === true;
    }

    /** Agora › A noite: a de hoje, de quem tem; sem nenhuma, sem cartão. */
    _renderNight() {
      const s = this._sleep();
      const itemList = s.ligado ? s.noites || [] : [];
      if (!itemList.length) return nothing;
      return html`<div class="panel nights" id="noite">
        ${this._panelHead("moon", "accent", "A noite")}
        ${itemList.map((n) => html`<button class="bill gerencia-notice" @click=${() => this._openSheet("noite", { quem: n.quem })}>
          <span class="avatar pc" style=${personColor(this, n.quem)} aria-hidden="true">${n.quem.trim().charAt(0).toUpperCase()}</span>
          <span class="bill-tx"><b>${n.quem} dormiu ${lasts(n.dormiu)}</b><small>${nightHours(n).replace(/^./, (c) => c.toUpperCase())}</small></span>
          ${icon("chevron-right", "gerencia-notice-chev")}
        </button>`)}
      </div>`;
    }

    /** A ficha: o que o aparelho mediu na noite de hoje. A noite que saiu (outro dia, ou o aparelho trocado) fecha a janela. */
    _renderNightSheet() {
      const { quem: who } = this._form;
      const n = (this._sleep().noites || []).find((x) => x.quem === who);
      return html`
        ${this._profileHead("moon", `A noite de ${who}`, n ? html`Sono · <b>${nightHours(n)}</b>` : "Sono")}
        ${n
          ? html`<div class="ev-facts">${nightMeasures(n).map(([ic, name, value]) => html`<div class="fact">${icon(ic)}<span>${name}: <b>${value}</b></span></div>`)}</div>`
          : html`<p class="sheet-note">${icon("info")} Nada da noite de hoje.</p>`}`;
    }

    /** Integrações › Sono: só com os aparelhos do Home Assistant (ou enquanto a chave está ligada). */
    _renderSleepPanel() {
      const on = this._sleepOn();
      if (!on && !window.appsDoSite.casa().aparelhos) return nothing;
      const peopleList = (this._ix().people || []).filter((p) => !p.pet).map((p) => p.name);
      const chose = Object.values(this._sensoresDe("sono")).some((v) => Object.keys(v).length);
      return html`<div class="panel" id="sono">
        ${this._secHead("moon", "Sono")}
        <div class="row switch-row integ-switch">
          <div class="grow"><div class="label">A noite no Agora</div><div class="hint" style="white-space:normal">Quanto cada pessoa da casa dormiu, pelo relógio, pela pulseira ou pelo celular.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ sono_on: e.target.checked ? true : null })} aria-label="Mostrar no Agora quanto cada pessoa dormiu" /><span class="track"></span></label>
        </div>
        ${on ? html`<div class="sub-op"><div class="sub-box">${this._renderSensoresPessoas("sono", peopleList)}${chose ? nothing : this._passosSensores("sono")}</div></div>` : nothing}
      </div>`;
    }
  };
