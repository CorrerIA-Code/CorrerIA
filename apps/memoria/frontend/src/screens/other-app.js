// A janela de cadastro de outro app (o Novo compromisso e o Novo remédio da CronologIA, o Novo item do ResolvIA), já com o nome, o dia e a hora, num
// quadro da mesma origem (como a tarefa do ResolvIA dentro da CronologIA). Ela avisa {novo: "pronto"}, "adicionado" (gravou e continua aberta),
// "salvo" e "fechou"; o X, o toque fora, o Esc e o Voltar daqui pedem o fechar a ela, que pergunta se há algo por salvar. No fim, volta a janela que
// estava aberta aqui. Sem o pronto em 10 s, desiste.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { visibleHeight } from "../shared/frame-height.js";
export { visibleHeight } from "../shared/frame-height.js";


export const OtherAppMixin = (Base) =>
  class extends Base {
    /** {tela, app (o nome dele), tipo (evento, remedio, item), nome, data, hora}; foi(): gravou lá. */
    _opensOther({ tela: screen, app, tipo: kind, nome: name, data, hora: time }, wasDone) {
      const q = new URLSearchParams({ novo: kind, janela: "1", nome: name, ...(data ? { data } : {}), ...(data && time ? { hora: time } : {}) });
      const o = { app, url: `${screen}/?${q}`, volta: { sheet: this._sheet, form: this._form }, pronto: false, fim: false };
      const wrote = () => {
        if (!o.foi) wasDone();
        o.foi = true;
      };
      o.ouve = (e) => {
        const board = this._otherBoard();
        if (this._outro !== o || !board || e.source !== board.contentWindow || e.origin !== location.origin || !e.data) return;
        const says = e.data.novo;
        if (says === "pronto") {
          o.pronto = true;
          clearInterval(o.mede);
          o.mede = setInterval(() => this._measureOther(o), 250);
          this._measureOther(o);
          this.requestUpdate();
        } else if (says === "adicionado") wrote();
        else if (says === "salvo") (wrote(), this._otherEnd(o));
        else if (says === "fechou") this._otherEnd(o);
        else if (says === "continua") this._forgetsLink();
      };
      window.addEventListener("message", o.ouve);
      o.tempo = setTimeout(() => {
        if (o.pronto || o.fim) return;
        if (this._sheet === "outro") this._showToast(`${app} não abriu. Tente de novo.`);
        this._otherEnd(o);
      }, 10000);
      this._outro = o;
      this._sheet = "outro";
      this._form = null;
    }

    _otherBoard() {
      return this.renderRoot && this.renderRoot.querySelector(".sheet-rv iframe");
    }

    _measureOther(o) {
      if (this._sheet !== "outro") return void this._otherEnd(o); // a tela saiu daqui por outro caminho
      const h = visibleHeight(this._otherBoard());
      if (!h || h === o.alt) return;
      o.alt = h;
      this.requestUpdate();
    }

    /** Fecha o quadro e devolve a janela de antes. */
    _otherEnd(o) {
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

    /**
     * Pede à janela do outro app que feche; antes do pronto, fecha direto. link: um link espera, e ela diz se a pessoa ficou («continua»). fora: foi o
     * toque fora ou o Esc; com a pergunta dela aberta, a pessoa continua editando.
     */
    _otherClose({ link = false, fora: outside = false } = {}) {
      const o = this._outro;
      const board = this._otherBoard();
      if (o.pronto && board && board.contentWindow) board.contentWindow.postMessage({ novo: "fechar", ...(link === true ? { link } : {}), ...(outside ? { fora: true } : {}) }, location.origin);
      else this._otherEnd(o);
    }

    /** A janela do outro app pergunta por ela. */
    _asksItself() {
      return this._sheet === "outro" && !!this._outro;
    }

    _requestClose(why = {}) {
      return this._sheet === "outro" && this._outro ? this._otherClose(why.link ? why : { fora: true }) : super._requestClose();
    }

    /** O Voltar com a janela do outro app aberta: a entrada volta (o quadro não tem uma dele) e só ela fecha. */
    _otherPop() {
      if (this._outroVolta) {
        this._outroVolta = false;
        return true;
      }
      if (this._sheet !== "outro" || !this._outro) return false;
      this._outroVolta = true;
      history.forward();
      this._otherClose();
      return true;
    }

    _renderOther() {
      const o = this._outro;
      return o ? html`<div class="rv-waiting" aria-hidden="true">${icon("hourglass")}<span>Abrindo ${o.app === "CronologIA" ? "a" : "o"} ${o.app}…</span></div><iframe title="Cadastro em ${o.app}" src=${o.url}></iframe>` : nothing;
    }
  };
