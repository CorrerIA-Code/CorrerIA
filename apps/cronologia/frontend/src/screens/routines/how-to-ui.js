// O Como se faz deste app: a folha do MemorIA escolhida na rotina, na manutenção ou no remédio, e o botão que a abre na hora de fazer (no Agora, na
// ficha e na Tela cheia). A chave, o campo e o botão são os do how-to.js, igual no ResolvIA; aqui, onde cada coisa aparece. Ela é da rotina
// inteira, e não de um dia (integrations/how-to.js): quando só ela muda, a agenda fica como está, e a janela não pergunta «só este dia?». Mixed into
// <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { HowToMixin } from "../../shared/how-to.js";
import { failedMsg } from "../../helpers/util.js";
import { isPossible } from "../../../../rootfs/app/services/kinds.js";

const comoId = (f) => (f ? f.id : "");

export const HowMixin = (Base) =>
  class extends HowToMixin(Base) {
    // o que o how-to.js espera de quem usa
    get hass() {
      return { callWS: ({ lista: itemList }) => this.api.folhas(itemList) };
    }

    get _sheetsKind() {
      return "cronologia/folhas/get";
    }

    _openHAPath(path) {
      this._openInHA(path);
    }

    /** Uma vez, com a chave ligada (e ao voltar para o app): onde o MemorIA abre as folhas. */
    _sheetsSee(again = false) {
      if (!this._ready || !this._sheetsOn() || (this._folhasViu && !again)) return;
      this._folhasViu = true;
      this._loadSheets();
    }

    /** A folha de um item da agenda ({cal, uid}): {id, titulo}, ou null. */
    _sheetFor(x) {
      return (x.uid && (this._ix().folhas || {})[`${x.cal}|${x.uid}`]) || null;
    }

    /** O botão numa linha do Agora, embaixo do nome. */
    _renderAsRow(x) {
      const b = this._renderHow(this._sheetFor(x));
      return b === nothing ? nothing : html`<span class="how-to-line">${b}</span>`;
    }

    /** O campo da janela, na rotina, na manutenção e no remédio. */
    _renderSheetForm(f) {
      return isPossible(f.kind) && (f.mode === "add" || f.uid) ? this._renderSheetField(f) : nothing;
    }

    /** O campo ao abrir a janela; ao Editar, a de antes também, para saber se mudou. */
    _sheetForm(ev = null) {
      const sheet = ev ? this._sheetFor(ev) : null;
      // a lista de novo a cada janela: a folha pode ter acabado de ser escrita no MemorIA
      if (!sheet && this._sheetsOn() && this._folhas && this._folhas.folhas) this._loadSheets(true);
      return { folha: sheet, folhaEra: sheet };
    }

    /** O que o Salvar manda: {folha} (null tira), ou {} quando ela não mudou. */
    _formSheet(f) {
      return comoId(f.folha) === comoId(f.folhaEra) ? {} : { folha: f.folha || null };
    }

    /** Na janela do Editar, só ela mudou (ou ela e o Tenho em casa do remédio). */
    _sheetOnly(f) {
      const g = this._stores;
      if (f.mode !== "edit" || !("folha" in this._formSheet(f)) || !g || g.sheet !== "form") return false;
      const was = JSON.parse(g.sinal);
      const outside = ["folha", "tem", "sai"];
      return g.chaves.every((k, i) => outside.includes(k) || JSON.stringify([f[k]]) === JSON.stringify([was[i]]));
    }

    /** "" quando gravou, ou a frase do erro. */
    async _saveSheetFromForm(f) {
      try {
        await this.api.folhaGuarda(f.origCal, f.uid, f.folha);
        return "";
      } catch (err) {
        return failedMsg("Não consegui salvar", err);
      }
    }
  };
