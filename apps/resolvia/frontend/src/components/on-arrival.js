// Quando chegar em: no item, os lugares do mapa do Home Assistant; quem chega a um deles recebe a tarefa no celular, com Concluir e Mais tarde (o
// servidor: services/on-arrival.js). Na lista, a etiqueta diz o lugar. Mixed into <resolvia-panel>.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { fold, naoDeu, naoSalvou } from "../helpers/util.js";
import { taskKey } from "../screens/rooms.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["map-pin"])}</svg>`;
const junta = (xs, e = "e") => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} ${e} ${xs.at(-1)}`);

export const ChegarMixin = (Base) =>
  class extends Base {
    async _loadChegar() {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._recebeChegar(await this.hass.callWS({ type: "resolvia/chegar/get" }));
      } catch {
        this._chegar = this._chegar || {};
      }
      this.requestUpdate();
    }

    _recebeChegar(r) {
      this._chegar = (r && r.chegar) || {};
      this._lugares = (r && r.lugares) || [];
    }

    /** De quem falta o celular ou a localização dele (a janela aberta pergunta de novo: alguém pode ter ligado agora). */
    async _loadSemLugar() {
      if (this._semLugarIndo) return;
      this._semLugarIndo = true;
      try {
        this._semLugar = (await this.hass.callWS({ type: "resolvia/chegar/sem" })).sem || [];
      } catch {
        this._semLugar = null; // sem resposta: a janela não diz nada
      }
      this._semLugarIndo = false;
      this.requestUpdate();
    }

    _chegarOf(listId, summary) {
      const map = this._chegar && this._chegar[listId];
      return (map && map[taskKey(summary)]) || [];
    }

    /** Os nomes dos lugares; o que saiu do mapa fica sem nome. */
    _nomesDosLugares(ids) {
      return (ids || []).map((id) => ((this._lugares || []).find((z) => z.id === id) || {}).nome).filter(Boolean);
    }

    /** «Mercado ou Farmácia» */
    _lugaresDizem(ids) {
      return junta(this._nomesDosLugares(ids), "ou");
    }

    /** Põe os lugares de uma tarefa ([] tira); `previous`: o nome de antes. */
    async _setTaskChegar(listId, summary, lugares, previous = null) {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._recebeChegar(await this.hass.callWS({ type: "resolvia/chegar/set", entity_id: listId, summary, lugares, ...(previous != null ? { previous_summary: previous } : {}) }));
        this.requestUpdate();
      } catch (err) {
        naoSalvou(this, err, "o lugar", naoDeu("Não consegui guardar o lugar.", err));
      }
    }

    async _saveTaskChegar(listId, summary, g, previous = null) {
      const now = g.chegar || [];
      const before = g.chegarOrig || [];
      if (JSON.stringify(now) !== JSON.stringify(before) || (previous && before.length)) await this._setTaskChegar(listId, summary, now, previous);
    }

    /** A etiqueta com o lugar, na linha da tarefa. */
    _renderChegarTag(listId, item) {
      const diz = this._lugaresDizem(this._chegarOf(listId, item.summary));
      return diz ? html`<span class="tag chegar">${icon("map-pin")}${diz}</span>` : nothing;
    }

    /** O campo da janela do item: um botão para cada lugar do mapa; o que põe também tira. */
    _renderChegarField(f) {
      const lugares = this._lugares || [];
      const tem = f.chegar || [];
      if (!lugares.length && !tem.length) return nothing;
      const fora = tem.filter((id) => !lugares.some((z) => z.id === id)).map((id) => ({ id, nome: "Saiu do mapa" }));
      const alterna = (id) => this._setForm({ chegar: tem.includes(id) ? tem.filter((x) => x !== id) : [...tem, id] });
      return html`<div class="field chegar-campo" data-vazio="Nenhum lugar">
        <span class="flabel">${icon("map-pin", "lbl-ic")}Quando chegar em</span>
        <div class="chip-row grid">
          ${[...lugares, ...fora].map(
            (z) => html`<button type="button" class="pick ${tem.includes(z.id) ? "on" : ""}" aria-pressed=${tem.includes(z.id) ? "true" : "false"} @click=${() => alterna(z.id)}>${icon(z.id === "zone.home" ? "house" : "map-pin")}<span>${z.nome}</span></button>`,
          )}
        </div>
        ${tem.length ? this._quemRecebe(f) : nothing}
        ${lugares.length < 2 && this._administra() ? html`<div class="field-hint">${icon("info")}<span>Marque outros lugares no mapa do Home Assistant, em Configurações › Áreas, etiquetas e zonas.</span></div>` : nothing}
      </div>`;
    }

    /** Quem recebe: quem chegar, ou só a pessoa da lista; e de quem falta a localização. */
    _quemRecebe(f) {
      if (this._semLugar === undefined) this._loadSemLugar();
      const dono = (this._list(f.target) || {}).owner || "";
      const sem = (this._semLugar || []).filter((n) => !dono || fold(n) === fold(dono));
      return html`<div class="field-hint">${icon("bell")}<span>${dono ? `O aviso vai para o celular de ${dono}.` : "O aviso vai para o celular de quem chegar."}</span></div>
        ${sem.length ? html`<div class="field-hint sem-lugar">${icon("info")}<span>${junta(sem)} não ${sem.length > 1 ? "recebem" : "recebe"}: falta a localização do celular${window.appsDoSite.casa().ha ? " no Home Assistant" : ""}.</span></div>` : nothing}`;
    }
  };
