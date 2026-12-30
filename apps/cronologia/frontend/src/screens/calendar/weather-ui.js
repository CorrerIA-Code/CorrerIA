// O tempo na agenda: a chuva e a temperatura na hora de cada compromisso (a linha, o cartão do Agora e a ficha), a faixa do aviso de tempestade e do
// alerta da Defesa Civil no alto do Agora e o cartão Tempo das Integrações. A conta é a do servidor (helpers/event-weather.js).
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { when } from "../../../../rootfs/app/services/measure-rules.js";
import { REGIONS, noticeLink, noticeName, whenNotice, stateCodeOf } from "../../../../rootfs/app/integrations/inmet.js";
import { eventTime, timeText } from "../../../../rootfs/app/helpers/event-weather.js";
import { viaInternet } from "../../../../rootfs/app/helpers/calendar-services.js";
import { WEATHER_IC } from "../now/panel-cards.js";
import { ymd } from "../../helpers/util.js";
import { noticeHourField, quietField, readingField } from "../settings/house-hours-ui.js";
import { icon } from "../../helpers/icon.js";


export const WeatherMixin = (Base) =>
  class extends Base {
    /** O tempo na hora de um compromisso; null: desligado, sem previsão, de outro tipo, pela internet ou com ninguém em casa. */
    _timeOf(e) {
      const t = this._ix().tempo;
      if (!t || !t.horas || this._app("tempo_on", false) !== true || e.kind || e.todo || e.gerencia || e.odisseia || e.football || viaInternet(e.location)) return null;
      const outside = this._away();
      const day = ymd(e.start);
      if (outside && day >= outside.from && day <= outside.to) return null;
      return eventTime(t, e.allDay ? { start: day, end: ymd(e.end) } : e, this._now);
    }

    /** «Chuva às 16h · 24°», para as linhas que juntam tudo num texto. O de dia todo (um feriado, um aniversário) só tem na ficha. */
    _timeText(e) {
      return e.allDay ? "" : timeText(this._timeOf(e));
    }

    /** O mesmo, com o ícone; antes: o que separa do que vem antes. */
    _renderTime(e, before = "") {
      const t = e.allDay ? null : this._timeOf(e);
      const text = timeText(t);
      return text ? html`${before}<span class="ev-weather ${t.chove ? "raining" : ""}">${icon(WEATHER_IC[t.como] || (t.chove ? "cloud-rain" : "cloud"))}${text}</span>` : "";
    }

    /** Na ficha, com a chance quando o serviço de tempo diz. */
    _renderTimeFact(e) {
      const t = this._timeOf(e);
      const text = timeText(t);
      return text ? html`<div class="fact">${icon(WEATHER_IC[t.como] || (t.chove ? "cloud-rain" : "cloud"))}<span>${text}${t.chance ? ` · ${Math.round(t.chance)}% de chance${t.chove ? "" : " de chuva"}` : ""}</span></div>` : nothing;
    }

    /** No alto do Agora, até acabar: o Perigo e o Grande Perigo do INMET, e os alertas altos e extremos da Defesa Civil. */
    _renderWeatherNotices() {
      const { avisos: itemList = [], silent = [] } = this._ix().tempo || {}, { inmet_page: page } = this._ix().pages || {};
      const missing = silent.length
        ? [html`<details class="notice-detail time-notice">
            <summary>${icon("cloud-lightning")}<span class="av-t">Os avisos de tempo não estão chegando<small>${silent.map((x) => `Os ${x.fonte}, desde ${when(x.desde, this._now)}`).join("; ")}</small></span>${icon("chevron-down", "av-ch")}</summary>
            <div class="av-body"><p>${silent.some((x) => x.mudou) ? "A lista mudou de formato, e o CronologIA não consegue ler." : "O CronologIA não consegue ler a lista."} O CronologIA tenta de novo sozinho, e a previsão continua. Até lá, acompanhe pela TV, pelo rádio ou pelo site.</p>${page ? html`<a class="site" href=${page} target="_blank" rel="noopener noreferrer">Ver no INMET</a>` : nothing}</div>
          </details>`]
        : [];
      const strips = itemList
        .filter((a) => a.fim > this._now)
        .map(
          (a) => {
            const [link, opens] = a.fonte === "defesa" ? [a.link, "O que fazer em cada caso"] : [noticeLink(a, page), "Ver no INMET"];
            return html`<details class="notice-detail time-notice ${a.grau > 2 ? "serious" : ""}">
            <summary>${icon("cloud-lightning")}<span class="av-t">${noticeName(a)}<small>${whenNotice(a, this._now)}</small></span>${icon("chevron-down", "av-ch")}</summary>
            <div class="av-body"><p>${a.texto}</p>${a.fazer ? html`<p>${a.fazer}</p>` : nothing}${a.quem ? html`<p>Fonte: ${a.quem}.</p>` : nothing}${link ? html`<a class="site" href=${link} target="_blank" rel="noopener noreferrer">${opens}</a>` : nothing}</div>
          </details>`;
          },
        );
      return [...strips, ...missing];
    }

    /** As cidades da região, uma vez por região; o erro fica até o Tentar de novo. */
    async _loadCities(region) {
      this._cities = { regiao: region };
      try {
        const itemList = await this.api.cidadesDaRegiao(region);
        if (this._cities.regiao === region) this._cities = { regiao: region, lista: itemList };
      } catch {
        if (this._cities.regiao === region) this._cities = { regiao: region, erro: true };
      }
      this.requestUpdate();
    }

    /** O campo da cidade, embaixo da região. */
    _renderCivilDefense(region, change) {
      if ((this._cities || {}).regiao !== region) this._loadCities(region);
      const { lista: itemList, erro: error } = this._cities;
      const city = this._app("defesa", null);
      if (error) return html`<p class="field-hint" role="alert">${icon("circle-alert")}<span>Não consegui buscar a lista de cidades. Toque em Tentar de novo.</span></p>
        <div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._loadCities(region)}>${icon("rotate-cw")}Tentar de novo</button></div>`;
      const put = (ibge) => this._saveAppPrefs({ defesa: itemList.find((c) => c.ibge === ibge) || null });
      return html`<div class="field">
        <span class="flabel">Alertas da Defesa Civil</span>
        <select class="select" aria-label="Cidade" ?disabled=${!itemList} @change=${(ev) => put(ev.target.value)}>
          <option value="" ?selected=${!city}>${itemList ? "Desligados" : "Buscando as cidades…"}</option>
          ${(itemList || (city ? [city] : [])).map((c) => html`<option value=${c.ibge} ?selected=${!!city && c.ibge === city.ibge}>${c.nome}</option>`)}
        </select>
        ${city ? html`<div class="field-hint">${icon("info")}<span>${change ? `${change.mudou ? "A lista da Defesa Civil mudou de formato, e os alertas estão parados" : "A Defesa Civil não está respondendo"} desde ${when(change.desde, this._now)}. O CronologIA tenta de novo sozinho.` : "Os alertas altos e extremos chegam no celular de todos da casa."}</span></div>` : nothing}
      </div>`;
    }

    /** Configurações › Integrações › Tempo. */
    _renderWeatherPanel() {
      const t = this._ix().tempo || {};
      const region = this._app("inmet", "") || "";
      const uf = this._tempoUf == null ? stateCodeOf(region) : this._tempoUf;
      const key = (id, name, sentence) => {
        const on = this._app(id, false) === true;
        return html`<div class="row switch-row">
          <div class="grow"><div class="label">${name}</div><div class="hint">${sentence}</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(ev) => this._saveAppPrefs({ [id]: ev.target.checked ? true : null })} aria-label=${name} /><span class="track"></span></label>
        </div>`;
      };
      const put = (r) => {
        // a cidade é da região: sai junto com ela
        if (r !== region) this._saveAppPrefs({ inmet: r || null, ...(this._app("defesa", null) ? { defesa: null } : {}) });
      };
      const state = (acronym) => {
        const [, so, another] = REGIONS[acronym] || [];
        this._tempoUf = so ? acronym : "";
        put(so && !another ? so : ""); // o Distrito Federal tem uma região só
        this.requestUpdate();
      };
      return html`<div class="panel" id="tempo">
        ${this._secHead("cloud-rain", "Tempo", "A chuva na sua agenda e os avisos de tempestade.")}
        ${t.tem
          ? html`${key("tempo_on", "Mostrar o tempo nos compromissos", "A chuva e a temperatura na hora de cada um.")}
              ${key("chuva_vespera", "Avisar na véspera se vai chover", "No celular de quem tem o compromisso.")}
              ${this._app("chuva_vespera", false) === true ? noticeHourField("chuva", this._app("chuva_hora", null), (v) => this._saveAppPrefs({ chuva_hora: v })) : nothing}`
          : !window.appsDoSite.casa().ha ? nothing : html`<div class="field-hint">${icon("info")}<span>Para ver a chuva nos compromissos, adicione uma previsão do tempo no Home Assistant, em Configurações › Dispositivos e serviços.</span></div>`}
        <div class="field">
          <span class="flabel">Avisos de tempestade</span>
          <select class="select" aria-label="Estado" @change=${(ev) => state(ev.target.value)}>
            <option value="" ?selected=${!uf}>${region && !stateCodeOf(region) ? "Escolha o estado" : "Desligados"}</option>
            ${Object.entries(REGIONS).map(([acronym, [name]]) => html`<option value=${acronym} ?selected=${acronym === uf}>${name}</option>`)}
          </select>
          ${region && !stateCodeOf(region) ? html`<div class="field-hint warn">${icon("triangle-alert")}<span>O INMET mudou o nome da região escolhida (${region}). Escolha a sua de novo, para os avisos voltarem.</span></div>` : nothing}
        </div>
        ${uf
          ? html`<div class="field">
              <span class="flabel">Região</span>
              <select class="select" aria-label="Região" @change=${(ev) => put(ev.target.value)}>
                ${region ? nothing : html`<option value="" selected>Escolha a região</option>`}
                ${REGIONS[uf].slice(1).map((r) => html`<option value=${r} ?selected=${r === region}>${r}</option>`)}
              </select>
              ${region ? html`<div class="field-hint">${icon("info")}<span>${t.mudo ? "O INMET não está respondendo. O CronologIA tenta de novo sozinho." : "Perigo e Grande Perigo chegam no celular de todos da casa. Fonte: INMET."}</span></div>` : nothing}
            </div>
            ${region ? this._renderCivilDefense(region, t.defesaMuda) : nothing}
            ${region ? html`${quietField(this)}${readingField(this, t.leitura || 0)}` : nothing}`
          : nothing}
      </div>`;
    }
  };
