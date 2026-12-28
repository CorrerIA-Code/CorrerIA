// Os gráficos e o relatório.
import { css } from "../../vendor/lit-all.min.js";

export const chartsStyles = css`
  /* ---------- Gráficos: mesmo padrão do ResolvIA (g-grid, g-panel, g-row) ---------- */
  .g-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    align-items: start;
  }
  @media (min-width: 1000px) {
    .g-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 20px 24px;
      align-items: stretch;
    }
  }
  .g-grid > .g-panel {
    margin: 0;
  }
  .g-panel {
    padding-bottom: 14px;
  }
  /* Os números no fim do cartão Resumo (o do Relatório e o dos Gráficos) a 18 px da borda de baixo, o mesmo respiro dos lados */
  .g-panel > .g-kpis:last-child {
    margin-bottom: 4px;
  }
  /* O Filtros é o cartão do alto das listas (.panel.alto-lista, a linha .agrupar-l); dentro dele, o Calendário a 18 px do Período (os 4 da grade e
     mais 14) e o título dele a 7 px da caixa */
  .g-filtros .field {
    margin: 14px 0 0;
    gap: 7px;
  }
  /* As oito do Período: duas por linha no celular, quatro no computador */
  .per-field > .chip-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  @media (min-width: 700px) {
    .per-field > .chip-row {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
  }
  .g-kpis {
    container-type: inline-size;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
    margin-top: 4px;
  }
  @media (min-width: 640px) {
    .g-kpis {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
  }
  /* Numa tela estreita o número e o anel não cabem em meia largura: um cartão por linha */
  @media (max-width: 357px) {
    .g-kpis {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  /* O ícone e o nome em cima, o número embaixo; o anel à direita num que conta (o kpiCartao) */
  .g-kpi {
    min-width: 0;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--rv-surface-2);
    border: 1px solid var(--rv-line);
    display: grid;
    grid-template-columns: 30px minmax(0, 1fr);
    align-items: center;
    align-content: start;
    column-gap: 10px;
    row-gap: 6px;
  }
  .g-kpi.com-anel {
    grid-template-columns: 30px minmax(0, 1fr) auto;
  }
  .g-kpi-ic {
    grid-column: 1;
    grid-row: 1;
    width: 30px;
    height: 30px;
    border-radius: 9px;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .g-kpi-ic .i {
    width: 18px;
    height: 18px;
  }
  .g-kpi > .g-kpi-t {
    grid-column: 2 / -1;
    grid-row: 1;
    min-width: 0;
    font-size: 14px;
    font-weight: 600;
    line-height: 1.25;
    color: var(--rv-text);
    overflow-wrap: anywhere;
  }
  .g-kpi > b {
    grid-column: 1 / 3;
    grid-row: 2;
    min-width: 0;
    font-family: var(--rv-display);
    font-size: 26px;
    font-weight: 700;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
  }
  /* O número na mesma altura nos quatro, com o anel ao lado ou sem ele */
  .g-kpis:has(.com-anel) .g-kpi > b {
    line-height: 44px;
  }
  /* na linha do número, à direita: o nome fica com a linha de cima inteira (no celular, duas colunas estreitas) */
  .g-kpi > .g-kpi-anel {
    grid-column: 3;
    grid-row: 2;
    display: inline-flex;
  }
  .g-kpi > small {
    grid-column: 1 / -1;
    margin-top: -4px;
    font-size: 13px;
    line-height: 1.3;
    color: var(--rv-muted);
  }
  /* Num cartão estreito «Compromissos» não cabe ao lado do ícone: em todos, o ícone em cima e o nome embaixo dele */
  @container ((min-width: 284px) and (max-width: 336px)) or ((min-width: 560px) and (max-width: 684px)) {
    .g-kpi {
      grid-template-columns: minmax(0, 1fr);
      padding: 12px;
    }
    .g-kpi.com-anel {
      grid-template-columns: minmax(0, 1fr) auto;
    }
    .g-kpi > .g-kpi-t {
      grid-column: 1 / -1;
      grid-row: 2;
    }
    .g-kpi > b {
      grid-column: 1;
      grid-row: 3;
    }
    .g-kpi > .g-kpi-anel {
      grid-column: 2;
      grid-row: 3;
    }
  }
  .g-row {
    display: grid;
    grid-template-columns: 34px minmax(0, 1fr) auto;
    grid-template-rows: auto auto;
    column-gap: 12px;
    row-gap: 7px;
    align-items: center;
    padding: 8px 0;
    color: var(--rv-text);
  }
  .g-tile .i {
    width: 18px;
    height: 18px;
  }
  .g-name {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    column-gap: 8px;
    min-width: 0;
    height: 20px;
    overflow: hidden;
  }
  .g-name b {
    flex: 0 1 auto;
    max-width: 100%;
    min-width: 0;
    font-size: 15px;
    font-weight: 600;
    line-height: 20px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .g-name small {
    flex: none;
    font-size: 13px;
    line-height: 20px;
    color: var(--rv-muted);
    white-space: nowrap;
  }
  /* Cotas das integrações nos Gráficos (padrão .vis-bar do CorrerIA / InventarIA / EconomIA) */
  .vis-bar { list-style: none; margin: 6px 0 4px; padding: 0; display: grid; gap: 12px; }
  .vis-bar li { display: grid; gap: 4px; min-width: 0; }
  .vis-b-l { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; min-width: 0; }
  .vis-b-l > span { overflow-wrap: anywhere; font-size: 15px; font-weight: 600; color: var(--rv-text); }
  .vis-b-l b { flex: none; font-family: var(--rv-display); font-weight: 700; font-size: 18px; line-height: 1.1; font-variant-numeric: tabular-nums; color: var(--rv-text); }
  .vis-bar small { color: var(--rv-muted); font-size: 13.5px; }
  .vis-b-t { position: relative; display: block; height: 10px; border-radius: 5px; background: var(--rv-surface-2); overflow: hidden; }
  .vis-b-t i { display: block; height: 100%; border-radius: 5px; background: var(--rv-accent); }
  .vis-bar li.atrasado .vis-b-l b { color: var(--rv-danger, #FF5A4F); }
  .vis-bar li.atrasado .vis-b-t i { background: var(--rv-danger, #FF5A4F); }
  .g-cols {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 8px;
    align-items: end;
    height: 136px;
    margin-top: 8px;
  }
  .g-col {
    display: grid;
    grid-template-rows: auto 1fr auto;
    align-items: end;
    justify-items: center;
    gap: 6px;
    height: 100%;
  }
  .g-col b {
    font-family: var(--rv-display);
    font-size: 15px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .g-col-track {
    width: 100%;
    max-width: 30px;
    height: 100%;
    border-radius: 8px;
    background: var(--rv-surface-2);
    display: flex;
    align-items: flex-end;
    overflow: hidden;
  }
  .g-col-bar {
    width: 100%;
    border-radius: 8px;
    background: var(--rv-accent);
  }
  .g-col span {
    font-size: 13px;
    color: var(--rv-muted);
    text-transform: uppercase;
  }
  /* A frase de cada gráfico (bom, ruim ou neutro), as colunas do tempo empilhadas por pessoa, o calendário das doses (as semanas em colunas) e os
     meses com as duas barras (rotinas e manutenções; remédios) */
  .g-frase {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin: 2px 0 12px;
    font-size: 15px;
    line-height: 1.4;
  }
  .g-frase .i {
    flex: none;
    width: 18px;
    height: 18px;
    margin-top: 1px;
    color: var(--rv-muted);
  }
  .g-frase.bom .i {
    color: #2e9d6f;
  }
  .g-frase.ruim .i {
    color: #e5484d;
  }
  .g-cols.g-tempo,
  .g-cols.g-meses {
    grid-template-columns: repeat(var(--n), minmax(0, 1fr));
    gap: 4px;
  }
  .g-tempo .g-col span,
  .g-meses .g-col span {
    font-size: 12px;
    text-transform: none;
    white-space: nowrap;
  }
  .g-tempo .g-col b,
  .g-meses .g-col b {
    font-size: 12px;
  }
  .g-col b i {
    font-style: normal;
  }
  /* Num cartão estreito as datas e os meses encostavam um no outro: um sim, um não (o último, sempre), e as porcentagens dos meses só com o número.
     O nome não alarga a coluna dele */
  .g-cols.g-tempo,
  .g-cols.g-meses {
    container-type: inline-size;
  }
  .g-tempo .g-col,
  .g-meses .g-col {
    grid-template-columns: minmax(0, 1fr);
  }
  @container (max-width: 400px) {
    .g-cols.muitas.datas .g-col:nth-last-child(even) > span {
      visibility: hidden;
    }
  }
  @container (max-width: 300px) {
    .g-cols.muitas .g-col:nth-last-child(even) > span {
      visibility: hidden;
    }
    .g-meses .g-col b i {
      display: none;
    }
  }
  .g-col-track.pilha {
    flex-direction: column-reverse;
    align-items: stretch;
  }
  .g-col-track.pilha .g-col-bar {
    border-radius: 0;
    flex: none;
  }
  .g-col-track.duas {
    gap: 2px;
  }
  .g-col-track.duas .g-col-bar {
    width: 50%;
  }
  .g-col-bar.rem,
  .g-legenda i.rem {
    background: #4ed3a6;
  }
  /* As letras dos dias à esquerda e as datas em cima; mais de meio ano, em dois pedaços, um embaixo do outro */
  .g-dosecal {
    display: grid;
    grid-auto-flow: column;
    grid-template-rows: repeat(8, auto);
    grid-template-columns: 14px repeat(var(--sem), minmax(0, 26px));
    gap: 3px;
    align-items: center;
    margin: 4px 0 10px;
  }
  .g-dosecal b,
  .g-dosecal span {
    font-size: 12px;
    font-weight: 500;
    line-height: 1.4;
    color: var(--rv-muted);
    white-space: nowrap;
  }
  .g-dosecal b {
    line-height: 0;
  }
  .g-dosecal span {
    width: 0;
  }
  .g-dosecal span.fim {
    justify-self: end;
    display: flex;
    justify-content: flex-end;
  }
  .g-dosecal.longo b:nth-of-type(even) {
    visibility: hidden;
  }
  .g-dosecal i,
  .g-legenda i {
    display: block;
    aspect-ratio: 1;
    border-radius: 3px;
    background: var(--rv-surface-2);
  }
  .g-dosecal i.fora {
    visibility: hidden;
  }
  .g-dosecal i.sem {
    opacity: 0.35;
  }
  .g-dosecal i.ok,
  .g-legenda i.ok {
    background: #4ed3a6;
  }
  .g-dosecal i.atraso,
  .g-legenda i.atraso {
    background: #ffa23e;
  }
  /* Um traço na esquecida, para quem não separa o vermelho do verde */
  .g-dosecal i.esquecida,
  .g-legenda i.esquecida {
    background: linear-gradient(#fff, #fff) center / 56% 16% no-repeat #ff5a4f;
  }
  .g-legenda.g-dia {
    margin: 0 0 8px;
  }
  .g-legenda {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 14px;
    font-size: 13px;
    color: var(--rv-muted);
  }
  .g-legenda span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .g-legenda i {
    width: 10px;
  }
  .g-legenda i.rot {
    background: var(--rv-accent);
  }
  .g-empty {
    margin: 4px 0 6px;
    color: var(--rv-muted);
    font-size: 15px;
  }
  .g-kpis + .g-empty {
    margin-top: 12px;
  }

  /* ---------- Relatório: as opções como no ResolvIA (o período e o calendário, as chaves em botões com contorno e o Baixar PDF, 280 px cada no
     computador), o cabeçalho dos apps (.rep-cab), os cartões em mosaico no computador (.rep-grade) e a marca da CorrerIA Code no fim ---------- */
  /* O cartão do Filtros e, embaixo, o Baixar PDF: a largura toda no celular, 280 px à direita no computador */
  .rep-tools {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    margin: 0 0 18px;
  }
  .rep-tools > .btn {
    justify-content: center;
    min-width: 0;
    text-decoration: none;
  }
  @media (min-width: 1000px) {
    .rep-tools > .btn {
      justify-self: end;
      width: 280px;
    }
  }
  /* o cabeçalho dos apps: a faixa na cor do app, o ícone, Cronolog**IA** · o que é, o título, o período, a contagem e quando */
  .rep-cab {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 0 0 18px;
    padding: 16px 18px;
    background: var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-left: 6px solid var(--rv-accent);
    border-radius: 22px;
  }
  .rep-cab .app-ic {
    flex: none;
    width: 52px;
    height: 52px;
    color: var(--rv-text);
  }
  .rep-cab-t {
    min-width: 0;
  }
  .rep-app {
    margin: 0;
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.2;
    color: var(--rv-muted);
  }
  .rep-wm {
    font-family: var(--rv-display);
    font-size: 19px;
    font-weight: 700;
    color: var(--rv-text);
  }
  .rep-wm b {
    color: var(--rv-accent-ink);
  }
  .rep-tit {
    margin: 4px 0;
    font-family: var(--rv-display);
    font-size: 30px;
    font-weight: 700;
    line-height: 1.05;
    text-wrap: balance;
  }
  .rep-meta {
    margin: 0;
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  /* a marca da CorrerIA Code, como no Sobre */
  .rep-marca {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 12px;
    margin: 10px 0 6px;
    padding-top: 20px;
    border-top: 1px solid var(--rv-line);
  }
  .rep-raio {
    display: grid;
    place-items: center;
    flex: none;
    width: 34px;
    height: 34px;
    border-radius: 11px;
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    transform: rotate(-8deg);
  }
  .rep-raio .i {
    width: 19px;
    height: 19px;
  }
  .rep-marca-nome {
    display: block;
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 700;
    line-height: 1;
  }
  .rep-marca-nome i {
    font-style: normal;
    color: var(--rv-accent-ink);
  }
  .rep-marca small {
    display: block;
    margin-top: 4px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--rv-muted);
  }
  .rep-list {
    list-style: none;
    margin: 4px 0 0;
    padding: 0;
    display: grid;
  }
  .rep-list li {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 0;
    border-top: 1px solid var(--rv-line);
    font-size: 15px;
  }
  .rep-list li:first-child {
    border-top: 0;
  }
  .rep-main {
    display: grid;
    gap: 2px;
    min-width: 0;
  }
  .rep-main b {
    font-weight: 600;
  }
  .rep-main small {
    font-size: 13.5px;
    color: var(--rv-muted);
  }
  .rep-right {
    flex: none;
    font-family: var(--rv-display);
    font-size: 16px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
`;
