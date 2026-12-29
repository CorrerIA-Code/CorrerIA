// A janela da Ordem dos cartões, a mesma na Agora e nos Gráficos: o título, a frase, uma linha por cartão com o ícone, o nome e a alça (o
// _cardDragStart do app) e a chave Mostrar (nos Gráficos; na Agora desde a 1.199.3); no pé, sempre à vista, o Voltar à ordem de sempre. A mesma no
// Relatório.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { SEM_CARTOES } from "../../../rootfs/app/reports/relatorio-textos.js";

/** No lugar dos cartões (o Agora, os Gráficos e o Relatório), com todos escondidos na Ordem dos cartões. */
export const semCartoes = () => html`<div class="panel"><div class="empty"><p>${SEM_CARTOES}</p></div></div>`;

/**
 * host: o app (o _sheetHead e o _cardDragStart). rows: [{ id, ic, name, sub, off }]; drop(id, to): o solto no lugar do
 * outro; reset: a função ou null (o botão desativado); show(id, on): só com a chave Mostrar.
 */
export function ordemJanela(host, icon, { note, rows, drop, reset = null, show = null }) {
  return html`${host._sheetHead("Ordem dos cartões")}
    <p class="sheet-note top">${note}</p>
    <ol class="now-cards">
      ${rows.map(
        (r) => html`<li class="row nc-row ${r.sub || r.off ? "off" : ""}" data-card=${r.id}>
          <span class="tile">${icon(r.ic)}</span>
          <div class="grow"><div class="label">${r.name}</div>${r.sub ? html`<div class="hint">${r.sub}</div>` : nothing}</div>
          <button class="icon-btn grip" tabindex="-1" aria-label="Arrastar ${r.name}" title="Arrastar para mudar a ordem" @pointerdown=${(e) => host._cardDragStart(e, drop)} @row-move=${(e) => host._cardDragStart(e, drop)} @click=${(e) => e.preventDefault()}>${icon("grip-vertical")}</button>
          ${show
            ? html`<label class="switch"><input type="checkbox" switch role="switch" .checked=${!r.off} @change=${(e) => show(r.id, e.target.checked)} aria-label=${`Mostrar ${r.name}`} /><span class="track"></span></label>`
            : nothing}
        </li>`,
      )}
    </ol>
    <div class="sheet-actions">
      <button class="btn outline" ?disabled=${!reset} @click=${() => reset && reset()}>${icon("rotate-ccw")}Voltar à ordem de sempre</button>
    </div>`;
}
