// Futebol: o cartão das Integrações (a chave grátis da football-data.org, o campeonato e o time) e a ficha de um jogo, só para ver. Quem pergunta é o
// servidor (integrations/football.js). Entra no <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { footballInfo } from "../routines/labels.js";
import { cap, dayLabel, hm, failedMsg, plural } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";

const SITE = "https://www.football-data.org/client/register";

export const FootballMixin = (Base) =>
  class extends Base {
    async _loadFootball() {
      if (!this.api || !this.api.footballState) return;
      try {
        this._football = await this.api.footballState();
        this._footballError = "";
        const { chave: key, team } = this._football;
        if (key) await this._loadFootballTeams(this._footballLeague || (team && team.liga) || this._firstLeague());
      } catch (err) {
        this._footballError = failedMsg("Não consegui ver o Futebol", err);
      }
      this.requestUpdate();
    }

    /** O campeonato que abre escolhido: o primeiro do plano da chave. */
    _firstLeague() {
      return Object.keys((this._football || {}).ligas || {})[0] || "";
    }

    async _loadFootballTeams(league) {
      Object.assign(this, { _footballLeague: league, _footballTeams: null, _footballError: "" });
      this.requestUpdate();
      try {
        const teams = await this.api.footballTeams(league);
        if (this._footballLeague === league) this._footballTeams = teams;
      } catch (err) {
        this._footballError = err.message;
      }
      this.requestUpdate();
    }

    async _saveFootballKey(key) {
      if (key === "") return this._showToast("Cole a chave da football-data.org.");
      this._footballBusy = true;
      this.requestUpdate();
      try {
        this._football = await this.api.footballKey(key || "");
        Object.assign(this, { _footballKey: "", _footballTeams: null });
        this._showToast(key ? "Chave da football-data.org funcionando" : "Chave da football-data.org apagada");
        if (key) {
          if (this._app("football_on", false) !== true) await this._saveAppPrefs({ football_on: true });
          await this._loadFootballTeams(this._firstLeague());
        }
      } catch (err) {
        this._showToast(err.message);
      } finally {
        this._footballBusy = false;
        this.requestUpdate();
      }
    }

    async _pickFootballTeam(id) {
      const team = (this._footballTeams || []).find((t) => String(t.id) === id);
      if (!(await this._saveAppPrefs({ football_team: team ? { ...team, liga: this._footballLeague } : null }))) return;
      if (team) this._showToast(`Os jogos do ${team.nome} vão para a agenda`);
      this._football = await this.api.footballState().catch(() => this._football);
      this.requestUpdate();
    }

    /** Configurações › Integrações › Futebol. */
    _renderFootballPanel() {
      if (!this.api || !this.api.footballState) return nothing;
      const f = this._football || { chave: "", ligas: {} };
      const on = this._app("football_on", false) === true;
      const steps = html`<ol class="steps football-steps">
        <li>Crie a chave grátis em <a class="site" href=${SITE} target="_blank" rel="noopener noreferrer">football-data.org</a>. Ela chega por e-mail.</li>
        <li>Cole aqui e toque em <b>Salvar e testar</b>.</li>
      </ol>`;
      return html`<div class="panel" id="football">
        ${this._secHead("soccer-ball", "Futebol", "Os jogos do seu time na agenda, com o placar depois do jogo.")}
        ${f.chave
          ? html`<div class="row switch-row">
              <div class="grow"><div class="label">Mostrar os jogos na agenda</div><div class="hint">Só para ver, sem ir para os seus calendários.</div></div>
              <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(ev) => this._saveAppPrefs({ football_on: ev.target.checked ? true : null })} aria-label="Mostrar os jogos na agenda" /><span class="track"></span></label>
            </div>
            ${on ? this._renderFootballTeam(f) : nothing}`
          : nothing}
        ${this._manages() ? this._renderFootballKey(f, steps) : html`<span class="field-hint">${icon("info")}<span>Só quem administra muda as chaves e as contas da casa.</span></span>`}
      </div>`;
    }

    _renderFootballTeam(f) {
      const team = this._app("football_team", null);
      const league = this._footballLeague || (team && team.liga) || this._firstLeague();
      const teams = this._footballTeams;
      const chosen = team && team.liga === league ? team : null;
      const error = this._footballError || f.erro;
      return html`<div class="field">
          <span class="flabel">Campeonato</span>
          <select class="select" aria-label="Campeonato" @change=${(ev) => this._loadFootballTeams(ev.target.value)}>
            ${Object.entries(f.ligas || {}).map(([code, name]) => html`<option value=${code} ?selected=${code === league}>${name}</option>`)}
          </select>
          ${f.saiu ? html`<div class="field-hint">${icon("info")}<span>O ${f.saiu} saiu do plano da sua chave, e os jogos dele podem não vir. Escolha outro campeonato.</span></div>` : nothing}
        </div>
        <div class="field">
          <span class="flabel">Time</span>
          <select class="select" aria-label="Time" ?disabled=${!teams} @change=${(ev) => this._pickFootballTeam(ev.target.value)}>
            <option value="" ?selected=${!chosen}>${teams ? "Escolha o time" : error ? "Sem a lista dos times" : "Buscando os times…"}</option>
            ${(teams || []).map((t) => html`<option value=${String(t.id)} ?selected=${!!chosen && t.id === chosen.id}>${t.nome}</option>`)}
          </select>
          ${error
            ? html`<div class="field-hint">${icon("info")}<span>${error}</span></div>`
            : team ? html`<div class="field-hint">${icon("info")}<span>${f.jogos ? `${plural(f.jogos, "jogo", "jogos")} do ${team.nome} nos próximos 90 dias.` : `Nenhum jogo do ${team.nome} nos próximos 90 dias.`}</span></div>` : nothing}
        </div>`;
    }

    _renderFootballKey(f, steps) {
      return html`${f.chave ? nothing : steps}
        <div class="field">
          <label class="flabel" for="football-key">Chave da API${f.chave ? html`<span class="airlabs-badge">${f.chave}</span>` : nothing}</label>
          <input id="football-key" type="password" autocomplete="off" placeholder=${f.chave ? "Cole outra para trocar" : "Cole aqui"} .value=${this._footballKey || ""} @input=${(ev) => (this._footballKey = ev.target.value)} />
        </div>
        <div class="ai-actions"><button type="button" class="btn primary" ?disabled=${!!this._footballBusy} @click=${() => this._saveFootballKey(String(this._footballKey || "").trim())}>${icon("check")}Salvar e testar</button></div>
        ${f.chave ? html`<div class="ai-actions"><button type="button" class="btn danger" ?disabled=${!!this._footballBusy} @click=${() => this._saveFootballKey(null)}>${icon("trash")}Apagar</button></div>` : nothing}`;
    }

    /** A ficha de um jogo do time (só para ver). */
    _renderMatchSheet() {
      const { e } = this._form;
      const m = e.football;
      const info = footballInfo({ ...m, campeonato: "" });
      return html`
        ${this._profileHead("soccer-ball", e.summary, html`Futebol${m.campeonato ? html` · <b>${m.campeonato}</b>` : nothing}`)}
        <div class="ev-facts">
          <div class="fact">${icon("calendar")}<span><b>${cap(dayLabel(e.start, new Date(this._now)))}</b>${m.hora ? `, às ${hm(e.start)}` : ""}</span></div>
          ${info ? html`<div class="fact">${icon("info")}<span>${info}</span></div>` : nothing}
          ${m.placar ? html`<div class="fact">${icon("trophy")}<span><b>${m.placar[0]} x ${m.placar[1]}</b>${m.situacao === "agora" ? " · o placar chega com alguns minutos de atraso" : ""}</span></div>` : nothing}
        </div>`;
    }
  };
