// Qual sensor da casa diz o peso, a pressão, a temperatura e o sono de cada pessoa. O cartão mostra uma linha por pessoa; ela abre os campos, e cada
// campo, a lista dos sensores que servem, com o valor de agora e a sugestão do servidor (services/health-sensors.js). A escolha vale na hora.
// Mixed into <cronologia-app>.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { GRUPOS } from "../../../../rootfs/app/services/health-sensors.js";
import { ICONS } from "../../helpers/icons.js";
import { corPessoa } from "../family/calendar-owners.js";
import { deNovo, naoVeio } from "../../shared/search.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const minuscula = (t) => t[0].toLowerCase() + t.slice(1);

export const SensoresMixin = (Base) =>
  class extends Base {
    /** {pessoa: {campo: entity_id}} do grupo («medidas» ou «sono»). */
    _sensoresDe(grupo) {
      return (grupo === "sono" ? this._app("sono_sensores", null) : this._medOpcoes().sensores) || {};
    }

    _sensoresSumidos(grupo, quem) {
      const l = ((this._ix()[grupo] || {}).sumiram || []).filter((x) => x.quem === quem);
      return l.map((x) => GRUPOS[grupo][x.campo][0]);
    }

    /** No cartão: uma linha por pessoa. */
    _renderSensoresPessoas(grupo, pessoas) {
      const todos = this._sensoresDe(grupo);
      return html`<div class="field people-field">
        ${pessoas.map((quem) => {
          const tem = Object.keys(GRUPOS[grupo]).filter((c) => (todos[quem] || {})[c]);
          const sumidos = this._sensoresSumidos(grupo, quem);
          return html`<button type="button" class="row person-row" @click=${() => this._abreSensores(grupo, quem)}>
            <span class="avatar pc" style=${corPessoa(this, quem)} aria-hidden="true">${quem.trim().charAt(0).toUpperCase()}</span>
            <span class="grow"><div class="label">${quem}</div><div class="hint">${sumidos.length ? `Escolha de novo: ${minuscula(sumidos.join(", "))}` : tem.length ? tem.map((c, i) => (i ? minuscula : String)(GRUPOS[grupo][c][0])).join(", ") : "Escolha os sensores"}</div></span>
            ${icon("chevron-right")}
          </button>`;
        })}
      </div>`;
    }

    _abreSensores(grupo, quem) {
      this._openSheet("sensores", { grupo, quem });
      this._leSensores(grupo);
    }

    async _leSensores(grupo) {
      this._sensoresCasa = null;
      this.requestUpdate();
      this._sensoresCasa = await this.api.sensoresDaCasa(grupo).then(
        (r) => r,
        (err) => ({ erro: naoVeio(err, "CronologIA") }),
      );
      this.requestUpdate();
    }

    /** Guarda a escolha da pessoa: {campo: entity_id}; "" tira. */
    async _guardaSensores(grupo, quem, campos) {
      const todos = this._sensoresDe(grupo);
      const dela = Object.fromEntries(Object.entries({ ...(todos[quem] || {}), ...campos }).filter(([, id]) => id));
      const sensores = { ...todos, [quem]: dela };
      return this._saveAppPrefs(grupo === "sono" ? { sono_sensores: sensores } : { medidas: { ...this._medOpcoes(), sensores } });
    }

    /** A sugestão que a pessoa ainda não usa: {campo: entity_id}. */
    _sugestoesNovas(grupo, quem) {
      const s = ((this._sensoresCasa || {}).sugestoes || {})[quem] || {};
      const tem = this._sensoresDe(grupo)[quem] || {};
      return Object.fromEntries(Object.entries(s).filter(([c]) => !tem[c]));
    }

    _sensorNaLista(campo, id) {
      return (((this._sensoresCasa || {}).opcoes || {})[campo] || []).find((x) => x.id === id);
    }

    _renderSensoresSheet() {
      const { grupo, quem } = this._form;
      const lido = this._sensoresCasa;
      const cabeca = this._sheetHead(grupo === "sono" ? `Sono de ${quem}` : `Sensores de ${quem}`, null, grupo === "sono" ? "moon" : "activity");
      if (!lido) return html`${cabeca}<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os sensores…</span></div>`;
      if (lido.erro) return html`${cabeca}${deNovo(lido.erro, () => this._leSensores(grupo))}`;
      const tem = this._sensoresDe(grupo)[quem] || {};
      const novas = this._sugestoesNovas(grupo, quem);
      const n = Object.keys(novas).length;
      const campos = Object.entries(GRUPOS[grupo]);
      const algum = campos.some(([c]) => (lido.opcoes[c] || []).length);
      if (!algum && !Object.keys(tem).length) return html`${cabeca}<p class="field-hint">${icon("info")}<span>${grupo === "sono" ? "Nenhum sensor da casa diz quanto alguém dormiu." : "Nenhum sensor da casa diz o peso, a pressão ou a temperatura."}</span></p>${this._passosSensores(grupo)}`;
      return html`${cabeca}
        ${n
          ? html`<div class="field sen-sug"><p class="field-hint">${icon("lightbulb")}<span>Achei no aparelho de ${quem}: ${Object.keys(novas).map((c) => minuscula(GRUPOS[grupo][c][0])).join(", ")}.</span></p>
              <button type="button" class="btn outline" @click=${() => this._guardaSensores(grupo, quem, novas)}>${icon("check")}<span>Usar ${n === 1 ? "a sugestão" : "as sugestões"}</span></button></div>`
          : nothing}
        ${campos.map(([c, [nome, ic]]) => {
          const s = tem[c] && this._sensorNaLista(c, tem[c]);
          const frase = !tem[c] ? "Nenhum sensor" : s ? [s.nome, s.agora || "sem valor agora"].join(" · ") : this._sensoresSumidos(grupo, quem).includes(nome) ? "O sensor não existe mais. Escolha outro." : tem[c];
          return html`<div class="row" data-campo=${c}>
            <div class="grow"><div class="label">${icon(ic, "lbl-ic")}${nome}</div><div class="hint">${frase}</div></div>
            <button type="button" class="btn outline sm" aria-label="${tem[c] ? "Mudar" : "Escolher"}: ${nome}" @click=${() => this._abreSensor(grupo, quem, c)}>${icon(tem[c] ? "pencil" : "plus")}<span>${tem[c] ? "Mudar" : "Escolher"}</span></button>
          </div>`;
        })}
        ${grupo === "medidas" && !tem.maxima !== !tem.minima ? html`<p class="field-hint">${icon("info")}<span>A pressão só entra com a máxima e a mínima.</span></p>` : nothing}`;
    }

    _abreSensor(grupo, quem, campo) {
      if (this._busca) this._buscaLimpar("sensor");
      this._openSubSheet("sensor", { grupo, quem, campo });
    }

    _renderSensorSheet() {
      const { grupo, quem, campo } = this._form;
      const lido = this._sensoresCasa || {};
      const agora = (this._sensoresDe(grupo)[quem] || {})[campo] || "";
      const sugestao = ((lido.sugestoes || {})[quem] || {})[campo];
      const lista = [...((lido.opcoes || {})[campo] || [])].sort((a, b) => (b.id === sugestao) - (a.id === sugestao));
      const vistas = lista.filter((o) => this._casa("sensor", o.nome, o.onde, o.id));
      const escolhe = async (id) => {
        if ((await this._guardaSensores(grupo, quem, { [campo]: id })) === false) return;
        if (this._sheet === "sensor") this._voltarAoPai();
      };
      const botao = (id, nome, sub) => html`<button type="button" class="pick ${agora === id ? "on" : ""}" aria-pressed=${agora === id ? "true" : "false"} @click=${() => escolhe(id)}><span>${nome}${sub ? html`<small class="pick-sub">${sub}</small>` : nothing}</span></button>`;
      return html`${this._sheetHead(`${GRUPOS[grupo][campo][0]} de ${quem}`, () => this._voltarAoPai(), GRUPOS[grupo][campo][1])}
        ${lista.length > 8 ? this._buscaCampo("sensor", "Procurar sensor", !vistas.length) : nothing}
        ${lista.length ? nothing : html`<p class="field-hint">${icon("info")}<span>Nenhum sensor da casa serve aqui.</span></p>`}
        <div class="chip-row grid apa-lista" role="group" aria-label=${GRUPOS[grupo][campo][0]}>
          ${botao("", "Nenhum", "")}
          ${vistas.map((o) => botao(o.id, o.nome, [o.id === sugestao && "Sugestão", o.agora || "Sem valor agora", !o.nome.includes(o.onde) && o.onde].filter(Boolean).join(" · ")))}
        </div>`;
    }

    /** Como fazer o sensor aparecer, quando falta. */
    _passosSensores(grupo) {
      if (grupo === "sono")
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
