// Preencher com a IA, a câmera e o que veio de fora.
import { css } from "../../vendor/lit-all.min.js";

export const importStyles = css`
  /* ---------- import ---------- */
  /* Colar mensagem, Escolher fotos ou PDF e Digitalizar com IA são as escolhas de sempre (.chip-row.grid). Sem câmera (o http), o Digitalizar diz
     por quê embaixo do nome */
  .pick.no-cam {
    border-style: dashed;
  }
  .pick.no-cam small {
    display: block;
    font-size: 12px;
    font-weight: 500;
    color: var(--rv-late-ink);
  }
  .ai-box .i {
    flex: none;
    width: 18px;
    height: 18px;
    margin-top: 1px;
    color: var(--rv-warn, #b45309);
  }
  /* Parado, o texto no cinza do app (legível) e só o ícone apagado */
  .panel.paused .row:not(.switch-row) :is(.label, .hint),
  .sub-box.paused .row :is(.label, .hint) {
    color: var(--rv-muted);
  }
  .panel.paused .row:not(.switch-row) .tile,
  .sub-box.paused .row .tile {
    opacity: 0.55;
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
  .imp-list {
    border: 1px solid var(--rv-line);
    border-radius: 16px;
    padding: 4px 6px 10px 12px;
    margin-bottom: 18px;
  }
  .imp-row {
    display: flex;
    align-items: center;
    gap: 10px;
    border-bottom: 1px solid var(--rv-line);
    padding: 4px 0;
  }
  /* Escolher é o círculo do Selecionar (a .sel-mark do search.js), com 44 px de toque */
  .imp-row .check {
    width: 26px;
    height: 26px;
    border-width: 2px;
    border-radius: 50%;
    margin: 0;
  }
  .imp-row .check::after {
    inset: -11px;
  }
  .imp-row .check .i {
    width: 15px;
    height: 15px;
    stroke-width: 3;
  }
  /* the text of each item: all of it, growing with the text (was one line, cut) */
  .imp-row .imp-text {
    flex: 1;
    min-width: 0;
    border: 0;
    outline: 0;
    background: none;
    font: inherit;
    font-size: 16px;
    line-height: 1.35;
    color: var(--rv-text);
    min-height: 0; /* A altura do texto, no meio da linha com o círculo e o X */
    padding: 10px 0;
    resize: none;
    field-sizing: content;
  }
  .imp-row.off .imp-text {
    color: var(--rv-muted);
    text-decoration: line-through;
  }
  /* the list, the room and the equipment of each item: chips under the text, a native picker over them */
  .imp-row.has-dest {
    flex-wrap: wrap;
    row-gap: 0;
    padding-bottom: 10px;
  }
  .imp-dest {
    position: relative;
    flex: 0 1 auto;
    display: flex;
    align-items: center;
    gap: 6px;
    max-width: 100%;
    min-height: 28px;
    padding: 4px 10px;
    border-radius: 14px;
    background: var(--cs);
    color: var(--ci);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    box-sizing: border-box;
  }
  .imp-dest .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--c);
    flex: none;
  }
  .imp-dest .dname {
    min-width: 0;
    line-height: 1.25;
    text-align: left;
    overflow-wrap: break-word;
  }
  .imp-dest .i {
    width: 14px;
    height: 14px;
    flex: none;
  }
  /* 44 px de toque, 8 a mais em cima e embaixo da etiqueta (a caixa de escolha fica por cima) */
  .imp-dest::before,
  .imp-dest select {
    position: absolute;
    inset: -8px 0;
  }
  .imp-dest::before {
    content: "";
  }
  .imp-dest select {
    width: 100%;
    height: calc(100% + 16px);
    opacity: 0;
    cursor: pointer;
    font-size: 16px;
  }
  .imp-dest:focus-within {
    outline: 2px solid var(--c);
    outline-offset: 1px;
  }
  /* the room chip: neutral, beside the list chip */
  .imp-dest.imp-room {
    --c: var(--rv-muted);
    --cs: color-mix(in srgb, var(--rv-muted) 14%, transparent);
    --ci: var(--rv-text-2);
  }
  /* list, room and equipment under the text: they wrap, all with the indent of the text */
  .imp-chips {
    /* por cima do respiro de baixo do texto: o toque perto da etiqueta é dela, sem abrir o teclado; o resto da fileira não
       tira nada do toque do círculo nem do X */
    position: relative;
    pointer-events: none;
    flex-basis: 100%;
    display: flex;
    flex-wrap: wrap;
    gap: 10px 6px;
    margin-top: -8px;
    padding: 8px 0 0 36px;
    box-sizing: border-box;
    min-width: 0;
  }
  .imp-chips > * {
    pointer-events: auto;
  }
  /* the equipment of a row: the search opens under it */
  .imp-eq {
    flex-basis: 100%;
    padding: 10px 0 2px 36px;
    box-sizing: border-box;
    display: grid;
    gap: 6px;
  }
  button.imp-dest {
    font: inherit;
    font-size: 13px;
    font-weight: 600;
    border: 0;
  }
  .imp-dest.open {
    outline: 2px solid var(--c);
    outline-offset: 1px;
  }
  .imp-dest.imp-room.none,
  .imp-row.off .imp-dest {
    --c: var(--rv-muted);
    --cs: var(--rv-surface-2);
    --ci: var(--rv-muted);
  }
  .icon-btn.mini {
    position: relative;
    width: 36px;
    height: 36px;
    color: var(--rv-faint);
  }
  .icon-btn.mini .i {
    width: 18px;
    height: 18px;
  }
  .imp-list .add-row {
    width: 100%;
    justify-content: center;
    margin-top: 10px;
  }
  .sheet-note.with-icon {
    display: flex;
    gap: 8px;
    align-items: flex-start;
  }
  .sheet-note.with-icon .i {
    flex: none;
    width: 16px;
    height: 16px;
    margin-top: 2px;
  }
  .ro-item {
    border: 1px solid var(--rv-line);
    background: var(--rv-surface-2);
    border-radius: 14px;
    padding: 14px;
    display: grid;
    gap: 8px;
  }
  .ro-item b {
    font-size: 17px;
    line-height: 1.35;
    color: var(--rv-text);
    overflow-wrap: anywhere;
  }
  .ro-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .ro-tags .tag {
    max-width: 100%;
    white-space: normal;
  }
  .ro-item p {
    margin: 0;
    font-size: 14px;
    line-height: 1.45;
    color: var(--rv-muted);
    white-space: pre-line;
    overflow-wrap: anywhere;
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
    display: inline-flex;
    align-items: center;
    gap: 6px;
    justify-self: end;
    padding: 12px 16px;
    border-radius: var(--rv-r-ctl);
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    font-weight: 600;
    font-size: 15px;
  }
  /* the Mais fotos and the Digitalizar mais of Ler com IA. Era .more-row, o nome das linhas do Mais, e esta regra (que vinha depois) passava por
     cima delas: a margem de -6 px em cima e 18 px embaixo deixava o conteúdo no alto */
  .more-photos {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin: -6px 0 18px;
  }
`;
