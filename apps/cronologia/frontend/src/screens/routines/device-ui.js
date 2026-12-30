// O Aparelho no Opções da rotina: o robô terminou, e ela aparece feita (Marcar sozinha); a lavadora terminou, e a rotina aparece, com o aviso no
// celular (Lembrar depois). Os aparelhos vêm do Home Assistant (integrations/devices.js). No Editar, a escolha vale na hora, como a Etiqueta de
// encostar; no Adicionar, vai junto ao salvar. A máquina que diz o estado com uma palavra que o CronologIA não conhece: a pessoa toca na que quer dizer
// «terminou», entre as que ela já teve.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { etiquetaDo } from "../../../../rootfs/app/services/touch-tag.js";
import { VERBO, fraseDo } from "../../../../rootfs/app/services/device-rules.js";
import { deNovo, naoVeio } from "../../shared/search.js";
import { naoDeu } from "../../helpers/util.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

const maiuscula = (t) => t[0].toUpperCase() + t.slice(1);

const MODO = {
  marca: ["Marcar sozinha", "list-checks", "A rotina aparece feita. Os pontos não vão para ninguém."],
  lembra: ["Lembrar depois", "bell", "A rotina só aparece no dia em que isso acontece, com um aviso no celular de quem faz."],
};

export const AparelhoMixin = (Base) =>
  class extends Base {
    /** O aparelho de uma rotina da agenda; null sem nenhum. Os aparelhos são os do Home Assistant: sem ele, nada disto aparece. */
    _aparelhoDo(ev) {
      if (!window.appsDoSite.casa().aparelhos) return null;
      return (this._ix().aparelhos || {})[etiquetaDo(ev)] || null;
    }

    _aparelhoDe(f) {
      return f.mode === "edit" ? this._aparelhoDo(f.raw) : f.aparelho || null;
    }

    /** A linha no Opções da rotina. */
    _renderAparelho(f) {
      if (!window.appsDoSite.casa().aparelhos) return nothing;
      const v = this._aparelhoDe(f);
      return html`<div class="row" data-aparelho>
        <div class="grow"><div class="label">Aparelho</div><div class="hint">${v ? fraseDo(v) : "O robô ou a lavadora marca Feito, ou diz a hora de fazer."}</div></div>
        <button type="button" class="btn outline sm" @click=${() => this._abreAparelho(f)}>${icon(v ? "pencil" : "plug")}<span>${v ? "Mudar" : "Escolher"}</span></button>
      </div>`;
    }

    _abreAparelho(f) {
      const v = this._aparelhoDe(f);
      if (this._busca) this._buscaLimpar("aparelho");
      this._openSubSheet("aparelho", { modo: v ? v.modo : "marca", id: v ? v.id : "", faz: v ? v.faz : "", aparelho: v ? v.aparelho : "", estados: (v && v.estados) || [], outros: false, tinha: !!v });
      this._leAparelhos();
    }

    /** outros: os que dizem o estado com palavras que o CronologIA não conhece. */
    async _leAparelhos(outros = false) {
      this._aparelhos = null;
      if (this._form.outros !== outros) this._setForm({ outros });
      this.requestUpdate();
      this._aparelhos = await this.api.aparelhosDaCasa(outros).then(
        (r) => r.aparelhos,
        (err) => ({ erro: naoVeio(err, "CronologIA") }),
      );
      const { id } = this._form;
      const o = this._opcaoDoAparelho();
      if (!outros && id && !o && Array.isArray(this._aparelhos)) return this._leAparelhos(true); // o escolhido é um dos outros
      if (o && o.palavras) this._leEstados(id);
      this.requestUpdate();
    }

    _opcaoDoAparelho() {
      const { id, faz } = this._form;
      return (Array.isArray(this._aparelhos) ? this._aparelhos : []).flatMap((a) => a.opcoes).find((o) => o.id === id && o.faz === faz) || null;
    }

    async _leEstados(sensor) {
      this._estadosApa = null;
      this.requestUpdate();
      const r = await this.api.estadosDoAparelho(sensor).then(
        (x) => x.estados,
        (err) => ({ erro: naoVeio(err, "CronologIA") }),
      );
      if (this._form && this._form.id === sensor) this._estadosApa = r;
      this.requestUpdate();
    }

    _escolheAparelho(o) {
      this._setForm({ id: o.id, faz: o.faz, aparelho: o.aparelho, estados: [] });
      if (o.palavras) this._leEstados(o.id);
    }

    /** Qual estado quer dizer que terminou: nenhum marcado, os que o CronologIA já conhece. */
    _renderEstados(f) {
      const o = this._opcaoDoAparelho();
      if (!o || !o.palavras) return nothing;
      const lido = this._estadosApa;
      const marca = (estado) => this._setForm({ estados: f.estados.includes(estado) ? f.estados.filter((x) => x !== estado) : [...f.estados, estado] });
      const botao = (on, nome, sub, toque) => html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${toque}><span>${nome}${sub ? html`<small class="pick-sub">${sub}</small>` : nothing}</span></button>`;
      const lista = Array.isArray(lido) ? [...lido, ...f.estados.filter((x) => !lido.some((y) => y.estado === x)).map((estado) => ({ estado, quer_dizer: "" }))] : [];
      return html`<div class="field" data-obrigatorio="estados"><span class="flabel">Terminou quando o estado é</span>
        ${lido === null || lido === undefined
          ? html`<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os estados…</span></div>`
          : !Array.isArray(lido)
            ? deNovo(lido.erro, () => this._leEstados(f.id))
            : html`<div class="chip-row grid apa-lista" role="group" aria-label="Terminou quando o estado é">
                ${f.outros ? nothing : botao(!f.estados.length, "Automático", "", () => this._setForm({ estados: [] }))}
                ${lista.map((x) => botao(f.estados.includes(x.estado), x.estado, x.quer_dizer === "terminou" ? "Já reconhecido" : "", () => marca(x.estado)))}
              </div>
              <span class="field-hint">${icon("info")}<span>${lista.length ? "São os estados que o aparelho já teve. Dá para marcar mais de um." : "Nenhum estado encontrado. Use o aparelho uma vez e volte aqui."}</span></span>`}
      </div>`;
    }

    _renderAparelhoSheet() {
      const f = this._form;
      const lista = this._aparelhos;
      const linhas = Array.isArray(lista) ? lista.flatMap((a) => a.opcoes.map((o) => ({ ...o, aparelho: [a.nome, o.nome].filter(Boolean).join(" · "), sub: [maiuscula(VERBO[o.faz]), a.onde].filter(Boolean).join(" · ") }))) : [];
      const vistas = linhas.filter((o) => this._casa("aparelho", o.aparelho, o.sub));
      return html`${this._sheetHead("Aparelho", () => this._voltarAoPai(), "plug")}
        <div class="field"><span class="flabel">O que fazer</span>
          <div class="chip-row grid" role="group" aria-label="O que fazer">
            ${Object.entries(MODO).map(([k, [nome, ic]]) => html`<button type="button" class="pick ${f.modo === k ? "on" : ""}" aria-pressed=${f.modo === k ? "true" : "false"} @click=${() => this._setForm({ modo: k })}>${icon(ic)}<span>${nome}</span></button>`)}
          </div>
          <span class="field-hint">${icon("info")}<span>${MODO[f.modo][2]}</span></span>
        </div>
        <div class="field" data-obrigatorio="aparelho"><span class="flabel">Quando</span>
          ${lista === null
            ? html`<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os aparelhos…</span></div>`
            : !Array.isArray(lista)
              ? deNovo(lista.erro, () => this._leAparelhos())
              : linhas.length
                ? html`${linhas.length > 8 ? this._buscaCampo("aparelho", "Procurar aparelho", !vistas.length) : nothing}
                    <div class="chip-row grid apa-lista" role="group" aria-label="Quando">
                      ${vistas.map((o) => {
                        const on = f.id === o.id && f.faz === o.faz;
                        return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this._escolheAparelho(o)}><span>${o.aparelho}<small class="pick-sub">${o.sub}</small></span></button>`;
                      })}
                    </div>`
                : html`<p class="field-hint">${icon("info")}<span>${f.outros ? "Nenhum outro sensor diz o estado com palavras." : "Nenhum aparelho diz quando termina, abre ou desliga. Ligue o robô, a tomada ou o sensor no Home Assistant e abra de novo."}</span></p>`}
          ${Array.isArray(lista) ? html`<button type="button" class="btn outline apa-outros" @click=${() => (this._setForm({ id: "", faz: "", aparelho: "", estados: [] }), this._leAparelhos(!f.outros))}>${icon(f.outros ? "chevron-left" : "plus")}<span>${f.outros ? "Voltar aos conhecidos" : "Outro aparelho"}</span></button>` : nothing}
        </div>
        ${this._renderEstados(f)}
        <div class="sheet-actions">
          ${f.tinha ? html`<button type="button" class="btn danger lixeira" @click=${() => this._guardaAparelho(null)} aria-label="Tirar o aparelho">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveAparelho()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _saveAparelho() {
      const { id, faz, modo, aparelho, estados, outros, saving } = this._form;
      if (saving) return;
      if (!id) return this._showToast("Escolha o aparelho"), this._recusar("aparelho");
      if (outros && !estados.length) return this._showToast("Toque no estado que quer dizer que terminou"), this._recusar("estados");
      await this._guardaAparelho({ id, faz, modo, aparelho, ...(estados.length ? { estados } : {}) });
    }

    /** null tira. */
    async _guardaAparelho(v) {
      const pai = this._parentSheet.form;
      const era = this._aparelhoDe(pai);
      if (pai.mode === "edit") {
        this._setForm({ saving: true });
        try {
          await this.api.guardarAparelho(pai.origCal, pai.uid, v);
        } catch (err) {
          if (this._sheet === "aparelho") this._setForm({ saving: false });
          return this._showToast(naoDeu("Não consegui guardar o aparelho", err));
        }
      }
      if (this._sheet === "aparelho") this._voltarAoPai(pai.mode === "edit" ? {} : { aparelho: v });
      const volta = () => this.api.guardarAparelho(pai.origCal, pai.uid, era).catch((err) => this._showToast(naoDeu("Não consegui voltar", err)));
      this._showToast(v ? "Aparelho ligado à rotina" : "Aparelho tirado da rotina", pai.mode === "edit" ? { label: "Desfazer", run: volta } : undefined);
    }
  };
