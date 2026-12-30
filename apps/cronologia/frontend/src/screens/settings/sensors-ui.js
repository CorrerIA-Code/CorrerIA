// Qual sensor da casa diz o peso, a pressão, a temperatura e o sono de cada pessoa. O cartão mostra uma linha por pessoa; ela abre os campos, e cada
// campo, a lista dos sensores que servem, com o valor de agora e a sugestão do servidor (services/health-sensors.js). A escolha vale na hora.
// Mixed into <cronologia-app>.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { GROUPS } from "../../../../rootfs/app/services/health-sensors.js";
import { ICONS } from "../../helpers/icons.js";
import { personColor } from "../family/calendar-owners.js";
import { again, didNotCome } from "../../shared/search.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const lowercase = (t) => t[0].toLowerCase() + t.slice(1);

export const SensoresMixin = (Base) =>
  class extends Base {
    /** {pessoa: {campo: entity_id}} do grupo («medidas» ou «sono»). */
    _sensoresDe(group) {
      return (group === "sono" ? this._app("sono_sensores", null) : this._medOptions().sensores) || {};
    }

    _sensoresSumidos(group, who) {
      const l = ((this._ix()[group] || {}).sumiram || []).filter((x) => x.quem === who);
      return l.map((x) => GROUPS[group][x.campo][0]);
    }

    /** No cartão: uma linha por pessoa. */
    _renderSensoresPessoas(group, peopleList) {
      const allItems = this._sensoresDe(group);
      return html`<div class="field people-field">
        ${peopleList.map((who) => {
          const has = Object.keys(GROUPS[group]).filter((c) => (allItems[who] || {})[c]);
          const sumidos = this._sensoresSumidos(group, who);
          return html`<button type="button" class="row person-row" @click=${() => this._abreSensores(group, who)}>
            <span class="avatar pc" style=${personColor(this, who)} aria-hidden="true">${who.trim().charAt(0).toUpperCase()}</span>
            <span class="grow"><div class="label">${who}</div><div class="hint">${sumidos.length ? `Escolha de novo: ${lowercase(sumidos.join(", "))}` : has.length ? has.map((c, i) => (i ? lowercase : String)(GROUPS[group][c][0])).join(", ") : "Escolha os sensores"}</div></span>
            ${icon("chevron-right")}
          </button>`;
        })}
      </div>`;
    }

    _abreSensores(group, who) {
      this._openSheet("sensores", { grupo: group, quem: who });
      this._leSensores(group);
    }

    async _leSensores(group) {
      this._sensoresCasa = null;
      this.requestUpdate();
      this._sensoresCasa = await this.api.sensoresDaCasa(group).then(
        (r) => r,
        (err) => ({ erro: didNotCome(err, "CronologIA") }),
      );
      this.requestUpdate();
    }

    /** Guarda a escolha da pessoa: {campo: entity_id}; "" tira. */
    async _guardaSensores(group, who, fields) {
      const allItems = this._sensoresDe(group);
      const its = Object.fromEntries(Object.entries({ ...(allItems[who] || {}), ...fields }).filter(([, id]) => id));
      const sensorList = { ...allItems, [who]: its };
      return this._saveAppPrefs(group === "sono" ? { sono_sensores: sensorList } : { medidas: { ...this._medOptions(), sensores: sensorList } });
    }

    /** A sugestão que a pessoa ainda não usa: {campo: entity_id}. */
    _sugestoesNovas(group, who) {
      const s = ((this._sensoresCasa || {}).sugestoes || {})[who] || {};
      const has = this._sensoresDe(group)[who] || {};
      return Object.fromEntries(Object.entries(s).filter(([c]) => !has[c]));
    }

    _sensorNaLista(field, id) {
      return (((this._sensoresCasa || {}).opcoes || {})[field] || []).find((x) => x.id === id);
    }

    _renderSensoresSheet() {
      const { grupo: group, quem: who } = this._form;
      const readData = this._sensoresCasa;
      const head = this._sheetHead(group === "sono" ? `Sono de ${who}` : `Sensores de ${who}`, null, group === "sono" ? "moon" : "activity");
      if (!readData) return html`${head}<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os sensores…</span></div>`;
      if (readData.erro) return html`${head}${again(readData.erro, () => this._leSensores(group))}`;
      const has = this._sensoresDe(group)[who] || {};
      const newList = this._sugestoesNovas(group, who);
      const n = Object.keys(newList).length;
      const fields = Object.entries(GROUPS[group]);
      const someOne = fields.some(([c]) => (readData.opcoes[c] || []).length);
      if (!someOne && !Object.keys(has).length) return html`${head}<p class="field-hint">${icon("info")}<span>${group === "sono" ? "Nenhum sensor da casa diz quanto alguém dormiu." : "Nenhum sensor da casa diz o peso, a pressão ou a temperatura."}</span></p>${this._passosSensores(group)}`;
      return html`${head}
        ${n
          ? html`<div class="field sen-sug"><p class="field-hint">${icon("lightbulb")}<span>Achei no aparelho de ${who}: ${fields.filter(([c]) => c in newList).map(([, [name]]) => lowercase(name)).join(", ")}.</span></p>
              <button type="button" class="btn outline" @click=${() => this._guardaSensores(group, who, newList)}>${icon("check")}<span>Usar ${n === 1 ? "a sugestão" : "as sugestões"}</span></button></div>`
          : nothing}
        ${fields.map(([c, [name, ic]]) => {
          const s = has[c] && this._sensorNaLista(c, has[c]);
          const sentence = !has[c] ? "Nenhum sensor" : s ? [s.nome, s.agora || "sem valor agora"].join(" · ") : this._sensoresSumidos(group, who).includes(name) ? "O sensor não existe mais. Escolha outro." : has[c];
          return html`<div class="row" data-campo=${c}>
            <div class="grow"><div class="label">${icon(ic, "lbl-ic")}${name}</div><div class="hint">${sentence}</div></div>
            <button type="button" class="btn outline sm" aria-label="${has[c] ? "Mudar" : "Escolher"}: ${name}" @click=${() => this._abreSensor(group, who, c)}>${icon(has[c] ? "pencil" : "plus")}<span>${has[c] ? "Mudar" : "Escolher"}</span></button>
          </div>`;
        })}
        ${group === "medidas" && !has.maxima !== !has.minima ? html`<p class="field-hint">${icon("info")}<span>A pressão só entra com a máxima e a mínima.</span></p>` : nothing}`;
    }

    _abreSensor(group, who, field) {
      if (this._search) this._searchClear("sensor");
      this._openSubSheet("sensor", { grupo: group, quem: who, campo: field });
    }

    _renderSensorSheet() {
      const { grupo: group, quem: who, campo: field } = this._form;
      const readData = this._sensoresCasa || {};
      const now = (this._sensoresDe(group)[who] || {})[field] || "";
      const sugestao = ((readData.sugestoes || {})[who] || {})[field];
      const itemList = [...((readData.opcoes || {})[field] || [])].sort((a, b) => (b.id === sugestao) - (a.id === sugestao));
      const sights = itemList.filter((o) => this._matches("sensor", o.nome, o.onde, o.id));
      const chooses = async (id) => {
        if ((await this._guardaSensores(group, who, { [field]: id })) === false) return;
        if (this._sheet === "sensor") this._backToParent();
      };
      const button = (id, name, sub) => html`<button type="button" class="pick ${now === id ? "on" : ""}" aria-pressed=${now === id ? "true" : "false"} @click=${() => chooses(id)}><span>${name}${sub ? html`<small class="pick-sub">${sub}</small>` : nothing}</span></button>`;
      return html`${this._sheetHead(`${GROUPS[group][field][0]} de ${who}`, () => this._backToParent(), GROUPS[group][field][1])}
        ${itemList.length > 8 ? this._searchField("sensor", "Procurar sensor", !sights.length) : nothing}
        ${itemList.length ? nothing : html`<p class="field-hint">${icon("info")}<span>Nenhum sensor da casa serve aqui.</span></p>`}
        <div class="chip-row grid appearance-list" role="group" aria-label=${GROUPS[group][field][0]}>
          ${button("", "Nenhum", "")}
          ${sights.map((o) => button(o.id, o.nome, [o.id === sugestao && "Sugestão", o.agora || "Sem valor agora", !o.nome.includes(o.onde) && o.onde].filter(Boolean).join(" · ")))}
        </div>`;
    }

    /** Como fazer o sensor aparecer, quando falta. */
    _passosSensores(group) {
      if (group === "sono")
        return html`<ol class="steps">
          <li>Ligue ao Home Assistant o que mede o seu sono: a integração do relógio ou da pulseira, ou o celular.</li>
          <li>No celular, no app Home Assistant, abra <b>Configurações › Aplicativo complementar</b> e ligue os sensores do sono.</li>
          <li>Volte aqui, toque no seu nome e escolha os sensores.</li>
        </ol>`;
      if (!window.appsDoSite.casa().ha)
        return html`<ol class="steps">
          <li>No celular Android de cada pessoa, no aplicativo CorrerIA, abra <b>A sua conta › Este celular › Escolher o que os módulos usam</b>.</li>
          <li>Ligue <b>Peso, pressão e febre</b> e deixe o aplicativo ler o Conexão Saúde.</li>
          <li>Volte aqui, toque no nome da pessoa e escolha os sensores.</li>
        </ol>`;
      return html`<ol class="steps">
        <li>No celular de cada pessoa, no app Home Assistant: <b>Configurações › Aplicativo complementar</b>.</li>
        <li>No Android, em <b>Gerenciar sensores</b>; no iPhone, em <b>Sensores › Apple Health</b>: ligue o peso, as duas pressões e a temperatura do corpo.</li>
        <li>Deixe o app ler os dados do Saúde quando o celular perguntar.</li>
        <li>Volte aqui, toque no nome da pessoa e escolha os sensores. Uma balança ligada ao Home Assistant também serve.</li>
      </ol>`;
    }
  };
