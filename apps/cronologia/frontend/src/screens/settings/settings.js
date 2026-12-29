// Mais e Configurações: o menu, a aparência, as opções e o atalho no celular. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { themePicker, colorPicker } from "../../shared/look.js";
import { temTudo } from "../../shared/busca.js";
import { aboutPage } from "../../shared/about.js";
import { MENU, CONFIG_TABS, pathOf, moreTitle } from "../../core/routes.js";
import { PALETTE, plural } from "../../helpers/util.js";
import { THEME_KEY, icon, local } from "../../core/keys.js";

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
        ${MENU.filter(([k]) => (k !== "rotinas" || (this._scoreOn() && !this._desk)) && !((k === "graficos" || k === "relatorio") && this._desk)).map(
          ([k, path, title, ic, lead]) => html`<li>
            <button class="menu-row" data-k=${k} @click=${() => this._go(path)}>
              <span class="mais-ic" aria-hidden="true">${icon(ic)}</span><span class="mb"><b>${title}</b><span>${lead}</span></span>${icon("chevron-right")}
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
    // Com algo escrito no campo, os cartões de todas as abas, um embaixo do outro, sem as abas (o _buscaConfig esconde os que não casam)
    const busca = v.config && this._buscando("config");
    const integracoes = () => html`${this._renderGerenciaPanel()} ${this._renderTodosSettings()} ${this._renderMemoriaSettings()} ${this._renderOdisseiaPanel()} ${this._renderSonoPanel()} ${this._renderCorreriaPanel()} ${this._renderTempoPanel()} ${this._renderSairPanel()} ${this._renderAirLabsPanel()} ${this._renderFootballPanel()} ${this._renderAiPanel()} ${this._aiOn() && this.api.memoriaIa ? this._renderMemoriaIa() : nothing} ${this._aiOn() && this.api.voiceStatus ? this._renderVoicePanel() : nothing} ${this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorsPanel()}`;
    if (busca || (v.config && this._cfgTodas)) body = html`${integracoes()} ${this._renderDataPanel()} ${this._renderAppearance()} ${this._renderOptions()}`;
    else if (v.config) {
      if (tab === "integracoes") body = html`${this._renderGerenciaPanel()} ${this._renderTodosSettings()} ${this._renderMemoriaSettings()} ${this._renderOdisseiaPanel()} ${this._renderSonoPanel()} ${this._renderCorreriaPanel()} ${this._renderTempoPanel()} ${this._renderSairPanel()} ${this._renderAirLabsPanel()} ${this._renderFootballPanel()} ${this._renderAiPanel()} ${this._aiOn() && this.api.memoriaIa ? this._renderMemoriaIa() : nothing} ${this._aiOn() && this.api.voiceStatus ? this._renderVoicePanel() : nothing} ${this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorsPanel()}`;
      else if (tab === "dados") body = this._renderDataPanel();
      else if (tab === "aparencia") body = this._renderAppearance();
      else body = this._renderOptions();
    } else if (tab === "rotinas") {
      body = this._renderCatalog();
      const n = this._catalogCount();
      status = { text: n ? `${plural(n, "cadastro", "cadastros")}` : "Nada cadastrado" };
    } else if (tab === "recompensas") body = this._renderRewardsMais(html`<button type="button" class="dobrar-tudo" data-cabecas=".panel.dobra > .fold-head" data-escopo=".page" data-min="1" hidden></button>`);
    else if (tab === "avisos") body = html`${this._renderAlertsPanel("pessoas")} ${this._renderVacinasPainel()} ${this._renderMedidasPainel()} ${this._renderDocumentosPainel()} ${this._renderCarrosPainel()} ${this._renderAwayOptions("tela")}`;
    else if (tab === "sobre") body = aboutPage({ app: "CronologIA", version: this._version, novidades: this._novidades });
    else {
      // O Procurar no alto, com o Abrir tudo ao lado
      body = this._renderCalendarsTab(html`<button type="button" class="dobrar-tudo" data-cabecas=".panel.dobra > .fold-head" data-escopo=".page" data-min="1" hidden></button>`);
      const cals = this._cals();
      const editable = cals.filter((c) => c.canCreate).length;
      status = { text: cals.length ? `${plural(cals.length, "calendário", "calendários")} · ${editable ? plural(editable, "com edição", "com edição") : "só leitura"}` : "Nenhum calendário" };
    }
    // Sem busca, no fim de uma linha fina; nas Rotinas, na linha da contagem
    const dobrar = tab === "sobre" || tab === "rotinas" || tab === "calendarios" || tab === "recompensas" ? nothing : html`<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".panel.dobra > .fold-head" data-escopo=".page" data-min="1" hidden></button></div>`;
    if (!v.config) return html`<section class="page more-page">${this._renderHead(moreTitle(v), status, nothing, true)} ${dobrar} ${body}</section>`;
    const go = (k) => {
      if (k === tab) return;
      this._haptic("light");
      this._go(pathOf({ name: "more", tab: k, config: true }), true);
    };
    return html`<section class="page more-page config-page">
      ${this._renderHead("Configurações", status, nothing, true)}
      ${this._buscaCampo("config", "Procurar", false, html`<button type="button" class="dobrar-tudo" data-cabecas=".panel > .fold-head" data-escopo=".page" data-todas hidden></button>`)}${this._buscaNada("config", "config-nada")}
      ${busca
        ? html`<div class="config-tudo cfg-pares">${body}</div>`
        : html`<div class="tabs-wrap"><div class="seg compact more-tabs" role="tablist" aria-label="Seções de Configurações" @scroll=${() => this._markTabs()}>
        ${CONFIG_TABS.map(([k, label, ic]) => html`<button class=${tab === k ? "on" : ""} role="tab" aria-selected=${tab === k ? "true" : "false"} @click=${() => go(k)}>${icon(ic)}<span>${label}</span></button>`)}
      </div><span class="tabs-fim esq" aria-hidden="true">${icon("chevron-left")}</span><span class="tabs-fim dir" aria-hidden="true">${icon("chevron-right")}</span></div>
      <div class="cfg-pares" role="tabpanel" aria-label=${CONFIG_TABS.find((t) => t[0] === tab)[1]}>${body}</div>`}
    </section>`;
  }

  /** A busca nas Configurações esconde os cartões que não casam (e diz quando nenhum casou). */
  _buscaConfig() {
    const raiz = this.renderRoot && this.renderRoot.querySelector(".config-page .config-tudo");
    const nada = this.renderRoot && this.renderRoot.querySelector("#config-nada");
    // sem nada escrito não há a caixa dos resultados: a frase do que não achou sai junto
    const algum = !raiz || this._buscaCartoes(raiz, "config");
    // O cartão que tem a palavra no nome vem primeiro (no celular, a caixa vira coluna para a ordem valer)
    if (raiz && raiz.style) {
      const coluna = this._buscando("config") && !this._desk;
      raiz.style.display = coluna ? "flex" : "";
      raiz.style.flexDirection = coluna ? "column" : "";
    }
    for (const c of raiz && raiz.querySelectorAll ? raiz.querySelectorAll(".panel") : []) {
      const nome = c.querySelector("h2");
      c.style.order = this._buscando("config") && nome && temTudo(nome.textContent, this._busca.config) ? "-1" : "";
    }
    if (nada) nada.hidden = algum || !this._buscando("config");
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
          <div class="grow"><div class="label">Local e observações</div><div class="hint" style="white-space:normal">Mostra os campos Local e Observações ao adicionar um evento.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${details} @change=${(e) => this._saveAppPrefs({ event_details: e.target.checked ? true : null })} aria-label="Local e observações" /><span class="track"></span></label>
        </div>
        ${this._renderCombinarOpcoes()}
      </div>
      ${'' /* Ligado de início; desligado, nenhum pedido à BrasilAPI e nenhum feriado no Agora, no Calendário e no Pular feriados das rotinas */}
      <div class="panel">
        ${this._secHead("party-popper", "Feriados")}
        <div class="row switch-row">
          <div class="grow"><div class="label">Feriados</div><div class="hint" style="white-space:normal">Os feriados nacionais no Agora e no Calendário, e o Pular feriados das rotinas.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("feriados", true) !== false} @change=${(e) => this._saveAppPrefs({ feriados: e.target.checked ? null : false })} aria-label="Feriados" /><span class="track"></span></label>
        </div>
      </div>
      ${'' /* 1.193.0 (os Anexos): a receita e a bula são dados de saúde; só com isto vão ao Gemini Notebook */}
      <div class="panel">
        ${this._secHead("paperclip", "Anexos")}
        <div class="row switch-row">
          <div class="grow"><div class="label">Permitir mandar receitas ao Gemini Notebook</div><div class="hint" style="white-space:normal">Envia a receita e a bula dos remédios ao Gemini Notebook, pelo CorrerIA.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("notebook_receitas", false) === true} @change=${(e) => this._saveAppPrefs({ notebook_receitas: e.target.checked ? true : null })} aria-label="Permitir mandar receitas ao Gemini Notebook" /><span class="track"></span></label>
        </div>
      </div>
      <div class="panel">
        ${this._secHead("calendar-days", "Semana", "Vale para o calendário e o placar.")}
        <div class="seg week-seg" role="radiogroup" aria-label="Início da semana">
          ${[
            [0, "Domingo"],
            [1, "Segunda"],
          ].map(([k, label]) => html`<button class=${ws === k ? "on" : ""} role="radio" aria-checked=${ws === k ? "true" : "false"} @click=${() => this._saveAppPrefs({ week_start: k })}>${icon("calendar-days")}<span>${label}</span></button>`)}
        </div>
      </div>
      ${'' /* O Placar (Usar recompensas e os ajustes) nas Opções; o Mais › Recompensas fica com os deméritos e o que vale pontos */}
      ${'' /* O aviso de remédio no celular */}
      ${this._renderAlertsPanel("aviso")}
      ${this._renderAgendaAvisos()}
      ${this._renderSaudeOpcoes()}
      ${this._renderDiaristaOpcoes()}
      ${this._renderScoreSettings()}
      ${this._renderAcesso()}
      ${this._renderShortcut()}
    `;
  }
};
