// O tempo na agenda: a chuva e a temperatura na hora de cada compromisso (a linha, o cartão do Agora e a ficha), a faixa do aviso de tempestade e do
// alerta da Defesa Civil no alto do Agora e o cartão Tempo das Integrações. A conta é a do servidor (helpers/event-weather.js).
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { quando } from "../../../../rootfs/app/services/measure-rules.js";
import { REGIOES, linkDoAviso, nomeDoAviso, quandoAviso, ufDe } from "../../../../rootfs/app/integrations/inmet.js";
import { pelaInternet, tempoDoEvento, tempoTexto } from "../../../../rootfs/app/helpers/event-weather.js";
import { TEMPO_IC } from "../now/panel-cards.js";
import { ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const TempoMixin = (Base) =>
  class extends Base {
    /** O tempo na hora de um compromisso; null: desligado, sem previsão, de outro tipo, pela internet ou com ninguém em casa. */
    _tempoDe(e) {
      const t = this._ix().tempo;
      if (!t || !t.horas || this._app("tempo_on", false) !== true || e.kind || e.todo || e.gerencia || e.odisseia || e.football || pelaInternet(e.location)) return null;
      const fora = this._away();
      const dia = ymd(e.start);
      if (fora && dia >= fora.from && dia <= fora.to) return null;
      return tempoDoEvento(t, e.allDay ? { start: dia, end: ymd(e.end) } : e, this._now);
    }

    /** «Chuva às 16h · 24°», para as linhas que juntam tudo num texto. O de dia todo (um feriado, um aniversário) só tem na ficha. */
    _tempoTexto(e) {
      return e.allDay ? "" : tempoTexto(this._tempoDe(e));
    }

    /** O mesmo, com o ícone; antes: o que separa do que vem antes. */
    _renderTempo(e, antes = "") {
      const t = e.allDay ? null : this._tempoDe(e);
      const texto = tempoTexto(t);
      return texto ? html`${antes}<span class="ev-tempo ${t.chove ? "chove" : ""}">${icon(TEMPO_IC[t.como] || (t.chove ? "cloud-rain" : "cloud"))}${texto}</span>` : "";
    }

    /** Na ficha, com a chance quando o serviço de tempo diz. */
    _renderTempoFato(e) {
      const t = this._tempoDe(e);
      const texto = tempoTexto(t);
      return texto ? html`<div class="fact">${icon(TEMPO_IC[t.como] || (t.chove ? "cloud-rain" : "cloud"))}<span>${texto}${t.chance ? ` · ${Math.round(t.chance)}% de chance${t.chove ? "" : " de chuva"}` : ""}</span></div>` : nothing;
    }

    /** No alto do Agora, até acabar: o Perigo e o Grande Perigo do INMET, e os alertas altos e extremos da Defesa Civil. */
    _renderTempoAvisos() {
      const { avisos: lista = [], silent = [] } = this._ix().tempo || {};
      const missing = silent.length
        ? [html`<details class="aviso-det tempo-aviso">
            <summary>${icon("cloud-lightning")}<span class="av-t">Os avisos de tempo não estão chegando<small>${silent.map((x) => `Os ${x.fonte}, desde ${quando(x.desde, this._now)}`).join("; ")}</small></span>${icon("chevron-down", "av-ch")}</summary>
            <div class="av-corpo"><p>${silent.some((x) => x.mudou) ? "A lista mudou de formato, e o CronologIA não consegue ler." : "O CronologIA não consegue ler a lista."} Ele tenta de novo sozinho, e a previsão continua. Até lá, acompanhe pela TV, pelo rádio ou pelo site.</p><a class="site" href="https://avisos.inmet.gov.br" target="_blank" rel="noopener noreferrer">Ver no INMET</a></div>
          </details>`]
        : [];
      const strips = lista
        .filter((a) => a.fim > this._now)
        .map(
          (a) => {
            const [link, abre] = a.fonte === "defesa" ? [a.link, "O que fazer em cada caso"] : [linkDoAviso(a), "Ver no INMET"];
            return html`<details class="aviso-det tempo-aviso ${a.grau > 2 ? "grave" : ""}">
            <summary>${icon("cloud-lightning")}<span class="av-t">${nomeDoAviso(a)}<small>${quandoAviso(a, this._now)}</small></span>${icon("chevron-down", "av-ch")}</summary>
            <div class="av-corpo"><p>${a.texto}</p>${a.fazer ? html`<p>${a.fazer}</p>` : nothing}${a.quem ? html`<p>Fonte: ${a.quem}.</p>` : nothing}${link ? html`<a class="site" href=${link} target="_blank" rel="noopener noreferrer">${abre}</a>` : nothing}</div>
          </details>`;
          },
        );
      return [...strips, ...missing];
    }

    /** As cidades da região, uma vez por região; o erro fica até o Tentar de novo. */
    async _loadCities(regiao) {
      this._cities = { regiao };
      try {
        const lista = await this.api.cidadesDaRegiao(regiao);
        if (this._cities.regiao === regiao) this._cities = { regiao, lista };
      } catch {
        if (this._cities.regiao === regiao) this._cities = { regiao, erro: true };
      }
      this.requestUpdate();
    }

    /** O campo da cidade, embaixo da região. */
    _renderCivilDefense(regiao, muda) {
      if ((this._cities || {}).regiao !== regiao) this._loadCities(regiao);
      const { lista, erro } = this._cities;
      const cidade = this._app("defesa", null);
      if (erro) return html`<p class="field-hint" role="alert">${icon("circle-alert")}<span>A lista de cidades não veio do IBGE.</span></p>
        <div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._loadCities(regiao)}>${icon("rotate-cw")}Tentar de novo</button></div>`;
      const poe = (ibge) => this._saveAppPrefs({ defesa: lista.find((c) => c.ibge === ibge) || null });
      return html`<div class="field">
        <span class="flabel">Alertas da Defesa Civil</span>
        <select class="select" aria-label="Cidade" ?disabled=${!lista} @change=${(ev) => poe(ev.target.value)}>
          <option value="" ?selected=${!cidade}>${lista ? "Desligados" : "Buscando as cidades…"}</option>
          ${(lista || (cidade ? [cidade] : [])).map((c) => html`<option value=${c.ibge} ?selected=${!!cidade && c.ibge === cidade.ibge}>${c.nome}</option>`)}
        </select>
        ${cidade ? html`<div class="field-hint">${icon("info")}<span>${muda ? `${muda.mudou ? "A lista da Defesa Civil mudou de formato, e os alertas estão parados" : "A Defesa Civil não está respondendo"} desde ${quando(muda.desde, this._now)}. O CronologIA tenta de novo sozinho.` : "Os alertas altos e extremos chegam no celular de todos da casa."}</span></div>` : nothing}
      </div>`;
    }

    /** Configurações › Integrações › Tempo. */
    _renderTempoPanel() {
      const t = this._ix().tempo || {};
      const regiao = this._app("inmet", "") || "";
      const uf = this._tempoUf == null ? ufDe(regiao) : this._tempoUf;
      const chave = (id, nome, frase) => {
        const on = this._app(id, false) === true;
        return html`<div class="row switch-row">
          <div class="grow"><div class="label">${nome}</div><div class="hint">${frase}</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(ev) => this._saveAppPrefs({ [id]: ev.target.checked ? true : null })} aria-label=${nome} /><span class="track"></span></label>
        </div>`;
      };
      const poe = (r) => {
        // a cidade é da região: sai junto com ela
        if (r !== regiao) this._saveAppPrefs({ inmet: r || null, ...(this._app("defesa", null) ? { defesa: null } : {}) });
      };
      const estado = (sigla) => {
        const [, so, outra] = REGIOES[sigla] || [];
        this._tempoUf = so ? sigla : "";
        poe(so && !outra ? so : ""); // o Distrito Federal tem uma região só
        this.requestUpdate();
      };
      return html`<div class="panel" id="tempo">
        ${this._secHead("cloud-rain", "Tempo", "A chuva na sua agenda e os avisos de tempestade.")}
        ${t.tem
          ? html`${chave("tempo_on", "Mostrar o tempo nos compromissos", "A chuva e a temperatura na hora de cada um.")}
              ${chave("chuva_vespera", "Avisar na véspera se vai chover", "Às 18h, no celular de quem tem o compromisso.")}`
          : !window.appsDoSite.casa().ha ? nothing : html`<div class="field-hint">${icon("info")}<span>Para ver a chuva nos compromissos, adicione uma previsão do tempo no Home Assistant, em Configurações › Dispositivos e serviços.</span></div>`}
        <div class="field">
          <span class="flabel">Avisos de tempestade</span>
          <select class="select" aria-label="Estado" @change=${(ev) => estado(ev.target.value)}>
            <option value="" ?selected=${!uf}>Desligados</option>
            ${Object.entries(REGIOES).map(([sigla, [nome]]) => html`<option value=${sigla} ?selected=${sigla === uf}>${nome}</option>`)}
          </select>
        </div>
        ${uf
          ? html`<div class="field">
              <span class="flabel">Região</span>
              <select class="select" aria-label="Região" @change=${(ev) => poe(ev.target.value)}>
                ${regiao ? nothing : html`<option value="" selected>Escolha a região</option>`}
                ${REGIOES[uf].slice(1).map((r) => html`<option value=${r} ?selected=${r === regiao}>${r}</option>`)}
              </select>
              ${regiao ? html`<div class="field-hint">${icon("info")}<span>${t.mudo ? "O INMET não está respondendo. O CronologIA tenta de novo sozinho." : "Perigo e Grande Perigo chegam no celular de todos da casa. Fonte: INMET."}</span></div>` : nothing}
            </div>
            ${regiao ? this._renderCivilDefense(regiao, t.defesaMuda) : nothing}`
          : nothing}
      </div>`;
    }
  };
