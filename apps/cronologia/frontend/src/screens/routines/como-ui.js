// O Como se faz deste app: a folha do MemorIA escolhida na rotina, na manutenção ou no remédio, e o botão que a abre na hora de fazer (no Agora, na
// ficha e na Tela cheia). A chave, o campo e o botão são os do como-se-faz.js, igual no ResolvIA; aqui, onde cada coisa aparece. Ela é da rotina
// inteira, e não de um dia (integrations/como.js): quando só ela muda, a agenda fica como está, e a janela não pergunta «só este dia?». Mixed into
// <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { ComoSeFazMixin } from "../../shared/como-se-faz.js";
import { naoDeu } from "../../helpers/util.js";
import { temComo } from "../../../../rootfs/app/services/kinds.js";

const idDa = (f) => (f ? f.id : "");

export const ComoMixin = (Base) =>
  class extends ComoSeFazMixin(Base) {
    // o que o como-se-faz.js espera de quem usa
    get hass() {
      return { callWS: ({ lista }) => this.api.folhas(lista) };
    }

    get _folhasTipo() {
      return "cronologia/folhas/get";
    }

    _abreNoHA(path) {
      this._openInHA(path);
    }

    /** Uma vez, com a chave ligada (e ao voltar para o app): onde o MemorIA abre as folhas. */
    _folhasVe(deNovo = false) {
      if (!this._ready || !this._folhasOn() || (this._folhasViu && !deNovo)) return;
      this._folhasViu = true;
      this._loadFolhas();
    }

    /** A folha de um item da agenda ({cal, uid}): {id, titulo}, ou null. */
    _folhaDe(x) {
      return (x.uid && (this._ix().folhas || {})[`${x.cal}|${x.uid}`]) || null;
    }

    /** O botão numa linha do Agora, embaixo do nome. */
    _renderComoLinha(x) {
      const b = this._renderComo(this._folhaDe(x));
      return b === nothing ? nothing : html`<span class="como-linha">${b}</span>`;
    }

    /** O campo da janela, na rotina, na manutenção e no remédio. */
    _renderFolhaForm(f) {
      return temComo(f.kind) && (f.mode === "add" || f.uid) ? this._renderFolhaField(f) : nothing;
    }

    /** O campo ao abrir a janela; ao Editar, a de antes também, para saber se mudou. */
    _folhaForm(ev = null) {
      const folha = ev ? this._folhaDe(ev) : null;
      // a lista de novo a cada janela: a folha pode ter acabado de ser escrita no MemorIA
      if (!folha && this._folhasOn() && this._folhas && this._folhas.folhas) this._loadFolhas(true);
      return { folha, folhaEra: folha };
    }

    /** O que o Salvar manda: {folha} (null tira), ou {} quando ela não mudou. */
    _folhaDoForm(f) {
      return idDa(f.folha) === idDa(f.folhaEra) ? {} : { folha: f.folha || null };
    }

    /** Na janela do Editar, só ela mudou (ou ela e o Tenho em casa do remédio). */
    _soFolha(f) {
      const g = this._guarda;
      if (f.mode !== "edit" || !("folha" in this._folhaDoForm(f)) || !g || g.sheet !== "form") return false;
      const era = JSON.parse(g.sinal);
      const fora = ["folha", "tem", "sai"];
      return g.chaves.every((k, i) => fora.includes(k) || JSON.stringify([f[k]]) === JSON.stringify([era[i]]));
    }

    /** "" quando gravou, ou a frase do erro. */
    async _saveFolhaFromForm(f) {
      try {
        await this.api.folhaGuarda(f.origCal, f.uid, f.folha);
        return "";
      } catch (err) {
        return naoDeu("Não consegui salvar", err);
      }
    }
  };
