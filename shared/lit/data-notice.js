// O que houve com o arquivo dos dados, contado na tela (igual no ResolvIA, no CronologIA e no MemorIA: tools/iguais.py; o
// servidor é o shared/data-notice.js): o cartão no alto do Agora e da aba Dados quando os dados não abriram, e a faixa
// vermelha em toda tela enquanto o que muda não fica guardado (o disco cheio). Na aba Dados, também o cartão de quando os dados
// não passaram para o banco (shared/database.js).
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { ICONS } from "../helpers/icons.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const p2 = (n) => String(n).padStart(2, "0");
/** 22/12/2026, 22:10 */
export const dayAndTime = (iso) => {
  const d = new Date(iso);
  return `${p2(d.getDate())}/${p2(d.getMonth() + 1)}/${d.getFullYear()}, ${p2(d.getHours())}:${p2(d.getMinutes())}`;
};

export const NoticeDataMixin = (Base) =>
  class extends Base {
    /** O que o servidor disse ({voltou, nao_abriu, falha, sem_banco}); nada (null, a cada conexão): tudo certo até ele dizer. */
    _dataChanged(d) {
      if (!d && !this._dados) return;
      this._dados = d;
      this.requestUpdate();
    }

    /** Nenhuma versão abriu: o Exportar e o Criar backup guardariam uma casa vazia. */
    _dataFailedToOpen() {
      return !!(this._dados && this._dados.nao_abriu);
    }

    /** Quem administra o Home Assistant: só ele importa, restaura e apaga tudo (o servidor confere). Cada app diz como sabe;
     *  sem saber, sim. */
    _manages() {
      return true;
    }

    /** O nome do app, para dizer o que reiniciar. */
    _appData() {
      return APP.nome;
    }

    /** A faixa do alto, em toda tela. */
    _dataRange() {
      const d = this._dados || {};
      const text = d.nao_abriu
        ? "O que você mudar agora não fica guardado: os dados não abriram."
        : d.falha === "cheio"
          ? `O disco do ${window.appsDoSite.casa().maquina} está cheio: o que você mudar agora não fica guardado. ${window.appsDoSite.casa().libere}`
          : d.falha
            ? "Não consegui guardar o que mudou. Tento de novo sozinho."
            : "";
      return text ? html`<div class="offline" role="alert">${icon("triangle-alert")}<span>${text}</span></div>` : nothing;
    }

    /** O cartão do alto do Agora; sem nenhuma versão boa, também o da aba Dados (`aba`). Quem não administra lê quem pode
     *  restaurar, sem os botões que levam às cópias. */
    _cardData(tab = false) {
      const d = this._dados || {};
      const can = this._manages();
      const hdr = (text) => this._secHead("triangle-alert", "Os dados não abriram", text);
      if (d.nao_abriu)
        return html`<div class="panel dados-aviso">
          ${hdr(`Não consegui abrir os dados guardados. Nada foi apagado. ${can ? "Restaure um backup ou importe um arquivo." : "Quem administra pode restaurar uma versão."}${tab ? " Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma casa vazia." : ""}`)}
          ${tab || !can ? nothing : html`<div class="btn-row sec-actions"><button class="btn outline sm" @click=${() => this._openBackups()}>${icon("archive-restore")}Ver backups</button></div>`}
        </div>`;
      if (tab && d.sem_banco)
        return html`<div class="panel dados-aviso">
          ${this._secHead("triangle-alert", "Os dados não mudaram de lugar", `Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o ${this._appData()}.`)}
        </div>`;
      if (!d.voltou || tab) return nothing;
      return html`<div class="panel dados-aviso">
        ${hdr(`O arquivo dos dados estragou. Voltei à versão de ${dayAndTime(d.voltou)}. O que mudou depois dela se perdeu.`)}
        <div class="btn-row sec-actions ${can ? "two" : ""}">
          <button class="btn outline sm" @click=${() => this._dataGotIt()}>${icon("check")}Entendi</button>
          ${can ? html`<button class="btn outline sm" @click=${() => this._openVersions()}>${icon("archive-restore")}Ver versões</button>` : nothing}
        </div>
      </div>`;
    }

    _dataUnderstood() {
      return this.api.dadosEntendi();
    }

    /** O recado sai para a casa toda: o servidor diz às telas abertas (também a esta). */
    async _dataGotIt() {
      try {
        await this._dataUnderstood();
      } catch (err) {
        this._showToast(err.message);
      }
    }
  };

/* O cartão usa as medidas dos botões da aba Dados: 50 px, a largura do cartão no celular (dois dividem a linha) e 280 px à
   direita no computador. */
export const noticeDataStyles = `
  .dados-aviso .mais-ic { background: var(--rv-late-soft); color: var(--rv-late-ink); }
  .dados-aviso .sec-actions { display: grid; grid-template-columns: 1fr; gap: 8px; }
  .dados-aviso .sec-actions.two { grid-template-columns: 1fr 1fr; }
  .dados-aviso .sec-actions .btn { width: 100%; min-width: 0; min-height: 50px; padding: 0 10px; font-size: 15px; justify-content: center; }
  @media (min-width: 1000px) {
    .dados-aviso .sec-actions { grid-template-columns: 280px; justify-content: end; }
    .dados-aviso .sec-actions.two { grid-template-columns: 280px 280px; }
    .cfg-pares .dados-aviso { grid-column: 1 / -1; } /* na aba Dados, a largura toda: é sobre os cartões de baixo */
  }
`;
