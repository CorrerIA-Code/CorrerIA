// Mais e Configurações: o menu, a aparência, as opções e o atalho no celular. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { themePicker, colorPicker } from "../../shared/look.js";
import { fold, hasAll } from "../../shared/search.js";
import { aboutPage } from "../../shared/about.js";
import { menuRows, CONFIG_TABS, pathOf, moreTitle } from "../../core/routes.js";
import { PALETTE, plural } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { THEME_KEY, local } from "../../core/keys.js";
import { dayPartsPanel } from "./house-hours-ui.js";

export const SettingsScreen = (Base) => class extends Base {
  _setTheme(theme) {
    this._theme = theme;
    local.set(THEME_KEY, theme);
    this._syncDark();
  }

  // ---------- Mais

  /** Mais: a menu, like the InventarIA. Each row opens its own screen; Configurações is the last one. */
  _renderMenu() {
    return html`<section class="page more-menu">
      ${this._renderHead("Mais", null)}
      <ul class="panel menu-list" aria-label="Mais">
        ${menuRows(this._scoreOn()).filter(([k]) => (k !== "rotinas" || (this._scoreOn() && !this._desk)) && !((k === "graficos" || k === "relatorio") && this._desk)).map(
          ([k, path, title, ic, lead]) => html`<li>
            <button class="menu-row" data-k=${k} @click=${() => this._go(path)}>
              <span class="more-ic" aria-hidden="true">${icon(ic)}</span><span class="mb"><b>${title}</b><span>${lead}</span></span>${icon("chevron-right")}
            </button>
          </li>`,
        )}
      </ul>
      ${this._renderFoot()}
    </section>`;
  }

  /**
   * A screen of Mais (/mais/calendarios, /mais/rotinas, /mais/recompensas, /mais/avisos, /mais/ferias, /mais/sobre) or
   * Configurações (/config, /config/dados, /config/aparencia, /config/opcoes), with "‹ Mais" at the top. The tabs of
   * Configurações replace the history entry, so Back goes to the menu.
   */
  _renderMore() {
    const v = this._view();
    if (v.tab === "menu") return this._renderMenu();
    const tab = v.tab;
    let body;
    let status = null;
    // Com algo escrito no campo, os cartões de todas as abas, um embaixo do outro, sem as abas (o _searchConfig esconde os que não casam)
    const search = v.config && this._searching("config");
    const integrations = () => html`${this._renderGerenciaPanel()} ${this._renderTodosSettings()} ${this._renderMemorySettings()} ${this._renderOdisseiaPanel()} ${this._renderSleepPanel()} ${this._renderCorreriaPanel()} ${this._renderWeatherPanel()} ${this._renderLeavePanel()} ${this._renderAirLabsPanel()} ${this._renderFootballPanel()} ${this._renderAiPanel()} ${this._aiOn() && this.api.memoriaIa ? this._renderAiMemory() : nothing} ${this._aiOn() && this.api.voiceStatus ? this._renderVoicePanel() : nothing} ${this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorsPanel()}`;
    if (search || (v.config && this._cfgTodas)) body = html`${integrations()} ${this._renderDataPanel()} ${this._renderAppearance()} ${this._renderOptions()}`;
    else if (v.config) {
      if (tab === "integracoes") body = html`${this._renderGerenciaPanel()} ${this._renderTodosSettings()} ${this._renderMemorySettings()} ${this._renderOdisseiaPanel()} ${this._renderSleepPanel()} ${this._renderCorreriaPanel()} ${this._renderWeatherPanel()} ${this._renderLeavePanel()} ${this._renderAirLabsPanel()} ${this._renderFootballPanel()} ${this._renderAiPanel()} ${this._aiOn() && this.api.memoriaIa ? this._renderAiMemory() : nothing} ${this._aiOn() && this.api.voiceStatus ? this._renderVoicePanel() : nothing} ${this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorsPanel()}`;
      else if (tab === "dados") body = this._renderDataPanel();
      else if (tab === "aparencia") body = this._renderAppearance();
      else body = this._renderOptions();
    } else if (tab === "rotinas") {
      body = this._renderCatalog();
      const n = this._catalogCount();
      status = { text: n ? `${plural(n, "cadastro", "cadastros")}` : "Nada cadastrado" };
    } else if (tab === "recompensas") body = this._renderMoreRewards(html`<button type="button" class="fold-all-button" data-cabecas=".panel.fold > .fold-head" data-escopo=".page" data-min="1" hidden></button>`);
    else if (tab === "avisos") body = html`${this._renderAlertsPanel("pessoas")} ${this._renderVaccinesPanel()} ${this._renderMeasuresPanel()} ${this._renderDocumentsPanel()} ${this._renderCarsPanel()} ${this._renderAwayOptions("tela")}`;
    else if (tab === "sobre") body = aboutPage({ app: "CronologIA", version: this._version, novidades: this._newsItems });
    else {
      // O Procurar no alto, com o Abrir tudo ao lado
      body = this._renderCalendarsTab(html`<button type="button" class="fold-all-button" data-cabecas=".panel.fold > .fold-head" data-escopo=".page" data-min="1" hidden></button>`);
      const cals = this._cals();
      const editable = cals.filter((c) => c.canCreate).length;
      status = { text: cals.length ? `${plural(cals.length, "calendário", "calendários")} · ${editable ? plural(editable, "com edição", "com edição") : "só leitura"}` : "Nenhum calendário" };
    }
    // Sem busca, no fim de uma linha fina; nas Rotinas, na linha da contagem
    const fold = tab === "sobre" || tab === "rotinas" || tab === "calendarios" || tab === "recompensas" ? nothing : html`<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas=".panel.fold > .fold-head" data-escopo=".page" data-min="1" hidden></button></div>`;
    if (!v.config) return html`<section class="page more-page">${this._renderHead(moreTitle(v), status, nothing, true)} ${fold} ${body}</section>`;
    const go = (k) => {
      if (k === tab) return;
      this._haptic("light");
      this._go(pathOf({ name: "more", tab: k, config: true }), true);
    };
    return html`<section class="page more-page config-page">
      ${this._renderHead("Configurações", status, nothing, true)}
      ${this._searchField("config", "Procurar", false, html`<button type="button" class="fold-all-button" data-cabecas=".panel > .fold-head" data-escopo=".page" data-todas hidden></button>`)}${this._searchNothing("config", "config-nothing")}
      ${search
        ? html`<div class="config-everything cfg-pairs">${body}</div>`
        : html`<div class="tabs-wrap"><div class="seg compact more-tabs" role="tablist" aria-label="Seções de Configurações" @scroll=${() => this._markTabs()}>
        ${CONFIG_TABS.map(([k, label, ic]) => html`<button class=${tab === k ? "on" : ""} role="tab" aria-selected=${tab === k ? "true" : "false"} @click=${() => go(k)}>${icon(ic)}<span>${label}</span></button>`)}
      </div><span class="tabs-end at-left" aria-hidden="true">${icon("chevron-left")}</span><span class="tabs-end at-right" aria-hidden="true">${icon("chevron-right")}</span></div>
      <div class="cfg-pairs" role="tabpanel" aria-label=${CONFIG_TABS.find((t) => t[0] === tab)[1]}>${body}</div>`}
    </section>`;
  }

  /** Quem procura por «evento», como no Google Agenda, acha também os cartões que dizem «compromisso». */
  _searchCards(root, k) {
    let someOne = super._searchCards(root, k);
    const asked = fold(this._search && this._search[k]).replace(/\beventos?\b/g, "compromisso");
    for (const c of root.querySelectorAll(".panel[data-search-outside]")) {
      if (!hasAll(c.textContent, asked)) continue;
      c.removeAttribute("data-search-outside");
      someOne = true;
    }
    return someOne;
  }

  /** A busca nas Configurações esconde os cartões que não casam (e diz quando nenhum casou). */
  _searchConfig() {
    const root = this.renderRoot && this.renderRoot.querySelector(".config-page .config-everything");
    const nothingVal = this.renderRoot && this.renderRoot.querySelector("#config-nothing");
    // sem nada escrito não há a caixa dos resultados: a frase do que não achou sai junto
    const someOne = !root || this._searchCards(root, "config");
    // O cartão que tem a palavra no nome vem primeiro (no celular, a caixa vira coluna para a ordem valer)
    if (root && root.style) {
      const column = this._searching("config") && !this._desk;
      root.style.display = column ? "flex" : "";
      root.style.flexDirection = column ? "column" : "";
    }
    for (const c of root && root.querySelectorAll ? root.querySelectorAll(".panel") : []) {
      const name = c.querySelector("h2");
      c.style.order = this._searching("config") && name && hasAll(name.textContent, this._search.config) ? "-1" : "";
    }
    if (nothingVal) nothingVal.hidden = someOne || !this._searching("config");
  }

  _renderAppearance() {
    const daily = this._accentDaily();
    const accent = this._accent().id;
    return html`
      <div class="panel">
        ${this._secHead("contrast", "Tema", "Cada aparelho guarda a sua escolha.")}
        ${themePicker({ theme: this._theme, onTheme: (k) => this._setTheme(k), icon })}
      </div>
      <div class="panel">
        ${this._secHead("palette", "Cor do módulo", "Vale para todos os aparelhos.")}
        <div class="row switch-row daily-row">
          <div class="grow"><div class="label">Cor do dia</div><div class="hint">Muda a cor do módulo todo dia.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${daily} @change=${(e) => this._saveAppPrefs({ accent_daily: e.target.checked ? null : false })} aria-label="Cor do dia" /><span class="track"></span></label>
        </div>
        ${colorPicker({ palette: PALETTE, value: accent, onPick: (id) => this._saveAppPrefs({ accent: id, accent_daily: false }) })}
      </div>
    `;
  }

  /** Mais › Configurações › Opções: how the agenda works, for the whole house. */
  _renderOptions() {
    const ws = this._app("week_start", 1);
    const details = this._app("event_details", false) === true;
    return html`
      <div class="panel">
        ${this._secHead("calendar-plus", "Adicionar")}
        <div class="row switch-row">
          <div class="grow"><div class="label">Local e observações</div><div class="hint" style="white-space:normal">Mostra os campos Local e Observações ao adicionar um compromisso.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${details} @change=${(e) => this._saveAppPrefs({ event_details: e.target.checked ? true : null })} aria-label="Local e observações" /><span class="track"></span></label>
        </div>
        ${this._renderAgreeOptions()}
      </div>
      ${'' /* Ligado de início; desligado, nenhum pedido à BrasilAPI e nenhum feriado no Agora, no Calendário e no Pular feriados das rotinas */}
      <div class="panel">
        ${this._secHead("party-popper", "Feriados")}
        <div class="row switch-row">
          <div class="grow"><div class="label">Feriados</div><div class="hint" style="white-space:normal">Os feriados nacionais no Agora e no Calendário, e o Pular feriados das rotinas.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("feriados", true) !== false} @change=${(e) => this._saveAppPrefs({ feriados: e.target.checked ? null : false })} aria-label="Feriados" /><span class="track"></span></label>
        </div>
      </div>
      ${'' /* A receita e a bula são dados de saúde; só com isto vão ao Gemini Notebook */}
      <div class="panel">
        ${this._secHead("paperclip", "Anexos")}
        <div class="row switch-row">
          <div class="grow"><div class="label">Permitir mandar receitas ao Gemini Notebook</div><div class="hint" style="white-space:normal">Envia a receita e a bula dos remédios ao Gemini Notebook, pelo CorrerIA.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("notebook_receitas", false) === true} @change=${(e) => this._saveAppPrefs({ notebook_receitas: e.target.checked ? true : null })} aria-label="Permitir mandar receitas ao Gemini Notebook" /><span class="track"></span></label>
        </div>
      </div>
      <div class="panel">
        ${this._secHead("calendar-days", "Semana", `Vale para o calendário${this._scoreOn() ? " e o placar" : ""}.`)}
        <div class="seg week-seg" role="radiogroup" aria-label="Início da semana">
          ${[
            [0, "Domingo"],
            [1, "Segunda"],
          ].map(([k, label]) => html`<button class=${ws === k ? "on" : ""} role="radio" aria-checked=${ws === k ? "true" : "false"} @click=${() => this._saveAppPrefs({ week_start: k })}>${icon("calendar-days")}<span>${label}</span></button>`)}
        </div>
      </div>
      ${dayPartsPanel(this)}
      ${'' /* O Placar (Usar recompensas e os ajustes) nas Opções; o Mais › Recompensas fica com os deméritos e o que vale pontos */}
      ${'' /* O aviso de remédio no celular */}
      ${this._renderAlertsPanel("aviso")}
      ${this._renderCalendarNotices()}
      ${this._renderHealthOptions()}
      ${this._renderCleanerOptions()}
      ${this._renderScoreSettings()}
      ${this._renderAccess()}
      ${this._renderShortcut()}
    `;
  }
};
