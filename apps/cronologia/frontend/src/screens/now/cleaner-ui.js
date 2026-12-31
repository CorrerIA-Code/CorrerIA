// O dia da diarista: o cartão do Agora (por onde começar, o que falta comprar, a mensagem e a guia do eSocial) e as opções dele. As contas ficam no
// servidor (services/cleaner.js).
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { DIA_MAX, WORD, prettyPhone, cleanPhone } from "../../../../rootfs/app/services/cleaner-rules.js";
import { parseMoney } from "../../../../rootfs/app/services/kinds.js";
import { fromYmd } from "../../helpers/util.js";
import { noticeHourField } from "../settings/house-hours-ui.js";
import { icon } from "../../helpers/icon.js";
import { houseDial } from "../../../../rootfs/app/shared/phone-codes.js";

const WEEK = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

/** «vence amanhã», «venceu sexta, 18/12». */
// o que a lei deixa sem contrato, da tabela da guia
const perWeek = (days) => `mais de ${days} ${days === 1 ? "dia" : "dias"} por semana`;

export function slipWhen({ vence: due, dias: days }) {
  if (days >= 0 && days < 2) return `vence ${days ? "amanhã" : "hoje"}`;
  return `${days < 0 ? "venceu" : "vence"} ${WEEK[fromYmd(due).getDay()]}, ${due.slice(8)}/${due.slice(5, 7)}`;
}

export const CleanerMixin = (Base) =>
  class extends Base {
    _cleanerOptions() {
      return { on: false, palavra: WORD, fone: "", avisar: false, conta: false, valor: 0, ...(this._app("diarista", null) || {}) };
    }

    /** O cartão do Agora, na véspera e no dia. */
    _renderCleaner() {
      const { visita: v, guia: guide } = this._ix().diarista || {}, { esocial } = this._ix().pages || {};
      if (!v && !guide) return nothing;
      const row = (ic, name, sentence, late = false) => html`<div class="bill gerencia-notice cleaner-line">
        <span class="bill-due gerencia-notice-ic">${icon(ic)}</span><span class="bill-tx"><b>${name}</b><small class=${late ? "late" : ""}>${sentence}</small></span>
      </div>`;
      return html`<div class="panel cleaner" id="diarista">
        ${v
          ? html`${this._panelHead("spray-can", "accent", v.titulo, v.quando)}
              ${v.comodos.length ? v.comodos.map((c) => row("door-open", c.nome, c.itens.join(" · "))) : html`<p class="empty-line cleaner-phrase">Nenhum cômodo atrasado.</p>`}
              ${v.falta.length ? row("shopping-cart", "Falta comprar", v.falta.join(" · ")) : nothing}
              <div class="bill-code cleaner-actions">
                <a class="btn outline" href=${v.link} target="_blank" rel="noopener noreferrer">${icon("message-circle")}Mandar no WhatsApp</a>
                <button class="btn outline" @click=${() => this._copyTextOf(v.texto, "Mensagem copiada")}>${icon("copy")}Copiar mensagem</button>
              </div>`
          : nothing}
        ${guide
          ? html`${this._panelHead("receipt", "gold", "Guia do eSocial", slipWhen(guide), { cls: v ? "sub" : "", smallCls: guide.dias < 0 ? "late" : "" })}
              <p class="empty-line cleaner-phrase">É a guia de ${guide.mes.slice(5)}/${guide.mes.slice(0, 4)}: a diarista veio ${perWeek(this._ix().diarista.diasSemGuia)}.</p>
              ${esocial ? nothing : html`<p class="empty-line cleaner-phrase">Para emitir, procure por eSocial doméstico no site gov.br.</p>`}
              <div class="bill-code cleaner-actions">
                ${esocial ? html`<a class="btn outline" href=${esocial} target="_blank" rel="noopener noreferrer">${icon("external-link")}Abrir o eSocial</a>` : nothing}
                <button class="btn outline" @click=${() => this._paidGuide(guide.mes)}>${icon("check")}Já paguei</button>
              </div>`
          : nothing}
      </div>`;
    }

    async _paidGuide(month) {
      try {
        await this.api.slipPaid(month, true);
      } catch (err) {
        return this._showToast(err.message);
      }
      this._showToast("Guia do eSocial: paga", { label: "Desfazer", run: () => this.api.slipPaid(month, false).catch((err) => this._showToast(err.message)) });
    }

    /** Configurações › Opções › Dia da diarista. */
    _renderCleanerOptions() {
      const o = this._cleanerOptions();
      const ix = this._ix();
      const change = (ch) => this._saveAppPrefs({ diarista: { ...o, ...ch } });
      const noGerencia = !(ix.gerencia || {}).ligado && !o.conta;
      const key = (id, name, sentence, locked = false) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${name}</div><div class="hint">${sentence}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} ?disabled=${locked} @change=${(e) => change({ [id]: e.target.checked })} aria-label=${name} /><span class="track"></span></label>
      </div>`;
      const phoneNum = (e) => {
        const d = cleanPhone(e.target.value);
        if (e.target.value.trim() && !d) return this._showToast(houseDial() === "55" ? "Escreva o telefone com o DDD, como (51) 99999-1234. O de outro país, com o + e o código dele." : "Escreva o telefone inteiro, ou com o + e o código do país.");
        e.target.value = prettyPhone(d);
        if (d !== o.fone) change({ fone: d });
      };
      const day = (e) => {
        const n = Number(e.target.value.replace(/\D/g, ""));
        if (n > DIA_MAX) this._showToast(`O dia vai de 1 a ${DIA_MAX}.`);
        const newItem = n > DIA_MAX ? o.dia || 0 : n;
        e.target.value = newItem || "";
        if (newItem !== (o.dia || 0)) change({ dia: newItem });
      };
      return html`<div class="panel" id="dia-diarista">
        ${this._secHead("spray-can", "Dia da diarista", "Na véspera, a mensagem para o WhatsApp já sai pronta.")}
        ${key("on", "Preparar a mensagem", "Diz por onde começar a limpeza e o que falta comprar.")}
        ${o.on
          ? html`<div class="sub-op"><div class="sub-box cleaner-op">
              <div class="field"><span class="flabel">Nome na agenda</span><input type="text" id="cleaner-word" maxlength="200" aria-label="Nome na agenda" .value=${o.palavra} @change=${(e) => change({ palavra: e.target.value.trim() || WORD })} />
                <div class="field-hint">${icon("info")}<span>O compromisso com este nome no título é o dia da limpeza.</span></div></div>
              <div class="field"><span class="flabel">WhatsApp da diarista</span><input type="text" id="cleaner-phone" aria-label="WhatsApp da diarista" inputmode="tel" maxlength="20" placeholder=${houseDial() === "55" ? "(51) 99999-1234" : `+${houseDial()}`} .value=${prettyPhone(o.fone)} @change=${phoneNum} />
                <div class="field-hint">${icon("info")}<span>Sem o número, o WhatsApp pergunta para quem mandar.</span></div></div>
              ${key("avisar", "Avisar na véspera", "No celular de quem tem o compromisso na agenda.")}
              ${o.avisar ? noticeHourField("diarista", o.hora, (hora) => change({ hora })) : nothing}
              ${key("conta", "Pôr o pagamento no GerencIA", noGerencia ? ((ix.gerencia || {}).fechado ? "Só para quem abre o GerencIA." : "Ligue antes o GerencIA em Integrações.") : "No dia, o valor entra em Contas a pagar.", noGerencia)}
              ${o.conta
                ? html`<div class="field"><span class="flabel">Valor do dia</span><span class="money"><span>R$</span><input type="text" id="cleaner-value" aria-label="Valor do dia" inputmode="decimal" maxlength="10" placeholder="0,00" .value=${o.valor ? o.valor.toFixed(2).replace(".", ",") : ""} @change=${(e) => change({ valor: parseMoney(e.target.value) || 0 })} /></span></div>`
                : nothing}
              <div class="field"><span class="flabel">Vencimento da guia do eSocial</span><input type="text" id="cleaner-day" aria-label="Vencimento da guia do eSocial" inputmode="numeric" maxlength="2" placeholder=${(ix.diarista || {}).diaDaTabela || ""} .value=${o.dia ? String(o.dia) : ""} @change=${day} />
                <div class="field-hint">${icon("info")}<span>Sem um dia aqui, vale o da lei.${ix.diarista ? ` A guia aparece no Agora quando a diarista vem ${perWeek(ix.diarista.diasSemGuia)}.` : ""}</span></div></div>
              ${ix.diarista && ix.diarista.tem === false ? html`<div class="field-hint" data-sem-economia>${icon("info")}<span>Para a mensagem dizer o que falta comprar, ligue no EconomIA: Mais › Configurações › Opções › Reposição › Remédios e limpeza do CronologIA.</span></div>` : nothing}
            </div></div>`
          : nothing}
      </div>`;
    }
  };
