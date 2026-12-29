// As opções da pontuação, os combinados e as tarefas trazidas do ResolvIA.
import { css } from "../../vendor/lit-all.min.js";

export const scoreSettingsStyles = css`
  /* ---------- tarefas com prazo (ResolvIA) ---------- */
  .panel.todos {
    padding: 0 0 4px;
  }
  .panel.todos.alert {
    border-color: var(--rv-late);
  }
  .chores-head small.late {
    color: var(--rv-late);
    font-weight: 600;
  }
  .chk.sq {
    border-radius: 9px;
  }
  /* a day's list: the events, then "Rotinas, tarefas e lembretes" */
  .day-sep {
    margin: 10px 0 2px;
    padding-top: 12px;
    border-top: 1px dashed var(--rv-line);
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
    color: var(--rv-text-2);
  }
  .day-sep.first {
    margin-top: 2px;
    padding-top: 4px;
    border-top: 0;
  }
  /* Tarefas do ResolvIA › whose the list is, as chosen in the ResolvIA (2.42.0+): only shown */
  .owner-of {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    margin-top: 6px;
    padding: 2px 10px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .owner-of .i {
    width: 14px;
    height: 14px;
  }
  /* Tarefas do ResolvIA › De quem é (Todos, or one person): embaixo da linha da lista, na largura dela */
  .row:has(> .owner-pick) {
    flex-wrap: wrap;
  }
  .owner-pick {
    flex: 0 0 100%;
    display: grid;
    gap: 8px;
  }
  .owner-pick .op-l {
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
    color: var(--rv-text-2);
  }
  /* Trazer do ResolvIA: review of the tasks of a list */
  .bring-list {
    display: grid;
    gap: 2px;
    margin: 4px 0 6px;
  }
  .bring-row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 6px;
    border-radius: 12px;
    text-align: left;
    width: 100%;
  }
  .bring-row .chk {
    flex: none;
    pointer-events: none;
  }
  .bring-row.off .bring-tx {
    opacity: 0.55;
  }
  .bring-tx {
    display: grid;
    gap: 2px;
    min-width: 0;
  }
  .bring-tx b {
    font-weight: 600;
    color: var(--rv-text);
    overflow-wrap: anywhere;
  }
  .bring-tx small {
    font-size: 13px;
    color: var(--rv-muted);
    line-height: 1.4;
  }
  .bring-all {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 8px;
  }
  .bring-lists .row {
    width: 100%;
    text-align: left;
  }
  .chore.todo.late .chore-tx small,
  .chore-tx small.late {
    color: var(--rv-late-ink);
  }
  .chore.todo.late {
    background: var(--rv-late-soft);
    margin: 2px 8px;
    padding: 4px 8px;
    border-radius: 14px;
  }
  .row.switch-row.off .label {
    color: var(--rv-muted);
  }

  /* ---------- Mais › Configurações: tabs at the top ---------- */
  .more-tabs {
    position: sticky;
    top: 0;
    z-index: 4;
    margin: 0 0 14px;
    box-shadow: 0 0 0 6px var(--rv-bg);
  }
  .seg.compact.more-tabs button {
    flex: 1 0 auto;
    padding-left: 6px;
    padding-right: 6px;
    white-space: nowrap;
  }
  /* phones: smaller, so the five fit */
  @media (max-width: 440px) {
    .seg.compact.more-tabs {
      gap: 4px;
    }
    .seg.compact.more-tabs button {
      font-size: 13px;
      padding-left: 4px;
      padding-right: 4px;
    }
  }
  /* 320 px: the five (with Recompensas, 1.55.0) still fit */
  @media (max-width: 360px) {
    .seg.compact.more-tabs button {
      font-size: 12px;
      padding-left: 1px;
      padding-right: 1px;
      letter-spacing: -0.1px;
    }
  }
  /* the icons only where there is room for them */
  @media (max-width: 600px) {
    .more-tabs .i {
      display: none;
    }
  }

  .sub-overline {
    margin: 16px 0 2px;
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
    color: var(--rv-text-2);
  }

  /* ---------- Recompensas: deméritos ---------- */
  .pts.neg,
  :host([dark]) .pts.neg {
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
  }
  :host([dark]) .btn-pts {
    color: #4a3200;
  }
  .neg-text {
    color: var(--rv-late);
  }
  .dm-lead {
    margin: 0;
    padding: 0 16px 4px;
    font-size: 13px;
    color: var(--rv-muted);
  }
  .demerit {
    padding: 10px 16px 12px;
    border-top: 1px solid var(--rv-line);
  }
  /* Mais › Recompensas › Lembrete diário */
  .remind-seg button {
    gap: 6px;
  }
  .remind-seg .i {
    width: 16px;
    height: 16px;
  }
  /* the exact time, then the line of who gets it and Testar no meu celular */
  .remind-row {
    display: grid;
    grid-template-columns: 1fr;
    gap: 8px;
    margin-top: 10px;
  }
  .remind-row .pickf.remind-time {
    width: 100%;
  }
  /* Quem recebe (and Quem cuida): a button for each person, the same size, side by side; who has no phone says so */
  .flabel.quem-l {
    display: block;
    margin-top: 14px;
  }
  /* Toda escolha de pessoas (o Quem participa, o Quem faz, o De quem, o Quem fez) é uma grade de dois por linha, na largura do campo, como o Quem
     recebe dos outros apps */
  .chip-row.quem,
  .chip-row.care-pick,
  .chip-row:has(> .pick.person) {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .chip-row > .pick.person {
    justify-content: center;
    min-width: 0;
  }
  .chip-row > .pick.quem-p {
    flex-wrap: wrap;
    gap: 0 7px;
    min-width: 0;
  }
  .pick.quem-p b {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 600;
  }
  .pick.quem-p small {
    width: 100%;
    color: var(--rv-muted);
    font-size: 13px;
    line-height: 1.2;
    white-space: nowrap;
  }
  .pick.quem-p.on small {
    color: inherit;
    opacity: 0.8;
  }
  .pick.quem-p .i {
    width: 17px;
    height: 17px;
    flex: none;
  }
  /* Testar no meu celular: the whole width, at the bottom (the same in all the apps) */
  #avisos .aviso-test,
  .field > .aviso-test {
    display: flex;
    width: 100%;
    min-height: 50px;
    margin: 4px 0 2px;
  }
  .remind-field .remind-test {
    display: flex;
    width: 100%;
    margin: 12px 0 0;
    min-height: 50px;
  }
  /* Modo férias: the deméritos rest */
  .dm-lead.dm-away {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0 16px 14px;
    font-size: 15px;
  }
  .dm-lead.dm-away .i {
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .dm-lead + .demerit {
    border-top: 0;
  }
  .dm-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
  }
  .dm-tx {
    flex: 1 1 140px;
    min-width: 0;
    display: flex;
    flex-direction: column;
    text-align: left;
  }
  .dm-tx b {
    font-weight: 600;
    line-height: 1.25;
  }
  .dm-tx small {
    font-size: 13px;
    color: var(--rv-muted);
  }
  .dm-ideas {
    padding: 2px 16px 8px;
  }
  .demerit.dm-edit {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    text-align: left;
    color: inherit;
  }
  /* O nome de cada demérito da lista com o peso normal (o Deméritos do Agora continua com o nome em destaque) */
  .dm-edit .dm-nome {
    font-weight: 400;
    line-height: 1.3;
  }
  .demerit.dm-edit > .i {
    flex: none;
    color: var(--rv-muted);
  }
  /* No computador, as linhas dos Deméritos e do Valem pontos em duas colunas, na ordem (da esquerda para a direita), cada cartão na largura toda; a
     linha fina em pé entre as colunas vai no da esquerda, também no último sozinho na linha, e não num item sozinho na lista (o ResolvIA 2.115.0); o
     título e o resto na largura toda */
  @media (min-width: 1000px) {
    .panel.demerits-set,
    .panel.valem-pontos {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      align-content: start;
    }
    .panel.demerits-set > :not(.dm-edit),
    .panel.valem-pontos > :not(.vp-row) {
      grid-column: 1 / -1;
    }
    .panel.demerits-set > .dm-edit:nth-child(odd of .dm-edit),
    .panel.valem-pontos > .vp-row:nth-child(odd of .vp-row) {
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    .panel.valem-pontos > .vp-row:nth-child(odd of .vp-row) {
      padding-right: 14px;
    }
    .panel.valem-pontos > .vp-row:nth-child(even of .vp-row) {
      padding-left: 14px;
    }
    .panel.demerits-set > .dm-edit:nth-child(1 of .dm-edit):nth-last-child(1 of .dm-edit),
    .panel.valem-pontos > .vp-row:nth-child(1 of .vp-row):nth-last-child(1 of .vp-row) {
      box-shadow: none;
    }
    /* As pessoas em duas colunas, na ordem, com a linha em pé entre elas; o aviso e o botão embaixo, na largura toda */
    #pessoas > .people-field {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 0;
      /* O vão de 8 px do .field entre as linhas da grade cortava a linha em pé */
      row-gap: 0;
      align-content: start;
    }
    #pessoas > .people-field > :not(.person-row) {
      grid-column: 1 / -1;
    }
    #pessoas > .people-field > .person-row:nth-child(odd of .person-row) {
      padding-right: 14px;
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    #pessoas > .people-field > .person-row:nth-child(even of .person-row) {
      padding-left: 14px;
    }
    #pessoas > .people-field > .person-row:nth-child(2 of .person-row) {
      border-top: 0;
    }
    #pessoas > .people-field > .person-row:nth-child(1 of .person-row):nth-last-child(1 of .person-row) {
      box-shadow: none;
    }
  }
  /* No computador, as linhas em duas colunas, na ordem (da esquerda para a direita), com a linha fina em pé no da esquerda; o resto (o título, as
     partes, o Concluídas, os botões, a seção dos pausados) na largura toda. Nas Rotinas futuras, cada dia é uma .future-lista (o dia em cima, na
     largura toda) */
  @media (min-width: 1000px) {
    /* As Mais puladas e as Esquecidas, cada uma na largura toda, uma embaixo da outra, e as rotinas delas em duas colunas, como as seções de cima (o
       .g-duas do GerencIA 1.165.1): o Fazer hoje e o Mudar a repetição embaixo de cada uma; com um número ímpar, a última fica sozinha à esquerda e
       a linha em pé vai até embaixo */
    .panel.cat-sec.esq-card > .esq-linha {
      grid-column: auto;
      min-width: 0;
    }
    .panel.cat-sec.esq-card > .esq-linha:nth-child(odd of .esq-linha) {
      padding-right: 12px;
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    .panel.cat-sec.esq-card > .esq-linha:nth-child(even of .esq-linha) {
      padding-left: 12px;
    }
    .panel.cat-sec.esq-card > .esq-linha:nth-child(2 of .esq-linha) {
      border-top: 0;
    }
    .panel.chores.score-today,
    .panel.chores.score-future .future-lista,
    .panel.cat-sec {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 0;
      align-content: start;
    }
    .panel.chores.score-today > :not(.chore),
    .panel.cat-sec > :not(.cat-linha) {
      grid-column: 1 / -1;
    }
    .panel.chores.score-today > .chore:not(.done):nth-child(odd of .chore:not(.done)),
    .panel.chores.score-today > .chore.done:nth-child(odd of .chore.done),
    .panel.chores.score-future .future-lista > .chore:nth-child(odd of .chore),
    .panel.cat-sec > .cat-linha:nth-child(odd of .cat-linha) {
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    .panel.cat-sec > .cat-linha:nth-child(odd of .cat-linha) {
      padding-right: 12px;
    }
    .panel.cat-sec > .cat-linha:nth-child(even of .cat-linha) {
      padding-left: 12px;
    }
    /* a primeira linha das duas colunas sem a linha deitada em cima (a do título já separa) */
    .panel.cat-sec > .cat-linha:nth-child(2 of .cat-linha) {
      border-top: 0;
    }
    /* Os deméritos em duas colunas, na ordem, com a linha em pé entre elas; o título e a frase de cima na largura toda */
    .panel.chores.demerits {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      column-gap: 0;
      align-content: start;
    }
    .panel.chores.demerits > :not(.demerit) {
      grid-column: 1 / -1;
    }
    .panel.chores.demerits > .demerit:nth-child(odd of .demerit) {
      box-shadow: inset -1px 0 0 var(--rv-line);
    }
    .panel.chores.demerits > .demerit:nth-child(1 of .demerit):nth-last-child(1 of .demerit) {
      box-shadow: none;
    }
    .panel.chores.demerits > .demerit:nth-child(2 of .demerit) {
      border-top: 0;
    }
  }
  /* Recompensas › Rotinas futuras (um cartão dele; antes, o Próximas rotinas do Para pontuar hoje); o mesmo recuo das linhas, também no computador */
  .future-note {
    margin: 0;
    padding: 2px 18px 6px;
    font-size: 13px;
    line-height: 1.45;
    color: var(--rv-muted);
  }
  /* O dia em que vencem, por cima das rotinas dele (o ícone na cor do app, como os dias do Extrato) */
  .future-dia {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 10px 0 0;
    padding: 4px 18px;
    font-size: 14px;
    font-weight: 600;
    color: var(--rv-text);
  }
  .future-dia .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent);
  }
  /* A linha fina (o::after, junto do Extrato) entre o dia e quantas */
  .future-dia small {
    order: 2;
    font-size: 13px;
    font-weight: 400;
    color: var(--rv-muted);
  }
`;
