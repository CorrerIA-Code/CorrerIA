// A janela de cadastro de outro app (o Novo compromisso e o Novo remédio da CronologIA, o Novo item do ResolvIA), já com o nome, o dia e a hora, num
// quadro da mesma origem (como a tarefa do ResolvIA dentro da CronologIA). Ela avisa {novo: "pronto"}, "adicionado" (gravou e continua aberta),
// "salvo" e "fechou"; o X, o toque fora, o Esc e o Voltar daqui pedem o fechar a ela, que pergunta se há algo por salvar. No fim, volta a janela que
// estava aberta aqui. Sem o pronto em 10 s, desiste.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { alturaDentro } from "../shared/basics.js";
export { alturaDentro } from "../shared/basics.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const OutroAppMixin = (Base) =>
  class extends Base {
    /** {tela, app (o nome dele), tipo (evento, remedio, item), nome, data, hora}; foi(): gravou lá. */
    _abreOutro({ tela, app, tipo, nome, data, hora }, foi) {
      const q = new URLSearchParams({ novo: tipo, janela: "1", nome, ...(data ? { data } : {}), ...(data && hora ? { hora } : {}) });
      const o = { app, url: `${tela}/?${q}`, volta: { sheet: this._sheet, form: this._form }, pronto: false, fim: false };
      const gravou = () => {
        if (!o.foi) foi();
        o.foi = true;
      };
      o.ouve = (e) => {
        const quadro = this._quadroDoOutro();
        if (this._outro !== o || !quadro || e.source !== quadro.contentWindow || e.origin !== location.origin || !e.data) return;
        const diz = e.data.novo;
        if (diz === "pronto") {
          o.pronto = true;
          clearInterval(o.mede);
          o.mede = setInterval(() => this._medeOutro(o), 250);
          this._medeOutro(o);
          this.requestUpdate();
        } else if (diz === "adicionado") gravou();
        else if (diz === "salvo") (gravou(), this._outroFim(o));
        else if (diz === "fechou") this._outroFim(o);
      };
      window.addEventListener("message", o.ouve);
      o.tempo = setTimeout(() => {
        if (o.pronto || o.fim) return;
        if (this._sheet === "outro") this._showToast(`${app} não abriu. Tente de novo.`);
        this._outroFim(o);
      }, 10000);
      this._outro = o;
      this._sheet = "outro";
      this._form = null;
    }

    _quadroDoOutro() {
      return this.renderRoot && this.renderRoot.querySelector(".sheet-rv iframe");
    }

    _medeOutro(o) {
      if (this._sheet !== "outro") return void this._outroFim(o); // a tela saiu daqui por outro caminho
      const h = alturaDentro(this._quadroDoOutro());
      if (!h || h === o.alt) return;
      o.alt = h;
      this.requestUpdate();
    }

    /** Fecha o quadro e devolve a janela de antes. */
    _outroFim(o) {
      if (o.fim) return;
      o.fim = true;
      clearTimeout(o.tempo);
      clearInterval(o.mede);
      window.removeEventListener("message", o.ouve);
      if (this._outro !== o) return;
      this._outro = null;
      if (this._sheet !== "outro") return;
      this._sheet = o.volta.sheet;
      this._form = o.volta.form;
      this.requestUpdate();
    }

    /** Pede à janela do outro app que feche; antes do pronto, fecha direto. */
    _outroFechar() {
      const o = this._outro;
      const quadro = this._quadroDoOutro();
      if (o.pronto && quadro && quadro.contentWindow) quadro.contentWindow.postMessage({ novo: "fechar" }, location.origin);
      else this._outroFim(o);
    }

    _fechar() {
      return this._sheet === "outro" && this._outro ? this._outroFechar() : super._fechar();
    }

    /** O Voltar com a janela do outro app aberta: a entrada volta (o quadro não tem uma dele) e só ela fecha. */
    _outroPop() {
      if (this._outroVolta) {
        this._outroVolta = false;
        return true;
      }
      if (this._sheet !== "outro" || !this._outro) return false;
      this._outroVolta = true;
      history.forward();
      this._outroFechar();
      return true;
    }

    _renderOutro() {
      const o = this._outro;
      return o ? html`<div class="rv-espera" aria-hidden="true">${icon("hourglass")}<span>Abrindo ${o.app === "CronologIA" ? "a" : "o"} ${o.app}…</span></div><iframe title="Cadastro em ${o.app}" src=${o.url}></iframe>` : nothing;
    }
  };
