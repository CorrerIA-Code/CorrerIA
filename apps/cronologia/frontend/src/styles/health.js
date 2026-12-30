// Os preparos, os documentos, as vacinas e a ficha dos remédios.
import { css } from "../../vendor/lit-all.min.js";

export const healthStyles = css`
  .wall-bills {
    flex: none;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 8px;
    margin-bottom: 12px;
  }
  .wall-account {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    padding: 9px 12px;
    text-align: left;
    color: var(--rv-text);
    background-color: var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-radius: var(--rv-r-card);
  }
  .wall-account-tx {
    display: grid;
    min-width: 0;
  }
  .wall-account-tx b {
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 600;
    line-height: 1.15;
  }
  .wall-account-tx small {
    font-size: 14px;
    line-height: 1.25;
    color: var(--rv-text-2);
    overflow-wrap: anywhere;
  }
  /* Os preparativos: no compromisso, as tarefas como as do Agora, na largura do campo; no Preparar, uma linha por tarefa, com o que se muda nela no
     quadro recuado; no Agora, a pergunta do compromisso que saiu */
  .prep .chore {
    padding: 4px 0;
  }
  .prep-n {
    margin: 0 0 6px;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .field .sheet-actions.prep-acts {
    margin: 12px 0 0;
    padding: 0;
  }
  .prep-acts:not(:has(> *)) {
    display: none;
  }
  .prep-tasks > .btn {
    width: 100%;
    margin-top: 10px;
  }
  .prep-item .bring-row {
    padding: 6px 0;
  }
  .prep-item button.chk {
    pointer-events: auto;
  }
  .prep-opener {
    display: flex;
    flex: 1;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-width: 0;
    min-height: 44px;
    text-align: left;
  }
  .prep-opener > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .prep-item > .sub-box {
    margin: 4px 0 10px;
  }
  .prep-orphan {
    padding: 6px 16px 14px;
  }
  .prep-orphan + .prep-orphan {
    border-top: 1px solid var(--rv-line);
    padding-top: 14px;
  }
  .prep-orphan .btn-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr));
    gap: 8px;
  }
  .prep-deletes .opt-rows {
    margin-left: 0;
  }
  .prep-orphan p {
    margin: 0 0 12px;
    font-size: 15px;
    line-height: 1.45;
  }
  /* Os documentos que vencem: o ícone do tipo na linha, a validade em vermelho quando passou, e a linha do cartão das Férias */
  .doc-ic {
    display: grid;
    flex: none;
    place-items: center;
    width: 36px;
    height: 36px;
    border-radius: 11px;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .doc-ic .i {
    width: 18px;
    height: 18px;
  }
  .doc-row .hint.late,
  .bill-tx small.late {
    color: var(--rv-late-ink);
  }
  /* O aparelho e, embaixo, o que ele faz e onde fica */
  .appearance-list .pick-sub {
    display: block;
  }
  .aw-docs {
    position: relative;
    z-index: 1;
    display: grid;
    gap: 8px;
    margin-top: 12px;
  }
  .aw-doc {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 50px;
    padding: 8px 14px;
    border: 1.5px solid color-mix(in srgb, var(--rv-late) 55%, transparent);
    border-radius: 14px;
    background: var(--rv-card);
    color: var(--rv-late);
    font-size: 14px;
    line-height: 1.4;
    text-align: left;
  }
  .aw-doc > span {
    flex: 1;
    min-width: 0;
  }
  .aw-doc .i {
    flex: none;
    width: 18px;
    height: 18px;
  }
  .vaccine-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0 12px;
  }
  .vaccine-sec .flabel,
  .med-sec .flabel {
    margin-block: 0 8px;
  }
  .vaccine-dose {
    width: 100%;
    gap: 12px;
    padding: 9px 0;
    text-align: left;
  }
  .vaccine-dose .hint {
    white-space: normal;
  }
  .vaccine-dose .late {
    color: var(--rv-late);
  }
  .vaccine-name {
    font-weight: 500;
  }
  .vaccine-name > span {
    margin-left: 4px;
    font-weight: 400;
    color: var(--rv-muted);
  }
  .vaccine-opener {
    display: grid;
    gap: 8px;
    padding: 4px 0 14px;
  }
  .vaccine-opener > .field {
    margin: 0;
  }
  .vaccine-day {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 12px 0 8px;
  }
  .vaccine-day b {
    display: block;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .vaccine-day div > span {
    font-size: 14px;
    color: var(--rv-muted);
  }
  .vaccine-far {
    margin-top: 8px;
    border-top: 1px solid var(--rv-line);
  }
  .vaccine-far > .vaccine-day {
    padding-bottom: 0;
  }
  .vaccine-read-acts {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin-top: 10px;
  }
  /* Peso, pressão e febre: o cartão do Agora, a última medida, o gráfico (só mostra) e a lista */
  .med-now {
    display: grid;
    margin: 12px 16px 14px;
  }
  .med-pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .money.med-num > input {
    flex: 1;
    min-width: 0;
  }
  .med-last {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
  }
  .med-last b {
    font-family: var(--rv-display);
    font-size: 34px;
    font-weight: 700;
    line-height: 1.02;
    font-variant-numeric: tabular-nums;
  }
  .med-last span {
    font-size: 14px;
    color: var(--rv-muted);
  }
  .med-chart {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 6px 10px;
    margin: 18px 6px 0 0;
  }
  .med-chart svg {
    display: block;
    width: 100%;
    height: 150px;
    overflow: visible;
  }
  .med-chart path {
    fill: none;
    vector-effect: non-scaling-stroke;
  }
  .med-ruler {
    stroke: var(--rv-line);
    stroke-width: 1;
  }
  .med-brand {
    stroke: var(--rv-muted);
    stroke-width: 1.5;
    stroke-dasharray: 4 4;
  }
  .med-dash {
    stroke: var(--rv-accent);
    stroke-width: 2;
    stroke-linejoin: round;
  }
  .med-dot {
    stroke: var(--rv-accent);
    stroke-width: 7;
    stroke-linecap: round;
  }
  .med-choice {
    position: relative;
    min-width: 30px;
  }
  .med-choice span {
    position: absolute;
    right: 0;
    transform: translateY(-50%);
  }
  .med-choice span,
  .med-axis {
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--rv-muted);
  }
  .med-axis {
    grid-column: 2;
    display: flex;
    justify-content: space-between;
  }
  .med-medicines {
    display: grid;
    gap: 6px;
    margin: 12px 0 0;
    padding: 0;
    list-style: none;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .med-medicines li {
    display: flex;
    gap: 8px;
  }
  .med-medicines .i {
    flex: none;
    width: 17px;
    height: 17px;
  }
  .med-items .row {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 46px;
    padding: 8px 0;
    text-align: left;
    font-variant-numeric: tabular-nums;
  }
  .med-items .row b {
    font-weight: 600;
  }
  .med-items .row span {
    flex: 1;
    text-align: right;
    color: var(--rv-muted);
  }
  .med-items .row .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .sub-box.cleaner-op > .row {
    padding: 0;
  }
  .sub-box.cleaner-op {
    display: grid;
    gap: 18px;
  }
  .sub-box.cleaner-op > .field {
    margin: 0;
  }
  /* A sugestão dos sensores: o botão da largura da janela, a 18 px do primeiro campo */
  .sen-sug {
    margin-bottom: 18px;
  }
  .sen-sug .btn {
    width: 100%;
  }
  a.bill.gerencia-notice {
    color: inherit;
    text-decoration: none;
  }
  .bill.gerencia-notice {
    gap: 10px;
    padding-top: 7px;
    padding-bottom: 7px;
  }
  .gerencia-notice-ic {
    height: 42px;
    justify-content: center;
    color: #b58200;
    background: rgba(242, 193, 78, 0.22);
  }
  :host([dark]) .gerencia-notice-ic {
    color: #f2c14e;
  }
  .gerencia-notice-ic .i {
    width: 20px;
    height: 20px;
  }
  .bill.gerencia-notice.warning .gerencia-notice-ic {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .gerencia-notice-n {
    flex: none;
    text-align: right;
    font-family: var(--rv-display);
    font-weight: 600;
    font-size: 17px;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .gerencia-notice-n.late {
    color: var(--rv-late);
  }
  .gerencia-notice-n small {
    display: block;
    font-family: var(--rv-font, inherit);
    font-size: 12px;
    font-weight: 400;
    color: var(--rv-muted);
  }
  .gerencia-notice-chev {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-faint);
  }
`;
