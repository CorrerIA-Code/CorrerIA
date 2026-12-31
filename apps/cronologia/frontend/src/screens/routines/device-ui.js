// O Aparelho no Opções da rotina: o robô terminou, e ela aparece feita (Marcar sozinha); a lavadora terminou, e a rotina aparece, com o aviso no
// celular (Lembrar depois). Os aparelhos vêm do Home Assistant (integrations/devices.js). No Editar, a escolha vale na hora, como a Etiqueta de
// encostar; no Adicionar, vai junto ao salvar. A máquina que diz o estado com uma palavra que o CronologIA não conhece: a pessoa toca na que quer dizer
// «terminou», entre as que ela já teve.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { tagOfThe } from "../../../../rootfs/app/services/touch-tag.js";
import { ENABLE_W, MAX_W, VERB, sentenceFrom } from "../../../../rootfs/app/services/device-rules.js";
import { numberOf } from "../../../../rootfs/app/services/medicine-stock.js";
import { again, didNotCome } from "../../shared/search.js";
import { failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";


const capitalize = (t) => t[0].toUpperCase() + t.slice(1);

const MODE = {
  marca: ["Marcar sozinha", "list-checks", "A rotina aparece feita."],
  lembra: ["Lembrar depois", "bell", "A rotina só aparece no dia em que isso acontece, com um aviso no celular de quem faz."],
};

export const DeviceMixin = (Base) =>
  class extends Base {
    /** O aparelho de uma rotina da agenda; null sem nenhum. Os aparelhos são os do Home Assistant: sem ele, nada disto aparece. */
    _deviceOfThe(ev) {
      if (!window.appsDoSite.casa().aparelhos) return null;
      return (this._ix().aparelhos || {})[tagOfThe(ev)] || null;
    }

    _deviceFrom(f) {
      return f.mode === "edit" ? this._deviceOfThe(f.raw) : f.aparelho || null;
    }

    /** A linha no Opções da rotina. */
    _renderDevice(f) {
      if (!window.appsDoSite.casa().aparelhos) return nothing;
      const v = this._deviceFrom(f);
      return html`<div class="row" data-aparelho>
        <div class="grow"><div class="label">Aparelho</div><div class="hint">${v ? sentenceFrom(v) : "O robô ou a lavadora marca Feito, ou diz a hora de fazer."}</div></div>
        <button type="button" class="btn outline sm" @click=${() => this._openDevice(f)}>${icon(v ? "pencil" : "plug")}<span>${v ? "Mudar" : "Escolher"}</span></button>
      </div>`;
    }

    _openDevice(f) {
      const v = this._deviceFrom(f);
      if (this._search) this._searchClear("aparelho");
      this._openSubSheet("aparelho", { modo: v ? v.modo : "marca", id: v ? v.id : "", faz: v ? v.faz : "", aparelho: v ? v.aparelho : "", estados: (v && v.estados) || [], ligado: v && v.ligado ? String(v.ligado).replace(".", ",") : "", outros: false, tinha: !!v });
      this._readDevices();
    }

    /** outros: os que dizem o estado com palavras que o CronologIA não conhece. */
    async _readDevices(otherItems = false) {
      this._homeDevices = null;
      if (this._form.outros !== otherItems) this._setForm({ outros: otherItems });
      this.requestUpdate();
      this._homeDevices = await this.api.homeDevices(otherItems).then(
        (r) => r.aparelhos,
        (err) => ({ erro: didNotCome(err, "CronologIA") }),
      );
      if (!this._form) return; // a janela fechou enquanto a lista vinha
      const { id } = this._form;
      const o = this._opcaoDoAparelho();
      if (!otherItems && id && !o && Array.isArray(this._homeDevices)) return this._readDevices(true); // o escolhido é um dos outros
      if (o && o.palavras) this._leEstados(id);
      this.requestUpdate();
    }

    _opcaoDoAparelho() {
      const { id, faz: does } = this._form;
      return (Array.isArray(this._homeDevices) ? this._homeDevices : []).flatMap((a) => a.opcoes).find((o) => o.id === id && o.faz === does) || null;
    }

    async _leEstados(sensor) {
      this._estadosApa = null;
      this.requestUpdate();
      const r = await this.api.estadosDoAparelho(sensor).then(
        (x) => x.estados,
        (err) => ({ erro: didNotCome(err, "CronologIA") }),
      );
      if (this._form && this._form.id === sensor) this._estadosApa = r;
      this.requestUpdate();
    }

    _escolheAparelho(o) {
      this._setForm({ id: o.id, faz: o.faz, aparelho: o.aparelho, estados: [], ligado: "" });
      if (o.palavras) this._leEstados(o.id);
    }

    /** Qual estado quer dizer que terminou: nenhum marcado, os que o CronologIA já conhece. */
    _renderEstados(f) {
      const o = this._opcaoDoAparelho();
      if (!o || !o.palavras) return nothing;
      const readData = this._estadosApa;
      const brand = (state) => this._setForm({ estados: f.estados.includes(state) ? f.estados.filter((x) => x !== state) : [...f.estados, state] });
      const button = (on, name, sub, tap) => html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${tap}><span>${name}${sub ? html`<small class="pick-sub">${sub}</small>` : nothing}</span></button>`;
      const itemList = Array.isArray(readData) ? [...readData, ...f.estados.filter((x) => !readData.some((y) => y.estado === x)).map((state) => ({ estado: state, quer_dizer: "" }))] : [];
      return html`<div class="field" data-obrigatorio="estados"><span class="flabel">Terminou quando o estado é</span>
        ${readData === null || readData === undefined
          ? html`<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os estados…</span></div>`
          : !Array.isArray(readData)
            ? again(readData.erro, () => this._leEstados(f.id))
            : html`<div class="chip-row grid appearance-list" role="group" aria-label="Terminou quando o estado é">
                ${f.outros ? nothing : button(!f.estados.length, "Automático", "", () => this._setForm({ estados: [] }))}
                ${itemList.map((x) => button(f.estados.includes(x.estado), x.estado, x.quer_dizer === "terminou" ? "Já reconhecido" : "", () => brand(x.estado)))}
              </div>
              <span class="field-hint">${icon("info")}<span>${itemList.length ? "São os estados que o aparelho já teve. Dá para marcar mais de um." : "Nenhum estado encontrado. Use o aparelho uma vez e volte aqui."}</span></span>`}
      </div>`;
    }

    /** A tomada que mede: a partir de quantos watts o aparelho está trabalhando. */
    _renderWatts(f) {
      const o = this._opcaoDoAparelho();
      if (!o || !("watts" in o)) return nothing;
      const now = Number.isFinite(o.watts) ? `Agora ele gasta ${String(o.watts).replace(".", ",")} W. ` : "";
      return html`<div class="field" data-obrigatorio="ligado"><span class="flabel">Ligado a partir de</span>
        <span class="money"><input type="text" id="device-watts" aria-label="Ligado a partir de quantos watts" inputmode="decimal" maxlength="6" placeholder=${String(ENABLE_W)} .value=${f.ligado} @input=${(e) => this._setForm({ ligado: e.target.value.replace(/[^\d.,]/g, "") })} /><span>W</span></span>
        <span class="field-hint">${icon("info")}<span>${now}Parado, ele precisa ficar abaixo deste número; trabalhando, acima.</span></span>
      </div>`;
    }

    _renderDeviceSheet() {
      const f = this._form;
      const itemList = this._homeDevices;
      const rows = Array.isArray(itemList) ? itemList.flatMap((a) => a.opcoes.map((o) => ({ ...o, aparelho: [a.nome, o.nome].filter(Boolean).join(" · "), sub: [capitalize(VERB[o.faz]), a.onde].filter(Boolean).join(" · ") }))) : [];
      const sights = rows.filter((o) => this._matches("aparelho", o.aparelho, o.sub));
      return html`${this._sheetHead("Aparelho", () => this._backToParent(), "plug")}
        <div class="field"><span class="flabel">O que fazer</span>
          <div class="chip-row grid" role="group" aria-label="O que fazer">
            ${Object.entries(MODE).map(([k, [name, ic]]) => html`<button type="button" class="pick ${f.modo === k ? "on" : ""}" aria-pressed=${f.modo === k ? "true" : "false"} @click=${() => this._setForm({ modo: k })}>${icon(ic)}<span>${name}</span></button>`)}
          </div>
          <span class="field-hint">${icon("info")}<span>${MODE[f.modo][2]}${f.modo === "marca" && this._scoreOn() ? " Os pontos não vão para ninguém." : ""}</span></span>
        </div>
        <div class="field" data-obrigatorio="aparelho"><span class="flabel">Quando</span>
          ${itemList === null
            ? html`<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os aparelhos…</span></div>`
            : !Array.isArray(itemList)
              ? again(itemList.erro, () => this._readDevices())
              : rows.length
                ? html`${rows.length > 8 ? this._searchField("aparelho", "Procurar aparelho", !sights.length) : nothing}
                    <div class="chip-row grid appearance-list" role="group" aria-label="Quando">
                      ${sights.map((o) => {
                        const on = f.id === o.id && f.faz === o.faz;
                        return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this._escolheAparelho(o)}><span>${o.aparelho}<small class="pick-sub">${o.sub}</small></span></button>`;
                      })}
                    </div>`
                : html`<p class="field-hint">${icon("info")}<span>${f.outros ? "Nenhum outro sensor diz o estado com palavras." : "Nenhum aparelho diz quando termina, abre ou desliga. Ligue o robô, a tomada ou o sensor no Home Assistant e abra de novo."}</span></p>`}
          ${Array.isArray(itemList) ? html`<button type="button" class="btn outline appearance-others" @click=${() => (this._setForm({ id: "", faz: "", aparelho: "", estados: [] }), this._readDevices(!f.outros))}>${icon(f.outros ? "chevron-left" : "plus")}<span>${f.outros ? "Voltar aos conhecidos" : "Outro aparelho"}</span></button>` : nothing}
        </div>
        ${this._renderEstados(f)}
        ${this._renderWatts(f)}
        <div class="sheet-actions">
          ${f.tinha ? html`<button type="button" class="btn danger trash" @click=${() => this._storesDevice(null)} aria-label="Tirar o aparelho">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveDevice()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _saveDevice() {
      const { id, faz: does, modo: mode, aparelho: device, estados: states, outros: otherItems, ligado: onFrom, saving } = this._form;
      if (saving) return;
      if (!id) return this._showToast("Escolha o aparelho"), this._refuse("aparelho");
      if (otherItems && !states.length) return this._showToast("Toque no estado que quer dizer que terminou"), this._refuse("estados");
      const watts = numberOf(onFrom, MAX_W); // «1.500» são os milhares, não 1,5
      if (onFrom && !watts) return this._showToast(`Escreva os watts, até ${MAX_W}`), this._refuse("ligado");
      await this._storesDevice({ id, faz: does, modo: mode, aparelho: device, ...(states.length ? { estados: states } : {}), ...(watts ? { ligado: watts } : {}) });
    }

    /** null tira. */
    async _storesDevice(v) {
      const parent = this._parentSheet.form;
      const was = this._deviceFrom(parent);
      const here = this._ofThisWindow();
      if (parent.mode === "edit") {
        this._setForm({ saving: true });
        try {
          await this.api.storeDevice(parent.origCal, parent.uid, v);
        } catch (err) {
          if (here()) this._setForm({ saving: false });
          return this._showToast(failedMsg("Não consegui guardar o aparelho", err));
        }
      }
      if (here()) this._backToParent(parent.mode === "edit" ? {} : { aparelho: v });
      const back = () => this.api.storeDevice(parent.origCal, parent.uid, was).catch((err) => this._showToast(failedMsg("Não consegui voltar", err)));
      this._showToast(v ? "Aparelho ligado à rotina" : "Aparelho tirado da rotina", parent.mode === "edit" ? { label: "Desfazer", run: back } : undefined);
    }
  };
