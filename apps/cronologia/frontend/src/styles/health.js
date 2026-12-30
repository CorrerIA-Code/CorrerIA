// Os preparos, os documentos, as vacinas e a ficha dos remédios.
import { css } from "../../vendor/lit-all.min.js";

export const healthStyles = css`
  .pn-contas {
    flex: none;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 8px;
    margin-bottom: 12px;
  }
  .pn-conta {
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
  .pn-conta-tx {
    display: grid;
    min-width: 0;
  }
  .pn-conta-tx b {
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 600;
    line-height: 1.15;
  }
  .pn-conta-tx small {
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
  .prep-tarefas > .btn {
    width: 100%;
    margin-top: 10px;
  }
  .prep-item .bring-row {
    padding: 6px 0;
  }
  .prep-item button.chk {
    pointer-events: auto;
  }
  .prep-abre {
    display: flex;
    flex: 1;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-width: 0;
    min-height: 44px;
    text-align: left;
  }
  .prep-abre > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .prep-item > .sub-box {
    margin: 4px 0 10px;
  }
  .prep-orfao {
    padding: 6px 16px 14px;
  }
  .prep-orfao + .prep-orfao {
    border-top: 1px solid var(--rv-line);
    padding-top: 14px;
  }
  .prep-orfao .btn-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr));
    gap: 8px;
  }
  .prep-apaga .opt-rows {
    margin-left: 0;
  }
  .prep-orfao p {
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
  .apa-lista .pick-sub {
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
  .vac-cab {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0 12px;
  }
  .vac-sec .flabel,
  .med-sec .flabel {
    margin-block: 0 8px;
  }
  .vac-dose {
    width: 100%;
    gap: 12px;
    padding: 9px 0;
    text-align: left;
  }
  .vac-dose .hint {
    white-space: normal;
  }
  .vac-dose .late {
    color: var(--rv-late);
  }
  .vac-nome {
    font-weight: 500;
  }
  .vac-nome > span {
    margin-left: 4px;
    font-weight: 400;
    color: var(--rv-muted);
  }
  .vac-abre {
    display: grid;
    gap: 8px;
    padding: 4px 0 14px;
  }
  .vac-abre > .field {
    margin: 0;
  }
  .vac-dia {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 12px 0 8px;
  }
  .vac-dia b {
    display: block;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .vac-dia div > span {
    font-size: 14px;
    color: var(--rv-muted);
  }
  .vac-longe {
    margin-top: 8px;
    border-top: 1px solid var(--rv-line);
  }
  .vac-longe > .vac-dia {
    padding-bottom: 0;
  }
  .vac-lida-acts {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin-top: 10px;
  }
  /* Peso, pressão e febre: o cartão do Agora, a última medida, o gráfico (só mostra) e a lista */
  .med-agora {
    display: grid;
    margin: 12px 16px 14px;
  }
  .med-par {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .money.med-num > input {
    flex: 1;
    min-width: 0;
  }
  .med-ultima {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
  }
  .med-ultima b {
    font-family: var(--rv-display);
    font-size: 34px;
    font-weight: 700;
    line-height: 1.02;
    font-variant-numeric: tabular-nums;
  }
  .med-ultima span {
    font-size: 14px;
    color: var(--rv-muted);
  }
  .med-graf {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 6px 10px;
    margin: 18px 6px 0 0;
  }
  .med-graf svg {
    display: block;
    width: 100%;
    height: 150px;
    overflow: visible;
  }
  .med-graf path {
    fill: none;
    vector-effect: non-scaling-stroke;
  }
  .med-regua {
    stroke: var(--rv-line);
    stroke-width: 1;
  }
  .med-marca {
    stroke: var(--rv-muted);
    stroke-width: 1.5;
    stroke-dasharray: 4 4;
  }
  .med-traco {
    stroke: var(--rv-accent);
    stroke-width: 2;
    stroke-linejoin: round;
  }
  .med-ponto {
    stroke: var(--rv-accent);
    stroke-width: 7;
    stroke-linecap: round;
  }
  .med-esc {
    position: relative;
    min-width: 30px;
  }
  .med-esc span {
    position: absolute;
    right: 0;
    transform: translateY(-50%);
  }
  .med-esc span,
  .med-eixo {
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    color: var(--rv-muted);
  }
  .med-eixo {
    grid-column: 2;
    display: flex;
    justify-content: space-between;
  }
  .med-remedios {
    display: grid;
    gap: 6px;
    margin: 12px 0 0;
    padding: 0;
    list-style: none;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .med-remedios li {
    display: flex;
    gap: 8px;
  }
  .med-remedios .i {
    flex: none;
    width: 17px;
    height: 17px;
  }
  .med-lista .row {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 46px;
    padding: 8px 0;
    text-align: left;
    font-variant-numeric: tabular-nums;
  }
  .med-lista .row b {
    font-weight: 600;
  }
  .med-lista .row span {
    flex: 1;
    text-align: right;
    color: var(--rv-muted);
  }
  .med-lista .row .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  .sub-box.di-op > .row {
    padding: 0;
  }
  .sub-box.di-op {
    display: grid;
    gap: 18px;
  }
  .sub-box.di-op > .field {
    margin: 0;
  }
  /* A sugestão dos sensores: o botão da largura da janela, a 18 px do primeiro campo */
  .sen-sug {
    margin-bottom: 18px;
  }
  .sen-sug .btn {
    width: 100%;
  }
  a.bill.gav {
    color: inherit;
    text-decoration: none;
  }
  .bill.gav {
    gap: 10px;
    padding-top: 7px;
    padding-bottom: 7px;
  }
  .gav-ic {
    height: 42px;
    justify-content: center;
    color: #b58200;
    background: rgba(242, 193, 78, 0.22);
  }
  :host([dark]) .gav-ic {
    color: #f2c14e;
  }
  .gav-ic .i {
    width: 20px;
    height: 20px;
  }
  .bill.gav.alerta .gav-ic {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  .gav-n {
    flex: none;
    text-align: right;
    font-family: var(--rv-display);
    font-weight: 600;
    font-size: 17px;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .gav-n.late {
    color: var(--rv-late);
  }
  .gav-n small {
    display: block;
    font-family: var(--rv-font, inherit);
    font-size: 12px;
    font-weight: 400;
    color: var(--rv-muted);
  }
  .gav-chev {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-faint);
  }
`;
