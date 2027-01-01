// Mais e Configurações: as listas, as repetições, as opções, a aparência e os avisos do que vence hoje. Mixed into <resolvia-panel>.
import { html, nothing, repeat, live } from "../../vendor/lit-all.min.js";
import { label } from "../../../rootfs/app/services/repeat-types.js";
import { themePicker, colorPicker } from "../shared/look.js";
import { PALETTE, colorById, colorVars, plural, timeSlots, numberOnly, failedMsg, clip, taskOrItem } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { hasHA } from "../shared/basics.js";
import { THEME_KEY, store } from "../core/keys.js";

// As linhas do Mais que são também uma linha da barra lateral; com ela à vista (o styles.js, 1000 px), ficam só lá
const IN_SIDEBAR = ["/graficos", "/relatorio"];

export const SettingsScreen = (Base) => class extends Base {
  _setTheme(theme) {
    this._theme = theme;
    store.set(THEME_KEY, theme);
  }

  /** Mais: the menu, like the InventarIA (each row opens its screen; Configurações last). */
  _renderMore() {
    return html`
      <section class="page">
        ${this._renderPageHead("Mais", null)}
        <div class="panel more-menu" role="navigation" aria-label="Mais">
          <ul>
            ${this._moreRows().map(
              ([path, ic, title, text]) => html`<li class=${IN_SIDEBAR.includes(path) ? "in-side" : ""}>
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

  /** A screen of Mais (Listas): "‹ Mais", its title and what it has. */
  _renderMoreScreen(title, status, body) {
    return html`
      <section class="page">
        ${this._renderPageHead(title, status, true)}
        ${body}
      </section>
    `;
  }

  /**
   * Mais › Configurações, in tabs at the top like the CronologIA: /config (Integrações),
   * /config/dados, /config/aparencia, /config/opcoes. Switching tabs replaces the history entry,
   * so Back goes back to the menu.
   */
  _renderConfig() {
    const tabs = this._configTabs();
    const tab = this._configTab();
    const go = (k) => {
      if (k === tab) return;
      this._haptic("light");
      this._go(this._configPath(k), true, history.state && history.state.rvUp ? { rvUp: true } : null);
    };
    const integrations = () => html`${this._renderRewardsPanel()} ${this._renderRoomsPanel()} ${this._renderSheetsPanel()} ${this._renderCorreriaPanel()} ${this._renderAiPanel()} ${this.hass.resolvia && this._aiOn() ? this._renderAiMemory() : nothing} ${this.hass.resolvia && this.hass.resolvia.voiceStatus && this._aiOn() ? this._renderVoicePanel() : nothing} ${this.hass.resolvia && this._aiOn() ? this._renderUsage() : nothing} ${this._renderSensorsPanel()}`;
    // Com algo escrito no campo, os cartões de todas as abas, um embaixo do outro, sem as abas; o filtro é pelo texto de cada cartão (_searchConfig)
    const search = this._searching("config");
    const src = { integracoes: integrations, dados: () => this._renderDataPanel(), aparencia: () => this._renderAppearanceTab(), opcoes: () => this._renderOptionsTab() };
    // O Abrir tudo e o Fechar tudo desenham todas as abas por um instante (_cfgTodas), para valer em todas
    const body = search || this._cfgTodas ? tabs.map(([k]) => (src[k] || src.opcoes)()) : (src[tab] || src.opcoes)();
    return html`
      <section class="page config-page">
        ${this._renderPageHead("Configurações", null, true)}
        ${this._searchField("config", "Procurar", false, this._foldAll(".panel > .more-head", false, 1, true))}${this._searchNothing("config", "config-nothing")}
        ${search
          ? html`<div class="config-everything cfg-pairs">${body}</div>`
          : html`<div class="tabs-wrap"><div class="seg compact more-tabs" role="tablist" aria-label="Seções de Configurações" @scroll=${() => this._markTabs()}>
          ${tabs.map(([k, label, ic]) => html`<button class=${tab === k ? "on" : ""} role="tab" aria-selected=${tab === k ? "true" : "false"} @click=${() => go(k)}>${icon(ic)}<span>${label}</span></button>`)}
        </div><span class="tabs-end at-left" aria-hidden="true">${icon("chevron-left")}</span><span class="tabs-end at-right" aria-hidden="true">${icon("chevron-right")}</span></div>
        <div class="cfg-pairs" role="tabpanel" aria-label=${tabs.find((t) => t[0] === tab)[1]}>${body}</div>`}
      </section>
    `;
  }

  /**
   * Inativos no fim, recolhidos (a rule of every app of the family): what is off goes in a section at the end of the
   * list, folded at first, with its name and how many, Nome (n); a tap opens it. `key` tells the sections apart (each stays as
   * it was while the app is open); `row` draws each one.
   */
  /** Mais › Listas: name, color, icon and show/hide of each list; new lists. */
  _renderListsTab() {
    const sw = (on, label, ev) => html`<label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${ev} aria-label=${label} /><span class="track"></span></label>`;
    // the ones turned off go last, folded under Inativas; A busca rápida filtra pelo nome
    const finds = (l) => this._matches("listas", l.name, l.group || "");
    const off = this._L.filter((l) => l.hidden && finds(l));
    const on = this._L.filter((l) => !l.hidden && finds(l));
    const row = (l) => html`
      <div class="row ${l.hidden ? "inact" : ""}" data-resultado style=${colorVars(l.color, this._dark)}>
        <button class="tile ${l.icon ? "" : "no"}" @click=${() => this._openCustomize(l)} aria-label="Personalizar ${l.name}">${l.icon ? icon(l.icon) : nothing}</button>
        <button class="grow" data-abre style="text-align:left" @click=${() => this._openCustomize(l)}>
          <div class="label">${l.name}</div>
          ${l.group ? html`<div class="hint">${l.group}</div>` : nothing}
        </button>
        <span class="opener-sep" aria-hidden="true"></span>${sw(!l.hidden, `Mostrar ${l.name}`, (e) => this._saveListPrefs(l.id, { hidden: e.target.checked ? null : true }))}
      </div>
    `;
    // O cartão Ativas e, com alguma desligada, o Inativas embaixo, fechado de início; o Abrir tudo e o Fechar tudo dos dois ao lado do Procurar (sem
    // a busca, na linha fina)
    const searching = this._searching("listas");
    const hdr = (ic, title, n) => html`<div class="more-head"><span class="more-ic" aria-hidden="true">${icon(ic)}</span><h2>${title}</h2><small class="mh-count">${n}</small></div>`;
    const fold = this._foldAll(".lists-panel > .more-head", this._L.length < 2);
    return html`
        ${this._L.length > 1 ? this._searchField("listas", "Procurar lista", !on.length && !off.length, fold) : fold}
        ${on.length || !searching
          ? html`<section class="panel lists-panel" id="listas-ativas" data-results>
              ${hdr("list-checks", "Ativas", on.length)}
              ${on.length ? repeat(on, (l) => l.id, row) : html`<div class="row"><div class="hint">${this._L.length ? "Nenhuma lista ativa." : "Nenhuma lista encontrada."}</div></div>`}
              ${/* O Adicionar do alto e o + da barra criam a lista aqui; o Nova lista no fim, só sem nenhuma lista */ ""}
              ${this._L.length ? nothing : this._renderNewList()}
            </section>`
          : nothing}
        ${off.length
          ? html`<section class="panel lists-panel inactive ${searching ? "searching" : ""}" id="listas-inativas" data-inicio-fechado data-results>${hdr("eye-off", "Inativas", off.length)}${repeat(off, (l) => l.id, row)}</section>`
          : nothing}

        ${hasHA() && this.hass.user && this.hass.user.is_admin
          ? html`<div class="panel">
              <button class="row" @click=${() => this._openInHA("/todo")}>
                <span class="tile" style=${colorVars(colorById("grafite"), this._dark)}>${icon("external-link")}</span>
                <span class="grow"><div class="label">Abrir as Tarefas do Home Assistant</div></span>
                ${icon("chevron-right")}
              </button>
            </div>`
          : nothing}

    `;
  }

  /**
   * Mais › Configurações › Opções › Repetição: the switch and, in the box under it, the tasks that come back by themselves (a sub-section of the
   * switch, not a card of its own).
   */
  _renderRulesPanels() {
    if (!this._rulesOk) return nothing;
    const on = this._repeatOn();
    const n = this._rules.length;
    return html`<div class="panel" id="repeticao">
              ${this._secHead("repeat", "Repetição")}
              <div class="row switch-row">
                <div class="grow">
                  <div class="label">${icon("repeat", "lbl-ic")}Repetir tarefas</div>
                  <div class="hint" style="white-space:normal">Depois de concluída, a tarefa volta sozinha: alguns dias depois, em dias da semana, num dia do mês ou do ano.</div>
                </div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ repeat_on: e.target.checked })} aria-label="Repetir tarefas" /><span class="track"></span></label>
              </div>
              ${!on && !n
                ? nothing
                : html`<div class="sub-op"><div class="sub-box rep-list ${on ? "" : "paused"}" id="repeat">
                    <div class="sub-heading">${icon("rotate-ccw", "lbl-ic")}<span>Tarefas que se repetem</span>${n ? html`<small>${n}</small>` : nothing}</div>
                    ${n < 2 ? nothing : this._searchField("repete", "Procurar tarefa", n > 0 && !this._rules.some((r) => this._matches("repete", r.summary || r.match, (this._list(r.entity_id) || {}).name || "")))}
                    ${!on && n
                      ? html`<p class="panel-lead">Pausadas: voltam a repetir quando você ligar de novo.</p>
                          <div class="btn-row sec-actions"><button class="btn danger sm" @click=${() => this._confirmClearRules()}>${icon("trash")}Apagar ${plural(n, "repetição", "repetições")}</button></div>`
                      : nothing}
                    ${n
                      ? html`<div data-results>${this._rules.map((r) => {
                          const l = this._list(r.entity_id);
                          if (!l || !this._matches("repete", r.summary || r.match, l.name)) return nothing;
                          return html`<div class="row" data-resultado style=${colorVars(l.color, this._dark)}>
                            <span class="tile">${icon("repeat")}</span>
                            <button class="grow" data-abre style="text-align:left" @click=${() => this._go(`/lista/${l.id}`)}>
                              <div class="label">${r.summary || r.match}</div>
                              <div class="hint">${l.name} · ${label(r)}${!on ? " · pausada" : r.reopen_at ? ` · ${this._returnOf(r)}` : ""}</div>
                            </button>
                            <button class="icon-btn" style="color:var(--rv-muted)" aria-label="Parar de repetir" @click=${() => this._confirmStopsRule(r, l)}>${icon("x")}</button>
                          </div>`;
                        })}</div>`
                      : html`<div class="row"><div class="hint" style="white-space:normal">Nenhuma tarefa se repete. Abra uma tarefa e escolha em Repete.</div></div>`}
                  </div></div>`}
            </div>`;
  }

  /** O X de uma repetição: a tarefa fica, e só ela sabia de quanto em quanto tempo voltava; por isso a pergunta antes. */
  _confirmStopsRule(r, l) {
    this._openSheet("confirm", {
      title: "Parar de repetir?",
      text: `“${clip(r.summary || r.match, 60)}” continua em ${clip(l.name, 28)}, mas não volta mais ${taskOrItem(l, "sozinha depois de concluída", "sozinho depois de concluído")}.`,
      label: "Parar de repetir",
      icon: "repeat",
      run: () => {
        this._closeSheet();
        return this._setRule(r.entity_id, { uid: r.uid, summary: r.match || r.summary, days: null });
      },
    });
  }

  _confirmClearRules() {
    const n = this._rules.length;
    this._openSheet("confirm", {
      title: "Apagar as repetições?",
      text: `${plural(n, "tarefa se repete", "tarefas se repetem")}. As tarefas continuam nas listas, mas não voltam mais sozinhas depois de concluídas.`,
      label: `Apagar ${plural(n, "repetição", "repetições")}`,
      run: async () => {
        this._closeSheet();
        try {
          await this.hass.callWS({ type: "resolvia/recurring/clear" });
          this._haptic("warning");
          this._showToast(plural(n, "repetição apagada", "repetições apagadas"));
        } catch (err) {
          this._showToast(failedMsg("Não consegui apagar as repetições.", err));
        }
      },
    });
  }

  /** Mais › Configurações › Opções: the deadlines, how the lists show (and the Observações field), Quem faz and the repetition. */
  _renderOptionsTab() {
    const sw = (on, label, ev) => html`<label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${ev} aria-label=${label} /><span class="track"></span></label>`;
    const dueOn = this._dueOn();
    return html`
        <div class="panel">
          ${this._secHead("calendar-clock", "Prazos")}
          <div class="row">
            <div class="grow"><div class="label">${icon("calendar-clock", "lbl-ic")}Controlar prazos</div><div class="hint" style="white-space:normal">O que vence fica vermelho e aparece no Agora.</div></div>
            ${sw(dueOn, "Controlar prazos", (e) => this._saveAppPrefs({ due_off: e.target.checked ? null : true }))}
          </div>
          ${dueOn ? this._renderDueAlert(sw) : nothing}
        </div>
        <div class="panel">
          ${this._secHead("layout-list", "Exibição")}
          <div class="row">
            <div class="grow"><div class="label">${icon("layers", "lbl-ic")}De onde vem</div><div class="hint" style="white-space:normal">Junta as listas que vêm do mesmo lugar, como as da Alexa.</div></div>
            ${sw(this._app("group_by_device", true), "De onde vem", (e) => this._saveAppPrefs({ group_by_device: e.target.checked }))}
          </div>
          <div class="row">
            <div class="grow"><div class="label">${icon("list-checks", "lbl-ic")}Mostrar os concluídos</div><div class="hint">Ficam à vista no fim da lista.</div></div>
            ${sw(this._app("show_done", false), "Mostrar os concluídos", (e) => this._saveAppPrefs({ show_done: e.target.checked }))}
          </div>
          <div class="row">
            <div class="grow"><div class="label">${icon("notebook-pen", "lbl-ic")}Observações</div><div class="hint" style="white-space:normal">Cada tarefa ganha um campo para os detalhes.</div></div>
            ${sw(this._notesOn(), "Observações", (e) => this._saveAppPrefs({ notes_off: e.target.checked ? null : true }))}
          </div>
          <div class="row">
            <div class="grow"><div class="label">${icon("user-round", "lbl-ic")}De quem é</div><div class="hint" style="white-space:normal">Cada lista pode ser de uma pessoa.</div></div>
            ${sw(this._ownersOn(), "De quem é", (e) => this._saveAppPrefs({ owners_on: e.target.checked ? true : false }))}
          </div>
        </div>
        ${this._renderNoAgoraOption(sw)}
        ${this._renderExternalOption(sw)}
        ${this._renderRulesPanels()}
        ${this._renderAccess()}
        ${this._renderShortcut()}
    `;
  }

  /**
   * Prazos › Avisar o que vence hoje: once a day, at the time chosen, each person chosen in Quem recebe gets on their
   * phone what is due today on their lists (Personalizar › De quem é) and on everyone's. The app looks at the person,
   * never at a device: the phones are the ones tied to each person in Home Assistant. The same piece as in every app
   * of the family (the model is the GerencIA): the time in a box of the app (no AM/PM), a button for each person of
   * the house (the same size, side by side) and, under them, Testar no meu celular (the whole width).
   */
  _renderDueAlert(sw) {
    const on = this._app("due_alert", false) === true;
    const time = /^\d{2}:\d{2}$/.test(this._app("due_alert_time", "")) ? this._app("due_alert_time") : "08:00";
    const people = this._alertPeople;
    if (on && people === undefined) this._loadAlertPeople();
    const me = (people || []).find((p) => p.me);
    const list = (ns) => (ns.length > 1 ? `${ns.slice(0, -1).join(", ")} e ${ns.at(-1)}` : ns[0]);
    const chosen = this._alertChosen();
    const isOn = (p) => !chosen || chosen.includes(p.id);
    const without = (people || []).filter((p) => isOn(p) && !p.phone).map((p) => p.name);
    const before = this._app("due_alert_days", 0) || 0;
    const other = this._antesOutro || (before && before !== 1 && before !== 3);
    const why = !people ? "" : !me && hasHA() ? "Sua conta não está ligada a uma pessoa no Home Assistant." : !me || !me.phone ? window.appsDoSite.casa().semCelular : "";
    return html`<div class="row">
        <div class="grow"><div class="label">${icon("bell", "lbl-ic")}Avisar o que vence hoje</div><div class="hint" style="white-space:normal">Cada pessoa recebe no celular as tarefas das listas dela e das listas de todos.</div></div>
        ${sw(on, "Avisar o que vence hoje", (e) => this._saveAppPrefs({ due_alert: e.target.checked ? true : null }))}
      </div>
      ${on
        ? html`<div class="sub-op"><div class="sub-box due-alert">
            <div class="alert-when">
              <label class="field">
                <span class="flabel">${icon("clock", "lbl-ic")}Horário</span>
                <select class="select remind-time" aria-label="Horário do aviso" .value=${live(time)} @change=${(e) => /^\d{2}:\d{2}$/.test(e.target.value) && this._saveAppPrefs({ due_alert_time: e.target.value })}>
                  ${timeSlots(time).map((t) => html`<option value=${t} ?selected=${t === time}>${t}</option>`)}
                </select>
              </label>
            </div>
            ${/* 2.183.0 (a ideia «Avisar alguns dias antes») */ ""}
            <div class="field">
              <span class="flabel" id="warning-before">${icon("calendar-clock", "lbl-ic")}Quando avisar</span>
              <div class="due-who" role="radiogroup" aria-labelledby="warning-before">
                ${[[0, "No dia", "sun"], [1, "Na véspera", "sunrise"], [3, "3 dias antes", "calendar-days"]].map(
                  ([n, name, ic]) => html`<button type="button" class="pick ${!other && before === n ? "on" : ""}" role="radio" aria-checked=${!other && before === n ? "true" : "false"} @click=${() => this._changeBefore(n)}>${icon(ic)}<span>${name}</span></button>`,
                )}
                <button type="button" class="pick ${other ? "on" : ""}" role="radio" aria-checked=${other ? "true" : "false"} @click=${() => this._changeBefore(before || 7, true)}>${icon("pencil")}<span>Outro</span></button>
              </div>
              ${other
                ? html`<div class="time-row">
                    <input type="text" inputmode="numeric" maxlength="2" class="num" aria-label="Quantos dias antes" .value=${live(String(before))} @input=${numberOnly} @change=${(e) => this._changeBefore(Math.max(1, Math.min(30, parseInt(e.target.value, 10) || before)), true)} />
                    <span class="tl">${before === 1 ? "dia" : "dias"} antes</span>
                  </div>`
                : nothing}
              ${before ? html`<div class="field-hint">${icon("info")}<span>Um aviso só, com o que vence hoje e o que vence ${before === 1 ? "amanhã" : `em ${before} dias`}.</span></div>` : nothing}
            </div>
            <div class="field">
              <span class="flabel">${icon("users", "lbl-ic")}Quem recebe</span>
              ${people === null
                ? html`<p class="field-hint">Não consegui ver as pessoas da casa.</p><button type="button" class="btn outline" @click=${() => { this._alertPeople = undefined; }}>${icon("rotate-cw")}Tentar de novo</button>`
                : people === undefined
                ? html`<p class="field-hint">Procurando as pessoas da casa…</p>`
                : people.length
                  ? html`<div class="due-who" role="group" aria-label="Quem recebe">${people.map(
                      (p) => html`<button type="button" class="dw ${isOn(p) ? "on" : ""} ${p.phone ? "" : "off"} ${this._personColor(p.name) ? "color" : ""}" style=${this._personColor(p.name)} aria-pressed=${isOn(p) ? "true" : "false"} @click=${() => this._toggleAlertPerson(p)}>${icon("user-round")}<b>${p.name}</b>${p.phone ? nothing : html`<span>sem celular</span>`}</button>`,
                    )}</div>
                    ${without.length
                      ? html`<p class="field-hint">${icon("info")}<span>Sem celular para ${list(without)}: ${window.appsDoSite.casa().comoLigar}</span></p>`
                      : nothing}`
                  : html`<p class="field-hint">${icon("info")}<span>${hasHA() ? "Nenhuma pessoa da casa no Home Assistant." : "Nenhuma pessoa cadastrada no site."}</span></p>`}
            </div>
            <button class="btn outline remind-test" ?disabled=${!me || !me.phone} @click=${() => this._testDueAlert()}>${icon("send")}Testar no meu celular</button>
            ${/* o porquê na tela, embaixo do botão: no celular o title não aparece (a skill textos, regra 6) */ ""}${why ? html`<p class="field-hint test-why">${icon("info")}<span>${why}</span></p>` : nothing}
          </div></div>`
        : nothing}`;
  }

  /** Quando avisar: quantos dias antes; outro: o campo livre fica à vista, também com um número dos botões. */
  _changeBefore(n, other = false) {
    this._haptic("light");
    this._antesOutro = other;
    this.requestUpdate();
    if (n !== (this._app("due_alert_days", 0) || 0)) this._saveAppPrefs({ due_alert_days: n || null });
  }

  /** Quem recebe: the persons chosen (person.*), or null when nobody was chosen by hand (every person of the house). */
  _alertChosen() {
    const v = this._app("due_alert_people", null);
    return Array.isArray(v) ? v : null;
  }

  /** A tap on a person: in or out of Quem recebe. The first tap writes the list (until then, everyone). */
  _toggleAlertPerson(p) {
    const all = (this._alertPeople || []).map((x) => x.id).filter(Boolean);
    const chosen = this._alertChosen() || all;
    const next = chosen.includes(p.id) ? chosen.filter((id) => id !== p.id) : [...chosen, p.id];
    this._haptic("light");
    // everyone again: back to "every person of the house" (a new person gets it too)
    this._saveAppPrefs({ due_alert_people: all.every((id) => next.includes(id)) ? null : next });
  }

  /** Who gets the alert of Prazos: [{id, name, phone: has a phone, me}]; undefined while looking, null when it failed. */
  async _loadAlertPeople() {
    if (this._alertPeopleLoading) return this._alertPeople;
    this._alertPeopleLoading = true;
    try {
      this._alertPeople = this._prefsRemote ? await this.hass.callWS({ type: "resolvia/due_alert/people" }) : [];
    } catch {
      this._alertPeople = null;
    }
    this._alertPeopleLoading = false;
    this.requestUpdate();
    return this._alertPeople;
  }

  async _testDueAlert() {
    try {
      const res = await this.hass.callWS({ type: "resolvia/due_alert/test" });
      this._showToast(res && (res.today || res.soon) ? "Aviso enviado para o seu celular. Toque no aviso para abrir o Agora." : "Aviso enviado para o seu celular (nada vence hoje).");
    } catch (err) {
      this._showToast(failedMsg("Não consegui enviar o aviso.", err));
    }
  }

  /** Mais › Configurações › Aparência: theme and color. */
  _renderAppearanceTab() {
    const daily = this._accentDaily();
    // a color saved before that left the palette shows as the nearest one (the saved choice stays)
    const accent = daily ? this._accent().id : (colorById(this._app("accent", "vermelho")) || PALETTE[0]).id;
    return html`
        <div class="panel">
          ${this._secHead("contrast", "Tema", "Cada aparelho guarda a sua escolha.")}
          ${themePicker({ theme: this._theme, onTheme: (k) => this._setTheme(k), icon })}
        </div>
        <div class="panel">
          ${this._secHead("palette", "Cor do módulo", "Vale para todos os aparelhos.")}
          <div class="row switch-row daily-row">
            <div class="grow"><div class="label">${icon("calendar", "lbl-ic")}Cor do dia</div><div class="hint">Muda a cor do módulo todo dia.</div></div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${daily} @change=${(e) => this._saveAppPrefs({ accent_daily: e.target.checked ? null : false })} aria-label="Cor do dia" /><span class="track"></span></label>
          </div>
          ${colorPicker({ palette: PALETTE, value: accent, onPick: (id) => this._saveAppPrefs({ accent: id === "vermelho" ? null : id, accent_daily: false }) })}
        </div>
    `;
  }
};
