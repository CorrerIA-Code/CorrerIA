// Quando chegar em: no item, os lugares do mapa do Home Assistant; quem chega a um deles recebe a tarefa no celular, com Concluir e Mais tarde (o
// servidor: services/on-arrival.js). Na lista, a etiqueta diz o lugar. Mixed into <resolvia-panel>.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { fold, failedMsg, didNotSave } from "../helpers/util.js";
import { taskKey } from "../screens/rooms.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["map-pin"])}</svg>`;
const merge = (xs, e = "e") => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} ${e} ${xs.at(-1)}`);

export const ArriveMixin = (Base) =>
  class extends Base {
    async _loadArrive() {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._receivesArrive(await this.hass.callWS({ type: "resolvia/chegar/get" }));
      } catch {
        this._chegar = this._chegar || {};
      }
      this.requestUpdate();
    }

    _receivesArrive(r) {
      this._chegar = (r && r.chegar) || {};
      this._places = (r && r.lugares) || [];
    }

    /** De quem falta o celular ou a localização dele (a janela aberta pergunta de novo: alguém pode ter ligado agora). */
    async _loadUnplaced() {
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

    _arriveOf(listId, summary) {
      const map = this._chegar && this._chegar[listId];
      return (map && map[taskKey(summary)]) || [];
    }

    /** Os nomes dos lugares; o que saiu do mapa fica sem nome. */
    _placeNames(ids) {
      return (ids || []).map((id) => ((this._places || []).find((z) => z.id === id) || {}).nome).filter(Boolean);
    }

    /** «Mercado ou Farmácia» */
    _placesSay(ids) {
      return merge(this._placeNames(ids), "ou");
    }

    /** Põe os lugares de uma tarefa ([] tira); `previous`: o nome de antes. */
    async _setTaskArrive(listId, summary, places, previous = null) {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._receivesArrive(await this.hass.callWS({ type: "resolvia/chegar/set", entity_id: listId, summary, lugares: places, ...(previous != null ? { previous_summary: previous } : {}) }));
        this.requestUpdate();
      } catch (err) {
        didNotSave(this, err, "o lugar", failedMsg("Não consegui guardar o lugar.", err));
      }
    }

    async _saveTaskArrive(listId, summary, g, previous = null) {
      const now = g.chegar || [];
      const before = g.chegarOrig || [];
      if (JSON.stringify(now) !== JSON.stringify(before) || (previous && before.length)) await this._setTaskArrive(listId, summary, now, previous);
    }

    /** A etiqueta com o lugar, na linha da tarefa. */
    _renderArriveTag(listId, item) {
      const says = this._placesSay(this._arriveOf(listId, item.summary));
      return says ? html`<span class="tag chegar">${icon("map-pin")}${says}</span>` : nothing;
    }

    /** O campo da janela do item: um botão para cada lugar do mapa; o que põe também tira. */
    _renderArriveField(f) {
      const places = this._places || [];
      const has = f.chegar || [];
      if (!places.length && !has.length) return nothing;
      const outside = has.filter((id) => !places.some((z) => z.id === id)).map((id) => ({ id, nome: "Saiu do mapa" }));
      const toggles = (id) => this._setForm({ chegar: has.includes(id) ? has.filter((x) => x !== id) : [...has, id] });
      return html`<div class="field chegar-campo" data-vazio="Nenhum lugar">
        <span class="flabel">${icon("map-pin", "lbl-ic")}Quando chegar em</span>
        <div class="chip-row grid">
          ${[...places, ...outside].map(
            (z) => html`<button type="button" class="pick ${has.includes(z.id) ? "on" : ""}" aria-pressed=${has.includes(z.id) ? "true" : "false"} @click=${() => toggles(z.id)}>${icon(z.id === "zone.home" ? "house" : "map-pin")}<span>${z.nome}</span></button>`,
          )}
        </div>
        ${has.length ? this._whoReceives(f) : nothing}
        ${places.length < 2 && this._manages() ? html`<div class="field-hint">${icon("info")}<span>Marque outros lugares no mapa do Home Assistant, em Configurações › Áreas, etiquetas e zonas.</span></div>` : nothing}
      </div>`;
    }

    /** Quem recebe: quem chegar, ou só a pessoa da lista; e de quem falta a localização. */
    _whoReceives(f) {
      if (this._semLugar === undefined) this._loadUnplaced();
      const owner = (this._list(f.target) || {}).owner || "";
      const without = (this._semLugar || []).filter((n) => !owner || fold(n) === fold(owner));
      return html`<div class="field-hint">${icon("bell")}<span>${owner ? `O aviso vai para o celular de ${owner}.` : "O aviso vai para o celular de quem chegar."}</span></div>
        ${without.length ? html`<div class="field-hint sem-lugar">${icon("info")}<span>${merge(without)} não ${without.length > 1 ? "recebem" : "recebe"}: falta a localização do celular${window.appsDoSite.casa().ha ? " no Home Assistant" : ""}.</span></div>` : nothing}`;
    }
  };
