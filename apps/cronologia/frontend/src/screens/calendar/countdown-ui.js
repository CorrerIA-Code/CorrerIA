// «Faltam 12 dias para a praia». O Contar os dias, na ficha de um compromisso, abre a janela das figuras; daí em diante, os dias que faltam aparecem
// no Agora e na Tela cheia, até três contagens, e no dia o cartão faz festa. As contas e quem acompanha o compromisso: services/countdown.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { FIGURAS, chaveDe, faltaTexto, figura, sugereFigura } from "../../../../rootfs/app/services/countdown.js";
import { entreDias } from "../../../../rootfs/app/services/preparation-rules.js";
import { addDays, clip, dayLabel, fromYmd, naoDeu, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const ContagemMixin = (Base) =>
  class extends Base {
    _contaOn() {
      return this._app("contagem_on", false) === true;
    }

    _contaHoje() {
      return ymd(new Date(this._now));
    }

    /** As contagens que esta pessoa vê: as dos calendários à vista, da mais perto para a mais longe. */
    _contagens() {
      if (!this._contaOn()) return [];
      const hoje = this._contaHoje();
      return (this._ix().contagens || []).filter((c) => c.data >= hoje && this._visible().some((cal) => cal.id === c.cal));
    }

    _contaDe(e) {
      return (this._contaOn() && e.uid && (this._ix().contagens || []).find((c) => c.chave === chaveDe(e.cal, e.uid, e.rid))) || null;
    }

    // ---------------------------------------------------------------- na ficha

    /** O botão: num compromisso que não passou, para contar ou, contando, para mudar a figura e parar. */
    _renderContaBotao(e) {
      const c = this._contaDe(e);
      if (!this._contaOn() || !e.uid || ymd(e.start) < this._contaHoje()) return nothing;
      return html`<button type="button" class="btn outline kind-act" id="contar" @click=${() => this._openSubSheet("contar", { ev: e, chave: c ? c.chave : "", figura: c ? c.figura : sugereFigura(e.summary) })}>${icon("hourglass")}${c ? "Mudar a contagem" : "Contar os dias"}</button>`;
    }

    _renderContarSheet() {
      const { ev, chave, figura: fig } = this._form;
      const agora = new Date(this._now);
      return html`${this._sheetHead("Contar os dias", () => this._fechar(), "hourglass")}
        <p class="sheet-note top">${clip(ev.summary, 60)} · ${dayLabel(ev.start, agora, { cap: false })}</p>
        <div class="field"><span class="flabel">Figura</span>
          <div class="chip-row grid" role="radiogroup" aria-label="Figura">
            ${FIGURAS.map((f) => html`<button type="button" class="pick ${f.id === fig ? "on" : ""}" role="radio" aria-checked=${f.id === fig ? "true" : "false"} @click=${() => this._setForm({ figura: f.id })}>${icon(f.ic)}<span>${f.nome}</span></button>`)}
          </div>
        </div>
        <div class="sheet-actions">
          ${chave ? html`<button type="button" class="btn danger lixeira" @click=${() => this._paraContagem()} aria-label="Parar de contar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" @click=${() => this._poeContagem(ev, fig)}>${icon("check")}${chave ? "Salvar" : "Contar os dias"}</button>
        </div>`;
    }

    async _poeContagem(ev, fig, volta = true) {
      try {
        await this.api.contagemPor(ev.cal, ev.uid, ev.rid, fig, { summary: ev.summary, start: ev.allDay ? ymd(ev.start) : ev.start.toISOString(), description: ev.description || "" });
      } catch (err) {
        return this._showToast(naoDeu("Não consegui contar", err));
      }
      this._haptic("light");
      this._showToast(faltaTexto(ymd(ev.start), this._contaHoje()));
      if (volta && this._sheet === "contar") this._voltarAoPai();
    }

    async _paraContagem() {
      const { ev, chave } = this._form;
      const era = this._contaDe(ev);
      try {
        await this.api.contagemTirar(chave);
      } catch (err) {
        return this._showToast(naoDeu("Não consegui parar", err));
      }
      this._haptic("light");
      this._showToast("Parou de contar", { label: "Desfazer", run: () => this._poeContagem(ev, era ? era.figura : "", false) });
      if (this._sheet === "contar") this._voltarAoPai();
    }

    // ---------------------------------------------------------------- no Agora e na Tela cheia

    async _abreContagem(c) {
      const de = fromYmd(c.data);
      const ate = addDays(de, 1);
      const acha = () => this._store.query(de, ate).find((e) => chaveDe(e.cal, e.uid, e.rid) === c.chave);
      for (let i = 0; i < 50 && !acha() && !this._store.ensure(de, ate); i++) await new Promise((r) => setTimeout(r, 100));
      const e = acha();
      if (e) this._openEvent(e);
      else this._showToast("Não achei na agenda. Tente de novo daqui a pouco.");
    }

    _renderContagemAgora() {
      const l = this._contagens();
      if (!l.length) return nothing;
      const [hoje, agora] = [this._contaHoje(), new Date(this._now)];
      return html`<div class="panel contagem" id="contagem-agora">
        ${this._panelHead("hourglass", "accent", "Contando os dias")}
        ${l.map((c) => {
          const n = entreDias(hoje, c.data);
          return html`<button type="button" class="bill gav conta-linha ${n ? "" : "hoje"}" aria-label="${c.nome}: ${faltaTexto(c.data, hoje)}" @click=${() => this._abreContagem(c)}>
            <span class="conta-fig">${icon(figura(c.figura).ic)}</span>
            <span class="bill-tx"><b>${c.nome}</b><small>${dayLabel(fromYmd(c.data), agora)}</small></span>
            ${n ? html`<span class="gav-n conta-n">${n}<small>${n === 1 ? "dia" : "dias"}</small></span>` : html`<span class="gav-n conta-n">É hoje!</span>`}
          </button>`;
        })}
      </div>`;
    }

    /** No alto do painel da casa, lado a lado. */
    _renderContagemPainel() {
      const l = this._contagens();
      if (!l.length) return nothing;
      const hoje = this._contaHoje();
      return html`<div class="pn-contas" id="contagem-painel">
        ${l.map((c) => html`<button type="button" class="pn-conta ${c.data === hoje ? "hoje" : ""}" @click=${() => this._abreContagem(c)}>
          <span class="conta-fig">${icon(figura(c.figura).ic)}</span>
          <span class="pn-conta-tx"><b>${faltaTexto(c.data, hoje)}</b><small>${c.nome}</small></span>
        </button>`)}
      </div>`;
    }
  };
