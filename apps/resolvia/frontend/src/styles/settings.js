// Configurações, os avisos, as fotos e os anexos, a aba Dados e a lateral.
import { css } from "../../vendor/lit-all.min.js";

export const settingsStyles = css`
  .toast button {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--rv-accent);
    font-weight: 600;
    padding: 6px 8px;
    border-radius: 8px;
  }
  :host([dark]) .toast button {
    color: var(--rv-accent-ink-light);
  }
  .toast button .i,
  .cam-done .i {
    width: 18px;
    height: 18px;
  }
  /* 2.126.0 (o Adicionar do CorrerIA, ?novo=item&janela=1): a página é a janela (o CorrerIA põe a moldura): na página toda,
     com o fundo do cartão, sem a sombra escura atrás */
  .root.window .scrim {
    display: none;
  }
  .root.window .sheet,
  .root.window .window-empty {
    position: fixed;
    inset: 0;
    max-width: none;
    max-height: none;
    height: auto;
    margin: 0;
    overflow-y: auto;
    background: var(--rv-surface);
    border-radius: 0;
    box-shadow: none;
    animation: none;
    --footer-bottom: calc(22px + env(safe-area-inset-bottom, 0px));
    padding: 10px 20px var(--footer-bottom);
  }
  /* A janela é a página toda: o aviso, no alto, em qualquer largura */
  .root.window .toast,
  .root.window .toast.has-sheet {
    left: 50%;
    top: calc(16px + env(safe-area-inset-top, 0px));
    bottom: auto;
  }

  @media (min-width: 700px) {    .hero {
      margin-left: 10px;
      margin-right: 10px;
    }
  }
  .shortcut .steps b {
    color: var(--rv-text);
    font-weight: 600;
  }
  .shortcut .field {
    margin-bottom: 12px; /* O Copiar a 18 px da borda, como no resto */
  }
  .copy-row input[type="text"] {
    min-width: 0;
    font-family: ui-monospace, monospace;
    font-size: 14px;
  }
  .ai-state {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--rv-surface-2);
  }
  .ai-state .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-top: 6px;
    flex: none;
    background: var(--rv-faint);
  }
  .ai-state.warn .dot {
    background: #e8a317;
    box-shadow: 0 0 0 3px rgba(232, 163, 23, 0.2);
  }
  .ai-state.bad .dot {
    background: var(--rv-late);
    box-shadow: 0 0 0 3px var(--rv-late-soft);
  }
  .ai-state span {
    display: block;
    font-size: 14px;
    color: var(--rv-muted);
    line-height: 1.45;
  }
  .select {
    width: 100%;
    font: inherit;
    font-size: 16px;
    color: var(--rv-text);
    background-color: var(--rv-bg);
    border: 1.5px solid var(--rv-field-line);
    border-radius: var(--rv-r-ctl);
    padding: 12px 40px 12px 14px;
    appearance: none;
    -webkit-appearance: none;
    /* a long name ends in "…" before the arrow (the whole name is in the sheet) */
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    background-image: var(--rv-sel-arrow);
    background-position: right 14px center;
    background-size: 18px;
    background-repeat: no-repeat;
  }
  /* Verificar de novo (IA, Falar, InventarIA): the width of the card on the phone, like the buttons of Dados */
  .ai-actions:not(.start-acts) .btn {
    flex: 1 1 100%;
    width: 100%;
    min-height: 50px;
  }
  /* No computador, o botão numa linha embaixo do texto, à direita, com 280 px */
  @media (min-width: 1000px) {
    .ai-actions:not(.start-acts) {
      justify-content: flex-end;
    }
    .ai-actions:not(.start-acts) .btn {
      flex: none;
      width: 280px;
      max-width: 100%; /* Com 1000 px, o cartão de meia largura é mais estreito, e o botão saía do quadro */
    }
  }
  .btn.sm {
    flex: none;
    min-height: 40px;
    font-size: 14px;
    padding: 0 14px;
    border-radius: 12px;
    gap: 6px;
    text-decoration: none;
    color: var(--rv-text);
  }
  .opts .ot span {
    display: block;
    margin-top: 2px;
    font-size: 14px;
    line-height: 1.4;
    color: var(--rv-muted);
  }
  /* Onde na alteração em lote: Manter, Nenhum, Casa, Bens */
  .chip-row.where.four {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  @media (min-width: 600px) {
    .chip-row.where.four {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
  }
  /* Repete: o jeito (Não, Depois de concluir, Dias da semana, Todo mês) e, embaixo, o que vale dele; os dias da semana em bolinhas D S T Q Q S S,
     como na CronologIA */
  .chip-row.grid.rep-modes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .chip-row.grid.rep-sub,
  .field .wdp-row,
  .field .rep-modes + .time-row {
    margin-top: 10px;
  }
  .field .wdp-row {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 44px));
    justify-content: space-between;
    gap: 4px;
  }
  .field .wdp {
    aspect-ratio: 1;
    width: 100%;
    max-width: 44px;
    border-radius: 50%;
    border: 1.5px solid var(--rv-line-strong);
    background: transparent;
    font: inherit;
    font-size: 15px;
    font-weight: 700;
    color: var(--rv-text-2);
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .field .wdp.on {
    background: var(--rv-accent);
    border-color: var(--rv-accent);
    color: var(--rv-on-accent);
  }
  /* Personalizar › Opções: as chaves com a letra dos títulos de cima (Cor, Ícone) */
  /* Os itens das Opções num quadro, recuado até depois do ícone do título, com a linha fina entre eles */
  .sheet .opt-rows {
    margin-left: 26px;
    padding: 2px 12px;
    border: 1px solid var(--rv-line);
    border-radius: 14px;
    background: var(--rv-surface-2);
  }
  .sheet .opt-rows .row {
    padding: 8px 0;
    border: 0;
  }
  .sheet .opt-rows .row + .row {
    border-top: 1px solid var(--rv-line);
  }
  .sheet .opt-rows .row .label {
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  .photo {
    position: relative;
    aspect-ratio: 1;
    border-radius: 12px;
    overflow: hidden;
    background: var(--rv-bg);
    border: 1px solid var(--rv-line);
  }
  .photo.busy {
    display: grid;
    place-items: center;
    color: var(--rv-muted);
  }
  .photo-open {
    display: block;
    width: 100%;
    height: 100%;
    padding: 0;
  }
  .photo-open img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
  /* Anexos: cada anexo numa linha (a foto pequena ou o PDF, o nome, tipo · tamanho · data e o que fazer) */
  .attachment-list {
    display: grid;
    gap: 8px;
    margin-top: 10px;
  }
  .attachment {
    display: grid;
    grid-template-columns: 56px minmax(0, 1fr);
    gap: 4px 12px;
    align-items: center;
    padding: 8px;
    border: 1px solid var(--rv-line);
    border-radius: 14px;
    background: var(--rv-surface);
  }
  .attachment.busy {
    grid-template-columns: auto 1fr;
    color: var(--rv-muted);
    min-height: 40px;
  }
  .attachment-thumb {
    width: 56px;
    height: 56px;
    border-radius: 10px;
    overflow: hidden;
    display: grid;
    place-items: center;
    padding: 0;
    background: var(--rv-bg);
    border: 1px solid var(--rv-line);
    color: var(--rv-text-2);
  }
  .attachment-thumb img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
  .attachment-thumb.pdf .i {
    width: 26px;
    height: 26px;
  }
  .attachment-txt {
    display: grid;
    min-width: 0;
    gap: 2px;
  }
  .attachment-name {
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .attachment-meta,
  .attachment-nb {
    font-size: 13px;
    color: var(--rv-muted);
  }
  .attachment-nb.error {
    color: var(--rv-late-ink);
  }
  .attachment-acts,
  .attachment-confirm,
  .attachment-sug {
    grid-column: 1 / -1;
  }
  .attachment-acts {
    display: flex;
    flex-wrap: wrap;
    gap: 0 14px;
  }
  .attachment-acts .text-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 40px;
    text-decoration: none;
  }
  .attachment-acts .text-btn .i {
    width: 18px;
    height: 18px;
  }
  .attachment-confirm,
  .attachment-sug {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 10px;
    border-radius: 10px;
    background: var(--rv-bg);
  }
  .attachment-confirm > span {
    flex: 1 1 100%;
  }
  .attachment-sug {
    display: grid;
  }
  .attachment-sug-t {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-weight: 600;
  }
  .attachment-sug-t .i {
    width: 18px;
    height: 18px;
  }
  .attachment-sug-l {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .attachment-sug-l > span {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .attachment-sug > .text-btn {
    justify-self: start;
  }
  /* Pela largura da lista, não da tela (a mesma linha fica na ficha, na janela e no celular). De 720 px: uma linha só, a foto, o nome (com o tipo
     embaixo) e os botões na direita; de 480 a 719: os botões embaixo, dois por linha e da mesma largura (um que não cabe na metade vai sozinho; o
     último, sozinho, fica na metade); abaixo de 480, como era */
  .attachment-list {
    container: anexos / inline-size;
  }
  @container anexos (min-width: 480px) and (max-width: 719.98px) {
    .attachment > .attachment-acts:has(> :nth-child(2)) > * {
      flex: 0 0 calc(50% - 7.5px);
      min-width: max-content;
      white-space: nowrap;
    }
  }
  @container anexos (min-width: 720px) {
    .attachment {
      grid-template-columns: 56px minmax(0, 1fr) auto;
    }
    .attachment > .attachment-acts {
      grid-column: 3;
      flex-wrap: nowrap;
      white-space: nowrap;
    }
  }
  .photo-view {
    position: fixed;
    inset: 0;
    z-index: 60;
    display: grid;
    place-items: center;
    background: rgba(0, 0, 0, 0.9);
    padding: 12px;
  }
  /* A foto em pé inteira na tela (os 100% do max-height não valiam numa grade sem altura) */
  .photo-view img {
    max-width: 100%;
    max-height: calc(100vh - 24px);
    max-height: calc(100dvh - 24px);
    object-fit: contain;
    border-radius: 8px;
  }
  .photo-missing {
    margin: 0;
    color: #fff;
    font-size: 15px;
    text-align: center;
  }
  .photo-view .photo-close {
    position: absolute;
    top: 12px;
    right: 12px;
    background: rgba(0, 0, 0, 0.6);
    color: #fff;
  }
  .row.inact .label {
    color: var(--rv-text-2);
  }
  /* Dados: the buttons of the family (the GerencIA is the model): the width of the card on the phone (250 px from
     1000 px on), the same height, the icon beside the text; Criar backup full, the others with a border, Apagar tudo red */
  .opts .btn,
  .queue > .sec-actions .btn,
  #dados .opts .btn,
  #dados .sec-actions .btn {
    flex: 1 1 100%;
    width: 100%;
    min-height: 50px;
    font-size: 15px;
    padding: 0 18px;
    justify-content: center;
    white-space: nowrap;
  }
  @media (min-width: 1000px) {
    .opts .btn,
    .queue > .sec-actions .btn,
    #dados .opts .btn,
    #dados .sec-actions .btn {
      flex: none;
      width: 280px;
      max-width: 100%;
    }
    .queue > .sec-actions,
    #dados .sec-actions:not(.two) {
      display: flex;
      justify-content: flex-end;
    }
  }
  #dados .sec-actions.two .btn {
    width: auto;
    min-width: 0;
    padding: 0 10px;
  }
  /* O ícone do Criar backup e do Ver backups fica; o no-clipping.js quebra o nome antes */
  @media (min-width: 1000px) {    #dados .sec-actions.two .btn {
      width: 280px;
    }
  }
  .data-item b {
    display: block;
    font-weight: 600;
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }
  .data-item span {
    display: block;
    font-size: 13px;
    color: var(--rv-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .sheet .data-item span {
    white-space: normal;
  }
  .data-item > div:has(> b > .lbl-ic) > span {
    padding-left: 26px;
    margin-top: 2px;
  }
  .data-row code {
    font-size: 13px;
    padding: 1px 5px;
    border-radius: 6px;
    background: var(--rv-line);
  }
  .seg.compact .i {
    width: 16px;
    height: 16px;
  }
  .more-tabs {
    position: relative;
    margin: 0;
    box-shadow: 0 0 0 6px var(--rv-bg);
  }
  .tabs-end .i {
    width: 18px;
    height: 18px;
  }
  .more-tabs button {
    flex: 1 0 auto;
    padding-left: 6px;
    padding-right: 6px;
    white-space: nowrap;
  }
  /* the icons only where there is room for them */
  @media (max-width: 600px) {
    .more-tabs .i {
      display: none;
    }
  }
  /* phones: smaller so the four fit (below ~340 px the bar scrolls sideways) */
  @media (max-width: 440px) {    .more-tabs button {
      font-size: 13px;
      padding-left: 4px;
      padding-right: 4px;
    }
  }
  .side-brand {
    font-family: var(--rv-display);
    font-size: 23px;
    font-weight: 700;
    line-height: 1;
    padding: 4px 10px 18px;
    color: var(--rv-text);
  }
  .side-brand span {
    color: var(--rv-accent-ink);
  }
  .side-link .i {
    width: 20px;
    height: 20px;
    flex: none;
    color: var(--rv-muted);
  }
  .side-link[aria-current="page"] .i {
    color: var(--rv-accent-ink);
  }
  .side-tile .i {
    width: 15px;
    height: 15px;
  }
  .sl-name {
    flex: 1;
    min-width: 0;
    line-height: 1.25;
    overflow-wrap: break-word;
  }
  .side-fold .i {
    width: 20px;
    height: 20px;
  }
`;
