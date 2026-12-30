// As janelas: os campos, os botões, a IA, os avisos e o que veio de fora.
import { css } from "../../vendor/lit-all.min.js";

export const windowsStyles = css`
  /* 1.139.0 (PADROES.md, «O alto das listas»): o Agrupar por num cartão só, o .panel, com o que abre dentro dele */
  .panel.upper-list {
    padding: 4px 14px;
    margin: 0 0 14px;
  }
  /* 1.139.0 (PADROES.md, «Mudar a ordem é arrastar e soltar»): a Ordem dos cartões pela alça */
  .nc-row .grip {
    cursor: grab;
    touch-action: none;
  }
  .grouping-l > .lbl-ic {
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .grouping-l > .arrow {
    width: 18px;
    height: 18px;
    margin-left: auto;
    color: var(--rv-muted);
    transition: transform 0.2s;
  }
  .grouping-l > .grouping-val {
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--rv-muted);
    font-weight: 500;
  }
  .seg.grouping-seg button {
    min-width: 0;
  }
  .foot b {
    font-family: var(--rv-display);
    font-size: 19px;
    color: var(--rv-muted);
    letter-spacing: 0.3px;
    font-weight: 600;
  }
  .tab .i {
    width: 23px;
    height: 23px;
  }
  .sheet {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 21;
    max-width: 640px;
    margin: 0 auto;
    max-height: 90%;
    overflow-y: auto;
    overscroll-behavior: contain;
    background: var(--rv-surface);
    border-radius: 28px 28px 0 0;
    --footer-bottom: calc(22px + env(safe-area-inset-bottom, 0px)); /* O de baixo da janela, o mesmo no pé preso */
    padding: 10px 20px var(--footer-bottom);
    scroll-padding-top: 76px;
    scroll-padding-bottom: 96px; /* o pé preso */
    box-shadow: var(--rv-shadow);
    animation: rv-up 0.3s cubic-bezier(0.2, 0.9, 0.25, 1) both;
  }
  .field textarea,
  .field input[type="text"],
  .field input[type="password"] {
    width: 100%;
    border: 1.5px solid var(--rv-field-line);
    background: var(--rv-bg);
    border-radius: var(--rv-r-ctl);
    padding: 12px 14px;
    font-size: 16px;
    outline: 0;
    resize: none;
    line-height: 1.4;
  }
  /* o campo logo depois do estado da IA (Falar e IA): 14 px abaixo do estado, 18 px entre um campo e outro */
  .ai-state ~ .field {
    margin: 18px 0 0;
  }
  .ai-state + .field {
    margin: 14px 0 0;
  }
  /* Os Avisos de tempestade embaixo da dica (sem a previsão no Home Assistant) */
  #tempo > .field-hint + .field {
    margin: 18px 0 0;
  }
  /* Novos eventos: a caixa da agenda logo abaixo do título do cartão */
  #novos-eventos > .field {
    margin: 4px 0 14px;
  }
  /* o prêmio: o campo depois do O mesmo para todos / Um para cada pessoa */
  .seg.kind-prize + .field {
    margin-top: 14px;
  }
  /* o Prazo da tarefa: o Sem prazo e o aviso colados no campo de data */
  .chip-row.with-prev {
    margin: -8px 0 18px;
  }
  .field-hint.deadline-tip {
    margin: -6px 0 18px;
  }

  /* O campo de número (Pontos › Outro) com a medida do campo de texto, só mais estreito */
  .field input.num {
    width: 84px;
    text-align: center;
  }
  .field textarea:focus,
  .field input:focus {
    border-color: var(--rv-accent);
  }
  /* O campo que o Salvar recusa vazio (o título, o valor de uma conta) tem a borda na cor do app, com a mesma espessura; recusado (aria-invalid), a
     borda vermelha, a do Apagar, até a pessoa escrever. O valor tem a borda no .money */
  .field textarea[aria-required="true"],
  .field input[aria-required="true"],
  .money:has(> input[aria-required="true"]) {
    border-color: color-mix(in srgb, var(--rv-accent) 55%, var(--rv-field-line));
  }
  .field textarea[aria-required="true"]:focus,
  .field input[aria-required="true"]:focus,
  .money:has(> input[aria-required="true"]:focus) {
    border-color: var(--rv-accent);
  }
  .field textarea[aria-invalid="true"],
  .field input[aria-invalid="true"],
  .field textarea[aria-invalid="true"]:focus,
  .field input[aria-invalid="true"]:focus,
  .money:has(> input[aria-invalid="true"]),
  .money:has(> input[aria-invalid="true"]:focus) {
    border-color: var(--rv-late);
  }
  .field .time-row input {
    width: auto;
    padding: 9px 12px;
    font-size: 16px;
  }
  /* O campo de número na linha (A cada, Volta, Por N dias) com o padding do campo de texto */
  .field .time-row input.num-input,
  .field .time-row input.num {
    padding: 12px 14px;
  }
  /* from and until: the two times share the width */
  .field .time-row .pickf.t {
    flex: 1;
  }
  /* depois de uma nota, de uma dica ou de uma lista (as manutenções, a Ordem dos cartões), os mesmos 18 px de depois de um campo */
  .sheet > :is(.sheet-note, .field-hint, .maint-list, .now-cards) + .sheet-actions {
    margin-top: 18px;
  }
  /* 1.191.0 (a ficha no painel do CorrerIA, ao lado da Conversa): os botões com nome do pé do mesmo tamanho (o Duplicar e
     o Editar), também numa janela estreita (o nome que não cabe, o no-clipping.js quebra); a lixeira sozinha, quadrada, à
     esquerda */
  .sheet-actions > .btn:not(.danger) {
    min-width: 0;
  }
  /* a borda do Duplicar (contorno) também no Editar, transparente: sem ela, o Editar ficava 3 px mais estreito */
  .sheet-actions > .btn.primary {
    border: 1.5px solid transparent;
  }
  .sheet-actions > .btn.trash {
    width: 50px;
    padding: 0;
  }
  .btn {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    min-height: 50px; /* o PADROES.md: uma altura só, 50 px */
    border-radius: var(--rv-r-ctl);
    font-weight: 500;
    font-size: 15px;
    padding: 0 18px;
    text-decoration: none; /* O que baixa um arquivo é um link (o Baixar .ics) */
    transition: transform 0.12s;
  }
  /* PADROES.md: a ação principal em verde, as escolhas na cor do app */
  .btn.primary {
    background: var(--action, #1a7f37);
    color: #fff;
    font-weight: 600;
  }
  /* o Abrir tudo e o Fechar tudo da janela no cabeçalho, antes do X; numa tela estreita, só o ícone */
  .sheet-head > .fold-all-button.dt-header,
  .ev-head > .fold-all-button.dt-header {
    flex: none;
    margin-left: auto;
  }
  @media (max-width: 420px) {
    .sheet-head > .fold-all-button.dt-header .dt-l,
    .ev-head > .fold-all-button.dt-header .dt-l {
      display: none;
    }
    /* O ícone sozinho tem 22 px; a área do toque, 44, sem chegar no X (10 px à direita) e sem mudar o lugar dele: em cima, embaixo e à direita, o
       respiro com a margem que o devolve; à esquerda, a caixa invisível */
    .sheet-head > .fold-all-button.dt-header,
    .ev-head > .fold-all-button.dt-header {
      position: relative;
      min-height: 44px;
      margin-block: -2px;
      padding-right: 10px;
      margin-right: -8px;
    }
    .sheet-head > .fold-all-button.dt-header::before,
    .ev-head > .fold-all-button.dt-header::before {
      content: "";
      position: absolute;
      inset: 0 0 0 -14px;
    }
  }
  /* PADROES.md: o Nova <coisa> e o Adicionar <coisa> das telas em laranja, #c83c0a, fora da paleta */
  .btn.new-button {
    background: var(--new, #c83c0a);
    border-color: transparent;
    color: #fff;
    font-weight: 600;
  }
  .btn > .i {
    width: 18px;
    height: 18px;
    flex: none;
  }
  .btn.outline {
    border: 1.5px solid var(--rv-line-strong);
  }
  a.btn.outline {
    color: var(--rv-text); /* O que abre outro app é um link: na cor dos outros botões */
  }
  /* PADROES.md: Apagar sempre em vermelho, o contorno e o texto */
  .btn.danger {
    flex: none;
    color: var(--rv-late);
    border: 1.5px solid color-mix(in srgb, var(--rv-late) 55%, transparent);
  }
  /* PADROES.md: botões lado a lado têm o mesmo tamanho; na confirmação, metade para cada um */
  .confirm-text + .sheet-actions > .btn {
    flex: 1 1 0;
    min-width: 0;
    padding-inline: 10px; /* em 320 px, mais lugar para o nome */
  }
  /* O botão da janela do calendário (Abrir na tela padrão do HA); era .menu-row e passava por cima do Mais */
  .ha-row {
    display: flex;
    align-items: center;
    gap: 14px;
    width: 100%;
    padding: 13px 4px;
    font-size: 16px;
    font-weight: 500;
    text-align: left;
    border-top: 1px solid var(--rv-line);
  }
  .ha-row:first-of-type {
    border-top: 0;
  }
  .ha-row .i {
    color: var(--rv-muted);
  }
  /* O campo Opções da janela do calendário, os itens no quadro recuado (como o Personalizar do ResolvIA) */
  .sheet .opt-rows {
    margin-left: 26px;
    padding: 2px 12px;
    border: 1px solid var(--rv-line);
    border-radius: var(--rv-r-ctl);
    background: var(--rv-surface-2);
  }
  .sheet .opt-rows > .row {
    padding: 10px 0;
    border: 0;
  }
  /* dois botões na mesma linha das opções: embaixo da frase, dividindo a largura */
  .sheet .opt-rows > .row.two-buttons {
    flex-wrap: wrap;
  }
  .sheet .opt-rows > .two-buttons > .grow {
    flex-basis: 100%;
  }
  .sheet .opt-rows > .two-buttons > .btn {
    flex: 1 1 0;
    padding-inline: 8px;
  }
  .sheet .opt-rows > .row .label {
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  .sheet .opt-rows > .ha-row {
    padding: 12px 0;
    gap: 10px;
    font-size: 14px;
    color: var(--rv-text-2);
    border-top: 1px solid var(--rv-line);
  }
  .sheet .opt-rows > .ha-row .i {
    width: 18px;
    height: 18px;
    color: var(--rv-accent);
  }
  .ha-row.danger,
  .ha-row.danger .i {
    color: var(--rv-late);
  }
  .ha-row .sub {
    margin-left: auto;
    color: var(--rv-muted);
    font-weight: 400;
    font-size: 14px;
  }
  .preview-tile {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 14px;
    border-radius: 18px;
    background: var(--rv-bg);
    margin-bottom: 18px;
  }
  .preview-tile .lc-title {
    font-size: 17px;
  }
  /* Novo › Evento: Colar mensagem / Escolher fotos / Digitalizar com IA, dashed tiles like the InventarIA and the ResolvIA */
  .imp-field {
    margin-bottom: 18px; /* Depois do nome, com os 18 dos outros campos */
  }
  .imp-tiles {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    place-items: stretch; /* todos com a altura do maior, também em 320 px */
    gap: 10px;
  }
  /* with Falar: four, lower */
  .imp-tiles:has(> :nth-child(4)) {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
  }
  /* Só duas (a caderneta de vacinas), na largura toda */
  .imp-tiles:has(> :nth-child(2):last-child) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .imp-tiles:has(> :nth-child(2):last-child) .imp-tile {
    aspect-ratio: auto;
    min-height: 92px;
  }
  .imp-tiles:has(> :nth-child(4)) .imp-tile {
    aspect-ratio: auto;
    min-height: 92px;
    padding: 8px 4px;
    font-size: 13px;
  }
  /* Digitalizar without camera (http): says so on the tile */
  .imp-tile.no-cam {
    border-style: dotted;
    color: var(--rv-muted);
  }
  .imp-tile.no-cam small {
    font-size: 12px;
    font-weight: 600;
    color: var(--rv-late, var(--rv-muted));
  }
  .imp-tile {
    aspect-ratio: 1;
    border-radius: 12px;
    border: 1.5px dashed var(--rv-line-strong);
    background: transparent;
    color: var(--rv-text);
    display: grid;
    place-items: center;
    align-content: center;
    gap: 8px;
    padding: 8px;
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
    text-align: center;
    text-wrap: balance;
  }
  .imp-tile .i {
    width: 22px;
    height: 22px;
    color: var(--rv-text-2);
  }
  .imp-tile:focus-visible {
    border-color: var(--rv-text-2);
    background: var(--rv-surface-2);
  }
  .imp-tile[disabled] {
    opacity: 0.45;
  }
  .ai-box .i {
    flex: none;
    width: 18px;
    height: 18px;
    margin-top: 1px;
    color: var(--rv-warn, #b45309);
  }
  .notice-detail {
    background: color-mix(in srgb, var(--rv-warn, #b45309) 12%, var(--rv-surface));
    border: 1px solid color-mix(in srgb, var(--rv-warn, #b45309) 32%, transparent);
    border-radius: 12px;
    overflow: hidden;
  }
  .notice-detail > summary {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 11px 13px;
    cursor: pointer;
    list-style: none;
    font-size: 14px;
    font-weight: 650;
    color: var(--rv-warn, #b45309);
    -webkit-tap-highlight-color: transparent;
  }
  .notice-detail > summary::-webkit-details-marker { display: none; }
  .notice-detail > summary .av-t { flex: 1 1 auto; min-width: 0; }
  .notice-detail > summary .av-ch { width: 16px; height: 16px; flex: none; transition: transform .15s; }
  .notice-detail[open] > summary .av-ch { transform: rotate(180deg); }
  /* O aviso do INMET no alto do Agora: o que é e até quando à vista; o texto, aberto */
  .notice-detail .av-t small {
    display: block;
    font-size: 14px;
    font-weight: 500;
    line-height: 1.35;
    color: var(--rv-text-2);
  }
  .notice-detail .av-body {
    padding: 0 13px 13px 39px;
    font-size: 14px;
    line-height: 1.45;
    color: var(--rv-text-2);
  }
  .notice-detail .av-body p { margin: 0 0 8px; }
  .time-notice { margin-bottom: 18px; }
  .time-notice > summary > .i:first-child {
    width: 18px;
    height: 18px;
    flex: none;
  }
  .time-notice.serious {
    --rv-warn: var(--rv-late);
  }
  .imp-ic .i {
    width: 21px;
    height: 21px;
  }
  .imp-tx b {
    font-size: 16px;
    font-weight: 600;
  }
  .imp-error {
    display: flex;
    gap: 9px;
    align-items: flex-start;
    padding: 11px 13px;
    border-radius: 13px;
    background: var(--rv-late-soft);
    color: var(--rv-late-ink);
    font-size: 13px;
    line-height: 1.45;
    margin-bottom: 14px;
  }
  .imp-error .i {
    width: 17px;
    height: 17px;
    margin-top: 1px;
    flex: none;
  }
  .imp-error.soft .i {
    color: var(--rv-accent-ink);
  }
  .spin .i {
    width: 34px;
    height: 34px;
  }
  .icon-btn.mini .i {
    width: 18px;
    height: 18px;
  }
  .sheet-head .back {
    width: 40px;
    height: 40px;
    margin-left: -10px;
    margin-right: -6px;
    color: var(--rv-text);
  }
  .brand {
    font-family: var(--rv-display);
    font-size: 21px;
    font-weight: 600;
    letter-spacing: 0;
    text-transform: none;
    color: var(--rv-text);
  }
  .brand span {
    color: var(--rv-accent-ink);
  }
  .cam-done {
    justify-self: end;
    padding: 12px 16px;
    border-radius: 14px;
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    font-weight: 600;
    font-size: 15px;
  }
  .more-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin: -6px 0 18px;
  }
  :host([dark]) .toast button {
    color: var(--rv-accent-ink-light);
  }
`;
