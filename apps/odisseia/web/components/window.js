/* As janelas: abrir, desenhar, fechar e perguntar se salva. */
import { sheetChanged } from "../core/navigation.js";
import { S, readJSON } from "../core/state.js";
import { addSheet, pasteSheet, speakSheet } from "../screens/add-title.js";
import { librarySheet, categorySheet, batchSheet, handSheet } from "../screens/categories.js";
import { orderSheet } from "../screens/charts.js";
import { conversationSheet, iaOn } from "../screens/chat.js";
import { catTitleSheet, togetherSheet, drawingLotsSheet } from "../screens/draw-title.js";
import { lookNews } from "../screens/research.js";
import { streamSheet } from "../screens/search.js";
import { watchedSheet, zipsSheet } from "../screens/settings-data.js";
import { collectionSheet, sheetStatusTitle, titleSheet } from "../screens/title-sheet.js";
import { focusOf, returnFocus } from "../shared/keep-focus.js";
import { append, draw, html, keyed, nothing } from "../shared/lit.js";
import { fieldValue, emptyOf } from "./fields.js";
import { $, ic } from "./icons.js";

// O campo pintado de novo volta com a mesma seleção (o começo, o fim e o lado), não só com o cursor no começo dela: com o texto marcado para ser
// trocado, a lista que chega no meio (o «Em alta» do Adicionar) fazia o que se digitava entrar antes do texto («viagemvi») em vez de trocar
export function selectionOf(a) { try { return a && a.selectionStart != null ? [a.selectionStart, a.selectionEnd, a.selectionDirection || 'none'] : null; } catch { return null; } }
export function voltarAoCampo(x, s) {
  if (x !== document.activeElement) x.focus({ preventScroll: true });
  const a = selectionOf(x);
  if (s && a && (a[0] !== s[0] || a[1] !== s[1])) { try { x.setSelectionRange(s[0], s[1], s[2]); } catch { /* sem seleção */ } }
}

/**
 * As janelas com campos (o Adicionar, a ficha do título, a categoria, o Alterar); a Conversa, os Backups, as Versões e a coleção ficam com os 600
 * px.
 */
const WIDE_SHEETS = ['adicionar', 'titulo', 'sit-titulo', 'mao', 'cat-titulo', 'categoria', 'lote'];
const FIELD_NAME = '#cat-nome, #mao-nome';

export function renderDialogWindow() {
  const el = $('#window');
  const f = S.folha;
  const ofTitle = f && ['titulo', 'cat-titulo', 'sit-titulo'].includes(f.tipo), t = ofTitle ? S.e.titulos.find(x => x.id === f.id) : null;
  const j = !f || (ofTitle && !t) || (f.tipo === 'conversa' && !iaOn()) || (f.tipo === 'falar' && !S.add) ? null : f.tipo === 'conversa' ? conversationSheet() : f.tipo === 'falar' ? speakSheet() : f.tipo === 'adicionar' ? addSheet() : f.tipo === 'colar' && S.add ? pasteSheet() : f.tipo === 'colecao' ? collectionSheet(f)
    : f.tipo === 'gr-ordem' ? orderSheet(f) : f.tipo === 'categoria' ? categorySheet(f) : f.tipo === 'bib' ? librarySheet(f) : f.tipo === 'lote' ? batchSheet() : f.tipo === 'mao' ? handSheet(f) : f.tipo === 'sorteio' ? drawingLotsSheet() : f.tipo === 'juntos' ? togetherSheet() : f.tipo === 'stream' ? streamSheet(f) : f.tipo === 'sit-titulo' ? sheetStatusTitle(t) : f.tipo === 'cat-titulo' ? catTitleSheet(t)
      : f.tipo === 'backups' || f.tipo === 'versoes' ? zipsSheet(f) : f.tipo === 'assistidos' ? watchedSheet() : titleSheet(t);
  if (!j) {
    draw(nothing, el);
    document.body.classList.remove('with-dialog');
    return;
  }
  const key = f.tipo + (f.id || ''), bodyBefore = el.querySelector('.dialog-body'), scrolled = bodyBefore && bodyBefore.dataset.k === key ? bodyBefore.scrollTop : 0;
  const focus = document.activeElement && el.contains(document.activeElement) ? document.activeElement.id : '';
  const sel = focus && selectionOf(document.activeElement);
  const btFocus = !focus ? focusOf(el) : null;  // Um botão com o foco do teclado continua com ele
  // a mesma janela pintada de novo (um toque, a lista que chegou) não sobe outra vez
  const pinned = bodyBefore && bodyBefore.dataset.k === key;
  // As de adicionar e de editar vão até 1280 px no computador (WIDE_SHEETS)
  const broad = WIDE_SHEETS.includes(f.tipo);
  // O Falar, pequeno no computador (o .speak): o pé fica dentro do que rola, preso no fim da janela (o position: sticky); o da Conversa é o campo de
  // escrever, que não rola
  const foot = j.pe ? html`<div class="dialog-footer">${j.pe}</div>` : '';
  // keyed: outra janela nasce de novo; a mesma, só o que mudou
  draw(keyed(key, html`<div class="veil" data-a="fechar"></div><div class="page-sheet${j.alta ? ' high' : ''}${j.conversa ? ' conversation' : ''}${pinned ? ' fixed' : ''}${broad ? ' is-wide' : ''}${f.tipo === 'falar' ? ' speak' : ''}" role="dialog" aria-modal="true" tabindex="-1" aria-label="${j.titulo}">
      <div class="dialog-header"><h2><span class="dialog-ic">${ic(j.icone)}</span><span class="dialog-tt">${j.titulo}</span></h2><button class="close" data-a="fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>
      <div class="dialog-body" data-k="${key}"><div class="dialog-middle">${j.corpo}</div>${j.conversa ? '' : foot}</div>${j.conversa ? foot : ''}</div>
      ${S.sair && sheetChanged() ? html`<div class="leave-backdrop" data-a="sair-ficar"><div class="leave-box" role="alertdialog" aria-modal="true" aria-labelledby="leave-t" data-a="sair-nada">
        <h2 id="leave-t"><span class="dialog-ic" aria-hidden="true">${ic('alert')}</span>Salvar as mudanças?</h2>
        <div class="actions two-cols"><button class="btn risk" data-a="sair-descartar">${ic('x', 'ic-s')}Descartar</button><button class="btn pri" data-a="sair-salvar">${ic('check', 'ic-s')}Salvar</button></div></div></div>` : ''}`), el);
  document.body.classList.add('with-dialog');
  const body = el.querySelector('.dialog-body');
  // Cada campo da janela fecha e abre pelo título, com a seta no canto; o aparelho lembra (pelo título): o nome do que se cria ou edita fica sempre
  // aberto, também no aparelho que o tinha fechado
  const F = new Set(readJSON('odisseia-campos', []));
  body.querySelectorAll('.dialog-middle > .form-field, .dialog-middle > .fields-pair > .form-field').forEach(c => {
    const r = c.querySelector(':scope > .lbl, :scope > label');
    if (!r || !c.children[1] || c.querySelector(FIELD_NAME)) return;
    const k = [...r.childNodes].filter(n => n.nodeType === 3 || (n.nodeType === 1 && !n.matches('.fl-val'))).map(n => n.textContent).join('').trim().replace(/^\d+ /, '');
    r.classList.add('fold-field');
    r.dataset.campo = k;
    r.setAttribute('role', 'button');
    const closed = F.has(k) && !(f.nov && c.classList.contains('news-field'));  // Quem veio pelas novidades acha a seção aberta
    r.setAttribute('aria-expanded', String(!closed));
    // Fechado, o escolhido ou o escrito ao lado do título, como nos outros apps
    const v = fieldValue(c) || (c.dataset.resumo != null ? '' : emptyOf(k));
    append(html`<span class="fl-val">${v ? `· ${v}` : ''}</span>${ic('chev', 'ic-s arrow')}`, r);
    c.classList.toggle('is-closed', closed);
  });
  if (scrolled) body.scrollTop = scrolled;
  lookNews(f, body);
  if (j.conversa && S.ch.rolar) { body.scrollTop = body.scrollHeight; S.ch.rolar = false; }  // a mensagem nova à vista
  if (focus && $('#' + focus)) voltarAoCampo($('#' + focus), sel);
  else if (btFocus) returnFocus(el, btFocus);
  else if (S.focarFolha) { S.focarFolha = false; const fo = el.querySelector('.page-sheet'); if (fo) fo.focus({ preventScroll: true }); }
}
