// A lista aberta: o progresso, o Adicionar, a fila de quem está sem conexão, dividir e rever.
import { css } from "../../vendor/lit-all.min.js";

export const listDetailStyles = css`
  /* ---------- list detail ---------- */
  /* 2.177.0 (o nome principal sai inteiro): no celular estreito, quando uma palavra do nome não cabe ao lado da seta e do
     ícone, o nome vai para a linha de baixo, na largura toda; ela não parte no meio */
  .detail-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    gap: 6px;
    margin: -6px -8px 6px 0;
  }
  .detail-head > .icon-btn:first-child {
    margin-left: -12px;
  }
  .detail-head .dh-text {
    flex: 1;
    flex-basis: min-content;
    min-width: 0;
    max-width: 100%;
    padding-top: 6px;
  }
  .detail-head h1 {
    font-size: 34px;
    overflow-wrap: break-word;
    font-weight: 700;
    line-height: 1;
  }
  .progress .bar {
    flex: 1;
    margin: 0;
    height: 6px;
  }

  .quick {
    position: sticky;
    top: 0;
    z-index: 3;
    margin: 0 -18px 14px;
    padding: 6px 18px 10px;
    background: linear-gradient(var(--rv-bg) 78%, transparent);
  }
  .quick input::placeholder {
    color: var(--rv-muted);
    opacity: 1;
  }
  /* ---------- Sugestões ---------- */
  .it-why {
    display: flex;
    gap: 6px;
    align-items: flex-start;
    margin-top: 4px;
    font-size: 13.5px;
    line-height: 1.35;
    color: var(--rv-text);
  }
  .it-why .i {
    width: 15px;
    height: 15px;
    flex: none;
    margin-top: 1px;
    color: var(--rv-accent-ink);
  }
  /* O que espera a conexão (offline-queue.js): a linha do item, com o que é no lugar do círculo e o X no fim */
  .fila > .item {
    flex-wrap: nowrap;
  }
  .fila-ic {
    display: grid;
    place-items: center;
    flex: none;
    width: 24px;
    height: 24px;
    margin-top: -1px;
    color: var(--rv-muted);
  }
  .fila-ic .i {
    width: 18px;
    height: 18px;
  }
  .fila > .item > .icon-btn {
    margin: -9px -10px -9px -4px;
  }
  .fila .it-why .i {
    color: var(--rv-late);
  }
  .panel.start, .panel.tempinho {
    padding-bottom: 14px;
  }
  /* Fechado, o mesmo respiro em cima e embaixo do título */
  .panel.start.dobra.fechada,
  .panel.tempinho.dobra.fechada {
    padding-bottom: 2px;
  }
  /* Quanto tempo você tem? e Ainda vale? (now-extras.js) */
  .tempinho .tempinho-op,
  .tempinho .field {
    margin: 0 0 12px;
  }
  .chip-row.grid.tempinho-op {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  @media (min-width: 700px) {
    .chip-row.grid.tempinho-op {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
  }
  .rever-txt {
    margin: 0;
    font-size: 15px;
    line-height: 1.45;
    color: var(--rv-text-2);
  }
  /* Apagar, Mover, Dividir e Alterar: dois por linha no celular (o .dois), numa linha só na tela larga */
  @media (min-width: 700px) {
    .sel-bar.quatro {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
  }
  /* Dividir as tarefas (split-tasks.js): a parte de cada pessoa, com o traço na cor dela */
  .div-parte {
    margin: 18px 0 0;
  }
  .div-quem {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 6px;
    font-size: 16px;
    font-weight: 600;
    line-height: 1.3;
  }
  .div-quem .dot {
    flex: none;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--c);
  }
  .div-quem .i {
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .div-quem small {
    margin-left: auto;
    font-size: 14px;
    font-weight: 400;
    color: var(--rv-text-2);
  }
  .div-item {
    border-top: 1px solid var(--rv-line);
  }
  .div-item > .chip-row {
    padding: 2px 0 12px;
  }
  .div-linha {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    min-height: 50px;
    padding: 6px 0;
    text-align: left;
    color: var(--rv-text);
  }
  .div-linha > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-text-2);
  }
  .div-nome {
    flex: 1;
    min-width: 0;
  }
  .div-nome b {
    display: block;
    font-size: 15px;
    font-weight: 500;
    line-height: 1.3;
    overflow-wrap: anywhere;
  }
  .div-nome small {
    display: block;
    font-size: 13px;
    line-height: 1.4;
    color: var(--rv-text-2);
  }
  .rever-nome {
    margin: 6px 0 0;
    font-size: 16px;
    font-weight: 600;
    line-height: 1.4;
    overflow-wrap: anywhere;
  }
  .rever-onde {
    margin: 4px 0 0;
    font-size: 14px;
    line-height: 1.4;
    color: var(--rv-text-2);
  }
  .rever-notas {
    margin: 10px 0 0;
    font-size: 15px;
    line-height: 1.45;
    white-space: pre-line;
  }
  .rever-ops {
    display: grid;
    gap: 8px;
    margin-top: 18px;
  }
  .rever-op {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 60px;
    padding: 10px 14px;
    text-align: left;
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 12px;
  }
  .rever-op .i {
    flex: none;
    width: 20px;
    height: 20px;
    color: var(--rv-accent-ink);
  }
  .rever-op b,
  .rever-op small {
    display: block;
  }
  .rever-op b {
    font-size: 15px;
    font-weight: 600;
  }
  .rever-op small {
    margin-top: 2px;
    font-size: 13.5px;
    line-height: 1.4;
    color: var(--rv-text-2);
  }
  .rever-op.perigo b,
  .rever-op.perigo .i {
    color: var(--rv-late);
  }
  /* Comece por aqui chosen by the AI: who chose it and when */
  .start-by {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    margin: -2px 0 6px;
    font-size: 13.5px;
    line-height: 1.45;
    color: var(--rv-text-2);
  }
  .start-by .i {
    width: 16px;
    height: 16px;
    flex: none;
    margin-top: 2px;
    color: var(--rv-accent-ink);
  }
  /* the same size, side by side when they fit, one under the other on the phone */
  .ai-actions.start-acts {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 13em), 1fr));
    gap: 8px;
  }
  .start-acts .btn {
    width: 100%;
  }
  .ai-note {
    font-size: 13px;
    color: var(--rv-muted);
    margin: 10px 0 0;
    line-height: 1.4;
  }
  .ai-note.err {
    color: var(--rv-late);
  }
  .ai-actions {
    display: flex;
    padding-top: 12px;
  }
  /* Embaixo do quadro recuado (o Verificar de novo da IA), o vão dos outros apps (o do quadro já conta) */
  .sub-op + .ai-actions {
    padding-top: 0;
  }
  .ai-actions .btn {
    flex: 1;
  }
  .ai-spin {
    animation: rv-spin 0.9s linear infinite;
  }
`;
