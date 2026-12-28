// As contas, a mala, o estoque e o Quem dirige.
import { css } from "../../vendor/lit-all.min.js";

export const billsStockStyles = css`
  .bills-head {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    padding: 14px 16px 6px;
  }
  .bills-sum {
    text-align: right;
    line-height: 1.1;
  }
  .bills-sum b {
    display: block;
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .bills-sum small {
    font-size: 13px;
    color: var(--rv-muted);
  }
  .panel.bills.alert .bills-sum small {
    color: var(--rv-late);
    font-weight: 600;
  }
  .bill {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 2px 12px 2px 8px;
    margin: 2px 8px;
    border-radius: 14px;
  }
  .bill.late {
    background: var(--rv-late-soft);
  }
  .bill.today {
    background: var(--rv-warn-soft);
  }
  .bill-cod {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 2px 16px 12px;
  }
  .ficha-cod {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 18px 0 8px;
  }
  .bill-cod > .btn,
  .ficha-cod > .btn {
    width: 100%;
  }
  .cod-aviso {
    margin: 0;
    color: var(--rv-late);
    font-size: 13px;
    line-height: 1.45;
  }
  .bill-main {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 0;
    text-align: left;
  }
  .bill-due {
    width: 42px;
    flex: none;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 3px 0;
    border-radius: 10px;
    background: var(--rv-surface-2);
    line-height: 1.05;
  }
  .bill-due b {
    font-family: var(--rv-display);
    font-size: 18px;
    font-weight: 700;
  }
  .bill-due small {
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--rv-muted);
  }
  .bill.late .bill-due {
    background: var(--rv-late);
    color: #fff;
  }
  /* no escuro, o vermelho é claro (#ff6b5e): o dia e o mês em escuro, como no aviso dos remédios */
  :host([dark]) .bill.late .bill-due {
    color: #1a0806;
  }
  .bill.late .bill-due small {
    color: inherit;
    opacity: 0.85;
  }
  .bill-tx {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .bill-tx b {
    font-weight: 600;
    line-height: 1.25;
    overflow-wrap: anywhere;
  }
  .bill-tx small {
    font-size: 13.5px;
    color: var(--rv-muted);
    line-height: 1.35;
  }
  .bill.late .bill-tx small {
    color: var(--rv-late);
  }
  .bill-val {
    font-family: var(--rv-display);
    font-weight: 600;
    font-size: 15px;
    color: var(--rv-text);
    font-variant-numeric: tabular-nums;
  }
  .bill.paid .bill-tx b,
  .bill.paid .bill-val {
    color: var(--rv-muted);
    text-decoration: line-through;
    text-decoration-color: var(--rv-faint);
  }
  .bill .dose-btn {
    min-width: 76px;
  }
  .bill .dose-done {
    margin: 0 18px;
  }
  .panel-foot.plain {
    margin-top: 4px;
  }
  /* Avisos do GerencIA: as linhas das contas, com o ícone no lugar do dia (um card à parte: .panel.bills é só o das contas) */
  .panel.gavisos,
  .panel.diarista,
  .panel.vacinas,
  .panel.medidas,
  .panel.documentos,
  .panel.preparos,
  .panel.contagem,
  .panel.noites {
    padding: 0 0 4px;
    overflow: hidden;
  }
  /* A noite, uma linha por pessoa, com a letra dela no lugar do ícone */
  .panel.noites .bill {
    width: calc(100% - 16px);
    text-align: left;
  }
  /* Os Remédios acabando, no cartão dos remédios: os botões ao lado do nome quando cabem; sem lugar (o celular, meia tela no computador), numa linha
     só deles, na largura do cartão */
  .bill.acaba {
    flex-wrap: wrap;
    row-gap: 1px;
    padding-bottom: 6px;
  }
  .bill.acaba > .bill-main {
    flex: 999 1 240px;
  }
  .acaba-bts {
    display: grid;
    flex: 1 1 308px;
    grid-auto-columns: minmax(0, 1fr);
    grid-auto-flow: column;
    gap: 8px;
  }
  .acaba-bts:has(> :only-child) {
    flex-basis: 150px;
  }
  .bill .acaba-bts > .dose-btn {
    min-width: 0;
  }
  .na-lista.on {
    background: var(--rv-accent);
    border-color: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  .opt-rows .num-input {
    flex: none;
    min-height: 50px;
  }
  /* O dia da diarista: os dois botões na largura do cartão, lado a lado quando cabem; as opções como as da noite */
  .di-acoes {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr));
    margin: 12px 16px 14px;
  }
  .empty-line.di-frase {
    margin: 8px 16px 0;
  }
  /* As vacinas: no Agora, uma linha por pessoa; na janela, uma por dose, com o círculo de marcar */
  .panel.vacinas .bill,
  .panel.medidas .bill,
  .panel.contagem .bill,
  .panel.documentos .bill {
    width: calc(100% - 16px);
    text-align: left;
  }
  .panel.vacinas .bill > .i,
  .panel.medidas .bill > .i,
  .panel.documentos .bill > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-muted);
  }
  /* O Achar um horário livre: o botão no Horário do evento, e cada horário numa linha que se toca; o Mandar: a mensagem */
  .livre-abre {
    margin-top: 10px;
    width: 100%;
  }
  /* O número do Outro em quilômetros («120.000») */
  .time-row .num-input.km {
    width: 110px;
  }
  .livre-op {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 56px;
    box-sizing: border-box;
    padding: 8px 14px;
    border: 1.5px solid var(--rv-line-strong);
    border-radius: 12px;
    background: none;
    color: var(--rv-text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .livre-op > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .livre-op > .i.sm {
    color: var(--rv-muted);
  }
  .livre-op > span {
    flex: 1;
    min-width: 0;
  }
  .livre-op b {
    display: block;
    font-weight: 600;
    font-size: 15px;
    line-height: 1.3;
  }
  .livre-op small {
    display: block;
    color: var(--rv-muted);
    font-size: 14px;
    line-height: 1.35;
    overflow-wrap: anywhere;
  }
  .livre-lista > .btn {
    width: 100%;
  }
  /* Os remédios da viagem: o Pôr na lista ao lado do remédio quando cabe; sem lugar, numa linha só dele (como o .bill.acaba) */
  .mala-lista .bring-list {
    margin: 0;
  }
  .mala-item {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    column-gap: 12px;
  }
  .mala-item > .bring-row {
    flex: 999 1 240px;
    width: auto;
    min-width: 0;
    padding-left: 0;
    padding-right: 0;
  }
  .mala-item > .bring-row.foi b {
    color: var(--rv-muted);
  }
  .mala-item > .dose-btn {
    flex: 1 1 150px;
    margin-bottom: 8px;
  }
  #mala-fora {
    width: 100%;
  }
  .bring-tx .falta {
    color: var(--rv-late);
  }
  .mandar-texto {
    padding: 12px 14px;
    border: 1px solid var(--rv-line);
    border-radius: 12px;
    background: var(--rv-bg);
    font-size: 15px;
    line-height: 1.45;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  /* Os dias que faltam: a figura, o compromisso e o número; no dia, o confete cai por trás da linha por uns 20 segundos e para (um tablet na parede
     não fica pintando a tela o dia todo) */
  .conta-fig {
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    width: 38px;
    height: 38px;
    border-radius: 11px;
    color: var(--rv-accent-ink);
    background: var(--rv-accent-soft);
  }
  .conta-fig .i {
    width: 20px;
    height: 20px;
  }
  .gav-n.conta-n {
    font-size: 23px;
    color: var(--rv-text);
  }
  .conta-linha.hoje .conta-n,
  .pn-conta.hoje b {
    color: var(--rv-accent-ink);
  }
  .conta-linha.hoje,
  .pn-conta.hoje {
    background-image: radial-gradient(circle, #f2c14e80 2.5px, transparent 3px), radial-gradient(circle, #e8663d80 2.5px, transparent 3px), radial-gradient(circle, #3fa7d680 2.5px, transparent 3px);
    background-size: 74px 60px, 98px 60px, 122px 60px;
    background-position: 10px 0, 44px 20px, 80px 40px;
    background-repeat: repeat;
  }
  @media (prefers-reduced-motion: no-preference) {
    .conta-linha.hoje,
    .pn-conta.hoje {
      animation: confete 7s linear 3;
    }
  }
  @keyframes confete {
    to {
      background-position: 10px 60px, 44px 80px, 80px 100px;
    }
  }
`;
