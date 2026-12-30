// Mais e Configurações: a aparência, as opções, as ligações com os outros apps e o Sobre. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { aboutPage } from "../shared/about.js";
import { themePicker, colorPicker } from "../shared/look.js";
import { PALETTE, colorVars, local, plural, hm } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { PERIODS, periodTimes } from "../../../rootfs/app/services/schedule.js";
import { hasHA } from "../shared/basics.js";
import { THEME_KEY } from "../core/keys.js";

export const SettingsScreen = (Base) => class extends Base {
  _setTheme(theme) {
    this._theme = theme;
    local.set(THEME_KEY, theme);
    this._syncDark();
  }

  // ---------- Mais: a menu; each row opens its own screen (Configurações, then Sobre)

  _renderMore() {
    return html`
      <section class="page">
        ${this._renderHead("Mais", null)}
        <div class="panel more-menu" role="navigation" aria-label="Mais">
          <ul>
            ${this._moreRows().map(
              ([path, ic, title, text]) => html`<li>
                <button class="more-row" @click=${() => this._openFromMenu(path)}>
                  <span class="more-ic" aria-hidden="true">${icon(ic)}</span>
                  <span class="mb"><b>${title}</b><span>${text}</span></span>
                  ${icon("chevron-right", "chev")}
                </button>
              </li>`,
            )}
          </ul>
        </div>
        ${this._renderFoot()}
      </section>
    `;
  }

  /**
   * Mais › Configurações, in tabs at the top like the other apps: /config (Integrações), /config/dados,
   * /config/aparencia, /config/opcoes. Switching tabs replaces the history entry, so Back goes to the menu.
   */
  _renderConfig() {
    const tabs = this._configTabs();
    const tab = this._configTab();
    const go = (k) => {
      if (k === tab) return;
      this._haptic("light");
      this._go(this._configPath(k), true, history.state && history.state.rvUp ? { rvUp: true } : null);
    };
    let body;
    // Com algo escrito no campo, os cartões de todas as abas, um embaixo do outro, sem as abas (o _searchConfig esconde os que não casam)
    const search = this._searching("config");
    // the order of the family: the other apps (o InventarIA) › CorrerIA › IA › Falar › Uso da IA › Sensores
    if (search || this._cfgTodas)
      body = html`${this._renderInventariaPanel()} ${this._renderCorreriaPanel()} ${this._renderAiPanel()} ${this._aiOn() && this.api.memoriaIa ? this._renderAiMemory() : nothing} ${this._aiOn() && this.api.voiceStatus ? this._renderVoicePanel() : nothing}
        ${this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorPanel()} ${this._renderDataPanel()} ${this._renderAppearanceTab()} ${this._renderOptionsTab()}`;
    else if (tab === "integracoes")
      body = html`${this._renderInventariaPanel()} ${this._renderCorreriaPanel()} ${this._renderAiPanel()} ${this._aiOn() && this.api.memoriaIa ? this._renderAiMemory() : nothing} ${this._aiOn() && this.api.voiceStatus ? this._renderVoicePanel() : nothing}
        ${this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorPanel()}`;
    else if (tab === "dados") body = this._renderDataPanel();
    else if (tab === "aparencia") body = this._renderAppearanceTab();
    else body = this._renderOptionsTab();
    return html`
      <section class="page config-page">
        ${this._renderHead("Configurações", null, true)}
        ${this._searchField("config", "Procurar", false, html`<button type="button" class="fold-all-button" data-cabecas=".panel > .more-head" data-escopo=".page" data-todas hidden></button>`)}${this._searchNothing("config", "config-nothing")}
        ${search
          ? html`<div class="config-everything cfg-pairs">${body}</div>`
          : html`<div class="tabs-wrap"><div class="seg compact more-tabs" role="tablist" aria-label="Seções de Configurações" @scroll=${() => this._markTabs()}>
          ${tabs.map(([k, label, ic]) => html`<button class=${tab === k ? "on" : ""} role="tab" aria-selected=${tab === k ? "true" : "false"} @click=${() => go(k)}>${icon(ic)}<span>${label}</span></button>`)}
        </div><span class="tabs-end at-left" aria-hidden="true">${icon("chevron-left")}</span><span class="tabs-end at-right" aria-hidden="true">${icon("chevron-right")}</span></div>
        <div class="cfg-pairs" role="tabpanel" aria-label=${tabs.find((t) => t[0] === tab)[1]}>${body}</div>`}
      </section>
    `;
  }

  /** A busca nas Configurações esconde os cartões que não casam (e diz quando nenhum casou). */
  _searchConfig() {
    const root = this.renderRoot && this.renderRoot.querySelector(".config-page .config-everything");
    const nothingVal = this.renderRoot && this.renderRoot.querySelector("#config-nothing");
    // sem nada escrito não há a caixa dos resultados: a frase do que não achou sai junto
    const someOne = !root || this._searchCards(root, "config");
    if (nothingVal) nothingVal.hidden = someOne || !this._searching("config");
  }

  /** Mais › Configurações › Aparência: theme, color of the app and the handwriting. */
  _renderAppearanceTab() {
    const daily = this._accentDaily();
    const accent = daily ? this._accent().id : this._app("accent", "lilas");
    return html`
      <div class="panel">
        ${this._secHead("contrast", "Tema", "Cada aparelho guarda a sua escolha.")}
        ${themePicker({ theme: this._theme, onTheme: (k) => this._setTheme(k), icon })}
      </div>
      <div class="panel">
        ${this._secHead("palette", "Cor do módulo", "Vale para todos os aparelhos.")}
        <div class="row switch-row daily-row">
          <div class="grow"><div class="label">${icon("calendar", "lbl-ic")}Cor do dia</div><div class="hint">Muda a cor do módulo todo dia.</div></div>
          ${this._switch(daily, "Cor do dia", (e) => this._saveSettings({ app: { accent_daily: e.target.checked ? null : false } }))}
        </div>
        ${colorPicker({ palette: PALETTE, value: accent, onPick: (id) => this._saveSettings({ app: { accent: id, accent_daily: false } }) })}
      </div>
      <div class="panel">
        ${this._secHead("pen-line", "Letra de mão")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("pen-line", "lbl-ic")}Folhas com letra de mão</div><div class="hint" style="white-space:normal">Como num caderno de verdade.</div></div>
          ${this._switch(this._app("hand", true), "Letra de mão", (e) => this._saveSettings({ app: { hand: e.target.checked } }))}
        </div>
      </div>
    `;
  }

  /** Mais › Configurações › Opções: categories and whose and when the periods of the day start. */
  _renderOptionsTab() {
    const periods = periodTimes(this._data);
    const cats = this._catsOn();
    const owners = this._ownersOn();
    const view = this._app("view", "caderno");
    const mode = (k, name, ic) => html`<button role="radio" aria-checked=${view === k ? "true" : "false"} class=${view === k ? "on" : ""}
      @click=${() => this._saveSettings({ app: { view: k === "rolar" ? "rolar" : null } })}>${icon(ic)}${name}</button>`;
    return html`<div class="panel" id="modo-ver">
      ${this._secHead("book-open", "Modo de ver")}
      <div class="row" style="display:block">
        <div class="label">${icon("book-open", "lbl-ic")}As folhas</div>
        <div class="seg view-seg" role="radiogroup" aria-label="Modo de ver">${mode("caderno", "Caderno", "notebook")}${mode("rolar", "Rolar", "file-text")}</div>
        <div class="hint view-hint">${view === "rolar" ? "As folhas uma embaixo da outra: a tela rola." : "Uma folha de cada vez, como num caderno."}</div>
      </div>
      ${'' /* Numa instalação nova começa desligada; desligada, sem o botão e sem a Tela cheia */}
      <div class="row switch-row">
        <div class="grow"><div class="label">${icon("maximize", "lbl-ic")}Tela cheia</div><div class="hint" style="white-space:normal">Um botão no alto mostra só a folha, na tela toda, como numa TV.</div></div>
        ${this._switch(this._fullAllowed(), "Tela cheia", (e) => this._saveSettings({ app: { full_off: e.target.checked ? null : true } }))}
      </div>
    </div>
    <div class="panel" id="organizar">
      ${this._secHead("library", "Blocos")}
      <div class="row switch-row">
        <div class="grow"><div class="label">${icon("tag", "lbl-ic")}Usar categorias</div><div class="hint" style="white-space:normal">Separe os blocos por assunto, cada um com a sua cor.</div></div>
        ${this._switch(cats, "Usar categorias", (e) => this._saveSettings({ app: { cats_off: e.target.checked ? null : true } }))}
      </div>
      <div class="row switch-row">
        <div class="grow"><div class="label">${icon("users", "lbl-ic")}Controle por pessoa</div><div class="hint" style="white-space:normal">Cada bloco tem dono, e cada pessoa vê os seus no Agora.</div></div>
        ${this._switch(owners, "Controle por pessoa", (e) => this._saveSettings({ app: { owners_off: e.target.checked ? null : true } }))}
      </div>
    </div>
    <div class="panel" id="periodos">
      ${this._secHead("sun-moon", "Períodos do dia", "Os blocos de um período abrem sozinhos a partir desse horário.")}
      ${PERIODS.map(
        (p) => html`<div class="row">
          <span class="tile" style=${colorVars(this._accent(), this._dark)}>${icon(p.icon)}</span>
          <div class="grow"><div class="label">${p.label}</div><div class="hint">Começa às</div></div>
          ${this._timeSelect(periods[p.id], `Começo da ${p.label}`, (t) => this._saveSettings({ periods: { [p.id]: t } }))}
        </div>`,
      )}
    </div>
    ${this._renderNewOptions()} ${this._renderSearchOptions()}
    ${this._renderAccess()} ${this._renderShortcut()}`;
  }

  /**
   * Mais › Configurações › Integrações › CorrerIA (off unless turned on, with or without Usar IA): the WhatsApp, the
   * Claude and the Gemini read and change the blocks through the app CorrerIA. When on, who used it last and when.
   */
  /**
   * Mais › Configurações › Integrações › InventarIA (o do ResolvIA): Cômodos do InventarIA e Equipamentos do InventarIA (os nomes da família,
   * «<Dado> do <App>») e, num quadro recuado embaixo, o que foi lido e o Verificar de novo. Bens do InventarIA com o InventarIA sem a área Bens: o
   * motivo no lugar da chave.
   */
  _renderInventariaPanel() {
    const r = this._rooms || {};
    const on = this._roomsOn();
    const eon = this._equipsOn();
    const nr = (r.comodos || []).length;
    const ne = (r.itens || []).length;
    let state = nothing;
    if (on || eon) {
      const busy = !!this._roomsBusy;
      const got = [on && nr ? plural(nr, "cômodo", "cômodos") : "", eon && ne ? plural(ne, "equipamento", "equipamentos") : ""].filter(Boolean).join(" · ");
      const tone = busy ? "off" : got ? (r.erro ? "warn" : "ok") : "bad";
      const title = busy ? "Verificando…" : got || (r.encontrado ? "Nada cadastrado" : "InventarIA não encontrado");
      const detail = busy ? "" : r.erro || (got ? "" : r.encontrado ? "Cadastre os cômodos e os itens no InventarIA." : "Instale ou atualize o InventarIA neste Home Assistant.");
      state = html`<div class="sub-op"><div class="sub-box"><div class="ai-state ${tone}"><span class="dot"></span><div><b>${title}</b>${detail ? html`<span>${detail}</span>` : nothing}</div></div>
        <div class="ai-actions"><button class="btn outline" ?disabled=${busy} @click=${() => this._refreshRooms()}>${icon("rotate-cw")}Verificar de novo</button></div></div></div>`;
    }
    const sw = (label, ic, value, hint, key) => html`<div class="row switch-row">
      <div class="grow"><div class="label">${icon(ic, "lbl-ic")}${label}</div><div class="hint" style="white-space:normal">${hint}</div></div>
      ${this._switch(value, label, (e) => this._toggleInv(key, e.target.checked))}
    </div>`;
    return html`<div class="panel" id="inventaria">
      ${this._secHead("package", "InventarIA", "Para ligar um bloco a um cômodo ou a um equipamento da casa.")}
      ${sw("Cômodos do InventarIA", "door-open", on, "Cada bloco pode ter cômodos, e Blocos agrupa por cômodo.", "rooms_on")}
      ${sw("Equipamentos do InventarIA", "package", eon, "Cada bloco pode ser de um equipamento. O InventarIA mostra as anotações na ficha do equipamento.", "equips_on")}
      ${(on || eon) && (!r.encontrado || r.bens) ? sw("Bens do InventarIA", "car", this._app("bens_on", false) === true, "Um bloco pode ser de um bem, como a casa ou o carro.", "bens_on") : nothing}
      ${(on || eon) && r.encontrado && !r.erro && !r.bens
        ? html`<div class="row" id="inv-assets-reason">
            <div class="grow"><div class="label">${icon("car", "lbl-ic")}Bens do InventarIA</div><div class="hint" style="white-space:normal">O InventarIA não está compartilhando os bens: ligue em InventarIA › Configurações › Opções › Usar bens.</div></div>
          </div>`
        : nothing}
      ${state}
    </div>`;
  }

  _renderCorreriaPanel() {
    const on = this._app("correria", false) === true;
    const last = this._correria && this._correria.ultimo;
    let used = "";
    if (last && last.em) {
      const d = new Date(last.em);
      if (!Number.isNaN(d.getTime())) {
        const today = new Date(this._now);
        const days = Math.round((new Date(today.getFullYear(), today.getMonth(), today.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / 86400000);
        const when = days === 0 ? "hoje" : days === 1 ? "ontem" : `em ${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
        used = `${last.cliente || "CorrerIA"} usou ${when} às ${hm(d)}`;
      }
    }
    return html`<div class="panel" id="correria">
      ${this._secHead("zap", "CorrerIA")}
      <div class="row switch-row">
        <div class="grow"><div class="label">${icon("zap", "lbl-ic")}Usar com o CorrerIA</div><div class="hint" style="white-space:normal">Veja e mude os seus blocos pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.</div></div>
        ${this._switch(on, "Usar com o CorrerIA", (e) => this._saveSettings({ app: { correria: e.target.checked ? true : null } }))}
      </div>
      ${on
        ? html`<div class="sub-op"><div class="sub-box"><div class="ai-state ${used ? "ok" : "off"} correria-usage"><span class="dot"></span><div>${used ? html`<b>${used}</b>` : html`<b>Nenhum pedido</b><span>Faça um pedido na Conversa do CorrerIA.</span>`}</div></div></div></div>`
        : nothing}
    </div>`;
  }

  /** Mais › Configurações › Integrações › Sensores no Home Assistant: Criar sensores and, in the box under it, each one (like the ResolvIA). */
  _renderSensorPanel() {
    if (!hasHA()) return nothing;
    const on = this._app("sensor", true);
    return html`<div class="panel" id="sensor">
      ${this._secHead("activity", "Sensores no Home Assistant")}
      <div class="row switch-row">
        <div class="grow"><div class="label">${icon("activity", "lbl-ic")}Criar sensores</div><div class="hint" style="white-space:normal">O que o MemorIA acompanha aparece no Home Assistant, para usar em painéis e automações.</div></div>
        ${this._switch(on, "Criar sensores", (e) => this._saveSettings({ app: { sensor: e.target.checked } }))}
      </div>
      ${on
        ? html`<div class="sub-op"><div class="sub-box sensor-list">
            ${[
              ["sensor.memoria_agora", "O bloco e a folha do momento"],
              ["sensor.memoria_proximo", "A hora do próximo bloco ou folha com horário"],
              ["sensor.memoria_dias_sem_escrever", "Os dias sem escrever"],
              ...(this._aiOn() ? [["sensor.memoria_ia_hoje", "Pedidos à IA hoje"]] : []),
            ].map(([id, what]) => html`<div class="sensor-row"><code>${id.split(/(?<=_)/).map((part) => html`${part}<wbr>`)}</code><span>${what}</span></div>`)}
          </div></div>`
        : nothing}
    </div>`;
  }

  /** Sobre › Novidades da versão: pedidas uma vez, quando o Sobre abre; sem elas, o cartão não aparece. */
  _newsLoad() {
    const here = this._view().name === "sobre";
    const entered = here && !this._sobreAqui;
    this._sobreAqui = here;
    if (!entered || this._newsItems || !this.api.novidades) return;
    this.api.novidades().then((r) => {
      this._newsItems = r.versoes;
      this.requestUpdate();
    }, () => {}); // não veio: pede de novo quando o Sobre abrir
  }

  /** Mais › Sobre: CorrerIA Code, the apps of the family and the GitHub (the same page as the other apps). */
  _renderAbout() {
    return html`<section class="page">
      ${this._renderHead("Sobre", null, true)} ${aboutPage({ app: "MemorIA", version: this._version, novidades: this._newsItems })}
    </section>`;
  }
};
