// O dia da diarista: o cartão do Agora (por onde começar, o que falta comprar, a mensagem e a guia do eSocial) e as opções dele. As contas ficam no
// servidor (services/cleaner.js).
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { DIA_MAX, PALAVRA, foneBonito, foneLimpo } from "../../../../rootfs/app/services/cleaner-rules.js";
import { parseMoney } from "../../../../rootfs/app/services/kinds.js";
import { fromYmd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

/** «vence amanhã», «venceu sexta, 18/12». */
// o que a lei deixa sem contrato, da tabela da guia
const perWeek = (days) => `mais de ${days} ${days === 1 ? "dia" : "dias"} por semana`;

export function guiaQuando({ vence, dias }) {
  if (dias >= 0 && dias < 2) return `vence ${dias ? "amanhã" : "hoje"}`;
  return `${dias < 0 ? "venceu" : "vence"} ${SEMANA[fromYmd(vence).getDay()]}, ${vence.slice(8)}/${vence.slice(5, 7)}`;
}

export const DiaristaMixin = (Base) =>
  class extends Base {
    _diaristaOpcoes() {
      return { on: false, palavra: PALAVRA, fone: "", avisar: false, conta: false, valor: 0, ...(this._app("diarista", null) || {}) };
    }

    /** O cartão do Agora, na véspera e no dia. */
    _renderDiarista() {
      const { visita: v, guia } = this._ix().diarista || {}, { esocial } = this._ix().pages || {};
      if (!v && !guia) return nothing;
      const linha = (ic, nome, frase, late = false) => html`<div class="bill gav di-linha">
        <span class="bill-due gav-ic">${icon(ic)}</span><span class="bill-tx"><b>${nome}</b><small class=${late ? "late" : ""}>${frase}</small></span>
      </div>`;
      return html`<div class="panel diarista" id="diarista">
        ${v
          ? html`${this._panelHead("spray-can", "accent", v.titulo, v.quando)}
              ${v.comodos.length ? v.comodos.map((c) => linha("door-open", c.nome, c.itens.join(" · "))) : html`<p class="empty-line di-frase">Nenhum cômodo atrasado.</p>`}
              ${v.falta.length ? linha("shopping-cart", "Falta comprar", v.falta.join(" · ")) : nothing}
              <div class="bill-cod di-acoes">
                <a class="btn outline" href=${v.link} target="_blank" rel="noopener noreferrer">${icon("message-circle")}Mandar no WhatsApp</a>
                <button class="btn outline" @click=${() => this._copiaTexto(v.texto, "Mensagem copiada")}>${icon("copy")}Copiar mensagem</button>
              </div>`
          : nothing}
        ${guia
          ? html`${this._panelHead("receipt", "gold", "Guia do eSocial", guiaQuando(guia), { cls: v ? "sub" : "", smallCls: guia.dias < 0 ? "late" : "" })}
              <p class="empty-line di-frase">É a guia de ${guia.mes.slice(5)}/${guia.mes.slice(0, 4)}: a diarista veio ${perWeek(this._ix().diarista.diasSemGuia)}.</p>
              ${esocial ? nothing : html`<p class="empty-line di-frase">Para emitir, procure por eSocial doméstico no site gov.br.</p>`}
              <div class="bill-cod di-acoes">
                ${esocial ? html`<a class="btn outline" href=${esocial} target="_blank" rel="noopener noreferrer">${icon("external-link")}Abrir o eSocial</a>` : nothing}
                <button class="btn outline" @click=${() => this._pagouGuia(guia.mes)}>${icon("check")}Já paguei</button>
              </div>`
          : nothing}
      </div>`;
    }

    async _pagouGuia(mes) {
      try {
        await this.api.guiaPaga(mes, true);
      } catch (err) {
        return this._showToast(err.message);
      }
      this._showToast("Guia do eSocial: paga", { label: "Desfazer", run: () => this.api.guiaPaga(mes, false).catch((err) => this._showToast(err.message)) });
    }

    /** Configurações › Opções › Dia da diarista. */
    _renderDiaristaOpcoes() {
      const o = this._diaristaOpcoes();
      const ix = this._ix();
      const muda = (ch) => this._saveAppPrefs({ diarista: { ...o, ...ch } });
      const semGerencia = !(ix.gerencia || {}).ligado && !o.conta;
      const chave = (id, nome, frase, travada = false) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${nome}</div><div class="hint">${frase}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} ?disabled=${travada} @change=${(e) => muda({ [id]: e.target.checked })} aria-label=${nome} /><span class="track"></span></label>
      </div>`;
      const fone = (e) => {
        const d = foneLimpo(e.target.value);
        if (e.target.value.trim() && !d) return this._showToast("Escreva o telefone com o DDD, como (51) 99999-1234.");
        e.target.value = foneBonito(d);
        if (d !== o.fone) muda({ fone: d });
      };
      const dia = (e) => {
        const n = Number(e.target.value.replace(/\D/g, ""));
        if (n > DIA_MAX) this._showToast(`O dia vai de 1 a ${DIA_MAX}.`);
        const novo = n > DIA_MAX ? o.dia || 0 : n;
        e.target.value = novo || "";
        if (novo !== (o.dia || 0)) muda({ dia: novo });
      };
      return html`<div class="panel" id="dia-diarista">
        ${this._secHead("spray-can", "Dia da diarista", "Na véspera, a mensagem para o WhatsApp já sai pronta.")}
        ${chave("on", "Preparar a mensagem", "Diz por onde começar a limpeza e o que falta comprar.")}
        ${o.on
          ? html`<div class="sub-op"><div class="sub-box di-op">
              <div class="field"><span class="flabel">Nome na agenda</span><input type="text" id="di-palavra" maxlength="40" aria-label="Nome na agenda" .value=${o.palavra} @change=${(e) => muda({ palavra: e.target.value.trim() || PALAVRA })} />
                <div class="field-hint">${icon("info")}<span>O compromisso com este nome no título é o dia da limpeza.</span></div></div>
              <div class="field"><span class="flabel">WhatsApp da diarista</span><input type="text" id="di-fone" aria-label="WhatsApp da diarista" inputmode="tel" maxlength="20" placeholder="(51) 99999-1234" .value=${foneBonito(o.fone)} @change=${fone} />
                <div class="field-hint">${icon("info")}<span>Sem o número, o WhatsApp pergunta para quem mandar.</span></div></div>
              ${chave("avisar", "Avisar na véspera", "Às 18h, no celular de quem tem o compromisso na agenda.")}
              ${chave("conta", "Pôr o pagamento no GerencIA", semGerencia ? ((ix.gerencia || {}).fechado ? "Só para quem abre o GerencIA." : "Ligue antes o GerencIA em Integrações.") : "No dia, o valor entra em Contas a pagar.", semGerencia)}
              ${o.conta
                ? html`<div class="field"><span class="flabel">Valor do dia</span><span class="money"><span>R$</span><input type="text" id="di-valor" aria-label="Valor do dia" inputmode="decimal" maxlength="10" placeholder="0,00" .value=${o.valor ? o.valor.toFixed(2).replace(".", ",") : ""} @change=${(e) => muda({ valor: parseMoney(e.target.value) || 0 })} /></span></div>`
                : nothing}
              <div class="field"><span class="flabel">Vencimento da guia do eSocial</span><input type="text" id="di-dia" aria-label="Vencimento da guia do eSocial" inputmode="numeric" maxlength="2" placeholder=${(ix.diarista || {}).diaDaTabela || ""} .value=${o.dia ? String(o.dia) : ""} @change=${dia} />
                <div class="field-hint">${icon("info")}<span>Sem um dia aqui, vale o da lei.${ix.diarista ? ` A guia aparece no Agora quando a diarista vem ${perWeek(ix.diarista.diasSemGuia)}.` : ""}</span></div></div>
              ${ix.diarista && ix.diarista.tem === false ? html`<div class="field-hint" data-sem-economia>${icon("info")}<span>Para a mensagem dizer o que falta comprar, ligue no EconomIA: Mais › Configurações › Opções › Reposição › Remédios do CronologIA.</span></div>` : nothing}
            </div></div>`
          : nothing}
      </div>`;
    }
  };
