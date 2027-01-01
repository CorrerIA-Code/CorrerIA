// Mais › Configurações › Integrações › Memória da IA: o que a casa pediu para a IA lembrar em toda conversa. Uma memória
// só, da casa, compartilhada por todos os apps da família (o servidor guarda na pasta share do Home Assistant:
// shared/ai-memory.js). O cartão vem logo depois do IA, só com Usar IA ligado: escrever uma frase, ver a lista, apagar.
// Arquivo igual nos apps em Node. Quem usa oferece _aiMemoryCall(acao, payload) -> {lista, max}
// (acao: get, add {texto}, del {frase: o id dela}), e tem o _secHead e o _showToast. A busca rápida (o campo no alto da
// lista, com mais de uma frase) é a do search.js (o SearchMixin), que quem usa também tem.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { APP } from "../core/app.js";
import { memoryCost } from "./memory-cost.js";
import { didNotCome } from "./search.js";


export const AI_MEMORY_REREAD_MS = 30000;
export const AI_MEMORY_LEAD = "O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.";

/** "02/11/2026 09:30 · ResolvIA · Ana" de uma frase {em, app, quem}. */
export function aiMemoryOf(x) {
  const t = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec((x && x.em) || "");
  return [t ? `${t[3]}/${t[2]}/${t[1]} ${t[4]}:${t[5]}` : "", x && x.app, x && x.quem].filter(Boolean).join(" · ");
}

export const aiMemoryStyles = `
  .mem-ai .mem-field { display: flex; flex-direction: column; gap: 8px; margin-top: 4px; }
  .mem-ai .mem-field .flabel { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 500; line-height: 1.3; color: var(--rv-text-2); }
  .mem-ai textarea { width: 100%; box-sizing: border-box; height: auto; min-height: 50px; max-height: 40vh; field-sizing: content; resize: vertical; padding: 12px 14px; border-radius: 12px;
    border: 1.5px solid var(--rv-field-line); background: var(--rv-bg); color: var(--rv-text); font: inherit; }
  .mem-ai textarea::placeholder { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .mem-ai textarea:focus { outline: none; border-color: var(--rv-accent); }
  .mem-ai .ai-actions { margin-top: 18px; padding-top: 0; }
  .mem-ai .did-not-come { margin-top: 18px; }
  .mem-ai .mem-list { list-style: none; margin: 14px 0 0; padding: 0; }
  .mem-ai .search-quick { margin: 18px 0 0; }
  .mem-ai .search-nothing { margin: 10px 0 0; }
  .mem-ai .mem-list li { display: flex; align-items: center; gap: 10px; padding: 10px 0; border-top: 1px solid var(--rv-line); }
  .mem-ai .mem-list li:first-child { border-top: 0; padding-top: 0; }
  .mem-ai .mem-list li > span { flex: 1; min-width: 0; display: flex; flex-direction: column; overflow-wrap: anywhere; }
  .mem-ai .mem-list b { font-weight: 600; }
  .mem-ai .mem-list small { color: var(--rv-muted); font-size: 13px; }
  /* PADROES.md, «Apagar sempre em vermelho»: o contorno e a lixeira vermelhos */
  .mem-ai .mem-del { flex: none; width: 44px; height: 44px; padding: 0; display: grid; place-items: center; border-radius: 12px;
    border: 1.5px solid color-mix(in srgb, var(--rv-late) 55%, transparent); background: transparent; color: var(--rv-late); cursor: pointer; }
  .mem-ai .mem-del svg { width: 20px; height: 20px; }
`;

export const AiMemoryMixin = (Base) =>
  class extends Base {
    /** Reads the list when the card shows, and again when the last reading is older than half a minute (another app of
     *  the house may have written: the memory is one, of all of them). */
    _aiMemoryLoad(now = Date.now()) {
      if (this._memIaAt && now - this._memIaAt < AI_MEMORY_REREAD_MS) return;
      this._memIaAt = now;
      if (this._memIa === undefined) this._memIa = null;
      this._aiMemoryFrom("get");
    }

    async _aiMemoryFrom(action, payload = {}) {
      try {
        const r = await this._aiMemoryCall(action, payload);
        this._memIa = { lista: Array.isArray(r && r.lista) ? r.lista : [], max: (r && r.max) || 0 };
        this._memIaErro = "";
      } catch (e) {
        if (action !== "get") this._showToast((e && e.message) || "Não consegui salvar");
        else {
          this._memIaErro = didNotCome(e, APP.nome); // o cartão diz; a lista que já tinha chegado continua
          this.requestUpdate();
        }
        return false;
      }
      this.requestUpdate();
      return true;
    }

    /** O Tentar de novo do cartão. */
    _aiMemoryAgain() {
      this._memIaErro = "";
      this._memIaAt = 0;
      this.requestUpdate(); // ao desenhar, ele lê de novo
    }

    async _aiMemoryAdd() {
      const ta = this.renderRoot && this.renderRoot.querySelector("#mem-ia-texto");
      if (!ta) return;
      if (await this._aiMemoryFrom("add", { texto: ta.value })) {
        ta.value = "";
        this._showToast("A IA vai lembrar");
      }
    }

    async _aiMemoryDel(id) {
      if (await this._aiMemoryFrom("del", { frase: id })) this._showToast("Apagado da memória");
    }

    _renderAiMemory() {
      this._aiMemoryLoad();
      const itemList = (this._memIa && this._memIa.lista) || [];
      const sights = this._matches ? itemList.filter((x) => this._matches("mem", x.texto, x.app || "", x.quem || "")) : itemList;
      return html`<div class="panel mem-ai" id="memoria-ia">
        ${this._secHead("sparkles", "Memória da IA", `${AI_MEMORY_LEAD} ${memoryCost(itemList)}`.trim())}
        <div class="mem-field">
          <label class="flabel" for="mem-ia-texto">${icon("pencil", "lbl-ic")}O que lembrar</label>
          <textarea id="mem-ia-texto" rows="1" maxlength="4000" placeholder="O café é sempre o da marca azul" aria-label="O que lembrar"></textarea>
        </div>
        <div class="ai-actions"><button class="btn new-button" id="mem-ai-save" @click=${() => this._aiMemoryAdd()}>${icon("plus")}Adicionar na memória</button></div>
        ${itemList.length > 1 && this._searchField ? this._searchField("mem", "Procurar na memória", !sights.length) : nothing}
        ${sights.length
          ? html`<ul class="mem-list">${sights.map(
              (x) => html`<li><span><b>${x.texto}</b><small>${aiMemoryOf(x)}</small></span><button class="mem-del" tabindex="-1" aria-label="Apagar" @click=${() => this._aiMemoryDel(x.id)}>${icon("trash")}</button></li>`
            )}</ul>`
          : nothing}
        ${this._memIaErro && !this._memIa
          ? html`<div class="did-not-come" role="status"><p>${this._memIaErro}</p><button type="button" class="btn outline" @click=${() => this._aiMemoryAgain()}>${icon("rotate-cw")}Tentar de novo</button></div>`
          : nothing}
      </div>`;
    }
  };
